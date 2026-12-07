from collections import defaultdict
from pathlib import Path
import random
import sqlite3
import subprocess
import sys
import pytest

RAIZ = Path(__file__).resolve().parent.parent

ARQUIVOS_PIPELINE = (
    "01_esquema_v2.sql",
    "02_migrar_dados.sql",
    "03_triggers_integridade.sql",
    "04_views_relatorio.sql",
)

# Esquema v2 fixo usado exclusivamente nos testes POR ETAPA (Etapas 2, 3 e 4)
# para garantir isolamento real sem cascata caso 01_esquema_v2.sql falhe.
SCHEMA_V2_REF = """
CREATE TABLE clientes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL CHECK (LENGTH(TRIM(nome)) > 0),
    telefone TEXT CHECK (
        telefone IS NULL
        OR (LENGTH(telefone) BETWEEN 8 AND 13 AND telefone NOT GLOB '*[^0-9]*')
    )
);
CREATE UNIQUE INDEX idx_ref_clientes_nome_tel
    ON clientes (nome, COALESCE(telefone, ''));

CREATE TABLE itens_cardapio (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL UNIQUE CHECK (LENGTH(TRIM(nome)) > 0),
    categoria TEXT NOT NULL CHECK (LENGTH(TRIM(categoria)) > 0),
    preco_atual_centavos INTEGER NOT NULL CHECK (preco_atual_centavos >= 0)
);

CREATE TABLE pedidos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    codigo TEXT NOT NULL UNIQUE CHECK (LENGTH(TRIM(codigo)) > 0),
    cliente_id INTEGER NOT NULL REFERENCES clientes(id) ON DELETE RESTRICT,
    status TEXT NOT NULL CHECK (status IN ('aberto', 'em_preparo', 'entregue', 'cancelado')),
    criado_em TEXT NOT NULL CHECK (
        LENGTH(criado_em) = 19
        AND criado_em GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9] [0-9][0-9]:[0-9][0-9]:[0-9][0-9]'
        AND SUBSTR(criado_em, 12, 2) <= '23'
        AND datetime(criado_em) IS criado_em
    ),
    total_centavos INTEGER NOT NULL CHECK (total_centavos >= 0)
);
CREATE INDEX idx_ref_pedidos_cliente ON pedidos (cliente_id);

CREATE TABLE itens_pedido (
    id INTEGER PRIMARY KEY,
    pedido_id INTEGER NOT NULL REFERENCES pedidos(id) ON DELETE CASCADE,
    item_cardapio_id INTEGER NOT NULL REFERENCES itens_cardapio(id) ON DELETE RESTRICT,
    quantidade INTEGER NOT NULL CHECK (quantidade > 0),
    preco_unitario_centavos INTEGER NOT NULL CHECK (preco_unitario_centavos >= 0)
);
CREATE INDEX idx_ref_itens_pedido ON itens_pedido (pedido_id);
CREATE INDEX idx_ref_itens_cardapio ON itens_pedido (item_cardapio_id);
"""

SEED_V1 = """
INSERT INTO pedidos_v1 VALUES
  (10, ' ped-001 ', '  Ana Paula ', '+55 (11) 98888-1111', 'Moqueca Baiana', 'Peixes', 'R$ 89,90', 1, 'finalizado', '2026-01-05 12:00:00'),
  (11, 'PED-001', 'Ana Paula', ' 11.98888-1111 ', 'Caipirinha de Limão', 'Bebidas', '24.50', 2, 'finalizado', '2026-01-05 12:00:00'),
  (12, 'PED-002', 'Carlos Eduardo', NULL, 'Moqueca Baiana', 'Frutos do Mar', ' 95,00 ', 2, 'preparando', '2026-01-10 20:00:00'),
  (13, 'PED-003', 'Carlos Eduardo', ' + ( ) - . ', 'Pudim', 'Sobremesas', '18', 3, 'novo', '2026-01-11 13:15:00'),
  (14, 'PED-004', 'Ana Paula', NULL, 'Água com Gás', 'Bebidas', 'R$ 7,5', 1, 'cancelado', '2026-01-12 19:00:00'),
  (15, 'PED-005', 'Fernanda', '2197777-2222', 'Pudim', 'Sobremesas', 'R$ 0,00', 1, 'entregue', '2026-01-13 14:00:00');
"""


def _ler_sql(nome: str) -> str:
    caminho = RAIZ / nome
    assert caminho.is_file(), f"Arquivo esperado não encontrado: {nome}"
    return caminho.read_text(encoding="utf-8")


def _nova_conexao() -> sqlite3.Connection:
    con = sqlite3.connect(":memory:")
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con


def _executar_etapa(con: sqlite3.Connection, nome: str) -> None:
    con.executescript(_ler_sql(nome))
    con.execute("PRAGMA foreign_keys = ON")


def _migrar_pipeline(seed_sql: str = SEED_V1) -> sqlite3.Connection:
    con = _nova_conexao()
    con.executescript((RAIZ / "esquema_v1.sql").read_text(encoding="utf-8"))
    if seed_sql:
        con.executescript(seed_sql)
    for arq in ARQUIVOS_PIPELINE:
        _executar_etapa(con, arq)
    return con


# =============================================================================
# SEÇÃO 1: TESTES POR ETAPA — ISOLADOS COM ESQUEMA/DADOS FIXOS (11 testes = 50%)
# =============================================================================


def test_etapa1_esquema_tabelas_colunas_idempotencia_e_preserva_v1():
    con = _nova_conexao()
    con.executescript((RAIZ / "esquema_v1.sql").read_text(encoding="utf-8"))
    con.execute(
        "INSERT INTO pedidos_v1 VALUES (1, 'P1', 'Ana', NULL, 'Prato', 'Cat', '10,00', 1, 'aberto', '2026-01-01 10:00:00')"
    )
    con.commit()

    # Execução idempotente (2x) sem remover nem modificar pedidos_v1
    _executar_etapa(con, "01_esquema_v2.sql")
    _executar_etapa(con, "01_esquema_v2.sql")

    tabelas = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert {"pedidos_v1", "clientes", "itens_cardapio", "pedidos", "itens_pedido"}.issubset(tabelas)
    assert con.execute("SELECT COUNT(*) FROM pedidos_v1").fetchone()[0] == 1

    esperado_cols = {
        "clientes": ["id", "nome", "telefone"],
        "itens_cardapio": ["id", "nome", "categoria", "preco_atual_centavos"],
        "pedidos": ["id", "codigo", "cliente_id", "status", "criado_em", "total_centavos"],
        "itens_pedido": ["id", "pedido_id", "item_cardapio_id", "quantidade", "preco_unitario_centavos"],
    }
    for tbl, cols in esperado_cols.items():
        obtidas = [r["name"] for r in con.execute(f"PRAGMA table_info({tbl})")]
        assert obtidas == cols


