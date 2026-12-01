import unittest
from importador import validar_csv, COLUNAS_CSV

CODIGOS = {'3303500001', '3303500002'}

def linha(codigo, ano='2026', ubs='3', aps='50.5'):
    return [codigo, ano, aps, ubs, '95.5', '6', '60', '75', '1350.00', '27.3']

def criar_csv(linhas):
    return ('\n'.join([','.join(COLUNAS_CSV)] + [','.join(l) for l in linhas]) + '\n').encode('utf-8')

class TestImportador(unittest.TestCase):
    def test_valido(self):
        df, erros = validar_csv(criar_csv([linha('3303500001'), linha('3303500002')]), CODIGOS)
        self.assertEqual(erros, [])
        self.assertEqual(len(df), 2)

    def test_codigo_duplicado_e_ausente(self):
        _, erros = validar_csv(criar_csv([linha('3303500001'), linha('3303500001')]), CODIGOS)
        self.assertTrue(any('duplicados' in e for e in erros))
        self.assertTrue(any('não informados' in e for e in erros))

    def test_percentual_invalido(self):
        _, erros = validar_csv(criar_csv([linha('3303500001',aps='105'), linha('3303500002')]), CODIGOS)
        self.assertTrue(any('entre 0 e 100' in e for e in erros))

    def test_contagem_inteira(self):
        _, erros = validar_csv(criar_csv([linha('3303500001',ubs='1.5'),linha('3303500002')]), CODIGOS)
        self.assertTrue(any('formato inválido' in e for e in erros))

    def test_ano_misto(self):
        _, erros = validar_csv(criar_csv([linha('3303500001',ano='2026'),linha('3303500002',ano='2025')]), CODIGOS)
        self.assertTrue(any('único ano' in e for e in erros))

    def test_coluna_extra(self):
        data=criar_csv([linha('3303500001'),linha('3303500002')]).decode()
        data=data.replace('codigo_bairro,','extra,codigo_bairro,',1)
        _, erros = validar_csv(data.encode(), CODIGOS)
        self.assertTrue(any('desconhecidas' in e for e in erros))

    def assert_rejeitado(self, conteudo, mensagem):
        tabela, erros = validar_csv(conteudo, CODIGOS)
        self.assertIsNone(tabela)
        self.assertTrue(any(mensagem in erro for erro in erros), erros)

    def test_codigo_desconhecido(self):
        self.assert_rejeitado(criar_csv([linha('3303500001'), linha('9999999999')]), 'desconhecidos')

    def test_bairro_ausente(self):
        self.assert_rejeitado(criar_csv([linha('3303500001')]), 'não informados')

    def test_coluna_obrigatoria_ausente(self):
        conteudo = criar_csv([linha('3303500001'), linha('3303500002')]).decode()
        linhas = [','.join(l.split(',')[:-1]) for l in conteudo.splitlines()]
        self.assert_rejeitado('\n'.join(linhas).encode(), 'Colunas ausentes: populacao_baixa_renda')

    def test_coluna_duplicada(self):
        conteudo = criar_csv([linha('3303500001'), linha('3303500002')])
        conteudo = conteudo.replace(b'cobertura_aps', b'quantidade_ubs', 1)
        self.assert_rejeitado(conteudo, 'colunas duplicados')

    def test_valores_negativos(self):
        for coluna in COLUNAS_CSV[2:]:
            with self.subTest(coluna=coluna):
                registro = linha('3303500001')
                registro[COLUNAS_CSV.index(coluna)] = '-1'
                self.assert_rejeitado(criar_csv([registro, linha('3303500002')]), 'formato inválido')

    def test_todos_os_percentuais_limitados(self):
        from importador import PERCENTUAIS
        for coluna in PERCENTUAIS:
            with self.subTest(coluna=coluna):
                registro = linha('3303500001')
                registro[COLUNAS_CSV.index(coluna)] = '100.01'
                self.assert_rejeitado(criar_csv([registro, linha('3303500002')]), 'entre 0 e 100')

    def test_campos_vazios_ou_so_espacos(self):
        for coluna in range(len(COLUNAS_CSV)):
            for valor in ('', '   '):
                with self.subTest(coluna=COLUNAS_CSV[coluna], valor=valor):
                    registro = linha('3303500001')
                    registro[coluna] = valor
                    self.assert_rejeitado(criar_csv([registro, linha('3303500002')]), 'em branco')

    def test_ano_deve_ter_quatro_digitos(self):
        for ano in ('26', '20260', '2026.0', 'abcd', '0000'):
            with self.subTest(ano=ano):
                self.assert_rejeitado(criar_csv([linha('3303500001', ano=ano),
                                                linha('3303500002', ano=ano)]), 'quatro dígitos')

    def test_codigos_preservam_zeros_a_esquerda(self):
        tabela, erros = validar_csv(criar_csv([linha('0001'), linha('0002')]), {'0001', '0002'})
        self.assertEqual(erros, [])
        self.assertEqual(tabela['codigo_bairro'].tolist(), ['0001', '0002'])

    def test_codificacao_invalida(self):
        self.assert_rejeitado(b'\xff\xfe', 'CSV UTF-8')

    def test_utf8_com_bom(self):
        tabela, erros = validar_csv(b'\xef\xbb\xbf' + criar_csv([linha('3303500001'),
                                                                   linha('3303500002')]), CODIGOS)
        self.assertEqual(erros, [])
        self.assertEqual(len(tabela), 2)

    def test_delimitador_invalido(self):
        conteudo = criar_csv([linha('3303500001'), linha('3303500002')]).replace(b',', b';')
        self.assert_rejeitado(conteudo, 'Colunas ausentes')

    def test_virgula_decimal_rejeitada(self):
        self.assert_rejeitado(criar_csv([linha('3303500001', aps='"50,5"'),
                                        linha('3303500002')]), 'formato inválido')

    def test_linhas_com_campos_a_mais_ou_a_menos(self):
        for registro in (linha('3303500001') + ['extra'], linha('3303500001')[:-1]):
            with self.subTest(registro=registro):
                self.assert_rejeitado(criar_csv([registro, linha('3303500002')]), 'Quantidade de campos inválida')

    def test_arquivo_vazio_ou_sem_registros(self):
        for conteudo in (b'', criar_csv([])):
            with self.subTest(conteudo=conteudo):
                tabela, erros = validar_csv(conteudo, CODIGOS)
                self.assertIsNone(tabela)
                self.assertTrue(erros)

    def test_csv_com_aspas_malformadas(self):
        conteudo = criar_csv([linha('3303500001'), linha('3303500002')])
        self.assert_rejeitado(conteudo + b'"incompleto', 'CSV UTF-8')

    def test_valores_nao_finitos_ou_nao_representaveis(self):
        for valor in ('NaN', 'inf', 'Infinity', '9' * 400):
            with self.subTest(valor=valor):
                registro = linha('3303500001')
                registro[8] = valor
                tabela, erros = validar_csv(criar_csv([registro, linha('3303500002')]), CODIGOS)
                self.assertIsNone(tabela)
                self.assertTrue(erros)

    def test_contagem_fora_do_limite_sqlite(self):
        for valor in ('9223372036854775808', '9' * 5000):
            with self.subTest(tamanho=len(valor)):
                self.assert_rejeitado(criar_csv([linha('3303500001', ubs=valor),
                                                linha('3303500002')]), 'limite do SQLite')

    def test_limites_validos(self):
        tabela, erros = validar_csv(criar_csv([linha('3303500001', aps='0', ubs='0'),
                                              linha('3303500002', aps='100', ubs='9223372036854775807')]), CODIGOS)
        self.assertEqual(erros, [])
        self.assertEqual(int(tabela['quantidade_ubs'].iloc[1]), 9223372036854775807)

    def test_caractere_nulo_rejeitado(self):
        self.assert_rejeitado(criar_csv([linha('3303500001', aps='50\x00invalido'),
                                        linha('3303500002')]), 'caractere nulo')

if __name__ == '__main__': unittest.main()
