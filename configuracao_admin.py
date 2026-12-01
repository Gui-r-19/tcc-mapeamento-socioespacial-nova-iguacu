"""Configuração administrativa local; contém apenas hash e chave de sessão."""
import json
import os
from pathlib import Path
import tempfile


def ler_configuracao_admin(caminho):
    caminho = Path(caminho)
    try:
        with caminho.open('rb') as arquivo:
            conteudo = arquivo.read(8193)
    except FileNotFoundError:
        return {}
    except OSError:
        raise ValueError('Não foi possível ler a configuração administrativa local.') from None
    try:
        if len(conteudo) > 8192:
            raise ValueError()
        dados = json.loads(conteudo)
        permitidos = {'ADMIN_PASSWORD_HASH', 'SECRET_KEY'}
        if not isinstance(dados, dict) or not set(dados) <= permitidos:
            raise ValueError()
        if not all(isinstance(valor, str) for valor in dados.values()):
            raise ValueError()
        return dados
    except (ValueError, TypeError, RecursionError):
        raise ValueError('A configuração administrativa local está inválida.') from None


def gravar_configuracao_admin(caminho, configuracao, substituir=True):
    """Publica o arquivo completo atomicamente, preservando o anterior em falhas."""
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    descritor, temporario = tempfile.mkstemp(prefix='.admin-config-', suffix='.tmp', dir=caminho.parent)
    try:
        with os.fdopen(descritor, 'w', encoding='utf-8', newline='\n') as arquivo:
            json.dump(configuracao, arquivo, ensure_ascii=True, indent=2)
            arquivo.write('\n')
            arquivo.flush()
            os.fsync(arquivo.fileno())
        os.chmod(temporario, 0o600)
        if substituir:
            os.replace(temporario, caminho)
        else:
            # Publicação sem sobrescrita: duas configurações iniciais
            # simultâneas não substituem a senha uma da outra sem confirmação.
            os.link(temporario, caminho)
    finally:
        Path(temporario).unlink(missing_ok=True)