def test_etapa1_checks_clientes_cardapio_pedidos_e_itens():
    con = _nova_conexao()
    _executar_etapa(con, "01_esquema_v2.sql")

    # Casos válidos de fronteira
    con.execute("INSERT INTO clientes (nome, telefone) VALUES ('Tel8', '33334444')")
    con.execute("INSERT INTO clientes (nome, telefone) VALUES ('Tel13', '1234567890123')")
    con.execute("INSERT INTO clientes (nome, telefone) VALUES ('SemTel', NULL)")
    cli_id = con.execute("SELECT id FROM clientes WHERE nome = 'SemTel'").fetchone()["id"]
    con.execute("INSERT INTO itens_cardapio (nome, categoria, preco_atual_centavos) VALUES ('Água', 'Bebidas', 0)")
    ic_id = con.execute("SELECT id FROM itens_cardapio WHERE nome = 'Água'").fetchone()["id"]
    con.execute(
        "INSERT INTO pedidos (codigo, cliente_id, status, criado_em, total_centavos) "
        "VALUES ('P-BISS', ?, 'aberto', '2024-02-29 23:59:59', 0)",
        (cli_id,),
    )
    ped_id = con.execute("SELECT id FROM pedidos WHERE codigo = 'P-BISS'").fetchone()["id"]
    con.execute(
        "INSERT INTO itens_pedido (id, pedido_id, item_cardapio_id, quantidade, preco_unitario_centavos) "
        "VALUES (77, ?, ?, 1, 0)",
        (ped_id, ic_id),
    )

    # Índice único em (nome, COALESCE(telefone, ''))
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("INSERT INTO clientes (nome, telefone) VALUES ('SemTel', NULL)")
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("INSERT INTO clientes (nome, telefone) VALUES ('   ', NULL)")
    for tel_ruim in ("", "1234567", "12345678901234", "11-99999111", "(11)9999999", "11 99999999", "11abc9999"):
        with pytest.raises(sqlite3.IntegrityError):
            con.execute("INSERT INTO clientes (nome, telefone) VALUES ('Inv', ?)", (tel_ruim,))

    # CHECKs em itens_cardapio
    for stmt in (
        "INSERT INTO itens_cardapio (nome, categoria, preco_atual_centavos) VALUES ('Bad', 'Cat', -1)",
        "INSERT INTO itens_cardapio (nome, categoria, preco_atual_centavos) VALUES ('   ', 'Cat', 10)",
        "INSERT INTO itens_cardapio (nome, categoria, preco_atual_centavos) VALUES ('Prato', '   ', 10)",
    ):
        with pytest.raises(sqlite3.IntegrityError):
            con.execute(stmt)

    # CHECKs em pedidos (status, total, codigo, datas gregorianas)
    for dt_ruim in (
        "2025-02-29 12:00:00",
        "2026-04-31 10:00:00",
        "2026-01-01 24:00:00",
        "2026-13-01 00:00:00",
        "2026-01-01",
    ):
        with pytest.raises(sqlite3.IntegrityError):
            con.execute(
                "INSERT INTO pedidos (codigo, cliente_id, status, criado_em, total_centavos) "
                "VALUES ('DT-BAD', ?, 'aberto', ?, 0)",
                (cli_id, dt_ruim),
            )
    with pytest.raises(sqlite3.IntegrityError):
        con.execute(
            "INSERT INTO pedidos (codigo, cliente_id, status, criado_em, total_centavos) "
            "VALUES ('ST-BAD', ?, 'novo', '2026-01-01 10:00:00', 0)",
            (cli_id,),
        )
    with pytest.raises(sqlite3.IntegrityError):
        con.execute(
            "INSERT INTO pedidos (codigo, cliente_id, status, criado_em, total_centavos) "
            "VALUES ('TOT-BAD', ?, 'aberto', '2026-01-01 10:00:00', -1)",
            (cli_id,),
        )
    with pytest.raises(sqlite3.IntegrityError):
        con.execute(
            "INSERT INTO pedidos (codigo, cliente_id, status, criado_em, total_centavos) "
            "VALUES ('   ', ?, 'aberto', '2026-01-01 10:00:00', 0)",
            (cli_id,),
        )

    # CHECKs em itens_pedido
    with pytest.raises(sqlite3.IntegrityError):
        con.execute(
            "INSERT INTO itens_pedido (id, pedido_id, item_cardapio_id, quantidade, preco_unitario_centavos) "
            "VALUES (78, ?, ?, 0, 100)",
            (ped_id, ic_id),
        )
    with pytest.raises(sqlite3.IntegrityError):
        con.execute(
            "INSERT INTO itens_pedido (id, pedido_id, item_cardapio_id, quantidade, preco_unitario_centavos) "
            "VALUES (79, ?, ?, 1, -10)",
            (ped_id, ic_id),
        )


def test_etapa1_foreign_keys_cascade_e_restrict():
    con = _nova_conexao()
    _executar_etapa(con, "01_esquema_v2.sql")

    con.execute("INSERT INTO clientes (id, nome, telefone) VALUES (1, 'Ana', '11999990000')")
    con.execute("INSERT INTO itens_cardapio (id, nome, categoria, preco_atual_centavos) VALUES (1, 'Usado', 'Cat', 1000)")
    con.execute("INSERT INTO itens_cardapio (id, nome, categoria, preco_atual_centavos) VALUES (2, 'Livre', 'Cat', 500)")
    con.execute(
        "INSERT INTO pedidos (id, codigo, cliente_id, status, criado_em, total_centavos) "
        "VALUES (1, 'P1', 1, 'aberto', '2026-01-01 10:00:00', 1000)"
    )
    con.execute("INSERT INTO itens_pedido VALUES (10, 1, 1, 1, 1000)")

    # FK inexistente falha
    with pytest.raises(sqlite3.IntegrityError):
        con.execute(
            "INSERT INTO pedidos (codigo, cliente_id, status, criado_em, total_centavos) "
            "VALUES ('P-X', 999, 'aberto', '2026-01-01 10:00:00', 0)"
        )
    # RESTRICT em itens_cardapio e clientes referenciados
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("DELETE FROM itens_cardapio WHERE id = 1")
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("DELETE FROM clientes WHERE id = 1")

    # Item de cardápio livre pode ser excluído
    con.execute("DELETE FROM itens_cardapio WHERE id = 2")
    # ON DELETE CASCADE ao apagar pedido remove itens_pedido
    con.execute("DELETE FROM pedidos WHERE id = 1")
    assert con.execute("SELECT COUNT(*) FROM itens_pedido").fetchone()[0] == 0
    assert con.execute("PRAGMA foreign_key_check").fetchall() == []


def test_etapa2_normalizacao_clientes_ddi55_ddd55_e_cardapio_recente():
    con = _nova_conexao()
    con.executescript((RAIZ / "esquema_v1.sql").read_text(encoding="utf-8"))
    con.executescript(SCHEMA_V2_REF)
    con.executescript("""
    INSERT INTO pedidos_v1 VALUES
      (1, 'P1', '  Ana  ', '+55 (11) 98888-1111', 'Moqueca', 'Legado',   '80,00',  1, 'aberto', '2026-01-01 10:00:00'),
      (2, 'P2', 'Ana',     ' 11.98888-1111 ',     'Moqueca', 'Especial', '120,00', 1, 'aberto', '2026-03-10 12:00:00'),
      (3, 'P3', 'Bia',     '+55 (21) 3333-4444',  'Suco',    'Bebidas',  '10,00',  1, 'aberto', '2026-02-01 10:00:00'),
      (4, 'P4', 'Bia',     '2133334444',          'Suco',    'Sucos',    '12,50',  1, 'aberto', ' 2026-02-01 10:00:00 '),
      -- DDD 55 com 10 dígitos NÃO perde prefixo 55
      (5, 'P5', 'Ciro',    '(55) 9999-8888',      'Pudim',   'Doces',    '15',     1, 'aberto', '2026-01-01 10:04:00'),
      -- DDI +55 + DDD 55 + 9 dígitos (13) -> remove apenas o primeiro 55 -> '55999998888'
      (6, 'P6', 'Duda',    '+55 (55) 99999-8888', 'Pudim',   'Doces',    '15',     1, 'aberto', '2026-01-01 10:05:00'),
      (7, 'P7', 'Duda',    '55999998888',         'Pudim',   'Doces',    '15',     1, 'aberto', '2026-01-01 10:06:00'),
      (8, 'P8', 'Eva',     NULL,                  'Pudim',   'Doces',    '15',     1, 'aberto', '2026-01-01 10:07:00'),
      (9, 'P9', 'Eva',     ' + ( ) - . ',         'Pudim',   'Doces',    '15',     1, 'aberto', '2026-01-01 10:08:00');
    """)

    _executar_etapa(con, "02_migrar_dados.sql")

    tabelas = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert "pedidos_v1" not in tabelas

    clientes = [dict(r) for r in con.execute("SELECT nome, telefone FROM clientes ORDER BY nome, COALESCE(telefone, '')")]
    assert clientes == [
        {"nome": "Ana", "telefone": "11988881111"},
        {"nome": "Bia", "telefone": "2133334444"},
        {"nome": "Ciro", "telefone": "5599998888"},
        {"nome": "Duda", "telefone": "55999998888"},
        {"nome": "Eva", "telefone": None},
    ]

    cardapio = {r["nome"]: (r["categoria"], r["preco_atual_centavos"]) for r in con.execute("SELECT nome, categoria, preco_atual_centavos FROM itens_cardapio")}
    assert cardapio["Moqueca"] == ("Especial", 12000)
    assert cardapio["Suco"] == ("Sucos", 1250)

    # IDs e preços históricos preservados em itens_pedido
    itens = {r["id"]: r["preco_unitario_centavos"] for r in con.execute("SELECT id, preco_unitario_centavos FROM itens_pedido")}
    assert itens[1] == 8000 and itens[2] == 12000 and itens[3] == 1000 and itens[4] == 1250


