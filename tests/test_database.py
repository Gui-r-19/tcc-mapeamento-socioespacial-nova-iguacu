import tempfile
import unittest
from pathlib import Path
from database import inicializar, conectar
import sqlite3
from database import consultar_indicadores, substituir_indicadores
from gerar_dados_demonstrativos import gerar_csv_demonstrativo
from importador import validar_csv
from tests.apoio import BancoTemporario

class TestDatabase(unittest.TestCase):
    def test_criar_tabelas(self):
        with tempfile.TemporaryDirectory() as pasta:
            db=Path(pasta)/'db.sqlite'
            inicializar(db)
            with conectar(db) as con:
                tabelas={r[0] for r in con.execute('SELECT name FROM sqlite_master WHERE type="table"')}
            self.assertTrue({'bairros','indicadores'} <= tabelas)


class TestSubstituicao(BancoTemporario):
    def novos_registros(self):
        tabela, erros = validar_csv(gerar_csv_demonstrativo(self.codigos), self.codigos)
        self.assertEqual(erros, [])
        return tabela.to_dict(orient='records')

    def test_substituir_base_preenchida_sem_alterar_bairros(self):
        anteriores = self.preencher_base()
        with conectar(self.db) as con:
            bairros = [tuple(r) for r in con.execute('SELECT * FROM bairros ORDER BY codigo_bairro')]
        novos = self.novos_registros()
        substituir_indicadores(self.db, novos)
        atuais = consultar_indicadores(self.db)
        self.assertNotEqual(atuais, anteriores)
        self.assertEqual(atuais, novos)
        with conectar(self.db) as con:
            self.assertEqual([tuple(r) for r in con.execute('SELECT * FROM bairros ORDER BY codigo_bairro')], bairros)

    def test_falha_apos_primeiro_insert_reverte_delete_e_insercoes(self):
        anteriores = self.preencher_base()
        with conectar(self.db) as con:
            # FAIL preserva a primeira inserção dentro da transação. É o rollback
            # da aplicação que deve restaurar inclusive os registros apagados.
            con.execute("""
                CREATE TRIGGER falha_no_segundo BEFORE INSERT ON indicadores
                WHEN NEW.codigo_bairro = '0002'
                BEGIN SELECT RAISE(FAIL, 'falha provocada na segunda insercao'); END
            """)
        with self.assertRaisesRegex(sqlite3.IntegrityError, 'falha provocada'):
            substituir_indicadores(self.db, self.novos_registros())
        self.assertEqual(consultar_indicadores(self.db), anteriores)

    def test_falha_de_constraint_preserva_base(self):
        anteriores = self.preencher_base()
        novos = self.novos_registros()
        novos[1]['cobertura_aps'] = 101
        with self.assertRaises(sqlite3.IntegrityError):
            substituir_indicadores(self.db, novos)
        self.assertEqual(consultar_indicadores(self.db), anteriores)

    def test_base_incompleta_duplicada_ou_vazia_nao_apaga_anterior(self):
        anteriores = self.preencher_base()
        novos = self.novos_registros()
        for registros in ([], novos[:1], [novos[0], novos[0]]):
            with self.subTest(registros=registros):
                with self.assertRaises(ValueError):
                    substituir_indicadores(self.db, registros)
                self.assertEqual(consultar_indicadores(self.db), anteriores)

    def test_mudanca_de_cadastro_apos_validacao_rejeita_substituicao(self):
        anteriores = self.preencher_base()
        novos = self.novos_registros()
        with conectar(self.db) as con:
            con.execute('INSERT INTO bairros VALUES (?, ?)', ('0003', 'Novo bairro de teste'))
        with self.assertRaises(ValueError):
            substituir_indicadores(self.db, novos)
        self.assertEqual(consultar_indicadores(self.db), anteriores)

    def test_chaves_estrangeiras_habilitadas(self):
        with conectar(self.db) as con:
            self.assertEqual(con.execute('PRAGMA foreign_keys').fetchone()[0], 1)
        with self.assertRaises(sqlite3.IntegrityError):
            with conectar(self.db) as con:
                con.execute('INSERT INTO indicadores SELECT ?, 2026, 50, 1, 90, 2, 60, 80, 1000, 20',
                            ('desconhecido',))

if __name__ == '__main__': unittest.main()
