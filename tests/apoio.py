import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from database import conectar, inicializar, consultar_indicadores
from gerar_dados_demonstrativos import gerar_csv_demonstrativo
from importador import importar_csv


class BancoTemporario(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.db = Path(pasta.name) / 'teste.sqlite'
        self.codigos = {'0001', '0002'}
        inicializar(self.db)
        with conectar(self.db) as con:
            con.executemany('INSERT INTO bairros VALUES (?, ?)',
                            [('0001', 'Bairro de teste A'), ('0002', 'Bairro de teste B')])

    def preencher_base(self, ano=2025):
        _, erros = importar_csv(gerar_csv_demonstrativo(self.codigos, ano), self.db)
        self.assertEqual(erros, [])
        return consultar_indicadores(self.db)


class AplicacaoTemporaria(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.db = Path(pasta.name) / 'teste.sqlite'
        # app.py mantém a instância global existente. Isola também essa primeira
        # inicialização, antes de construir a aplicação específica de cada teste.
        with patch.dict(os.environ, {'TCC_DATABASE': str(self.db)}):
            from app import criar_app
        self.app = criar_app({'TESTING': True, 'DATABASE': str(self.db),
                              'ADMIN_CONFIG_FILE': str(self.db.parent / 'admin_config.json')})
        from database import codigos_cadastrados
        self.codigos = codigos_cadastrados(self.db)
        self.arquivo = self.db.parent / 'indicadores_demonstrativos.csv'
        self.arquivo.write_bytes(gerar_csv_demonstrativo(self.codigos))