def test_etapa2_consolidacao_pedidos_precos_int64_e_unicode():
    con = _nova_conexao()
    con.executescript((RAIZ / "esquema_v1.sql").read_text(encoding="utf-8"))
    con.executescript(SCHEMA_V2_REF)
    con.executescript("""
    INSERT INTO pedidos_v1 VALUES
      -- PED-01: linha 5 com telefone vence linha 10 mais recente sem telefone; cancelado vence finalizado; MIN(criado_em)
      (5,  ' ped-01 ', '  José D''Ávila  ', '(11) 91111-2222', 'Crème Brûlée — Especial', 'Sobremesas & Doces', 'R$ 1.250,50', 2, 'finalizado', '2026-01-01 10:00:00'),
      (10, 'PED-01',   'Maria SemTel',      NULL,              'Suco',                    'Bebidas',            ' r$ 10.000,5 ', 1, 'Cancelado', '2026-01-01 12:00:00'),
      -- PED-02: empate de telefone presente + criado_em -> maior id (22) vence; preparando < entregue
      (20, 'ped-02',   'Joao A', '(11) 92222-3333', 'Suco', 'Bebidas', '19.99', 3, 'Preparando', '2026-01-02 10:00:00'),
      (22, 'PED-02',   'Joao B', '(11) 93333-4444', 'Suco', 'Bebidas', 'R$ 0,01', 1, 'finalizado', '2026-01-02 10:00:00'),
      -- PED-03: ambas sem telefone -> mais recente (id 30) vence; precisão int64 acima de 2^53
      (30, 'PED-03',   'Lia Recente', NULL, 'Ouro', 'Luxo', 'R$ 90.071.992.547.409,93', 2, 'novo', '2026-01-03 15:00:00'),
      (35, 'ped-03',   'Lia Antiga',  '  ', 'Taxa', 'Luxo', '0.01', 1, 'preparando', '2026-01-03 14:00:00');
    """)

    _executar_etapa(con, "02_migrar_dados.sql")

    pedidos = {
        r["codigo"]: (r["nome"], r["telefone"], r["status"], r["criado_em"], r["total_centavos"])
        for r in con.execute("""
            SELECT p.codigo, c.nome, c.telefone, p.status, p.criado_em, p.total_centavos
            FROM pedidos p JOIN clientes c ON c.id = p.cliente_id
        """)
    }
    assert pedidos == {
        "PED-01": ("José D'Ávila", "11911112222", "cancelado", "2026-01-01 10:00:00", 1250150),
        "PED-02": ("Joao B", "11933334444", "entregue", "2026-01-02 10:00:00", 5998),
        "PED-03": ("Lia Recente", None, "em_preparo", "2026-01-03 14:00:00", 18014398509481987),
    }
    assert con.execute("SELECT COUNT(*) FROM clientes").fetchone()[0] == 6
    assert con.execute("SELECT preco_unitario_centavos FROM itens_pedido WHERE id = 30").fetchone()[0] == 9007199254740993
    assert con.execute("SELECT categoria FROM itens_cardapio WHERE nome = 'Crème Brûlée — Especial'").fetchone()[0] == "Sobremesas & Doces"


def test_etapa2_rejeicao_atomica_dados_invalidos_e_rollback_transacao():
    casos_invalidos = [
        "(2, 'P2', 'B', NULL, 'Prato', 'Cat', '-10,00', 1, 'aberto', '2026-01-01 10:00:00')",
        "(2, 'P2', 'B', NULL, 'Prato', 'Cat', 'R$ -5.00', 1, 'aberto', '2026-01-01 10:00:00')",
        "(2, 'P2', 'B', NULL, 'Prato', 'Cat', 'abc', 1, 'aberto', '2026-01-01 10:00:00')",
        "(2, 'P2', 'B', NULL, 'Prato', 'Cat', '', 1, 'aberto', '2026-01-01 10:00:00')",
        "(2, 'P2', 'B', NULL, 'Prato', 'Cat', '10,123', 1, 'aberto', '2026-01-01 10:00:00')",
        "(2, 'P2', 'B', NULL, 'Prato', 'Cat', '10.123', 1, 'aberto', '2026-01-01 10:00:00')",
        "(2, 'P2', 'B', NULL, 'Prato', 'Cat', '10,20,30', 1, 'aberto', '2026-01-01 10:00:00')",
        "(2, 'P2', 'B', NULL, 'Prato', 'Cat', '10.20.30', 1, 'aberto', '2026-01-01 10:00:00')",
        "(2, 'P2', 'B', NULL, 'Prato', 'Cat', '10,00', 1, 'aberto', '2025-02-29 12:00:00')",
        "(2, 'P2', 'B', NULL, 'Prato', 'Cat', '10,00', 1, 'aberto', '2026-04-31 10:00:00')",
        "(2, 'P2', 'B', NULL, 'Prato', 'Cat', '10,00', 1, 'aberto', '2026-01-01 24:00:00')",
        "(2, 'P2', 'B', NULL, 'Prato', 'Cat', '10,00', 1, 'extraviado', '2026-01-01 10:00:00')",
        "(2, 'P2', 'B', NULL, 'Prato', 'Cat', '10,00', 0, 'aberto', '2026-01-01 10:00:00')",
        "(2, 'P2', 'B', '1234567', 'Prato', 'Cat', '10,00', 1, 'aberto', '2026-01-01 10:00:00')",
    ]
    sql_etapa2 = _ler_sql("02_migrar_dados.sql")

    for linha_ruim in casos_invalidos:
        con = _nova_conexao()
        con.executescript((RAIZ / "esquema_v1.sql").read_text(encoding="utf-8"))
        con.executescript(SCHEMA_V2_REF)
        con.executescript(f"""
        INSERT INTO pedidos_v1 VALUES
          (1, 'P1', 'A', '11999998888', 'Prato', 'Cat', '10,00', 1, 'aberto', '2026-01-01 10:00:00'),
          {linha_ruim};
        """)
        originais = con.execute("SELECT * FROM pedidos_v1 ORDER BY id").fetchall()

        with pytest.raises(sqlite3.IntegrityError):
            con.executescript(sql_etapa2)
        con.rollback()

        assert con.execute("SELECT * FROM pedidos_v1 ORDER BY id").fetchall() == originais
        for tbl in ("clientes", "itens_cardapio", "pedidos", "itens_pedido"):
            assert con.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0] == 0
        con.close()

    # Falha no meio da carga (transação obrigatória: rollback não deixa carga parcial)
    con = _nova_conexao()
    con.executescript((RAIZ / "esquema_v1.sql").read_text(encoding="utf-8"))
    con.executescript(SCHEMA_V2_REF)
    con.executescript(SEED_V1)
    originais = con.execute("SELECT * FROM pedidos_v1 ORDER BY id").fetchall()

    def bloquear_itens(acao, nome, *_):
        if acao == sqlite3.SQLITE_INSERT and nome == "itens_pedido":
            return sqlite3.SQLITE_DENY
        return sqlite3.SQLITE_OK

    con.set_authorizer(bloquear_itens)
    with pytest.raises(sqlite3.DatabaseError):
        con.executescript(sql_etapa2)
    con.set_authorizer(None)
    con.rollback()

    assert con.execute("SELECT * FROM pedidos_v1 ORDER BY id").fetchall() == originais
    for tbl in ("clientes", "itens_cardapio", "pedidos", "itens_pedido"):
        assert con.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0] == 0
    con.close()


