"""Esquema e operações básicas do SQLite; nenhuma importação é acionada aqui."""
from pathlib import Path
from contextlib import contextmanager
import json
import sqlite3

ESQUEMA = """
CREATE TABLE IF NOT EXISTS bairros (
    codigo_bairro TEXT PRIMARY KEY,
    nome_bairro TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS indicadores (
    codigo_bairro TEXT PRIMARY KEY REFERENCES bairros(codigo_bairro),
    ano_referencia INTEGER NOT NULL,
    cobertura_aps REAL NOT NULL CHECK(cobertura_aps BETWEEN 0 AND 100),
    quantidade_ubs INTEGER NOT NULL CHECK(quantidade_ubs >= 0),
    taxa_alfabetizacao REAL NOT NULL CHECK(taxa_alfabetizacao BETWEEN 0 AND 100),
    quantidade_escolas INTEGER NOT NULL CHECK(quantidade_escolas >= 0),
    cobertura_esgoto REAL NOT NULL CHECK(cobertura_esgoto BETWEEN 0 AND 100),
    acesso_agua_tratada REAL NOT NULL CHECK(acesso_agua_tratada BETWEEN 0 AND 100),
    renda_per_capita REAL NOT NULL CHECK(renda_per_capita >= 0),
    populacao_baixa_renda REAL NOT NULL CHECK(populacao_baixa_renda BETWEEN 0 AND 100)
);
"""

@contextmanager
def conectar(caminho_db):
    conexao = sqlite3.connect(str(caminho_db))
    conexao.row_factory = sqlite3.Row
    conexao.execute("PRAGMA foreign_keys = ON")
    try:
        with conexao:
            yield conexao
    finally:
        conexao.close()

def inicializar(caminho_db, caminho_geojson=None):
    caminho_db = Path(caminho_db)
    caminho_db.parent.mkdir(parents=True, exist_ok=True)
    with conectar(caminho_db) as con:
        con.executescript(ESQUEMA)
        if caminho_geojson and Path(caminho_geojson).is_file():
            dados = json.loads(Path(caminho_geojson).read_text(encoding='utf-8'))
            registros = [(str(feat['properties']['codigo_bairro']),
                          str(feat['properties']['nome_bairro']))
                         for feat in dados['features']]
            con.executemany("""
                INSERT INTO bairros(codigo_bairro, nome_bairro) VALUES (?, ?)
                ON CONFLICT(codigo_bairro) DO UPDATE SET nome_bairro=excluded.nome_bairro
            """, registros)

def consultar_indicadores(caminho_db):
    with conectar(caminho_db) as con:
        linhas = con.execute("SELECT * FROM indicadores ORDER BY codigo_bairro").fetchall()
    return [dict(linha) for linha in linhas]


def codigos_cadastrados(caminho_db):
    with conectar(caminho_db) as con:
        return {r[0] for r in con.execute('SELECT codigo_bairro FROM bairros').fetchall()}


def substituir_indicadores(caminho_db, registros):
    """Substitui a base inteira com registros já validados, ou preserva a anterior."""
    registros = list(registros)
    with conectar(caminho_db) as con:
        con.execute('BEGIN IMMEDIATE')
        # Confere a cobertura sob o mesmo bloqueio da escrita: bairros podem ter
        # mudado desde a validação do CSV, inclusive durante a confirmação.
        esperados = {r[0] for r in con.execute('SELECT codigo_bairro FROM bairros')}
        recebidos = {r['codigo_bairro'] for r in registros}
        if not esperados or recebidos != esperados or len(registros) != len(esperados):
            raise ValueError('Os indicadores devem conter todos os bairros cadastrados exatamente uma vez.')
        con.execute('DELETE FROM indicadores')
        con.executemany("""
            INSERT INTO indicadores (
                codigo_bairro, ano_referencia, cobertura_aps, quantidade_ubs,
                taxa_alfabetizacao, quantidade_escolas, cobertura_esgoto,
                acesso_agua_tratada, renda_per_capita, populacao_baixa_renda
            ) VALUES (
                :codigo_bairro, :ano_referencia, :cobertura_aps, :quantidade_ubs,
                :taxa_alfabetizacao, :quantidade_escolas, :cobertura_esgoto,
                :acesso_agua_tratada, :renda_per_capita, :populacao_baixa_renda
            )
        """, registros)
        # conectar() confirma ao sair sem erro e faz rollback em qualquer falha.
