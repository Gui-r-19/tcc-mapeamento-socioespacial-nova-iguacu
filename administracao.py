"""Autenticação de administrador único e interface da importação existente."""
import hashlib
import hmac
from pathlib import Path
import re
import secrets
import sqlite3
import time

from flask import (Blueprint, current_app, flash, redirect, render_template,
                   request, session, url_for)
from flask.sessions import SecureCookieSessionInterface
from werkzeug.security import check_password_hash

from database import codigos_cadastrados, consultar_indicadores
from importador import COLUNAS_CSV, INDICADORES, importar_csv, preparar_importacao
from previas import ArmazenamentoPrevias, PreviaInvalida

admin = Blueprint('admin', __name__, url_prefix='/admin')


class SessaoSegura(SecureCookieSessionInterface):
    def get_cookie_secure(self, app):
        return bool(app.config['SESSION_COOKIE_SECURE'] or request.is_secure)


def configurado():
    senha_hash = current_app.config.get('ADMIN_PASSWORD_HASH', '')
    if not current_app.secret_key or not isinstance(senha_hash, str):
        return False
    partes = senha_hash.split('$')
    if len(partes) != 3 or not partes[1] or not re.fullmatch('[0-9a-f]+', partes[2]):
        return False
    metodo = partes[0].split(':')
    # Somente os métodos de hash seguro suportados pelo Werkzeug; texto puro,
    # hashes legados e parâmetros inválidos mantêm a autenticação indisponível.
    if metodo[0] == 'scrypt':
        if len(metodo) != 4 or not all(p.isdecimal() and len(p) <= 10 for p in metodo[1:]):
            return False
        n, r, p = map(int, metodo[1:])
        return (
            n >= 16384 and n & (n - 1) == 0
            and r > 0 and p > 0 and len(partes[2]) == 128
        )
    if metodo[0] == 'pbkdf2':
        if len(metodo) != 3:
            return False
        _, algoritmo, iteracoes = metodo
        if algoritmo not in {'sha256', 'sha512'}:
            return False
        if not iteracoes.isdecimal() or len(iteracoes) > 10:
            return False
        tamanho_hash = 64 if algoritmo == 'sha256' else 128
        return int(iteracoes) >= 600000 and len(partes[2]) == tamanho_hash
    return False


def _credencial_atual():
    return hashlib.sha256(current_app.config['ADMIN_PASSWORD_HASH'].encode()).hexdigest()


def _autenticado():
    identidade = session.get('_admin_id')
    credencial = session.get('_admin_credencial', '')
    if not isinstance(identidade, str) or not re.fullmatch(r'[0-9a-f]{64}', identidade):
        return False
    if not isinstance(credencial, str):
        return False
    return hmac.compare_digest(credencial, _credencial_atual())


def csrf_token():
    if '_csrf_token' not in session:
        session['_csrf_token'] = secrets.token_hex(32)
    return session['_csrf_token']


def _armazenamento():
    return current_app.extensions['previas_admin']


def _descartar_previa():
    identificador = session.pop('_admin_previa', None)
    if identificador:
        try:
            _armazenamento().remover(identificador, session.get('_admin_id', ''))
        except PreviaInvalida:
            pass


def _painel(status=200, erro=None, erros=None):
    registros = consultar_indicadores(current_app.config['DATABASE'])
    situacao = {'bairros': len(codigos_cadastrados(current_app.config['DATABASE'])),
                'registros': len(registros),
                'ano_referencia': registros[0]['ano_referencia'] if registros else None}
    previa = None
    identificador = session.get('_admin_previa')
    if identificador:
        try:
            previa = _armazenamento().consultar(identificador, session['_admin_id'])
            # O horário de calendário do servidor não é necessário para o usuário.
            restante = max(1, int((previa['expira_em'] - time.time() + 59) / 60))
            previa['expira_em'] = f'em até {restante} minuto(s)'
        except PreviaInvalida:
            session.pop('_admin_previa', None)
            erro = erro or 'A prévia expirou ou está indisponível. Valide o arquivo novamente.'
    return render_template('admin.html', situacao=situacao, previa=previa,
                           erro=erro, erros=erros or [], colunas_csv=COLUNAS_CSV,
                           limite_upload_mb=current_app.config['MAX_CONTENT_LENGTH'] / (1024 * 1024)), status


@admin.before_request
def proteger_administracao():
    if not configurado():
        return render_template('login.html', configurado=False), 503
    if request.endpoint != 'admin.login' and not _autenticado():
        return redirect(url_for('admin.login'), code=303)
    _armazenamento().limpar_expiradas()
    if request.method == 'POST':
        recebido = request.form.get('csrf_token', '')
        esperado = session.get('_csrf_token')
        if (not isinstance(esperado, str) or not re.fullmatch(r'[0-9a-f]{64}', recebido)
                or not hmac.compare_digest(recebido, esperado)):
            erro = 'Não foi possível verificar o formulário. Recarregue a página e tente novamente.'
            if request.endpoint == 'admin.login':
                return render_template('login.html', configurado=True, erro=erro), 400
            return _painel(400, erro=erro)


@admin.after_request
def proteger_resposta(resposta):
    resposta.headers['Cache-Control'] = 'no-store, private'
    resposta.headers['Pragma'] = 'no-cache'
    resposta.headers['X-Content-Type-Options'] = 'nosniff'
    resposta.headers['X-Frame-Options'] = 'DENY'
    resposta.headers['Referrer-Policy'] = 'same-origin'
    return resposta