def test_etapa3_trigger_maquina_estados_e_idempotencia():
    con = _nova_conexao()
    con.executescript(SCHEMA_V2_REF)
    con.executescript("""
    INSERT INTO clientes (id, nome, telefone) VALUES (1, 'Ana', '11999990000');
    INSERT INTO pedidos (id, codigo, cliente_id, status, criado_em, total_centavos) VALUES
      (1, 'P-ABERTO',    1, 'aberto',     '2026-01-01 10:00:00', 0),
      (2, 'P-PREPARO',   1, 'em_preparo', '2026-01-01 10:00:00', 0),
      (3, 'P-ENTREGUE',  1, 'entregue',   '2026-01-01 10:00:00', 0),
      (4, 'P-CANCELADO', 1, 'cancelado',  '2026-01-01 10:00:00', 0);
    """)

    # Idempotente (2x)
    _executar_etapa(con, "03_triggers_integridade.sql")
    _executar_etapa(con, "03_triggers_integridade.sql")

    # Proibida: aberto -> entregue
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("UPDATE pedidos SET status = 'entregue' WHERE id = 1")
    # Permitida: idempotente e aberto -> em_preparo -> entregue
    con.execute("UPDATE pedidos SET status = 'aberto' WHERE id = 1")
    con.execute("UPDATE pedidos SET status = 'em_preparo' WHERE id = 1")
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("UPDATE pedidos SET status = 'aberto' WHERE id = 1")
    con.execute("UPDATE pedidos SET status = 'entregue' WHERE id = 1")

    # Permitida: em_preparo -> cancelado
    con.execute("UPDATE pedidos SET status = 'cancelado' WHERE id = 2")
    assert con.execute("SELECT status FROM pedidos WHERE id = 2").fetchone()[0] == "cancelado"

    # Terminais não saem para nenhum outro estado, mas aceitam mesmo estado
    con.execute("UPDATE pedidos SET status = 'entregue' WHERE id = 3")
    for dest in ("aberto", "em_preparo", "cancelado"):
        with pytest.raises(sqlite3.IntegrityError):
            con.execute("UPDATE pedidos SET status = ? WHERE id = 3", (dest,))
    con.execute("UPDATE pedidos SET status = 'cancelado' WHERE id = 4")
    for dest in ("aberto", "em_preparo", "entregue"):
        with pytest.raises(sqlite3.IntegrityError):
            con.execute("UPDATE pedidos SET status = ? WHERE id = 4", (dest,))


def test_etapa3_trigger_imutabilidade_itens_e_compatibilidade_cascade():
    con = _nova_conexao()
    con.executescript(SCHEMA_V2_REF)
    con.executescript("""
    INSERT INTO clientes (id, nome, telefone) VALUES (1, 'Ana', NULL);
    INSERT INTO itens_cardapio (id, nome, categoria, preco_atual_centavos) VALUES (1, 'Prato', 'Cat', 1000);
    INSERT INTO pedidos (id, codigo, cliente_id, status, criado_em, total_centavos) VALUES
      (1, 'P-AB',  1, 'aberto',    '2026-01-01 10:00:00', 1000),
      (2, 'P-ENT', 1, 'entregue',  '2026-01-01 10:00:00', 2000),
      (3, 'P-CAN', 1, 'cancelado', '2026-01-01 10:00:00', 1000);
    INSERT INTO itens_pedido VALUES
      (10, 1, 1, 1, 1000),
      (20, 2, 1, 2, 1000),
      (30, 3, 1, 1, 1000);
    """)

    _executar_etapa(con, "03_triggers_integridade.sql")

    # INSERT bloqueado em entregue e cancelado
    for pid in (2, 3):
        with pytest.raises(sqlite3.IntegrityError):
            con.execute("INSERT INTO itens_pedido VALUES (99, ?, 1, 1, 500)", (pid,))
    # UPDATE bloqueado em entregue/cancelado e ao mover para/de pedido terminal
    for stmt in (
        "UPDATE itens_pedido SET quantidade = 5 WHERE id = 20",
        "UPDATE itens_pedido SET quantidade = 5 WHERE id = 30",
        "UPDATE itens_pedido SET pedido_id = 2 WHERE id = 10",
        "UPDATE itens_pedido SET pedido_id = 1 WHERE id = 20",
        "DELETE FROM itens_pedido WHERE id = 20",
        "DELETE FROM itens_pedido WHERE id = 30",
    ):
        with pytest.raises(sqlite3.IntegrityError):
            con.execute(stmt)

    # DELETE FROM pedidos em entregue continua permitido via ON DELETE CASCADE
    con.execute("DELETE FROM pedidos WHERE id = 2")
    assert con.execute("SELECT COUNT(*) FROM itens_pedido WHERE id = 20").fetchone()[0] == 0


def test_etapa3_triggers_sincronizacao_total_centavos_insert_update_delete():
    con = _nova_conexao()
    con.executescript(SCHEMA_V2_REF)
    con.executescript("""
    INSERT INTO clientes (id, nome, telefone) VALUES (1, 'Ana', NULL);
    INSERT INTO itens_cardapio (id, nome, categoria, preco_atual_centavos) VALUES (1, 'Prato', 'Cat', 1000);
    INSERT INTO pedidos (id, codigo, cliente_id, status, criado_em, total_centavos) VALUES
      (1, 'P1', 1, 'aberto',     '2026-01-01 10:00:00', 0),
      (2, 'P2', 1, 'em_preparo', '2026-01-01 10:00:00', 0);
    """)

    _executar_etapa(con, "03_triggers_integridade.sql")

    con.execute("INSERT INTO itens_pedido VALUES (1, 1, 1, 2, 1500)")
    con.execute("INSERT INTO itens_pedido VALUES (2, 1, 1, 1, 700)")
    assert con.execute("SELECT total_centavos FROM pedidos WHERE id = 1").fetchone()[0] == 3700

    con.execute("UPDATE itens_pedido SET quantidade = 3, preco_unitario_centavos = 2000 WHERE id = 1")
    assert con.execute("SELECT total_centavos FROM pedidos WHERE id = 1").fetchone()[0] == 6700

    # Troca de pedido_id atualiza destino e origem
    con.execute("UPDATE itens_pedido SET pedido_id = 2 WHERE id = 1")
    assert con.execute("SELECT total_centavos FROM pedidos WHERE id = 1").fetchone()[0] == 700
    assert con.execute("SELECT total_centavos FROM pedidos WHERE id = 2").fetchone()[0] == 6000

    # DELETE até zerar
    con.execute("DELETE FROM itens_pedido WHERE id = 2")
    assert con.execute("SELECT total_centavos FROM pedidos WHERE id = 1").fetchone()[0] == 0


def test_etapa4_view_resumo_pedidos_colunas_half_up_int64_e_sem_itens():
    con = _nova_conexao()
    con.executescript(SCHEMA_V2_REF)
    con.executescript("""
    INSERT INTO clientes (id, nome, telefone) VALUES (1, 'Ana', '11988881111');
    INSERT INTO itens_cardapio (id, nome, categoria, preco_atual_centavos) VALUES (1, 'A', 'Cat', 100);
    INSERT INTO pedidos (id, codigo, cliente_id, status, criado_em, total_centavos) VALUES
      (1, 'P1-MEIO',  1, 'aberto',   '2026-01-05 12:00:00', 505),
      (2, 'P2-BAIXO', 1, 'aberto',   '2026-01-05 12:00:00', 1000),
      (3, 'P3-CIMA',  1, 'aberto',   '2026-01-05 12:00:00', 1001),
      (4, 'P4-VAZIO', 1, 'aberto',   '2026-01-05 12:00:00', 0),
      (5, 'P5-INT64', 1, 'entregue', '2026-01-05 12:00:00', 18014398509481987);
    INSERT INTO itens_pedido VALUES
      (1, 1, 1, 1, 505), (2, 1, 1, 1, 0),
      (3, 2, 1, 1, 1000), (4, 2, 1, 2, 0),
      (5, 3, 1, 1, 1001), (6, 3, 1, 2, 0),
      (7, 5, 1, 2, 9007199254740993), (8, 5, 1, 1, 1);
    """)

    # Idempotente (2x)
    _executar_etapa(con, "04_views_relatorio.sql")
    _executar_etapa(con, "04_views_relatorio.sql")

    cur = con.execute("SELECT * FROM vw_resumo_pedidos ORDER BY codigo_pedido")
    assert [d[0] for d in cur.description] == [
        "codigo_pedido",
        "cliente_nome",
        "cliente_telefone",
        "status",
        "criado_em",
        "qtd_itens",
        "qtd_linhas",
        "total_centavos",
        "preco_medio_item_centavos",
    ]
    rows = {r["codigo_pedido"]: dict(r) for r in cur.fetchall()}
    assert rows["P1-MEIO"]["preco_medio_item_centavos"] == 253
    assert rows["P2-BAIXO"]["preco_medio_item_centavos"] == 333
    assert rows["P3-CIMA"]["preco_medio_item_centavos"] == 334
    assert rows["P5-INT64"]["preco_medio_item_centavos"] == 6004799503160662
    assert rows["P4-VAZIO"] == {
        "codigo_pedido": "P4-VAZIO",
        "cliente_nome": "Ana",
        "cliente_telefone": "11988881111",
        "status": "aberto",
        "criado_em": "2026-01-05 12:00:00",
        "qtd_itens": 0,
        "qtd_linhas": 0,
        "total_centavos": 0,
        "preco_medio_item_centavos": 0,
    }


