"""Prévias privadas, assinadas, com expiração e consumo único no servidor."""
import base64
from contextlib import contextmanager
import hashlib
import hmac
import json
from pathlib import Path
import re
import secrets
import time


class PreviaInvalida(ValueError):
    """A prévia não pode mais ser utilizada; o chamador deve validar outro CSV."""


class _OutraSessao(PreviaInvalida):
    pass


class ArmazenamentoPrevias:
    def __init__(self, pasta, chave, prazo=900, limite=2 * 1024 * 1024):
        self.pasta = Path(pasta).resolve()
        self.chave = chave.encode() if isinstance(chave, str) else chave
        self.prazo = prazo
        self.limite = limite

    def _caminho(self, identificador):
        if not isinstance(identificador, str) or not re.fullmatch(r'[0-9a-f]{64}', identificador):
            raise PreviaInvalida()
        return self.pasta / (identificador + '.json')

    @staticmethod
    def _serializar(dados):
        return json.dumps(dados, ensure_ascii=True, sort_keys=True, separators=(',', ':')).encode()

    def _assinar(self, dados):
        return hmac.new(self.chave, b'previa-admin-v1\0' + self._serializar(dados), hashlib.sha256).hexdigest()

    def guardar(self, conteudo, dono, nome_arquivo, resumo):
        if len(conteudo) > self.limite:
            raise PreviaInvalida()
        self.pasta.mkdir(parents=True, exist_ok=True, mode=0o700)
        identificador = secrets.token_hex(32)
        dados = {
            'id': identificador,
            'dono': dono,
            'expira_em': time.time() + self.prazo,
            'nome_arquivo': nome_arquivo,
            'resumo': resumo,
            'sha256': hashlib.sha256(conteudo).hexdigest(),
            'conteudo': base64.b64encode(conteudo).decode('ascii'),
        }
        caminho = self._caminho(identificador)
        gravando = caminho.with_suffix('.gravando')
        try:
            with gravando.open('xb') as arquivo:
                arquivo.write(self._serializar({'dados': dados, 'assinatura': self._assinar(dados)}))
            gravando.chmod(0o600)
            gravando.rename(caminho)
        except OSError:
            self._apagar(gravando)
            raise
        return identificador

    def _ler(self, caminho, identificador, dono=None):
        try:
            # Limita também leituras de arquivos locais adulterados.
            with caminho.open('rb') as arquivo:
                bruto = arquivo.read(self.limite * 2 + 16385)
            if len(bruto) > self.limite * 2 + 16384:
                raise PreviaInvalida()
            envelope = json.loads(bruto)
            dados = envelope['dados']
            if not hmac.compare_digest(envelope['assinatura'], self._assinar(dados)):
                raise PreviaInvalida()
            if dados['id'] != identificador:
                raise PreviaInvalida()
            if dono is not None and not hmac.compare_digest(dados['dono'], dono):
                raise _OutraSessao()
            if time.time() >= dados['expira_em']:
                raise PreviaInvalida()
            conteudo = base64.b64decode(dados['conteudo'], validate=True)
            if len(conteudo) > self.limite or not hmac.compare_digest(
                    hashlib.sha256(conteudo).hexdigest(), dados['sha256']):
                raise PreviaInvalida()
            return dados, conteudo
        except _OutraSessao:
            raise
        except (OSError, ValueError, KeyError, TypeError, RecursionError):
            raise PreviaInvalida() from None

    @staticmethod
    def _apagar(caminho):
        try:
            caminho.unlink(missing_ok=True)
        except OSError:
            # A limpeza será tentada novamente; nunca mascara um commit já feito.
            pass

    def consultar(self, identificador, dono):
        caminho = self._caminho(identificador)
        try:
            dados, _ = self._ler(caminho, identificador, dono)
            return {**dados['resumo'], 'nome_arquivo': dados['nome_arquivo'],
                    'expira_em': dados['expira_em']}
        except _OutraSessao:
            raise
        except PreviaInvalida:
            self._apagar(caminho)
            raise

    @contextmanager
    def consumir(self, identificador, dono):
        caminho = self._caminho(identificador)
        self.consultar(identificador, dono)
        reservado = caminho.with_suffix('.confirmando')
        bloqueio = caminho.with_suffix('.bloqueio')
        try:
            # A criação exclusiva funciona também entre processos no Windows.
            # Não depende de como o sistema arbitra renomeações concorrentes.
            with bloqueio.open('xb'):
                pass
        except OSError:
            raise PreviaInvalida() from None
        try:
            try:
                caminho.rename(reservado)
            except OSError:
                raise PreviaInvalida() from None
            _, conteudo = self._ler(reservado, identificador, dono)
            yield conteudo
        finally:
            self._apagar(reservado)
            self._apagar(bloqueio)

    def remover(self, identificador, dono):
        caminho = self._caminho(identificador)
        try:
            self._ler(caminho, identificador, dono)
        except _OutraSessao:
            return
        except PreviaInvalida:
            pass
        self._apagar(caminho)

    def limpar_expiradas(self):
        if not self.pasta.exists():
            return
        for caminho in self.pasta.iterdir():
            if caminho.suffix in {'.gravando', '.bloqueio'} and re.fullmatch(r'[0-9a-f]{64}', caminho.stem):
                try:
                    if time.time() - caminho.stat().st_mtime >= self.prazo:
                        self._apagar(caminho)
                except FileNotFoundError:
                    pass
                continue
            if caminho.suffix not in {'.json', '.confirmando'} or not re.fullmatch(r'[0-9a-f]{64}', caminho.stem):
                continue
            try:
                self._ler(caminho, caminho.stem)
            except PreviaInvalida:
                self._apagar(caminho)
