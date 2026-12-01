from unittest.mock import patch

from database import consultar_indicadores, inicializar
from gerar_dados_demonstrativos import gerar_csv_demonstrativo
from importador import importar_csv, preparar_importacao
from tests.apoio import BancoTemporario


class TestIntegracaoImportacao(BancoTemporario):
    def test_validar_nao_modifica_base(self):
        anteriores = self.preencher_base()
        tabela, erros = preparar_importacao(gerar_csv_demonstrativo(self.codigos), self.db)
        self.assertEqual(erros, [])
        self.assertEqual(len(tabela), 2)
        self.assertEqual(consultar_indicadores(self.db), anteriores)

    def test_importacao_valida_substitui_ano(self):
        self.preencher_base()
        tabela, erros = importar_csv(gerar_csv_demonstrativo(self.codigos), self.db)
        self.assertEqual(erros, [])
        self.assertEqual(consultar_indicadores(self.db), tabela.to_dict(orient='records'))
        self.assertEqual({r['ano_referencia'] for r in consultar_indicadores(self.db)}, {2026})

    def test_csvs_rejeitados_nao_iniciam_substituicao(self):
        anteriores = self.preencher_base()
        valido = gerar_csv_demonstrativo(self.codigos)
        invalidos = [
            valido.replace(b'0002', b'0001'),
            valido.replace(b'0002', b'9999'),
            gerar_csv_demonstrativo({'0001'}),
            valido.replace(b',2026,', b',2025,', 1),
            valido.replace(b'cobertura_aps', b'coluna_invalida', 1),
        ]
        with patch('importador.substituir_indicadores') as substituir:
            for conteudo in invalidos:
                with self.subTest(conteudo=conteudo):
                    tabela, erros = importar_csv(conteudo, self.db)
                    self.assertIsNone(tabela)
                    self.assertTrue(erros)
                    self.assertEqual(consultar_indicadores(self.db), anteriores)
            substituir.assert_not_called()

    def test_sem_bairros_rejeita_sem_gravar(self):
        vazio = self.db.parent / 'sem_bairros.sqlite'
        inicializar(vazio)
        tabela, erros = importar_csv(gerar_csv_demonstrativo(self.codigos), vazio)
        self.assertIsNone(tabela)
        self.assertIn('Não há bairros', erros[0])
        self.assertEqual(consultar_indicadores(vazio), [])

    def test_renda_acima_de_int64_e_armazenada_como_real_finito(self):
        conteudo = gerar_csv_demonstrativo(self.codigos).decode()
        linhas = conteudo.splitlines()
        for indice in range(1, len(linhas)):
            campos = linhas[indice].split(',')
            campos[8] = '18446744073709551615'
            linhas[indice] = ','.join(campos)
        _, erros = importar_csv('\n'.join(linhas).encode(), self.db)
        self.assertEqual(erros, [])
        self.assertEqual(consultar_indicadores(self.db)[0]['renda_per_capita'], float('18446744073709551615'))