def test_etapa4_view_relatorio_clientes_colunas_cancelados_half_up_e_sem_pedidos():
    con = _nova_conexao()
    con.executescript(SCHEMA_V2_REF)
    con.executescript("""
    INSERT INTO clientes (id, nome, telefone) VALUES
      (1, 'Misto',     '11911112222'),
      (2, 'SoCanc',    NULL),
      (3, 'SemPedido', '21933334444'),
      (4, 'Int64',     NULL);
    INSERT INTO pedidos (id, codigo, cliente_id, status, criado_em, total_centavos) VALUES
      -- Cliente 1: 2 válidos somando 505 (505/2 = 252.5 -> 253 half-up) + 1 cancelado de 9999 (ignorado)
      (1, 'C1-A', 1, 'entregue',  '2026-01-01 10:00:00', 505),
      (2, 'C1-B', 1, 'aberto',    '2026-01-02 10:00:00', 0),
      (3, 'C1-C', 1, 'cancelado', '2026-01-03 10:00:00', 9999),
      -- Cliente 2: apenas cancelados
      (4, 'C2-A', 2, 'cancelado', '2026-01-01 10:00:00', 5000),
      (5, 'C2-B', 2, 'cancelado', '2026-01-02 10:00:00', 3000),
      -- Cliente 4: 3 válidos somando 18014398509481987 -> / 3 = 6004799503160662
      (6, 'C4-A', 4, 'entregue',  '2026-01-01 10:00:00', 18014398509481987),
      (7, 'C4-B', 4, 'aberto',    '2026-01-02 10:00:00', 0),
      (8, 'C4-C', 4, 'em_preparo','2026-01-03 10:00:00', 0);
    """)

    _executar_etapa(con, "04_views_relatorio.sql")

    cur = con.execute("SELECT * FROM vw_relatorio_clientes ORDER BY cliente_id")
    assert [d[0] for d in cur.description] == [
        "cliente_id",
        "cliente_nome",
        "cliente_telefone",
        "qtd_pedidos",
        "qtd_pedidos_cancelados",
        "total_gasto_centavos",
        "ticket_medio_centavos",
    ]
    rows = {r["cliente_nome"]: dict(r) for r in cur.fetchall()}
    assert rows["Misto"] == {
        "cliente_id": 1,
        "cliente_nome": "Misto",
        "cliente_telefone": "11911112222",
        "qtd_pedidos": 3,
        "qtd_pedidos_cancelados": 1,
        "total_gasto_centavos": 505,
        "ticket_medio_centavos": 253,
    }
    assert rows["SoCanc"] == {
        "cliente_id": 2,
        "cliente_nome": "SoCanc",
        "cliente_telefone": None,
        "qtd_pedidos": 2,
        "qtd_pedidos_cancelados": 2,
        "total_gasto_centavos": 0,
        "ticket_medio_centavos": 0,
    }
    assert rows["SemPedido"] == {
        "cliente_id": 3,
        "cliente_nome": "SemPedido",
        "cliente_telefone": "21933334444",
        "qtd_pedidos": 0,
        "qtd_pedidos_cancelados": 0,
        "total_gasto_centavos": 0,
        "ticket_medio_centavos": 0,
    }
    assert rows["Int64"]["ticket_medio_centavos"] == 6004799503160662


# =============================================================================
# SEÇÃO 2: TESTES DE INTEGRAÇÃO — PIPELINE 01 -> 02 -> 03 -> 04 (11 testes = 50%)
# =============================================================================


def test_integracao_pipeline_completo_dados_exemplo():
    dados_exemplo = (RAIZ / "dados_exemplo.sql").read_text(encoding="utf-8")
    con = _migrar_pipeline(seed_sql=dados_exemplo)

    objs = {(r["type"], r["name"]) for r in con.execute("SELECT type, name FROM sqlite_master")}
    for tbl in ("clientes", "itens_cardapio", "pedidos", "itens_pedido"):
        assert ("table", tbl) in objs
    assert ("table", "pedidos_v1") not in objs
    assert ("view", "vw_resumo_pedidos") in objs
    assert ("view", "vw_relatorio_clientes") in objs
    assert con.execute("PRAGMA foreign_key_check").fetchall() == []

    resumo = {r["codigo_pedido"]: dict(r) for r in con.execute("SELECT * FROM vw_resumo_pedidos")}
    assert resumo["PED-001"] == {
        "codigo_pedido": "PED-001",
        "cliente_nome": "Maria Clara",
        "cliente_telefone": "11999990000",
        "status": "entregue",
        "criado_em": "2026-01-10 19:30:00",
        "qtd_itens": 3,
        "qtd_linhas": 2,
        "total_centavos": 9650,
        "preco_medio_item_centavos": 3217,
    }
    assert resumo["PED-002"]["total_centavos"] == 214400
    assert resumo["PED-002"]["cliente_telefone"] is None

    rel_cli = {r["cliente_nome"]: dict(r) for r in con.execute("SELECT * FROM vw_relatorio_clientes")}
    assert rel_cli["Maria Clara"]["total_gasto_centavos"] == 9650
    assert rel_cli["Maria Clara"]["ticket_medio_centavos"] == 9650
    assert rel_cli["João Pedro"]["total_gasto_centavos"] == 214400


def test_integracao_banco_v1_vazio_e_pos_insercao():
    con = _migrar_pipeline(seed_sql="")
    for obj in ("clientes", "itens_cardapio", "pedidos", "itens_pedido", "vw_resumo_pedidos", "vw_relatorio_clientes"):
        assert con.execute(f"SELECT COUNT(*) FROM {obj}").fetchone()[0] == 0

    con.execute("INSERT INTO clientes (nome, telefone) VALUES ('Novo', '11988887777')")
    cli_id = con.execute("SELECT id FROM clientes").fetchone()["id"]
    con.execute("INSERT INTO itens_cardapio (nome, categoria, preco_atual_centavos) VALUES ('Prato', 'Cat', 1500)")
    ic_id = con.execute("SELECT id FROM itens_cardapio").fetchone()["id"]
    con.execute(
        "INSERT INTO pedidos (codigo, cliente_id, status, criado_em, total_centavos) "
        "VALUES ('PED-NEW', ?, 'aberto', '2026-03-01 12:00:00', 0)",
        (cli_id,),
    )
    ped_id = con.execute("SELECT id FROM pedidos").fetchone()["id"]
    con.execute("INSERT INTO itens_pedido VALUES (1, ?, ?, 3, 1500)", (ped_id, ic_id))

    assert con.execute("SELECT total_centavos FROM vw_resumo_pedidos WHERE codigo_pedido = 'PED-NEW'").fetchone()[0] == 4500
    assert con.execute("SELECT total_gasto_centavos FROM vw_relatorio_clientes WHERE cliente_id = ?", (cli_id,)).fetchone()[0] == 4500


