from unittest.mock import patch

from database import conectar, consultar_indicadores
from gerar_dados_demonstrativos import gerar_csv_demonstrativo
from importador import importar_csv
from tests.apoio import AplicacaoTemporaria


class TestComandoImportacao(AplicacaoTemporaria):
    def executar(self, *opcoes, resposta=None):
        return self.app.test_cli_runner().invoke(args=['importar-csv', str(self.arquivo), *opcoes], input=resposta)

    def preencher_base(self):
        importar_csv(gerar_csv_demonstrativo(self.codigos, 2025), self.db)
        return consultar_indicadores(self.db)

    def test_somente_validar_exibe_resumo_sem_escrever(self):
        anteriores = self.preencher_base()
        resultado = self.executar('--validar')
        self.assertEqual(resultado.exit_code, 0, resultado.output)
        self.assertIn(f'{len(self.codigos)} bairros', resultado.output)
        self.assertIn('2026', resultado.output)
        self.assertIn('Somente validação', resultado.output)
        self.assertNotIn('Digite SUBSTITUIR', resultado.output)
        self.assertEqual(consultar_indicadores(self.db), anteriores)

    def test_confirmacao_importa_e_api_consulta(self):
        self.preencher_base()
        resultado = self.executar(resposta='SUBSTITUIR\n')
        self.assertEqual(resultado.exit_code, 0, resultado.output)
        self.assertIn('Importação concluída', resultado.output)
        dados = self.app.test_client().get('/api/dados').get_json()
        self.assertEqual(dados['ano_referencia'], 2026)
        self.assertEqual(len(dados['registros']), len(self.codigos))

    def test_resposta_diferente_cancela_sem_escrever(self):
        anteriores = self.preencher_base()
        for resposta in ('nao\n', '\n', 'sim\n'):
            with self.subTest(resposta=resposta):
                resultado = self.executar(resposta=resposta)
                self.assertIn('Importação cancelada', resultado.output)
                self.assertEqual(consultar_indicadores(self.db), anteriores)

    def test_entrada_encerrada_sem_confirmacao_nao_escreve(self):
        anteriores = self.preencher_base()
        resultado = self.executar(resposta='')
        self.assertNotEqual(resultado.exit_code, 0)
        self.assertEqual(consultar_indicadores(self.db), anteriores)

    def test_csv_invalido_nao_solicita_confirmacao(self):
        anteriores = self.preencher_base()
        self.arquivo.write_bytes(self.arquivo.read_bytes().replace(b'2026', b'26'))
        resultado = self.executar(resposta='SUBSTITUIR\n')
        self.assertNotEqual(resultado.exit_code, 0)
        self.assertIn('Importação rejeitada', resultado.output)
        self.assertNotIn('Digite SUBSTITUIR', resultado.output)
        self.assertEqual(consultar_indicadores(self.db), anteriores)

    def test_falha_de_gravacao_informa_preservacao(self):
        anteriores = self.preencher_base()
        with conectar(self.db) as con:
            con.execute("""CREATE TRIGGER impedir_escrita BEFORE INSERT ON indicadores
                           BEGIN SELECT RAISE(FAIL, 'falha provocada'); END""")
        resultado = self.executar(resposta='SUBSTITUIR\n')
        self.assertNotEqual(resultado.exit_code, 0)
        self.assertIn('anteriores foram preservados', resultado.output)
        self.assertNotIn('Importação concluída', resultado.output)
        self.assertEqual(consultar_indicadores(self.db), anteriores)

    def test_alteracao_de_cadastro_na_confirmacao_revalida(self):
        anteriores = self.preencher_base()

        def confirmar(*args, **kwargs):
            with conectar(self.db) as con:
                con.execute('INSERT INTO bairros VALUES (?, ?)', ('novo', 'Bairro de teste'))
            return 'SUBSTITUIR'

        with patch('comandos.click.prompt', side_effect=confirmar):
            resultado = self.executar()
        self.assertNotEqual(resultado.exit_code, 0)
        self.assertIn('Bairros não informados', resultado.output)
        self.assertEqual(consultar_indicadores(self.db), anteriores)

    def test_caminho_inexistente_rejeitado(self):
        self.arquivo.unlink()
        resultado = self.executar()
        self.assertNotEqual(resultado.exit_code, 0)
        self.assertEqual(consultar_indicadores(self.db), [])
