"""Consulta pública e administração dos indicadores sociais sintéticos."""
from datetime import timedelta
from pathlib import Path
import json
import os
from flask import Flask, jsonify, render_template
from database import inicializar, consultar_indicadores
from importador import INDICADORES
from comandos import (importar_csv_comando, gerar_senha_admin_comando,
                      limpar_previas_admin_comando, configurar_admin_comando)
from configuracao_admin import ler_configuracao_admin
from administracao import registrar_administracao

BASE_DIR = Path(__file__).resolve().parent
ARQUIVO_BAIRROS = BASE_DIR / 'static' / 'geojson' / 'bairros_ibge2022.geojson'


def criar_app(configuracao=None):
    app = Flask(__name__)
    arquivo_config_admin = Path((configuracao or {}).get(
        'ADMIN_CONFIG_FILE', BASE_DIR / 'instance' / 'admin_config.json')).resolve()
    publico = Path(app.static_folder).resolve()
    if arquivo_config_admin == publico or publico in arquivo_config_admin.parents:
        raise ValueError('A configuração administrativa deve ficar fora de static.')
    try:
        config_admin = ler_configuracao_admin(arquivo_config_admin)
    except ValueError:
        # Um arquivo local inválido desabilita as credenciais locais, sem
        # interromper a consulta pública ou substituir a configuração existente.
        config_admin = {}
    app.config.update(
        DATABASE=os.environ.get('TCC_DATABASE', str(BASE_DIR / 'instance' / 'tcc.sqlite')),
        SECRET_KEY=os.environ.get('TCC_SECRET_KEY', config_admin.get('SECRET_KEY')) or None,
        ADMIN_PASSWORD_HASH=os.environ.get('TCC_ADMIN_PASSWORD_HASH', config_admin.get('ADMIN_PASSWORD_HASH', '')),
        ADMIN_CONFIG_FILE=str(arquivo_config_admin),
        ADMIN_UPLOAD_DIR=str(BASE_DIR / 'instance' / 'admin_importacoes'),
        ADMIN_PREVIEW_TTL=15 * 60,
        MAX_CONTENT_LENGTH=2 * 1024 * 1024,
        MAX_FORM_MEMORY_SIZE=64 * 1024,
        MAX_FORM_PARTS=10,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE='Lax',
        SESSION_COOKIE_SECURE=os.environ.get('TCC_COOKIE_SECURE', '').lower() in {'1', 'true'},
        PERMANENT_SESSION_LIFETIME=timedelta(minutes=30),
        SESSION_REFRESH_EACH_REQUEST=False,
    )
    if configuracao:
        app.config.update(configuracao)
    inicializar(app.config['DATABASE'], ARQUIVO_BAIRROS)
    app.cli.add_command(importar_csv_comando)
    app.cli.add_command(gerar_senha_admin_comando)
    app.cli.add_command(configurar_admin_comando)
    app.cli.add_command(limpar_previas_admin_comando)
    registrar_administracao(app)

    @app.get('/')
    def inicio():
        return render_template('index.html')

    @app.get('/api/saude')
    def saude():
        return jsonify({'status': 'ok', 'fase': 'estrutura inicial'})

    @app.get('/api/indicadores')
    def indicadores():
        return jsonify(INDICADORES)

    @app.get('/api/bairros')
    def bairros():
        if not ARQUIVO_BAIRROS.exists():
            return jsonify({'erro': 'A malha geográfica ainda não foi adicionada.'}), 503
        return jsonify(json.loads(ARQUIVO_BAIRROS.read_text(encoding='utf-8')))

    @app.get('/api/dados')
    def dados():
        registros = consultar_indicadores(app.config['DATABASE'])
        ano = registros[0]['ano_referencia'] if registros else None
        return jsonify({'ano_referencia': ano, 'registros': registros, 'sinteticos': True})

    return app


app = criar_app()
if __name__ == '__main__':
    app.run(debug=False)