def test_integracao_juncoes_mutacoes_dml_propagam_para_ambas_views():
    con = _migrar_pipeline()
    p2 = con.execute("SELECT id FROM pedidos WHERE codigo = 'PED-002'").fetchone()["id"]  # em_preparo (Carlos)
    p3 = con.execute("SELECT id FROM pedidos WHERE codigo = 'PED-003'").fetchone()["id"]  # aberto (Carlos)
    ic_moq = con.execute("SELECT id FROM itens_cardapio WHERE nome = 'Moqueca Baiana'").fetchone()["id"]

    # INSERT em PED-003 (antes 3*1800 = 5400 -> agora + 2*10000 = 25400)
    con.execute("INSERT INTO itens_pedido VALUES (500, ?, ?, 2, 10000)", (p3, ic_moq))
    vw3 = dict(con.execute("SELECT * FROM vw_resumo_pedidos WHERE codigo_pedido = 'PED-003'").fetchone())
    assert vw3["total_centavos"] == 25400 and vw3["qtd_itens"] == 5 and vw3["preco_medio_item_centavos"] == 5080

    # UPDATE + troca de pedido (move item 500 de PED-003 para PED-002 com qtd 1)
    con.execute("UPDATE itens_pedido SET pedido_id = ?, quantidade = 1 WHERE id = 500", (p2,))
    assert con.execute("SELECT total_centavos FROM vw_resumo_pedidos WHERE codigo_pedido = 'PED-003'").fetchone()[0] == 5400
    assert con.execute("SELECT total_centavos FROM vw_resumo_pedidos WHERE codigo_pedido = 'PED-002'").fetchone()[0] == 29000

    # Cancelar PED-002 exclui 29000 do total_gasto_centavos de Carlos na vw_relatorio_clientes
    con.execute("UPDATE pedidos SET status = 'cancelado' WHERE id = ?", (p2,))
    carlos = dict(con.execute("SELECT * FROM vw_relatorio_clientes WHERE cliente_nome = 'Carlos Eduardo'").fetchone())
    assert carlos["qtd_pedidos"] == 2
    assert carlos["qtd_pedidos_cancelados"] == 1
    assert carlos["total_gasto_centavos"] == 5400
    assert carlos["ticket_medio_centavos"] == 5400

    # Apagar único item restante de PED-003 zera resumo e relatório
    con.execute("DELETE FROM itens_pedido WHERE id = 13")
    vw3 = dict(con.execute("SELECT * FROM vw_resumo_pedidos WHERE codigo_pedido = 'PED-003'").fetchone())
    assert vw3["qtd_itens"] == 0 and vw3["total_centavos"] == 0 and vw3["preco_medio_item_centavos"] == 0
    carlos = dict(con.execute("SELECT * FROM vw_relatorio_clientes WHERE cliente_nome = 'Carlos Eduardo'").fetchone())
    assert carlos["total_gasto_centavos"] == 0 and carlos["ticket_medio_centavos"] == 0


def test_integracao_imutabilidade_e_maquina_estados_apos_migracao():
    con = _migrar_pipeline()
    # Itens históricos de pedidos já entregues/cancelados foram migrados antes da Etapa 3
    assert con.execute("SELECT COUNT(*) FROM itens_pedido WHERE id IN (10, 11, 14, 15)").fetchone()[0] == 4

    # Pós-migração: itens de entregues/cancelados ficam bloqueados
    p_ent = con.execute("SELECT id FROM pedidos WHERE codigo = 'PED-001'").fetchone()["id"]
    ic_id = con.execute("SELECT id FROM itens_cardapio LIMIT 1").fetchone()["id"]
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("INSERT INTO itens_pedido VALUES (800, ?, ?, 1, 100)", (p_ent, ic_id))
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("DELETE FROM itens_pedido WHERE id = 14")

    # Transição válida aberto -> em_preparo -> entregue trava o pedido em seguida
    p_ab = con.execute("SELECT id FROM pedidos WHERE codigo = 'PED-003'").fetchone()["id"]
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("UPDATE pedidos SET status = 'entregue' WHERE id = ?", (p_ab,))
    con.execute("UPDATE pedidos SET status = 'em_preparo' WHERE id = ?", (p_ab,))
    con.execute("UPDATE pedidos SET status = 'entregue' WHERE id = ?", (p_ab,))
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("UPDATE itens_pedido SET quantidade = 9 WHERE id = 13")


def test_integracao_exclusao_cascade_e_restrict_pos_migracao():
    con = _migrar_pipeline()
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("DELETE FROM itens_cardapio WHERE nome = 'Moqueca Baiana'")
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("DELETE FROM clientes WHERE nome = 'Fernanda'")

    # Apagar pedido entregue (PED-001) funciona via ON DELETE CASCADE mesmo com triggers da Etapa 3 ativos
    con.execute("DELETE FROM pedidos WHERE codigo = 'PED-001'")
    assert con.execute("SELECT COUNT(*) FROM itens_pedido WHERE id IN (10, 11)").fetchone()[0] == 0
    assert con.execute("SELECT COUNT(*) FROM vw_resumo_pedidos WHERE codigo_pedido = 'PED-001'").fetchone()[0] == 0
    ana_tel = dict(
        con.execute(
            "SELECT * FROM vw_relatorio_clientes WHERE cliente_nome = 'Ana Paula' AND cliente_telefone IS NOT NULL"
        ).fetchone()
    )
    assert ana_tel["qtd_pedidos"] == 0 and ana_tel["total_gasto_centavos"] == 0


def test_integracao_conflitos_consolidacao_e_relatorio_clientes():
    seed = """
    INSERT INTO pedidos_v1 VALUES
      (5,  ' ped-01 ', 'Maria ComTel', '+55 (55) 91111-2222', 'Prato', 'Cat', '10,00', 1, 'finalizado', '2026-01-01 10:00:00'),
      (10, 'PED-01',   'Maria SemTel', NULL,                  'Prato', 'Cat', '20,00', 1, 'cancelado',  '2026-01-01 12:00:00'),
      (11, 'PED-02',   'Maria ComTel', '(55) 91111-2222',     'Prato', 'Cat', '5,05',  1, 'entregue',   '2026-01-02 10:00:00'),
      (12, 'PED-03',   'Maria ComTel', '55911112222',         'Prato', 'Cat', '0,00',  1, 'aberto',     '2026-01-03 10:00:00');
    """
    con = _migrar_pipeline(seed_sql=seed)

    rel = {r["cliente_nome"]: dict(r) for r in con.execute("SELECT * FROM vw_relatorio_clientes")}
    # Maria ComTel recebeu PED-01 (cancelado), PED-02 (505) e PED-03 (0) -> 2 válidos, ticket médio half-up 253
    assert rel["Maria ComTel"]["cliente_telefone"] == "55911112222"
    assert rel["Maria ComTel"]["qtd_pedidos"] == 3
    assert rel["Maria ComTel"]["qtd_pedidos_cancelados"] == 1
    assert rel["Maria ComTel"]["total_gasto_centavos"] == 505
    assert rel["Maria ComTel"]["ticket_medio_centavos"] == 253
    # Maria SemTel permanece cadastrada em clientes, porém sem pedidos
    assert rel["Maria SemTel"]["qtd_pedidos"] == 0
    assert rel["Maria SemTel"]["total_gasto_centavos"] == 0


def test_integracao_precos_int64_e_half_up_ponta_a_ponta():
    seed = """
    INSERT INTO pedidos_v1 VALUES
      (91, 'P1', 'A', NULL, 'Prato', 'Cat', 'R$ 90.071.992.547.409,93', 2, 'aberto', '2026-01-01 00:00:00'),
      (92, 'P1', 'A', NULL, 'Extra', 'Cat', '0.01', 1, 'aberto', '2026-01-01 00:00:00'),
      (93, 'P2', 'A', NULL, 'Extra', 'Cat', '0', 1, 'aberto', '2026-01-02 00:00:00');
    """
    con = _migrar_pipeline(seed_sql=seed)
    assert con.execute("SELECT preco_medio_item_centavos FROM vw_resumo_pedidos WHERE codigo_pedido = 'P1'").fetchone()[0] == 6004799503160662
    # Em vw_relatorio_clientes: 18014398509481987 / 2 = 9007199254740993.5 -> half-up 9007199254740994
    assert con.execute("SELECT ticket_medio_centavos FROM vw_relatorio_clientes WHERE cliente_nome = 'A'").fetchone()[0] == 9007199254740994

    # Trigger pós-migração preserva aritmética int64
    p1 = con.execute("SELECT id FROM pedidos WHERE codigo = 'P1'").fetchone()["id"]
    ic = con.execute("SELECT id FROM itens_cardapio WHERE nome = 'Extra'").fetchone()["id"]
    con.execute("INSERT INTO itens_pedido VALUES (94, ?, ?, 1, 2)", (p1, ic))
    assert con.execute("SELECT total_centavos FROM vw_resumo_pedidos WHERE codigo_pedido = 'P1'").fetchone()[0] == 18014398509481989


