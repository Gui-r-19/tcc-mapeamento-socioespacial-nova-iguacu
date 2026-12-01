"""Contrato CSV, validação sem efeitos colaterais e importação transacional."""
import csv
from io import StringIO
from math import isfinite
import re
import pandas as pd
from database import codigos_cadastrados, substituir_indicadores

INDICADORES = [
    {'campo': 'cobertura_aps', 'rotulo': 'Cobertura da Atenção Primária', 'dimensao': 'Saúde', 'unidade': '%'},
    {'campo': 'quantidade_ubs', 'rotulo': 'Quantidade de UBS', 'dimensao': 'Saúde', 'unidade': 'unidades'},
    {'campo': 'taxa_alfabetizacao', 'rotulo': 'Taxa de alfabetização (15+)', 'dimensao': 'Educação', 'unidade': '%'},
    {'campo': 'quantidade_escolas', 'rotulo': 'Quantidade de escolas públicas', 'dimensao': 'Educação', 'unidade': 'unidades'},
    {'campo': 'cobertura_esgoto', 'rotulo': 'Cobertura de esgoto', 'dimensao': 'Saneamento', 'unidade': '%'},
    {'campo': 'acesso_agua_tratada', 'rotulo': 'Acesso à água tratada', 'dimensao': 'Saneamento', 'unidade': '%'},
    {'campo': 'renda_per_capita', 'rotulo': 'Renda mensal per capita', 'dimensao': 'Renda', 'unidade': 'R$'},
    {'campo': 'populacao_baixa_renda', 'rotulo': 'População de baixa renda', 'dimensao': 'Renda', 'unidade': '%'},
]
COLUNAS_CSV = ['codigo_bairro', 'ano_referencia', *[i['campo'] for i in INDICADORES]]
PERCENTUAIS = {'cobertura_aps', 'taxa_alfabetizacao', 'cobertura_esgoto',
               'acesso_agua_tratada', 'populacao_baixa_renda'}
INTEIROS = {'quantidade_ubs', 'quantidade_escolas'}
DECIMAL = re.compile(r'^(?:0|[1-9][0-9]*)(?:\.[0-9]+)?$')


def validar_csv(conteudo: bytes, codigos_esperados: set[str]):
    """Retorna (DataFrame normalizado | None, erros: list[str]). Não altera dados ativos."""
    erros = []
    try:
        texto = conteudo.decode('utf-8-sig')
        if '\x00' in texto:
            raise ValueError('O arquivo contém um caractere nulo.')
        leitor = csv.reader(StringIO(texto, newline=''), strict=True)
        cabecalho = next(leitor, [])
        # Pandas renomeia cabeçalhos repetidos e pode interpretar campos extras
        # como índice. A leitura estrita evita aceitar esses arquivos alterados.
        if len(cabecalho) != len(set(cabecalho)):
            return None, ['O arquivo possui nomes de colunas duplicados.']
        faltantes = sorted(set(COLUNAS_CSV) - set(cabecalho))
        extras = sorted(set(cabecalho) - set(COLUNAS_CSV))
        if faltantes:
            erros.append('Colunas ausentes: ' + ', '.join(faltantes))
        if extras:
            erros.append('Colunas desconhecidas: ' + ', '.join(extras))
        if erros:
            return None, erros
        for campos in leitor:
            if campos and len(campos) != len(cabecalho):
                return None, [f'Quantidade de campos inválida na linha {leitor.line_num}: '
                              f'esperados {len(cabecalho)}; recebidos {len(campos)}.']
        # dtype=str impede conversão acidental de códigos que são identificadores.
        tabela = pd.read_csv(StringIO(texto), sep=',', dtype=str,
                             keep_default_na=False, on_bad_lines='error')
    except (UnicodeDecodeError, csv.Error, pd.errors.ParserError, ValueError, pd.errors.EmptyDataError) as exc:
        return None, [f'Não foi possível ler o CSV UTF-8: {exc}']
    if tabela.empty:
        return None, ['O CSV não possui registros.']
    if len(tabela) != len(codigos_esperados):
        erros.append(f'Esperados {len(codigos_esperados)} bairros; recebidos {len(tabela)} registros.')

    erros.extend(validar_bairros(tabela['codigo_bairro'], codigos_esperados))
    for coluna in COLUNAS_CSV:
        valores = tabela[coluna]
        if valores.str.strip().eq('').any() or valores.isna().any():
            erros.append(f'Campo obrigatório em branco: {coluna}.')
    if erros:
        return None, erros

    erros.extend(validar_anos(tabela['ano_referencia']))
    erros.extend(validar_valores(tabela))
    if erros:
        return None, erros

    tabela = tabela[COLUNAS_CSV].copy()
    tabela['ano_referencia'] = tabela['ano_referencia'].astype(int)
    for coluna in COLUNAS_CSV[2:]:
        tipo = 'int64' if coluna in INTEIROS else float
        tabela[coluna] = pd.to_numeric(tabela[coluna]).astype(tipo)
    return tabela, []


