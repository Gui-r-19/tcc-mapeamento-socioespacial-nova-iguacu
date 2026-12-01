"""Configuração privada, precedência e troca explícita do administrador único."""
import json
import os
from pathlib import Path
import re
import secrets
import tempfile
import unittest
from unittest.mock import patch

from werkzeug.security import check_password_hash, generate_password_hash


class TestConfiguracaoAdmin(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.senha = secrets.token_urlsafe(18)
        cls.nova_senha = secrets.token_urlsafe(18)
        cls.hash_senha = generate_password_hash(cls.senha)

    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.pasta = Path(pasta.name)
        self.arquivo = self.pasta / 'privado' / 'admin_config.json'
        ambiente = {chave: valor for chave, valor in os.environ.items()
                    if chave not in {'TCC_ADMIN_PASSWORD_HASH', 'TCC_SECRET_KEY', 'TCC_COOKIE_SECURE'}}
        ambiente['TCC_DATABASE'] = str(self.pasta / 'importacao_global.sqlite')
        substituicao = patch.dict(os.environ, ambiente, clear=True)
        substituicao.start()
        self.addCleanup(substituicao.stop)
        # A instância global também deve usar um banco isolado no primeiro import.
        from app import criar_app
        self.criar_app = criar_app
        self.configuracao = {
            'TESTING': True,
            'DATABASE': str(self.pasta / 'teste.sqlite'),
            'ADMIN_CONFIG_FILE': str(self.arquivo),
            'ADMIN_UPLOAD_DIR': str(self.pasta / 'previas'),
        }

    def app(self, **configuracao):
        return self.criar_app({**self.configuracao, **configuracao})

    def salvar(self, **dados):
        dados = {'ADMIN_PASSWORD_HASH': self.hash_senha, 'SECRET_KEY': secrets.token_hex(32), **dados}
        self.arquivo.parent.mkdir(parents=True, exist_ok=True)
        self.arquivo.write_text(json.dumps(dados), encoding='utf-8')
        return dados

    def comando(self, resposta='', aplicacao=None):
        aplicacao = aplicacao or self.app()
        return aplicacao.test_cli_runner().invoke(args=['configurar-admin'], input=resposta)

    def entrar(self, aplicacao, senha):
        cliente = aplicacao.test_client()
        pagina = cliente.get('/admin/login')
        token = re.search(r'name="csrf_token"\s+value="([^"]+)"', pagina.get_data(as_text=True))
        self.assertIsNotNone(token)
        return cliente.post('/admin/login', data={
            'usuario': 'administrador', 'senha': senha, 'csrf_token': token.group(1),
        }, follow_redirects=True)

    def test_carrega_hash_e_segredo_do_arquivo_privado(self):
        dados = self.salvar()
        aplicacao = self.app()
        self.assertEqual(aplicacao.config['ADMIN_PASSWORD_HASH'], dados['ADMIN_PASSWORD_HASH'])
        self.assertEqual(aplicacao.secret_key, dados['SECRET_KEY'])
        self.assertEqual(self.entrar(aplicacao, self.senha).status_code, 200)

    def test_ambiente_tem_prioridade_sobre_arquivo(self):
        self.salvar()
        outro_hash = generate_password_hash(self.nova_senha)
        segredo = secrets.token_hex(32)
        with patch.dict(os.environ, {'TCC_ADMIN_PASSWORD_HASH': outro_hash, 'TCC_SECRET_KEY': segredo}):
            aplicacao = self.app()
        self.assertEqual(aplicacao.config['ADMIN_PASSWORD_HASH'], outro_hash)
        self.assertEqual(aplicacao.secret_key, segredo)

    def test_configuracao_explicita_tem_prioridade_sobre_ambiente(self):
        self.salvar()
        segredo = secrets.token_hex(32)
        with patch.dict(os.environ, {'TCC_ADMIN_PASSWORD_HASH': 'valor-do-ambiente',
                                    'TCC_SECRET_KEY': 'valor-do-ambiente'}):
            aplicacao = self.app(ADMIN_PASSWORD_HASH=self.hash_senha, SECRET_KEY=segredo)
        self.assertEqual(aplicacao.config['ADMIN_PASSWORD_HASH'], self.hash_senha)
        self.assertEqual(aplicacao.secret_key, segredo)

    def test_configuracao_inicial_grava_somente_hash_e_chave(self):
        resultado = self.comando(self.senha + '\n' + self.senha + '\n')
        self.assertEqual(resultado.exit_code, 0, resultado.output)
        dados = json.loads(self.arquivo.read_text(encoding='utf-8'))
        self.assertEqual(set(dados), {'ADMIN_PASSWORD_HASH', 'SECRET_KEY'})
        self.assertTrue(check_password_hash(dados['ADMIN_PASSWORD_HASH'], self.senha))
        self.assertGreaterEqual(len(dados['SECRET_KEY']), 32)
        self.assertNotIn(self.senha, self.arquivo.read_text(encoding='utf-8'))
        self.assertNotIn(self.senha, resultado.output)
        self.assertNotIn(dados['SECRET_KEY'], resultado.output)
        self.assertNotIn(dados['ADMIN_PASSWORD_HASH'], resultado.output)
        self.assertEqual(self.entrar(self.app(), self.senha).status_code, 200)

    def test_troca_exige_confirmacao_e_preserva_chave_existente(self):
        anteriores = self.salvar()
        resultado = self.comando('y\n' + self.nova_senha + '\n' + self.nova_senha + '\n')
        self.assertEqual(resultado.exit_code, 0, resultado.output)
        atuais = json.loads(self.arquivo.read_text(encoding='utf-8'))
        self.assertEqual(atuais['SECRET_KEY'], anteriores['SECRET_KEY'])
        self.assertTrue(check_password_hash(atuais['ADMIN_PASSWORD_HASH'], self.nova_senha))
        self.assertFalse(check_password_hash(atuais['ADMIN_PASSWORD_HASH'], self.senha))
        self.assertEqual(self.entrar(self.app(), self.nova_senha).status_code, 200)
        self.assertEqual(self.entrar(self.app(), self.senha).status_code, 401)

    def test_negacao_confirmacao_vazia_ou_eof_preservam_configuracao(self):
        self.salvar()
        antes = self.arquivo.read_bytes()
        for resposta in ('n\n', '\n', ''):
            with self.subTest(resposta=repr(resposta)):
                self.comando(resposta)
                self.assertEqual(self.arquivo.read_bytes(), antes)

    def test_arquivo_json_vazio_exige_confirmacao_e_permite_configuracao(self):
        self.arquivo.parent.mkdir(parents=True)
        self.arquivo.write_text('{}', encoding='utf-8')
        antes = self.arquivo.read_bytes()
        resultado = self.comando('n\n')
        self.assertNotEqual(resultado.exit_code, 0)
        self.assertEqual(self.arquivo.read_bytes(), antes)
        resultado = self.comando('y\n' + self.senha + '\n' + self.senha + '\n')
        self.assertEqual(resultado.exit_code, 0, resultado.output)
        dados = json.loads(self.arquivo.read_text(encoding='utf-8'))
        self.assertEqual(set(dados), {'ADMIN_PASSWORD_HASH', 'SECRET_KEY'})
        self.assertTrue(check_password_hash(dados['ADMIN_PASSWORD_HASH'], self.senha))
        self.assertNotIn(self.senha, resultado.output)
        self.assertNotIn(dados['SECRET_KEY'], resultado.output)
        self.assertNotIn(dados['ADMIN_PASSWORD_HASH'], resultado.output)
        self.assertEqual(self.entrar(self.app(), self.senha).status_code, 200)

    def test_hash_do_ambiente_impede_gravacao_local_ineficaz(self):
        with patch.dict(os.environ, {'TCC_ADMIN_PASSWORD_HASH': self.hash_senha}):
            resultado = self.comando(self.nova_senha + '\n' + self.nova_senha + '\n')
        self.assertNotEqual(resultado.exit_code, 0)
        self.assertFalse(self.arquivo.exists())
        self.assertIn('TCC_ADMIN_PASSWORD_HASH', resultado.output)

    def test_segredo_do_ambiente_e_preservado_ao_configurar_hash(self):
        segredo = secrets.token_hex(32)
        with patch.dict(os.environ, {'TCC_SECRET_KEY': segredo}):
            resultado = self.comando(self.senha + '\n' + self.senha + '\n')
        self.assertEqual(resultado.exit_code, 0, resultado.output)
        dados = json.loads(self.arquivo.read_text(encoding='utf-8'))
        self.assertEqual(dados['SECRET_KEY'], segredo)

    def test_senha_em_branco_ou_confirmacao_diferente_nao_criam_arquivo(self):
        for resposta in ('   \n   \n', self.senha + '\noutra-senha\n'):
            with self.subTest(tipo='branco' if resposta.startswith(' ') else 'divergente'):
                resultado = self.comando(resposta)
                self.assertNotEqual(resultado.exit_code, 0)
                self.assertFalse(self.arquivo.exists())

    def test_arquivo_invalido_preserva_consulta_publica_e_bloqueia_login(self):
        self.arquivo.parent.mkdir(parents=True)
        self.arquivo.write_text('{configuracao danificada', encoding='utf-8')
        aplicacao = self.app()
        cliente = aplicacao.test_client()
        self.assertEqual(cliente.get('/').status_code, 200)
        self.assertEqual(cliente.get('/api/bairros').status_code, 200)
        self.assertEqual(cliente.get('/admin/login').status_code, 503)
        antes = self.arquivo.read_bytes()
        resultado = self.comando(self.senha + '\n' + self.senha + '\n', aplicacao)
        self.assertNotEqual(resultado.exit_code, 0)
        self.assertEqual(self.arquivo.read_bytes(), antes)

    def test_parametros_excessivos_de_hash_bloqueiam_login_sem_interromper_api(self):
        hashes_invalidos = (
            'scrypt:' + '9' * 5000 + ':8:1$salt$' + 'f' * 128,
            'pbkdf2:sha256:' + '9' * 5000 + '$salt$' + 'f' * 64,
        )
        for invalido in hashes_invalidos:
            with self.subTest(metodo=invalido.split(':', 1)[0]):
                aplicacao = self.app(ADMIN_PASSWORD_HASH=invalido, SECRET_KEY=secrets.token_hex(32))
                cliente = aplicacao.test_client()
                self.assertEqual(cliente.get('/admin/login').status_code, 503)
                self.assertEqual(cliente.get('/api/dados').status_code, 200)

    def test_caminho_dentro_de_static_e_rejeitado(self):
        caminho = Path(__file__).resolve().parents[1] / 'static' / 'admin_config.json'
        with self.assertRaises(ValueError):
            self.app(ADMIN_CONFIG_FILE=str(caminho))
        self.assertFalse(caminho.exists())

    def test_arquivo_privado_nao_e_servido_por_static(self):
        self.salvar()
        cliente = self.app().test_client()
        for caminho in ('/static/admin_config.json', '/static/../instance/admin_config.json'):
            with self.subTest(caminho=caminho):
                self.assertEqual(cliente.get(caminho).status_code, 404)

    def test_falha_na_substituicao_atomica_preserva_arquivo_anterior(self):
        self.salvar()
        antes = self.arquivo.read_bytes()
        from configuracao_admin import gravar_configuracao_admin
        novos = {'ADMIN_PASSWORD_HASH': generate_password_hash(self.nova_senha),
                 'SECRET_KEY': secrets.token_hex(32)}
        with patch('configuracao_admin.os.replace', side_effect=OSError('falha simulada')):
            with self.assertRaises(OSError):
                gravar_configuracao_admin(self.arquivo, novos)
        self.assertEqual(self.arquivo.read_bytes(), antes)
        self.assertEqual(list(self.arquivo.parent.glob('*.tmp')), [])

    def test_configuracao_inicial_nao_sobrescreve_arquivo_publicado_por_outro_processo(self):
        from configuracao_admin import gravar_configuracao_admin
        primeiros = {'ADMIN_PASSWORD_HASH': self.hash_senha, 'SECRET_KEY': secrets.token_hex(32)}
        gravar_configuracao_admin(self.arquivo, primeiros, substituir=False)
        antes = self.arquivo.read_bytes()
        concorrentes = {'ADMIN_PASSWORD_HASH': generate_password_hash(self.nova_senha),
                        'SECRET_KEY': secrets.token_hex(32)}
        with self.assertRaises(FileExistsError):
            gravar_configuracao_admin(self.arquivo, concorrentes, substituir=False)
        self.assertEqual(self.arquivo.read_bytes(), antes)
        self.assertEqual(list(self.arquivo.parent.glob('*.tmp')), [])