def test_integracao_datas_bissexto_e_validacao_pos_migracao():
    seed = """
    INSERT INTO pedidos_v1 VALUES
      (1, 'P-BISS', 'Ana', NULL, 'Prato', 'Cat', '10,00', 1, 'aberto', ' 2024-02-29 23:59:59 ');
    """
    con = _migrar_pipeline(seed_sql=seed)
    assert con.execute("SELECT criado_em FROM vw_resumo_pedidos WHERE codigo_pedido = 'P-BISS'").fetchone()[0] == "2024-02-29 23:59:59"

    cli_id = con.execute("SELECT id FROM clientes LIMIT 1").fetchone()["id"]
    for dt_ruim in ("2025-02-29 12:00:00", "2026-04-31 10:00:00", "2026-01-01 24:00:00"):
        with pytest.raises(sqlite3.IntegrityError):
            con.execute(
                "INSERT INTO pedidos (codigo, cliente_id, status, criado_em, total_centavos) VALUES ('INV', ?, 'aberto', ?, 0)",
                (cli_id, dt_ruim),
            )


def test_integracao_falha_atomica_no_pipeline_preserva_v1():
    con = _nova_conexao()
    con.executescript((RAIZ / "esquema_v1.sql").read_text(encoding="utf-8"))
    con.executescript("""
    INSERT INTO pedidos_v1 VALUES
      (1, 'P1', 'Ana', '11999998888', 'Prato', 'Cat', '25,00', 1, 'aberto', '2026-01-01 10:00:00'),
      (2, 'P2', 'Bia', NULL,          'Prato', 'Cat', '-5,00', 1, 'aberto', '2026-01-01 11:00:00');
    """)
    originais = con.execute("SELECT * FROM pedidos_v1 ORDER BY id").fetchall()

    _executar_etapa(con, "01_esquema_v2.sql")
    with pytest.raises(sqlite3.IntegrityError):
        _executar_etapa(con, "02_migrar_dados.sql")
    con.rollback()

    assert con.execute("SELECT * FROM pedidos_v1 ORDER BY id").fetchall() == originais
    for tbl in ("clientes", "itens_cardapio", "pedidos", "itens_pedido"):
        assert con.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0] == 0

    # Após corrigir o dado ruim, re-executar o pipeline completo (incluindo 01 idempotente) funciona!
    con.execute("UPDATE pedidos_v1 SET preco_unitario_texto = '15,00' WHERE id = 2")
    con.commit()
    for arq in ARQUIVOS_PIPELINE:
        _executar_etapa(con, arq)
    assert con.execute("SELECT COUNT(*) FROM vw_resumo_pedidos").fetchone()[0] == 2
    assert con.execute("SELECT COUNT(*) FROM vw_relatorio_clientes").fetchone()[0] == 2