@admin.errorhandler(413)
def upload_grande(erro):
    mensagem = 'O envio excede o limite permitido. Selecione um CSV menor e tente novamente.'
    if configurado() and _autenticado():
        return _painel(413, erro=mensagem)
    return render_template('login.html', configurado=configurado(), erro=mensagem), 413


@admin.route('/login', methods=['GET', 'POST'])
def login():
    if _autenticado():
        return redirect(url_for('admin.painel'), code=303)
    if request.method == 'POST':
        usuario = request.form.get('usuario', '')
        senha = request.form.get('senha', '')
        try:
            senha_valida = check_password_hash(current_app.config['ADMIN_PASSWORD_HASH'], senha)
        except (ValueError, TypeError):
            senha_valida = False
        valida = (hmac.compare_digest(usuario.encode('utf-8'), b'administrador')
                  and bool(senha) and senha_valida)
        if not valida:
            return render_template('login.html', configurado=True,
                                   erro='Usuário ou senha inválidos'), 401
        session.clear()
        session.permanent = True
        session['_admin_id'] = secrets.token_hex(32)
        session['_admin_credencial'] = _credencial_atual()
        csrf_token()
        return redirect(url_for('admin.painel'), code=303)
    return render_template('login.html', configurado=True)


@admin.get('')
def painel():
    return _painel()


@admin.post('/validar')
def validar():
    _descartar_previa()
    arquivo = request.files.get('arquivo')
    if not arquivo or not arquivo.filename:
        return _painel(400, erro='Selecione um arquivo CSV para validar.')
    # O nome é somente apresentação; jamais participa de um caminho no servidor.
    nome = arquivo.filename.replace('\\', '/').rsplit('/', 1)[-1][:180]
    if not nome.lower().endswith('.csv'):
        return _painel(400, erro='Selecione um arquivo com extensão .csv.')
    try:
        conteudo = arquivo.read(current_app.config['MAX_CONTENT_LENGTH'] + 1)
        if len(conteudo) > current_app.config['MAX_CONTENT_LENGTH']:
            return upload_grande(None)
        tabela, erros = preparar_importacao(conteudo, current_app.config['DATABASE'])
        if erros:
            return _painel(422, erro='O arquivo não foi aprovado. Corrija os itens abaixo.', erros=erros)
        resumo = {'registros': len(tabela), 'ano_referencia': int(tabela['ano_referencia'].iloc[0]),
                  'indicadores': len(INDICADORES)}
        session['_admin_previa'] = _armazenamento().guardar(
            conteudo, session['_admin_id'], nome, resumo)
        # Uma aba antiga não pode confirmar o arquivo enviado em outra aba.
        # O formulário exibido deve pertencer à prévia que está ativa agora.
        session['_csrf_token'] = secrets.token_hex(32)
    except (OSError, sqlite3.Error, ValueError):
        return _painel(500, erro='Não foi possível preparar a importação. Nenhum indicador foi alterado.')
    flash('Arquivo validado. Confira o resumo antes de confirmar a substituição.', 'sucesso')
    return redirect(url_for('admin.painel', _anchor='titulo-previa'), code=303)


@admin.post('/confirmar')
def confirmar():
    identificador = session.pop('_admin_previa', None)
    if not identificador:
        return _painel(400, erro='Não há prévia válida. Envie e valide um CSV antes de confirmar.')
    try:
        with _armazenamento().consumir(identificador, session['_admin_id']) as conteudo:
            # importar_csv revalida os mesmos bytes contra o cadastro atual e
            # chama a substituição transacional que já protege os dados ativos.
            tabela, erros = importar_csv(conteudo, current_app.config['DATABASE'])
            if erros:
                return _painel(422, erro='O cadastro mudou ou o CSV não é mais válido. Valide novamente.', erros=erros)
    except PreviaInvalida:
        return _painel(400, erro='A prévia expirou, foi alterada ou já foi utilizada. Valide o CSV novamente.')
    except (OSError, sqlite3.Error, ValueError):
        return _painel(500, erro='A importação não foi concluída. Os indicadores anteriores foram preservados. Valide novamente para tentar outra vez.')
    flash(f'Importação concluída: {len(tabela)} registros substituídos. Os novos indicadores já estão disponíveis na consulta pública.', 'sucesso')
    return redirect(url_for('admin.painel'), code=303)


@admin.post('/cancelar')
def cancelar():
    _descartar_previa()
    flash('Importação cancelada. Nenhum indicador foi alterado.', 'aviso')
    return redirect(url_for('admin.painel'), code=303)


@admin.post('/logout')
def logout():
    _descartar_previa()
    session.clear()
    return redirect(url_for('admin.login'), code=303)


def registrar_administracao(app):
    pasta = Path(app.config['ADMIN_UPLOAD_DIR']).resolve()
    publico = Path(app.static_folder).resolve()
    if pasta == publico or publico in pasta.parents:
        raise ValueError('O armazenamento administrativo deve ficar fora de static.')
    app.extensions['previas_admin'] = ArmazenamentoPrevias(
        pasta, app.secret_key or secrets.token_bytes(32),
        app.config['ADMIN_PREVIEW_TTL'], app.config['MAX_CONTENT_LENGTH'])
    app.extensions['previas_admin'].limpar_expiradas()
    app.session_interface = SessaoSegura()
    app.jinja_env.globals['csrf_token'] = csrf_token
    app.register_blueprint(admin)
