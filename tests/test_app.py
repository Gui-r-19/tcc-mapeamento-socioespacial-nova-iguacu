import json

from database import consultar_indicadores
from importador import importar_csv
from tests.apoio import AplicacaoTemporaria


class TestAPI(AplicacaoTemporaria):
    def test_api_apos_importacao_retorna_bairros_ano_e_indicadores(self):
        tabela, erros = importar_csv(self.arquivo.read_bytes(), self.db)
        self.assertEqual(erros, [])
        resposta = self.app.test_client().get('/api/dados')
        self.assertEqual(resposta.status_code, 200)
        dados = resposta.get_json()
        self.assertEqual(len(dados['registros']), len(self.codigos))
        self.assertEqual(dados['ano_referencia'], 2026)
        self.assertIs(dados['sinteticos'], True)
        self.assertEqual(dados['registros'], tabela.to_dict(orient='records'))

    def test_inicializacao_nao_importa_indicadores(self):
        self.assertEqual(consultar_indicadores(self.db), [])
        resposta = self.app.test_client().get('/api/dados')
        self.assertEqual(resposta.get_json(), {'ano_referencia': None, 'registros': [], 'sinteticos': True})

    def test_reinicializacao_preserva_indicadores_ativos(self):
        importar_csv(self.arquivo.read_bytes(), self.db)
        anteriores = consultar_indicadores(self.db)
        from app import criar_app
        criar_app({'TESTING': True, 'DATABASE': str(self.db)})
        self.assertEqual(consultar_indicadores(self.db), anteriores)

    def test_rotas_publicas_e_aviso_de_dados_sinteticos_preservados(self):
        from app import ARQUIVO_BAIRROS
        cliente = self.app.test_client()
        self.assertEqual(cliente.get('/api/saude').status_code, 200)
        self.assertEqual(len(cliente.get('/api/indicadores').get_json()), 8)
        bairros = cliente.get('/api/bairros').get_json()
        self.assertEqual(bairros, json.loads(ARQUIVO_BAIRROS.read_text(encoding='utf-8')))
        self.assertEqual(len(bairros['features']), 67)
        self.assertEqual({str(f['properties']['codigo_bairro']) for f in bairros['features']}, self.codigos)
        pagina = cliente.get('/')
        self.assertEqual(pagina.status_code, 200)
        self.assertIn('Dados sintéticos', pagina.get_data(as_text=True))
        self.assertEqual(cliente.post('/api/dados').status_code, 405)