def validar_bairros(codigos, codigos_esperados):
    erros = []
    if codigos.duplicated().any():
        erros.append('Códigos duplicados: ' + ', '.join(sorted(codigos[codigos.duplicated()].unique())))
    encontrados = set(codigos)
    desconhecidos = sorted(encontrados - codigos_esperados)
    ausentes = sorted(codigos_esperados - encontrados)
    if desconhecidos:
        erros.append('Códigos desconhecidos: ' + ', '.join(desconhecidos))
    if ausentes:
        erros.append('Bairros não informados: ' + ', '.join(ausentes))

    return erros


def validar_anos(anos):
    erros = []
    if not anos.map(lambda x: bool(re.fullmatch(r'[0-9]{4}', x)) and int(x) > 0).all():
        erros.append('ano_referencia deve ser um ano válido de quatro dígitos.')
    if anos.nunique() != 1:
        erros.append('O CSV deve conter um único ano de referência.')

    return erros


def validar_valores(tabela):
    erros = []
    for coluna in COLUNAS_CSV[2:]:
        valores = tabela[coluna]
        padrao = r'^(0|[1-9][0-9]*)$' if coluna in INTEIROS else DECIMAL.pattern
        if not valores.str.fullmatch(padrao).all():
            erros.append(f'Valor com formato inválido em {coluna}: use número não negativo, ponto decimal e inteiro para contagens.')
            continue
        if coluna in INTEIROS:
            # SQLite armazena inteiros de até 64 bits com sinal. Comparar o
            # texto evita perda de precisão ou overflow durante a conversão.
            limite = '9223372036854775807'
            if not valores.map(lambda v: len(v) < len(limite) or
                               (len(v) == len(limite) and v <= limite)).all():
                erros.append(f'Valor inteiro fora do limite do SQLite em {coluna}.')
                continue
        numericos = pd.to_numeric(valores, errors='coerce')
        if not numericos.map(isfinite).all():
            erros.append(f'Valor numérico não representável em {coluna}.')
        elif coluna in PERCENTUAIS and not numericos.between(0, 100).all():
            erros.append(f'{coluna} deve estar entre 0 e 100.')
    return erros


def preparar_importacao(conteudo: bytes, caminho_db):
    """Valida usando o cadastro ativo, sem iniciar a substituição dos dados."""
    codigos = codigos_cadastrados(caminho_db)
    if not codigos:
        return None, ['Não há bairros cadastrados para validar a importação.']
    return validar_csv(conteudo, codigos)


def importar_csv(conteudo: bytes, caminho_db):
    """Valida e persiste tudo; retorna (tabela, erros) e propaga falhas de escrita.

    A interface chamadora deve obter a confirmação explícita do usuário antes
    desta chamada. CSV rejeitado retorna (None, erros), sem iniciar a escrita.
    """
    tabela, erros = preparar_importacao(conteudo, caminho_db)
    if erros:
        return None, erros
    substituir_indicadores(caminho_db, tabela.to_dict(orient='records'))
    return tabela, []
