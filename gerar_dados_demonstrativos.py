"""Gera indicadores inteiramente sintéticos, sem fontes ou significado empírico."""
import argparse
import csv
from io import StringIO
import json
from pathlib import Path
import random

from importador import COLUNAS_CSV, validar_csv

BASE_DIR = Path(__file__).resolve().parent
GEOJSON_PADRAO = BASE_DIR / 'static' / 'geojson' / 'bairros_ibge2022.geojson'
SAIDA_PADRAO = BASE_DIR / 'dados' / 'indicadores_demonstrativos.csv'


def gerar_csv_demonstrativo(codigos, ano_referencia=2026, semente=42):
    """Retorna CSV UTF-8 reproduzível, ordenado por código territorial."""
    codigos = set(codigos)
    aleatorio = random.Random(semente)
    arquivo = StringIO(newline='')
    escritor = csv.writer(arquivo, lineterminator='\n')
    escritor.writerow(COLUNAS_CSV)
    for codigo in sorted(codigos):
        escritor.writerow([
            codigo, ano_referencia,
            f'{aleatorio.uniform(0, 100):.2f}', aleatorio.randint(0, 12),
            f'{aleatorio.uniform(0, 100):.2f}', aleatorio.randint(0, 30),
            f'{aleatorio.uniform(0, 100):.2f}', f'{aleatorio.uniform(0, 100):.2f}',
            f'{aleatorio.uniform(0, 5000):.2f}', f'{aleatorio.uniform(0, 100):.2f}',
        ])
    conteudo = arquivo.getvalue().encode('utf-8')
    _, erros = validar_csv(conteudo, set(codigos))
    if erros:
        raise ValueError('; '.join(erros))
    return conteudo


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--geojson', type=Path, default=GEOJSON_PADRAO)
    parser.add_argument('--saida', type=Path, default=SAIDA_PADRAO)
    parser.add_argument('--ano', type=int, default=2026)
    parser.add_argument('--semente', type=int, default=42)
    argumentos = parser.parse_args()
    try:
        dados = json.loads(argumentos.geojson.read_text(encoding='utf-8'))
        codigos = {str(f['properties']['codigo_bairro']) for f in dados['features']}
        conteudo = gerar_csv_demonstrativo(codigos, argumentos.ano, argumentos.semente)
        argumentos.saida.parent.mkdir(parents=True, exist_ok=True)
        argumentos.saida.write_bytes(conteudo)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(1, f'Não foi possível gerar o CSV demonstrativo: {exc}\n')
    print(f'CSV DEMONSTRATIVO gerado: {argumentos.saida}')
    print(f'{len(codigos)} bairros; ano {argumentos.ano}; semente {argumentos.semente}.')
    print('Valores inteiramente sintéticos, sem validade estatística. Banco não alterado.')


if __name__ == '__main__':
    main()