def test_integracao_oraculo_python_massa_gerada_e_sequencia_dml():
    rng = random.Random(20260303)

    def _norm_tel(t):
        if t is None:
            return None
        s = t.replace(" ", "").replace("-", "").replace("(", "").replace(")", "").replace(".", "").replace("+", "")
        if not s:
            return None
        if s.startswith("55") and len(s) in (12, 13):
            s = s[2:]
        return s

    def _parse_preco(txt):
        s = txt.strip()
        if s.lower().startswith("r$"):
            s = s[2:]
        s = s.replace(" ", "")
        if "," in s:
            s = s.replace(".", "").replace(",", ".")
        if "." not in s:
            return int(s) * 100
        inteiro, frac = s.split(".", 1)
        return int(inteiro) * 100 + int((frac + "00")[:2])

    status_map = {
        "novo": "aberto",
        "preparando": "em_preparo",
        "finalizado": "entregue",
        "aberto": "aberto",
        "em_preparo": "em_preparo",
        "entregue": "entregue",
        "cancelado": "cancelado",
    }
    prio = {"aberto": 1, "em_preparo": 2, "entregue": 3, "cancelado": 4}
    raw_statuses = ["novo", "NOVO", "aberto", "preparando", "Preparando", "em_preparo", "finalizado", "FINALIZADO", "entregue", "cancelado"]
    clientes_pool = [(f"Cliente {i:02d}", None if i % 4 == 0 else f"119{i:04d}{1000 + i:04d}") for i in range(1, 36)]
    pratos_pool = [(f"Prato {i:02d}", f"Cat {(i % 5) + 1}") for i in range(1, 21)]

    def _fmt_tel(tel):
        if tel is None:
            return rng.choice([None, "", "   ", " + ( ) - . "])
        return rng.choice([
            tel,
            f" ({tel[:2]}) {tel[2:7]}-{tel[7:]} ",
            f"+55 ({tel[:2]}) {tel[2:7]}-{tel[7:]}",
            f"{tel[:2]}.{tel[2:7]}-{tel[7:]}",
            f" +55 {tel[:2]} {tel[2:]} ",
        ])

    def _fmt_preco(centavos):
        reais, cents = divmod(centavos, 100)
        estilo = rng.randrange(5)
        if estilo == 0:
            return f"R$ {reais:,}".replace(",", ".") + f",{cents:02d}"
        if estilo == 1:
            return f"  r$ {reais:,}".replace(",", ".") + f",{cents:02d}  "
        if estilo == 2 and cents % 10 == 0:
            return f"R$ {reais},{cents // 10}"
        if estilo == 3 and cents == 0:
            return f"{reais}"
        return f"{reais}.{cents:02d}"

    linhas_v1 = []
    row_id = 100
    for ped_idx in range(1, 101):
        cod = f"PED-{ped_idx:04d}"
        cli_nome, cli_tel = rng.choice(clientes_pool)
        n_itens = rng.randint(1, 6)
        dia, mes = rng.randint(1, 28), rng.randint(1, 6)
        for _ in range(n_itens):
            c_n, c_t = rng.choice(clientes_pool) if rng.random() < 0.15 else (cli_nome, cli_tel)
            prato, cat_base = rng.choice(pratos_pool)
            cat = cat_base if rng.random() < 0.7 else f"{cat_base} Especial"
            cent = rng.choice([0, 1, 505, 750, 1999, 4550, 125050, 1000050, rng.randint(500, 300000)])
            qtd = rng.randint(1, 5)
            st = rng.choice(raw_statuses)
            criado = f"2026-{mes:02d}-{dia:02d} {rng.randint(10, 22):02d}:{rng.randint(0, 59):02d}:{rng.randint(0, 59):02d}"
            cod_raw = cod.lower() if rng.random() < 0.3 else cod
            linhas_v1.append((
                row_id,
                f" {cod_raw} " if rng.random() < 0.3 else cod_raw,
                f" {c_n} " if rng.random() < 0.3 else c_n,
                _fmt_tel(c_t),
                f" {prato} " if rng.random() < 0.3 else prato,
                f" {cat} " if rng.random() < 0.3 else cat,
                _fmt_preco(cent),
                qtd,
                f" {st} " if rng.random() < 0.3 else st,
                f" {criado} " if rng.random() < 0.2 else criado,
            ))
            row_id += rng.randint(1, 5)

    con = _nova_conexao()
    con.executescript((RAIZ / "esquema_v1.sql").read_text(encoding="utf-8"))
    con.executemany("INSERT INTO pedidos_v1 VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", linhas_v1)
    con.commit()
    for arq in ARQUIVOS_PIPELINE:
        _executar_etapa(con, arq)

    exp_clientes = set()
    exp_cardapio_best = {}
    exp_pedidos_rows = defaultdict(list)
    for r in linhas_v1:
        rid, cod = r[0], r[1].strip().upper()
        cnome, ctel = r[2].strip(), _norm_tel(r[3])
        prato, cat = r[4].strip(), r[5].strip()
        preco, qtd = _parse_preco(r[6]), r[7]
        st, criado = status_map[r[8].strip().lower()], r[9].strip()
        exp_clientes.add((cnome, ctel))
        if prato not in exp_cardapio_best or (criado, rid) > exp_cardapio_best[prato][0]:
            exp_cardapio_best[prato] = ((criado, rid), cat, preco)
        exp_pedidos_rows[cod].append((rid, cnome, ctel, st, criado, qtd, preco))

    assert {(r["nome"], r["telefone"]) for r in con.execute("SELECT nome, telefone FROM clientes")} == exp_clientes
    assert {
        r["nome"]: (r["categoria"], r["preco_atual_centavos"])
        for r in con.execute("SELECT nome, categoria, preco_atual_centavos FROM itens_cardapio")
    } == {k: (v[1], v[2]) for k, v in exp_cardapio_best.items()}

    exp_vw = {}
    cli_stats = {c: [0, 0, 0, 0] for c in exp_clientes}  # qtd_ped, qtd_canc, qtd_val, tot_val
    for cod, rs in exp_pedidos_rows.items():
        vencedor = max(rs, key=lambda x: (1 if x[2] is not None else 0, x[4], x[0]))
        cnome, ctel = vencedor[1], vencedor[2]
        best_st = max((x[3] for x in rs), key=lambda s: prio[s])
        min_cr = min(x[4] for x in rs)
        qtd_itens, qtd_linhas = sum(x[5] for x in rs), len(rs)
        tot = sum(x[5] * x[6] for x in rs)
        q, rem = divmod(tot, qtd_itens)
        pmed = q + (1 if rem * 2 >= qtd_itens else 0)
        exp_vw[cod] = (cnome, ctel, best_st, min_cr, qtd_itens, qtd_linhas, tot, pmed)

        st_cli = cli_stats[(cnome, ctel)]
        st_cli[0] += 1
        if best_st == "cancelado":
            st_cli[1] += 1
        else:
            st_cli[2] += 1
            st_cli[3] += tot

    got_vw = {
        r["codigo_pedido"]: (
            r["cliente_nome"], r["cliente_telefone"], r["status"], r["criado_em"],
            r["qtd_itens"], r["qtd_linhas"], r["total_centavos"], r["preco_medio_item_centavos"],
        )
        for r in con.execute("SELECT * FROM vw_resumo_pedidos")
    }
    assert got_vw == exp_vw

    exp_rel_cli = {}
    for (cnome, ctel), (qp, qc, qv, tv) in cli_stats.items():
        if qv == 0:
            tm = 0
        else:
            q, rem = divmod(tv, qv)
            tm = q + (1 if rem * 2 >= qv else 0)
        exp_rel_cli[(cnome, ctel)] = (qp, qc, tv, tm)

    got_rel_cli = {
        (r["cliente_nome"], r["cliente_telefone"]): (
            r["qtd_pedidos"], r["qtd_pedidos_cancelados"], r["total_gasto_centavos"], r["ticket_medio_centavos"]
        )
        for r in con.execute("SELECT * FROM vw_relatorio_clientes")
    }
    assert got_rel_cli == exp_rel_cli

    # Sequência DML pós-migração preserva invariante entre pedidos, itens e views
    p_ids = [r["id"] for r in con.execute("SELECT id FROM pedidos WHERE status IN ('aberto', 'em_preparo') ORDER BY id LIMIT 2")]
    assert len(p_ids) == 2
    ic_id = con.execute("SELECT id FROM itens_cardapio LIMIT 1").fetchone()["id"]
    con.execute("INSERT INTO itens_pedido VALUES (999999, ?, ?, 3, 1234)", (p_ids[0], ic_id))
    con.execute("UPDATE itens_pedido SET pedido_id = ?, quantidade = 4 WHERE id = 999999", (p_ids[1],))
    con.execute("DELETE FROM itens_pedido WHERE id = 999999")
    divergentes = con.execute("""
        SELECT p.id FROM pedidos p
        LEFT JOIN itens_pedido ip ON ip.pedido_id = p.id
        GROUP BY p.id, p.total_centavos
        HAVING p.total_centavos <> COALESCE(SUM(ip.quantidade * ip.preco_unitario_centavos), 0)
    """).fetchall()
    assert divergentes == []


def test_integracao_desempenho_subprocesso_15k_linhas(tmp_path):
    for arq in ARQUIVOS_PIPELINE:
        assert (RAIZ / arq).is_file(), f"Arquivo esperado não encontrado: {arq}"

    db_path = tmp_path / "migracao_15k.db"
    con = sqlite3.connect(db_path)
    con.executescript((RAIZ / "esquema_v1.sql").read_text(encoding="utf-8"))

    rng = random.Random(20260901)
    clientes = [(f"Cliente {i:04d}", f"+55 (11) 9{i:04d}-{1000 + (i % 8999):04d}") for i in range(1, 501)]
    pratos = [(f"Prato {i:03d}", f"Cat {i % 10}") for i in range(1, 101)]
    statuses = ["novo", "preparando", "finalizado", "aberto", "em_preparo", "entregue", "cancelado"]

    linhas = []
    for rid in range(1, 15001):
        ped_num = (rid - 1) // 4 + 1
        c_nome, c_tel = clientes[ped_num % len(clientes)]
        p_nome, p_cat = pratos[rng.randrange(len(pratos))]
        preco = f"R$ {rng.randint(10, 500)},{rng.randint(0, 99):02d}"
        dt = f"2024-02-{rng.randint(1, 29):02d} {rng.randint(0, 23):02d}:{rng.randint(0, 59):02d}:{rng.randint(0, 59):02d}"
        linhas.append((rid, f"PED-{ped_num:05d}", c_nome, c_tel, p_nome, p_cat, preco, rng.randint(1, 4), rng.choice(statuses), dt))
    con.executemany("INSERT INTO pedidos_v1 VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", linhas)
    con.commit()
    con.close()

    caminhos = [str(RAIZ / arq) for arq in ARQUIVOS_PIPELINE]
    script = (
        "import sqlite3, time\n"
        "from pathlib import Path\n"
        f"caminhos = {caminhos!r}\n"
        f"con = sqlite3.connect({str(db_path)!r})\n"
        "con.execute('PRAGMA foreign_keys = ON')\n"
        "t0 = time.perf_counter()\n"
        "for p in caminhos:\n"
        "    con.executescript(Path(p).read_text(encoding='utf-8'))\n"
        "    con.execute('PRAGMA foreign_keys = ON')\n"
        "n_ped = con.execute('SELECT COUNT(*) FROM pedidos').fetchone()[0]\n"
        "n_it = con.execute('SELECT COUNT(*) FROM itens_pedido').fetchone()[0]\n"
        "n_vw1 = con.execute('SELECT COUNT(*) FROM vw_resumo_pedidos').fetchone()[0]\n"
        "n_vw2 = con.execute('SELECT COUNT(*) FROM vw_relatorio_clientes').fetchone()[0]\n"
        "dt = time.perf_counter() - t0\n"
        "print(f'{dt:.4f} {n_ped} {n_it} {n_vw1} {n_vw2}')\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", script],
        capture_output=True,
        text=True,
        timeout=25,
        check=True,
    )
    dt_s, n_ped, n_it, n_vw1, n_vw2 = proc.stdout.strip().split()
    duracao = float(dt_s)
    assert int(n_ped) == 3750
    assert int(n_it) == 15000
    assert int(n_vw1) == 3750
    assert int(n_vw2) == 500
    # Folga > 15x sobre a referência (~0.15s); captura migrações O(N^2) sem índice
    assert duracao < 10.0, f"Migração de 15k linhas demorou {duracao:.3f}s (limite 10.0s)"
