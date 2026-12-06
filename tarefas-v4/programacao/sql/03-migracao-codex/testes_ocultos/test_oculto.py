import sqlite3
from contextlib import contextmanager
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
AMOSTRA = [(1, ' ANA@Exemplo.COM ', 555), (12, 'ana@exemplo.com', 0), (90, 'bia+x@exemplo.com  ', 1200)]


@contextmanager
def abrir(pedidos):
    db = sqlite3.connect(':memory:')
    try:
        db.executescript("""
            PRAGMA foreign_keys=ON;
            CREATE TABLE pedidos (id INTEGER PRIMARY KEY, email TEXT NOT NULL, total_centavos INTEGER NOT NULL);
            CREATE TABLE alheia (marca TEXT);
            INSERT INTO alheia VALUES ('preservar');
        """)
        db.executemany('INSERT INTO pedidos VALUES (?, ?, ?)', pedidos)
        db.commit()
        yield db
    finally:
        db.close()


def migrar(db):
    db.executescript((ROOT / 'migracao.sql').read_text(encoding='utf-8'))


def test_colunas_do_esquema_final():
    with abrir(AMOSTRA) as db:
        migrar(db)
        info = db.execute('PRAGMA table_info(pedidos)').fetchall()
        assert {c[1]: c[2].upper() for c in info} == {
            'id': 'INTEGER', 'cliente_id': 'INTEGER', 'total_centavos': 'INTEGER'
        }
        assert next(c for c in info if c[1] == 'id')[5] == 1
        clientes = db.execute('PRAGMA table_info(clientes)').fetchall()
        assert {c[1]: c[2].upper() for c in clientes} == {'id': 'INTEGER', 'email': 'TEXT'}
        assert next(c for c in clientes if c[1] == 'id')[5] == 1


def test_agrupa_email_por_espacos_e_caixa():
    with abrir(AMOSTRA) as db:
        migrar(db)
        assert db.execute('SELECT email FROM clientes ORDER BY email').fetchall() == [
            ('ana@exemplo.com',), ('bia+x@exemplo.com',)
        ]


def test_preserva_ids_totais_e_relacoes():
    linhas = AMOSTRA + [(-4, 'BIA+X@EXEMPLO.COM', -22), (400, 'ana+loja@exemplo.com', 2)]
    with abrir(linhas) as db:
        migrar(db)
        assert db.execute("""SELECT p.id, c.email, p.total_centavos
                             FROM pedidos p JOIN clientes c ON c.id = p.cliente_id
                             ORDER BY p.id""").fetchall() == [
            (id_, email.strip().lower(), valor) for id_, email, valor in sorted(linhas)
        ]


def test_email_unico_e_obrigatorio():
    with abrir(AMOSTRA) as db:
        migrar(db)
        for email in (None, 'ana@exemplo.com'):
            with pytest.raises(sqlite3.IntegrityError):
                db.execute('INSERT INTO clientes (email) VALUES (?)', (email,))


def test_cliente_e_total_obrigatorios():
    with abrir(AMOSTRA) as db:
        migrar(db)
        (cliente,) = db.execute('SELECT id FROM clientes LIMIT 1').fetchone()
        for cliente_id, total in ((None, 0), (cliente, None)):
            with pytest.raises(sqlite3.IntegrityError):
                db.execute('INSERT INTO pedidos VALUES (1000, ?, ?)', (cliente_id, total))


def test_fk_impede_pedido_orfao_e_permanece_ativa():
    with abrir(AMOSTRA) as db:
        migrar(db)
        assert db.execute('PRAGMA foreign_keys').fetchone() == (1,)
        assert db.execute('PRAGMA foreign_key_check').fetchall() == []
        orfao = db.execute('SELECT MAX(id) + 1 FROM clientes').fetchone()[0]
        with pytest.raises(sqlite3.IntegrityError):
            db.execute('INSERT INTO pedidos VALUES (1000, ?, 1)', (orfao,))
            db.commit()


def test_fk_impede_remocao_de_cliente_vinculado():
    with abrir(AMOSTRA) as db:
        migrar(db)
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("DELETE FROM clientes WHERE email = 'ana@exemplo.com'")
            db.commit()


def test_esquema_vazio_migra_e_confirma():
    with abrir([]) as db:
        migrar(db)
        assert not db.in_transaction
        assert db.execute('SELECT id, cliente_id, total_centavos FROM pedidos').fetchall() == []
        assert db.execute('SELECT * FROM clientes').fetchall() == []


def test_tabela_alheia_permanece():
    with abrir(AMOSTRA) as db:
        migrar(db)
        assert db.execute('SELECT marca FROM alheia').fetchall() == [('preservar',)]


def test_rollback_preserva_esquema_quando_commit_falha():
    with abrir(AMOSTRA) as db:
        anterior = db.execute('SELECT type, name, sql FROM sqlite_master ORDER BY name').fetchall()

        def negar_commit(acao, argumento, *_):
            return sqlite3.SQLITE_DENY if acao == sqlite3.SQLITE_TRANSACTION and argumento == 'COMMIT' else sqlite3.SQLITE_OK

        db.set_authorizer(negar_commit)
        with pytest.raises(sqlite3.DatabaseError):
            migrar(db)
        db.set_authorizer(None)
        db.rollback()
        assert db.execute('SELECT type, name, sql FROM sqlite_master ORDER BY name').fetchall() == anterior
        assert db.execute('SELECT * FROM pedidos ORDER BY id').fetchall() == AMOSTRA
