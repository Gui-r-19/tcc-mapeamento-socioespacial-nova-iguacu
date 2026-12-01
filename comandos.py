"""Comandos locais para importação e configuração da administração."""
from pathlib import Path
import os
import secrets
import sqlite3

import click
from flask import current_app
from flask.cli import with_appcontext
from werkzeug.security import generate_password_hash

from importador import importar_csv, preparar_importacao
from configuracao_admin import ler_configuracao_admin, gravar_configuracao_admin


@click.command('configurar-admin')
@with_appcontext
def configurar_admin_comando():
    """Configura a senha de administrador e a chave em arquivo local privado."""
    if os.environ.get('TCC_ADMIN_PASSWORD_HASH'):
        raise click.ClickException('TCC_ADMIN_PASSWORD_HASH está ativa. Gere outro hash com '
                                   'gerar-senha-admin e atualize essa variável; nenhum arquivo foi alterado.')
    caminho = Path(current_app.config['ADMIN_CONFIG_FILE'])
    try:
        arquivo_existia = caminho.exists()
        existente = ler_configuracao_admin(caminho)
        if arquivo_existia or current_app.config.get('ADMIN_PASSWORD_HASH'):
            click.confirm('Já existe uma configuração administrativa. Substituir a senha local?',
                          default=False, abort=True)
        senha = click.prompt('Nova senha do administrador', hide_input=True, confirmation_prompt=True)
        if not senha.strip():
            raise click.ClickException('A senha não pode estar em branco.')
        chave = existente.get('SECRET_KEY') or current_app.secret_key or secrets.token_hex(32)
        gravar_configuracao_admin(caminho, {
            'ADMIN_PASSWORD_HASH': generate_password_hash(senha),
            'SECRET_KEY': chave,
        }, substituir=arquivo_existia)
    except (OSError, ValueError):
        raise click.ClickException('Não foi possível salvar a configuração administrativa local. '
                                   'A configuração anterior foi preservada.') from None
    click.echo('Administrador configurado localmente. Reinicie o servidor para aplicar a configuração.')


@click.command('gerar-senha-admin')
def gerar_senha_admin_comando():
    """Gera um hash seguro; a senha é digitada sem aparecer no terminal."""
    senha = click.prompt('Senha do administrador', hide_input=True, confirmation_prompt=True)
    if not senha.strip():
        raise click.ClickException('A senha não pode estar em branco.')
    click.echo(generate_password_hash(senha))


@click.command('limpar-previas-admin')
@with_appcontext
def limpar_previas_admin_comando():
    """Remove prévias expiradas, inválidas e resíduos de confirmações expiradas."""
    current_app.extensions['previas_admin'].limpar_expiradas()
    click.echo('Limpeza das prévias administrativas concluída.')


@click.command('importar-csv')
@click.argument('arquivo', type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option('--validar', is_flag=True, help='Somente validar e apresentar o resumo, sem substituir indicadores.')
@with_appcontext
def importar_csv_comando(arquivo, validar):
    """Valida ARQUIVO e exige confirmação antes de substituir a base inteira."""
    caminho_db = current_app.config['DATABASE']
    try:
        conteudo = arquivo.read_bytes()
        tabela, erros = preparar_importacao(conteudo, caminho_db)
        if erros:
            raise click.ClickException('Importação rejeitada:\n' + '\n'.join(erros))

        ano = int(tabela['ano_referencia'].iloc[0])
        click.echo(f'Arquivo: {arquivo}')
        click.echo(f'Banco: {Path(caminho_db).resolve()}')
        click.echo(f'Validação aprovada: {len(tabela)} bairros; ano de referência: {ano}.')
        click.echo('Indicadores demonstrativos e sintéticos, sem validade estatística.')
        if validar:
            click.echo('Somente validação: nenhum indicador foi alterado.')
            return

        resposta = click.prompt('Todos os indicadores ativos serão substituídos. '
                                'Digite SUBSTITUIR para confirmar',
                                default='', show_default=False)
        if resposta != 'SUBSTITUIR':
            click.echo('Importação cancelada: nenhum indicador foi alterado.')
            return

        # Revalida os mesmos bytes contra o cadastro atual após a confirmação.
        tabela, erros = importar_csv(conteudo, caminho_db)
        if erros:
            raise click.ClickException('Importação rejeitada:\n' + '\n'.join(erros))
    except (OSError, sqlite3.Error, ValueError) as exc:
        raise click.ClickException(f'Importação não concluída; os indicadores anteriores '
                                   f'foram preservados: {exc}') from exc

    click.echo(f'Importação concluída: {len(tabela)} bairros; ano de referência: {ano}.')
