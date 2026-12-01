import json
import unittest

from gerar_dados_demonstrativos import GEOJSON_PADRAO, gerar_csv_demonstrativo
from importador import COLUNAS_CSV, validar_csv


class TestGerador(unittest.TestCase):
    def test_cobre_todos_os_codigos_do_geojson_no_contrato(self):
        dados = json.loads(GEOJSON_PADRAO.read_text(encoding='utf-8'))
        codigos = {f['properties']['codigo_bairro'] for f in dados['features']}
        conteudo = gerar_csv_demonstrativo(codigos, 2026, 42)
        tabela, erros = validar_csv(conteudo, codigos)
        self.assertEqual(erros, [])
        self.assertEqual(tabela.columns.tolist(), COLUNAS_CSV)
        self.assertEqual(len(tabela), len(codigos))
        self.assertEqual(set(tabela['codigo_bairro']), codigos)
        self.assertEqual(set(tabela['ano_referencia']), {2026})

    def test_semente_e_ordem_reproduziveis(self):
        primeiro = gerar_csv_demonstrativo(['0001', '0002'], 2026, 42)
        segundo = gerar_csv_demonstrativo(['0002', '0001'], 2026, 42)
        self.assertEqual(primeiro, segundo)
        self.assertNotEqual(primeiro, gerar_csv_demonstrativo(['0001', '0002'], 2026, 43))

    def test_ano_invalido_nao_gera_csv(self):
        with self.assertRaisesRegex(ValueError, 'quatro dígitos'):
            gerar_csv_demonstrativo({'0001'}, 26)
