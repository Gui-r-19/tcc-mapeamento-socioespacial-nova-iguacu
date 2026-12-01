"""Fluxo administrativo real, com sessões, CSRF, arquivos privados e SQLite isolados."""
from io import BytesIO
import base64
import hashlib
import json
import re
import secrets
import time
from unittest.mock import patch

from werkzeug.security import check_password_hash, generate_password_hash

from database import conectar, consultar_indicadores
from gerar_dados_demonstrativos import gerar_csv_demonstrativo
from importador import importar_csv
from tests.apoio import AplicacaoTemporaria


class TestAdministracao(AplicacaoTemporaria):
    @classmethod
    def setUpClass(cls):
        cls.senha = secrets.token_urlsafe(18)
        cls.hash_senha = generate_password_hash(cls.senha)

    def setUp(self):
        super().setUp()
        from app import criar_app
        self.pasta_previas = self.db.parent / 'previas_privadas'
        self.configuracao = {
            'TESTING': True,
            'DATABASE': str(self.db),
            'SECRET_KEY': secrets.token_hex(32),
            'ADMIN_PASSWORD_HASH': self.hash_senha,
            'ADMIN_UPLOAD_DIR': str(self.pasta_previas),
            'ADMIN_PREVIEW_TTL': 900,
            'MAX_CONTENT_LENGTH': 2 * 1024 * 1024,
            'SESSION_COOKIE_SECURE': False,
        }
        self.app = criar_app(self.configuracao)
        self.cliente = self.app.test_client()
        _, erros = importar_csv(gerar_csv_demonstrativo(self.codigos, 2025), self.db)
        self.assertEqual(erros, [])
        self.anteriores = consultar_indicadores(self.db)

    def csrf(self, cliente=None):
        cliente = cliente or self.cliente
        pagina = cliente.get('/admin', follow_redirects=True)
        encontrado = re.search(r'name="csrf_token"\s+value="([^"]+)"',
                               pagina.get_data(as_text=True))
        self.assertIsNotNone(encontrado, 'O formulário deve fornecer token CSRF.')
        return encontrado.group(1)

    def entrar(self, cliente=None, senha=None, usuario='administrador'):
        cliente = cliente or self.cliente
        return cliente.post('/admin/login', data={
            'csrf_token': self.csrf(cliente),
            'usuario': usuario,
            'senha': self.senha if senha is None else senha,
        }, follow_redirects=True)

    def enviar(self, conteudo=None, nome='indicadores.csv', cliente=None):
        cliente = cliente or self.cliente
        return cliente.post('/admin/validar', data={
            'csrf_token': self.csrf(cliente),
            'arquivo': (BytesIO(self.arquivo.read_bytes() if conteudo is None else conteudo), nome),
        }, content_type='multipart/form-data', follow_redirects=True)

    def confirmar(self, **campos):
        return self.cliente.post('/admin/confirmar', data={
            'csrf_token': self.csrf(), **campos,
        }, follow_redirects=True)

    def arquivos_temporarios(self):
        return list(self.pasta_previas.glob('*.json'))

    def assert_base_preservada(self):
        self.assertEqual(consultar_indicadores(self.db), self.anteriores)

    def test_login_correto_abre_painel_com_resumo_da_base(self):
        resposta = self.entrar()
        self.assertEqual(resposta.status_code, 200)
        texto = resposta.get_data(as_text=True)
        self.assertIn('Gerenciamento de indicadores', texto)
        self.assertIn('2025', texto)
        self.assertIn(str(len(self.codigos)), texto)
        with self.cliente.session_transaction() as sessao:
            self.assertTrue(sessao.get('_admin_id'))
        self.assertNotIn(self.senha, texto)
        self.assertNotIn(self.hash_senha, texto)

    def test_senha_incorreta_nao_autentica(self):
        resposta = self.entrar(senha='incorreta')
        self.assertEqual(resposta.status_code, 401)
        self.assertIn('Usuário ou senha inválidos', resposta.get_data(as_text=True))
        self.assertNotIn('Gerenciamento de indicadores', resposta.get_data(as_text=True))
        with self.cliente.session_transaction() as sessao:
            self.assertFalse(sessao.get('_admin_id'))
        self.assert_base_preservada()

    def test_formulario_apresenta_usuario_senha_e_botao_entrar(self):
        pagina = self.cliente.get('/admin/login').get_data(as_text=True)
        self.assertRegex(pagina, r'<input[^>]+name="usuario"[^>]+autocomplete="username"')
        self.assertRegex(pagina, r'<input[^>]+name="senha"[^>]+type="password"')
        self.assertIn('Nome de usuário', pagina)
        self.assertIn('Entrar</button>', pagina)

    def test_login_aceita_senha_inicial_somente_apos_configuracao_do_hash(self):
        # A senha de demonstração é criada em memória; nenhuma credencial em
        # texto puro é mantida como valor padrão no código ou no armazenamento.
        senha_inicial = ''.join(map(str, range(1, 9)))
        self.app.config['ADMIN_PASSWORD_HASH'] = generate_password_hash(senha_inicial)
        resposta = self.entrar(senha=senha_inicial)
        self.assertEqual(resposta.status_code, 200)
        self.assertIn('Gerenciamento de indicadores', resposta.get_data(as_text=True))
        self.assertNotIn(senha_inicial, resposta.get_data(as_text=True))
        self.assertEqual(self.cliente.get('/admin').status_code, 200)
        self.assert_base_preservada()

    def test_usuario_incorreto_nao_autentica_mesmo_com_senha_correta(self):
        for usuario in ('outro', 'administradór', 'ADMINISTRADOR'):
            with self.subTest(usuario=usuario):
                resposta = self.entrar(usuario=usuario)
                self.assertEqual(resposta.status_code, 401)
                self.assertIn('Usuário ou senha inválidos', resposta.get_data(as_text=True))
                with self.cliente.session_transaction() as sessao:
                    self.assertFalse(sessao.get('_admin_id'))
                self.assertIn(self.cliente.get('/admin').status_code, (302, 303, 401))
        self.assert_base_preservada()

    def test_campos_de_login_ausentes_ou_vazios_sao_rejeitados(self):
        campos_invalidos = (
            {}, {'usuario': 'administrador'}, {'senha': self.senha},
            {'usuario': '', 'senha': self.senha},
            {'usuario': 'administrador', 'senha': ''},
            {'usuario': '', 'senha': ''},
        )
        for campos in campos_invalidos:
            with self.subTest(campos=list(campos)):
                resposta = self.cliente.post('/admin/login', data={
                    'csrf_token': self.csrf(), **campos,
                })
                self.assertEqual(resposta.status_code, 401)
                self.assertIn('Usuário ou senha inválidos', resposta.get_data(as_text=True))
                with self.cliente.session_transaction() as sessao:
                    self.assertFalse(sessao.get('_admin_id'))
        self.assert_base_preservada()

    def test_erro_de_login_nao_revela_qual_credencial_esta_incorreta(self):
        for usuario, senha in (('outro', self.senha), ('administrador', 'incorreta'),
                               ('outro', 'incorreta')):
            with self.subTest(usuario=usuario):
                resposta = self.entrar(usuario=usuario, senha=senha)
                texto = resposta.get_data(as_text=True)
                self.assertEqual(resposta.status_code, 401)
                self.assertIn('Usuário ou senha inválidos', texto)
                self.assertNotIn('Senha incorreta', texto)
                self.assertNotIn('Usuário incorreto', texto)
                self.assertNotIn(self.senha, texto)
                self.assertNotIn(self.hash_senha, texto)
        self.assert_base_preservada()

    def test_rotas_sensiveis_exigem_autenticacao(self):
        for caminho, metodo in [('/admin', 'get'), ('/admin/validar', 'post'),
                                ('/admin/confirmar', 'post'), ('/admin/cancelar', 'post'),
                                ('/admin/logout', 'post')]:
            with self.subTest(caminho=caminho):
                resposta = getattr(self.cliente, metodo)(caminho)
                self.assertIn(resposta.status_code, (302, 303, 401, 403))
                self.assertNotIn('action="/admin/confirmar"', resposta.get_data(as_text=True))
        self.assert_base_preservada()

    def test_logout_encerra_sessao_e_remove_previa(self):
        self.entrar()
        self.enviar()
        self.assertEqual(len(self.arquivos_temporarios()), 1)
        resposta = self.cliente.post('/admin/logout', data={'csrf_token': self.csrf()},
                                     follow_redirects=True)
        self.assertEqual(resposta.status_code, 200)
        with self.cliente.session_transaction() as sessao:
            self.assertFalse(sessao.get('_admin_id'))
            self.assertFalse(sessao.get('_admin_previa'))
        self.assertEqual(self.arquivos_temporarios(), [])
        self.assertIn(self.cliente.get('/admin').status_code, (302, 303, 401))
        self.assert_base_preservada()

    def test_login_exige_csrf_e_rotaciona_token_apos_autenticar(self):
        anterior = self.csrf()
        for dados in ({'usuario': 'administrador', 'senha': self.senha},
                      {'usuario': 'administrador', 'senha': self.senha, 'csrf_token': 'invalido'},
                      {'usuario': 'administrador', 'senha': self.senha, 'csrf_token': 'inválido'}):
            with self.subTest(dados=list(dados)):
                self.assertIn(self.cliente.post('/admin/login', data=dados).status_code, (400, 403))
        self.entrar()
        self.assertNotEqual(self.csrf(), anterior)

    def test_todos_posts_administrativos_exigem_csrf_valido(self):
        self.entrar()
        self.enviar()
        for caminho in ('/admin/validar', '/admin/confirmar', '/admin/cancelar', '/admin/logout'):
            for campos in ({}, {'csrf_token': 'invalido'}, {'csrf_token': 'inválido'}):
                with self.subTest(caminho=caminho, campos=campos):
                    resposta = self.cliente.post(caminho, data=campos)
                    self.assertIn(resposta.status_code, (400, 403))
                    self.assert_base_preservada()
        self.assertEqual(self.cliente.get('/admin').status_code, 200)

    def test_upload_valido_e_previa_nao_alteram_banco(self):
        self.entrar()
        resposta = self.enviar()
        self.assertEqual(resposta.status_code, 200)
        texto = resposta.get_data(as_text=True)
        for trecho in ('indicadores.csv', '2026', 'Confirmar substituição', 'Cancelar importação'):
            self.assertIn(trecho, texto)
        self.assertEqual(len(self.arquivos_temporarios()), 1)
        self.assert_base_preservada()
        self.cliente.get('/admin')
        self.assert_base_preservada()
        self.assertEqual(self.cliente.get('/api/dados').get_json()['ano_referencia'], 2025)

    def test_csv_invalido_exibe_erros_sem_criar_previa(self):
        self.entrar()
        resposta = self.enviar(b'codigo_bairro,ano_referencia\nINVALIDO,2026\n')
        self.assertIn(resposta.status_code, (200, 400, 422))
        self.assertIn('Colunas ausentes', resposta.get_data(as_text=True))
        self.assertNotIn('action="/admin/confirmar"', resposta.get_data(as_text=True))
        self.assertEqual(self.arquivos_temporarios(), [])
        self.assert_base_preservada()

    def test_upload_ausente_vazio_ou_extensao_incorreta_rejeitados(self):
        self.entrar()
        resposta = self.cliente.post('/admin/validar', data={'csrf_token': self.csrf()},
                                     follow_redirects=True)
        self.assertIn(resposta.status_code, (200, 400, 422))
        for conteudo, nome in ((b'', 'vazio.csv'), (self.arquivo.read_bytes(), 'arquivo.html')):
            with self.subTest(nome=nome):
                resposta = self.enviar(conteudo, nome)
                self.assertIn(resposta.status_code, (200, 400, 422))
                self.assertNotIn('action="/admin/confirmar"', resposta.get_data(as_text=True))
                self.assertEqual(self.arquivos_temporarios(), [])
        self.assert_base_preservada()

    def test_cancelar_remove_temporario_e_preserva_base(self):
        self.entrar()
        self.enviar()
        resposta = self.cliente.post('/admin/cancelar', data={'csrf_token': self.csrf()},
                                     follow_redirects=True)
        self.assertEqual(resposta.status_code, 200)
        self.assertNotIn('action="/admin/confirmar"', resposta.get_data(as_text=True))
        self.assertEqual(self.arquivos_temporarios(), [])
        self.assert_base_preservada()
        self.confirmar()
        self.assert_base_preservada()

    def test_confirmar_substitui_base_e_disponibiliza_novos_dados_na_api(self):
        self.entrar()
        self.enviar()
        resposta = self.confirmar()
        self.assertEqual(resposta.status_code, 200)
        dados = self.cliente.get('/api/dados').get_json()
        self.assertEqual(dados['ano_referencia'], 2026)
        self.assertEqual(len(dados['registros']), len(self.codigos))
        self.assertIs(dados['sinteticos'], True)
        self.assertNotEqual(dados['registros'], self.anteriores)
        self.assertEqual(dados['registros'], consultar_indicadores(self.db))
        self.assertEqual(self.arquivos_temporarios(), [])
        self.assertNotIn('action="/admin/confirmar"', resposta.get_data(as_text=True))

    def test_confirmacao_usa_somente_bytes_aprovados_e_ignora_caminho_cliente(self):
        self.entrar()
        self.enviar()
        outro = self.db.parent / 'outro.csv'
        outro.write_bytes(gerar_csv_demonstrativo(self.codigos, 2027))
        self.confirmar(caminho=str(outro), arquivo=str(outro), previa=str(outro))
        self.assertEqual(self.cliente.get('/api/dados').get_json()['ano_referencia'], 2026)
        self.assertTrue(outro.exists())

    def test_aba_com_resumo_antigo_nao_confirma_arquivo_de_outra_previa(self):
        self.entrar()
        self.enviar(gerar_csv_demonstrativo(self.codigos, 2026))
        token_aba_antiga = self.csrf()
        self.enviar(gerar_csv_demonstrativo(self.codigos, 2027))
        resposta = self.cliente.post('/admin/confirmar', data={'csrf_token': token_aba_antiga},
                                     follow_redirects=True)
        self.assertIn(resposta.status_code, (400, 403))
        self.assert_base_preservada()
        self.assertEqual(len(self.arquivos_temporarios()), 1)
        # A rejeição do formulário antigo não invalida a prévia atual.
        self.assertIn('2027', self.cliente.get('/admin').get_data(as_text=True))
        resposta = self.confirmar()
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(self.cliente.get('/api/dados').get_json()['ano_referencia'], 2027)

    def test_falha_apos_primeira_insercao_faz_rollback_completo(self):
        self.entrar()
        self.enviar()
        segundo_codigo = sorted(self.codigos)[1]
        with conectar(self.db) as con:
            con.execute('''CREATE TRIGGER impedir_segundo BEFORE INSERT ON indicadores
                           WHEN NEW.codigo_bairro = '%s'
                           BEGIN SELECT RAISE(FAIL, 'detalhe interno privado'); END'''
                        % segundo_codigo)
        resposta = self.confirmar()
        self.assertIn(resposta.status_code, (200, 400, 409, 500, 503))
        self.assertNotIn('detalhe interno privado', resposta.get_data(as_text=True))
        self.assertNotIn('Traceback', resposta.get_data(as_text=True))
        self.assert_base_preservada()
        self.assertEqual(self.arquivos_temporarios(), [])

    def test_confirmacao_revalida_cadastro_territorial_atual(self):
        self.entrar()
        self.enviar()
        with conectar(self.db) as con:
            con.execute('INSERT INTO bairros VALUES (?, ?)', ('novo', 'Bairro novo'))
        resposta = self.confirmar()
        self.assertIn(resposta.status_code, (200, 400, 409, 422))
        self.assertNotIn('Importação concluída', resposta.get_data(as_text=True))
        self.assert_base_preservada()
        self.assertEqual(self.arquivos_temporarios(), [])

    def test_confirmar_sem_previa_valida_nao_altera_banco(self):
        self.entrar()
        resposta = self.confirmar()
        self.assertIn(resposta.status_code, (200, 400, 409, 410, 422))
        self.assertNotIn('Importação concluída', resposta.get_data(as_text=True))
        self.assert_base_preservada()

    def test_confirmacao_nao_pode_ser_repetida(self):
        self.entrar()
        self.enviar()
        self.confirmar()
        with conectar(self.db) as con:
            con.execute('''CREATE TRIGGER detectar_repeticao BEFORE DELETE ON indicadores
                           BEGIN SELECT RAISE(FAIL, 'nova escrita indevida'); END''')
        resposta = self.confirmar()
        self.assertNotIn('nova escrita indevida', resposta.get_data(as_text=True))
        self.assertNotIn('Importação concluída', resposta.get_data(as_text=True))
        self.assertEqual(self.cliente.get('/api/dados').get_json()['ano_referencia'], 2026)

    def test_temporario_adulterado_e_removido_sem_importacao(self):
        self.entrar()
        self.enviar()
        self.arquivos_temporarios()[0].write_bytes(b'{"conteudo": "alterado"}')
        resposta = self.confirmar()
        self.assertIn(resposta.status_code, (200, 400, 409, 410, 422))
        self.assert_base_preservada()
        self.assertEqual(self.arquivos_temporarios(), [])

    def test_temporario_expirado_e_removido_sem_importacao(self):
        self.entrar()
        self.enviar()
        csrf = self.csrf()
        futuro = time.time() + self.app.config['ADMIN_PREVIEW_TTL'] + 1
        with patch('previas.time.time', return_value=futuro):
            resposta = self.cliente.post('/admin/confirmar', data={'csrf_token': csrf},
                                         follow_redirects=True)
        self.assertIn(resposta.status_code, (200, 400, 409, 410, 422))
        self.assert_base_preservada()
        self.assertEqual(self.arquivos_temporarios(), [])

    def test_conteudo_e_hash_adulterados_nao_burlam_assinatura_do_servidor(self):
        self.entrar()
        self.enviar()
        caminho = self.arquivos_temporarios()[0]
        envelope = json.loads(caminho.read_text(encoding='utf-8'))
        adulterado = gerar_csv_demonstrativo(self.codigos, 2027)
        envelope['dados']['conteudo'] = base64.b64encode(adulterado).decode('ascii')
        envelope['dados']['sha256'] = hashlib.sha256(adulterado).hexdigest()
        caminho.write_text(json.dumps(envelope), encoding='utf-8')
        self.confirmar()
        self.assert_base_preservada()
        self.assertEqual(self.arquivos_temporarios(), [])

    def test_previa_de_outra_sessao_nao_e_exibida_ou_importada(self):
        self.entrar()
        self.enviar(nome='arquivo_privado.csv')
        with self.cliente.session_transaction() as sessao:
            identificador = sessao['_admin_previa']
        outro = self.app.test_client()
        self.entrar(outro)
        with outro.session_transaction() as sessao:
            sessao['_admin_previa'] = identificador
        pagina = outro.get('/admin')
        self.assertNotIn('arquivo_privado.csv', pagina.get_data(as_text=True))
        resposta = outro.post('/admin/confirmar', data={'csrf_token': self.csrf(outro)},
                              follow_redirects=True)
        self.assertNotIn('Importação concluída', resposta.get_data(as_text=True))
        self.assert_base_preservada()
        # O dono ainda consegue acessar sua própria prévia após a tentativa.
        self.assertIn('arquivo_privado.csv', self.cliente.get('/admin').get_data(as_text=True))

    def test_upload_acima_do_limite_retorna_413_sem_escrever(self):
        self.entrar()
        self.app.config['MAX_CONTENT_LENGTH'] = 2048
        resposta = self.enviar(b'a' * 3000)
        self.assertEqual(resposta.status_code, 413)
        self.assert_base_preservada()
        self.assertEqual(self.arquivos_temporarios(), [])

    def test_temporario_fica_fora_de_static_e_cookie_nao_contem_csv(self):
        self.entrar()
        self.enviar(nome='../../../indicadores.csv')
        self.assertFalse(self.pasta_previas.is_relative_to(self.app.static_folder))
        arquivos = self.arquivos_temporarios()
        self.assertEqual(len(arquivos), 1)
        self.assertRegex(arquivos[0].stem, r'^[a-zA-Z0-9_-]{32,}$')
        with self.cliente.session_transaction() as sessao:
            self.assertNotIn('codigo_bairro', str(dict(sessao)))
            self.assertLess(len(str(dict(sessao))), 2000)
        self.assertEqual(self.cliente.get('/static/' + arquivos[0].name).status_code, 404)

    def test_cookies_possuem_protecoes_e_secure_em_https(self):
        resposta = self.cliente.get('/admin/login')
        cookie = resposta.headers.get('Set-Cookie', '')
        self.assertIn('HttpOnly', cookie)
        self.assertIn('SameSite=Lax', cookie)
        cliente_https = self.app.test_client()
        resposta = cliente_https.get('/admin/login', base_url='https://localhost')
        self.assertIn('Secure', resposta.headers.get('Set-Cookie', ''))

    def test_sessao_expirada_nao_autoriza_painel_ou_escrita(self):
        self.entrar()
        prazo = int(self.app.config['PERMANENT_SESSION_LIFETIME'].total_seconds())
        futuro = int(time.time()) + prazo + 1
        with patch('itsdangerous.timed.TimestampSigner.get_timestamp', return_value=futuro):
            resposta = self.cliente.get('/admin')
            self.assertIn(resposta.status_code, (302, 303, 401))
            self.assertNotIn('Gerenciamento de indicadores', resposta.get_data(as_text=True))
            self.assertIn(self.cliente.post('/admin/confirmar').status_code, (302, 303, 401, 403))
        self.assert_base_preservada()

    def test_alteracao_do_hash_invalida_sessao_anterior(self):
        self.entrar()
        self.app.config['ADMIN_PASSWORD_HASH'] = generate_password_hash(secrets.token_urlsafe(18))
        resposta = self.cliente.get('/admin')
        self.assertIn(resposta.status_code, (302, 303, 401))
        resposta = self.cliente.post('/admin/confirmar', data={'csrf_token': self.csrf()})
        self.assertIn(resposta.status_code, (302, 303, 401, 403))
        self.assert_base_preservada()

    def test_login_indisponivel_sem_segredo_hash_ou_com_hash_invalido(self):
        from app import criar_app
        for alteracao in ({'SECRET_KEY': None}, {'ADMIN_PASSWORD_HASH': None},
                          {'ADMIN_PASSWORD_HASH': 'senha_em_texto'},
                          {'ADMIN_PASSWORD_HASH': 'scrypt$invalido'}):
            with self.subTest(configuracao=list(alteracao)):
                aplicacao = criar_app({**self.configuracao, **alteracao})
                cliente = aplicacao.test_client()
                for metodo in ('get', 'post'):
                    resposta = getattr(cliente, metodo)('/admin/login', data={
                        'usuario': 'administrador', 'senha': self.senha,
                    })
                    self.assertEqual(resposta.status_code, 503)
                    self.assertIn('TCC_', resposta.get_data(as_text=True))
                    self.assertNotIn(self.hash_senha, resposta.get_data(as_text=True))
                self.assertEqual(cliente.get('/api/dados').status_code, 200)
        self.assert_base_preservada()

    def test_paginas_privadas_nao_podem_ser_armazenadas_em_cache(self):
        resposta = self.cliente.get('/admin/login')
        self.assertIn('no-store', resposta.headers.get('Cache-Control', ''))
        self.entrar()
        self.enviar()
        resposta = self.cliente.get('/admin')
        self.assertIn('no-store', resposta.headers.get('Cache-Control', ''))

    def test_nome_html_do_upload_e_escapado_na_previa(self):
        self.entrar()
        nome = '<img src=x onerror=alert(1)>.csv'
        resposta = self.enviar(nome=nome)
        self.assertEqual(resposta.status_code, 200)
        texto = resposta.get_data(as_text=True)
        self.assertIn('&lt;img src=x onerror=alert(1)&gt;.csv', texto)
        self.assertNotIn(nome, texto)
        self.assert_base_preservada()

    def test_payloads_sql_e_html_no_codigo_sao_rejeitados_sem_alterar_base(self):
        self.entrar()
        primeiro = sorted(self.codigos)[0].encode()
        for payload in ("x'); DROP TABLE indicadores;--", '<img src=x onerror=alert(1)>'):
            with self.subTest(tipo='html' if payload.startswith('<') else 'sql'):
                conteudo = self.arquivo.read_bytes().replace(primeiro, payload.encode(), 1)
                resposta = self.enviar(conteudo)
                self.assertEqual(resposta.status_code, 422)
                texto = resposta.get_data(as_text=True)
                self.assertIn('desconhecidos', texto)
                if payload.startswith('<'):
                    self.assertNotIn(payload, texto)
                    self.assertIn('&lt;img src=x onerror=alert(1)&gt;', texto)
                self.assertEqual(self.arquivos_temporarios(), [])
                self.assert_base_preservada()
                with conectar(self.db) as con:
                    self.assertEqual(con.execute('SELECT count(*) FROM indicadores').fetchone()[0],
                                     len(self.codigos))

    def test_cookie_com_assinatura_adulterada_nao_autoriza_painel_ou_escrita(self):
        self.entrar()
        self.enviar()
        cookie = self.cliente.get_cookie(self.app.config['SESSION_COOKIE_NAME']).value
        corpo, assinatura = cookie.rsplit('.', 1)
        alterada = ('A' if assinatura[0] != 'A' else 'B') + assinatura[1:]
        outro = self.app.test_client()
        outro.set_cookie(self.app.config['SESSION_COOKIE_NAME'], corpo + '.' + alterada)
        self.assertEqual(outro.get('/admin').status_code, 303)
        self.assertEqual(outro.post('/admin/confirmar').status_code, 303)
        self.assert_base_preservada()
        # A tentativa não consome a prévia privada do navegador autenticado.
        self.assertEqual(len(self.arquivos_temporarios()), 1)

    def test_comando_gera_hash_verificavel_sem_exibir_senha(self):
        resultado = self.app.test_cli_runner().invoke(
            args=['gerar-senha-admin'], input=self.senha + '\n' + self.senha + '\n')
        self.assertEqual(resultado.exit_code, 0, resultado.output)
        self.assertNotIn(self.senha, resultado.output)
        hash_gerado = resultado.output.strip().splitlines()[-1]
        self.assertTrue(check_password_hash(hash_gerado, self.senha))

    def test_comando_remove_previa_expirada_sem_alterar_banco(self):
        self.entrar()
        self.enviar()
        futuro = time.time() + self.app.config['ADMIN_PREVIEW_TTL'] + 1
        with patch('previas.time.time', return_value=futuro):
            resultado = self.app.test_cli_runner().invoke(args=['limpar-previas-admin'])
        self.assertEqual(resultado.exit_code, 0, resultado.output)
        self.assertEqual(self.arquivos_temporarios(), [])
        self.assert_base_preservada()

    def test_rotas_publicas_mapa_filtros_comparacao_ranking_preservados(self):
        # O contrato HTTP e os pontos de integração do dashboard permanecem iguais.
        resposta = self.cliente.get('/')
        self.assertEqual(resposta.status_code, 200)
        texto = resposta.get_data(as_text=True)
        for identificador in ('mapa', 'busca-explorar', 'dimensao', 'indicador', 'detalhes',
                              'painel-comparar', 'painel-ranking', 'legenda'):
            self.assertIn('id="' + identificador + '"', texto)
        self.assertIn('js/dashboard.js', texto)
        self.assertIn('Dados sintéticos', texto)
        bairros = self.cliente.get('/api/bairros').get_json()
        self.assertEqual(bairros['type'], 'FeatureCollection')
        self.assertEqual({str(f['properties']['codigo_bairro']) for f in bairros['features']},
                         self.codigos)
        self.assertEqual(len(self.cliente.get('/api/indicadores').get_json()), 8)
        self.assertEqual(self.cliente.get('/api/dados').get_json()['registros'], self.anteriores)
        self.assertEqual(self.cliente.post('/api/dados').status_code, 405)
        for caminho in ('/admin/validar', '/admin/confirmar', '/admin/cancelar', '/admin/logout'):
            self.assertEqual(self.cliente.get(caminho).status_code, 405)
