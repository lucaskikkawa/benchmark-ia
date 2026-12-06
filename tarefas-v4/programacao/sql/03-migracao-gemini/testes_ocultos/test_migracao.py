from pathlib import Path
import sqlite3
import pytest

RAIZ = Path(__file__).resolve().parent.parent

SEED_V1 = """
INSERT INTO pedidos_v1 VALUES
  (10, ' PED-001 ', '  Ana Paula ', '1198888-1111', 'Moqueca Baiana', 'Peixes', 'R$ 89,90', 1, 'finalizado', '2026-01-05 12:00:00'),
  (11, 'PED-001', 'Ana Paula', ' 1198888-1111 ', 'Caipirinha de Limão', 'Bebidas', '24.50', 2, 'finalizado', '2026-01-05 12:00:00'),
  (12, 'PED-002', 'Carlos Eduardo', NULL, 'Moqueca Baiana', 'Frutos do Mar', ' 95,00 ', 2, 'preparando', '2026-01-10 20:00:00'),
  (13, 'PED-003', 'Carlos Eduardo', '   ', 'Pudim', 'Sobremesas', '18', 3, 'novo', '2026-01-11 13:15:00'),
  (14, 'PED-004', 'Ana Paula', NULL, 'Água com Gás', 'Bebidas', 'R$ 7,5', 1, 'cancelado', '2026-01-12 19:00:00'),
  (15, 'PED-005', 'Fernanda', '2197777-2222', 'Pudim', 'Sobremesas', 'R$ 0,00', 1, 'entregue', '2026-01-13 14:00:00');
"""


def _migrar(seed_sql: str = SEED_V1) -> sqlite3.Connection:
    mig = RAIZ / "migracao.sql"
    assert mig.is_file(), "migracao.sql não encontrado"
    con = sqlite3.connect(":memory:")
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.executescript((RAIZ / "esquema_v1.sql").read_text(encoding="utf-8"))
    if seed_sql:
        con.executescript(seed_sql)
    con.executescript(mig.read_text(encoding="utf-8"))
    con.execute("PRAGMA foreign_keys = ON")
    return con


def test_tabelas_v2_criadas_e_pedidos_v1_removida():
    con = _migrar()
    objs = {
        (r["type"], r["name"])
        for r in con.execute("SELECT type, name FROM sqlite_master").fetchall()
    }
    for tbl in ("clientes", "itens_cardapio", "pedidos", "itens_pedido"):
        assert ("table", tbl) in objs
    assert ("table", "pedidos_v1") not in objs
    assert ("view", "vw_resumo_pedidos") in objs


def test_deduplicacao_clientes_trim_e_telefone_nulo_vs_vazio():
    con = _migrar()
    rows = [dict(r) for r in con.execute("SELECT nome, telefone FROM clientes ORDER BY nome, telefone").fetchall()]
    # Ana Paula tem duas entradas distintas: com telefone '1198888-1111' e sem telefone (NULL)
    # Carlos Eduardo aparece com NULL e '   ' -> deve deduplicar em UM único cliente com telefone NULL!
    assert rows == [
        {"nome": "Ana Paula", "telefone": None},
        {"nome": "Ana Paula", "telefone": "1198888-1111"},
        {"nome": "Carlos Eduardo", "telefone": None},
        {"nome": "Fernanda", "telefone": "2197777-2222"},
    ]


def test_unicidade_clientes_com_telefone_nulo_bloqueada_por_constraint():
    con = _migrar()
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("INSERT INTO clientes (nome, telefone) VALUES ('Carlos Eduardo', NULL)")


def test_itens_cardapio_preco_mais_recente_e_categoria_atualizada():
    con = _migrar()
    cardapio = {
        r["nome"]: (r["categoria"], r["preco_atual_centavos"])
        for r in con.execute("SELECT nome, categoria, preco_atual_centavos FROM itens_cardapio").fetchall()
    }
    # Moqueca Baiana: id 10 era 8990 ('Peixes'), id 12 é 9500 ('Frutos do Mar') -> mais recente vence!
    assert cardapio["Moqueca Baiana"] == ("Frutos do Mar", 9500)
    # Pudim: id 13 era 1800, id 15 é 0 -> mais recente vence!
    assert cardapio["Pudim"] == ("Sobremesas", 0)
    assert cardapio["Caipirinha de Limão"] == ("Bebidas", 2450)
    assert cardapio["Água com Gás"] == ("Bebidas", 750)


def test_itens_pedido_preservam_ids_originais_e_precos_historicos():
    con = _migrar()
    rows = {
        r["id"]: (r["quantidade"], r["preco_unitario_centavos"])
        for r in con.execute("SELECT id, quantidade, preco_unitario_centavos FROM itens_pedido").fetchall()
    }
    assert rows == {
        10: (1, 8990),
        11: (2, 2450),
        12: (2, 9500),
        13: (3, 1800),
        14: (1, 750),
        15: (1, 0),
    }


def test_pedidos_mapeamento_status_e_totais_exatos():
    con = _migrar()
    pedidos = {
        r["codigo"]: (r["status"], r["total_centavos"])
        for r in con.execute("SELECT codigo, status, total_centavos FROM pedidos").fetchall()
    }
    # PED-001: 8990*1 + 2450*2 = 13890
    assert pedidos == {
        "PED-001": ("entregue", 13890),
        "PED-002": ("em_preparo", 19000),
        "PED-003": ("aberto", 5400),
        "PED-004": ("cancelado", 750),
        "PED-005": ("entregue", 0),
    }


def test_view_resumo_pedidos_colunas_e_valores():
    con = _migrar()
    cur = con.execute("SELECT * FROM vw_resumo_pedidos ORDER BY codigo_pedido")
    cols = [d[0] for d in cur.description]
    assert cols == ["codigo_pedido", "cliente_nome", "status", "criado_em", "qtd_itens", "total_centavos"]
    rows = [dict(r) for r in cur.fetchall()]
    assert rows[0] == {
        "codigo_pedido": "PED-001",
        "cliente_nome": "Ana Paula",
        "status": "entregue",
        "criado_em": "2026-01-05 12:00:00",
        "qtd_itens": 3,
        "total_centavos": 13890,
    }
    assert len(rows) == 5


def test_integridade_foreign_keys_e_on_delete_cascade():
    con = _migrar()
    assert con.execute("PRAGMA foreign_key_check").fetchall() == []
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("INSERT INTO pedidos (codigo, cliente_id, status, criado_em, total_centavos) VALUES ('X', 99999, 'aberto', '2026-01-01', 0)")
    # ON DELETE CASCADE em itens_pedido ao remover pedido
    con.execute("DELETE FROM pedidos WHERE codigo = 'PED-001'")
    restantes = [r["id"] for r in con.execute("SELECT id FROM itens_pedido ORDER BY id").fetchall()]
    assert 10 not in restantes and 11 not in restantes
    assert restantes == [12, 13, 14, 15]


def test_check_constraints_rejeitam_valores_invalidos():
    con = _migrar()
    cli_id = con.execute("SELECT id FROM clientes LIMIT 1").fetchone()["id"]
    ped_id = con.execute("SELECT id FROM pedidos LIMIT 1").fetchone()["id"]
    item_id = con.execute("SELECT id FROM itens_cardapio LIMIT 1").fetchone()["id"]

    with pytest.raises(sqlite3.IntegrityError):
        con.execute("INSERT INTO pedidos (codigo, cliente_id, status, criado_em, total_centavos) VALUES ('INV1', ?, 'novo', '2026-01-01', 100)", (cli_id,))
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("INSERT INTO pedidos (codigo, cliente_id, status, criado_em, total_centavos) VALUES ('INV2', ?, 'aberto', '2026-01-01', -1)", (cli_id,))
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("INSERT INTO itens_cardapio (nome, categoria, preco_atual_centavos) VALUES ('Bad', 'Cat', -10)")
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("INSERT INTO itens_pedido (id, pedido_id, item_cardapio_id, quantidade, preco_unitario_centavos) VALUES (999, ?, ?, 0, 100)", (ped_id, item_id))


def test_migracao_tabela_v1_vazia():
    con = _migrar(seed_sql="")
    assert con.execute("SELECT COUNT(*) FROM clientes").fetchone()[0] == 0
    assert con.execute("SELECT COUNT(*) FROM pedidos").fetchone()[0] == 0
    assert con.execute("SELECT COUNT(*) FROM vw_resumo_pedidos").fetchone()[0] == 0


def test_precisao_centavos_valores_complicados():
    seed = """
    INSERT INTO pedidos_v1 VALUES
      (1, 'P1', 'A', '1', 'Prato 1', 'Cat', '19.99', 3, 'aberto', '2026-01-01 10:00:00'),
      (2, 'P1', 'A', '1', 'Prato 2', 'Cat', ' R$ 0,01 ', 1, 'aberto', '2026-01-01 10:00:00'),
      (3, 'P2', 'B', NULL, 'Prato 3', 'Cat', '100,10', 2, 'em_preparo', '2026-01-01 11:00:00');
    """
    con = _migrar(seed_sql=seed)
    totais = {r["codigo"]: r["total_centavos"] for r in con.execute("SELECT codigo, total_centavos FROM pedidos").fetchall()}
    assert totais == {"P1": 5998, "P2": 20020}


def test_rollback_da_transacao_preserva_esquema_e_dados_legados():
    with sqlite3.connect(":memory:") as con:
        con.execute("PRAGMA foreign_keys = ON")
        con.executescript((RAIZ / "esquema_v1.sql").read_text(encoding="utf-8"))
        con.executescript(SEED_V1)
        originais = con.execute("SELECT * FROM pedidos_v1 ORDER BY id").fetchall()

        def bloquear_view(acao, nome, *_):
            if acao == sqlite3.SQLITE_CREATE_VIEW and nome == "vw_resumo_pedidos":
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK

        con.set_authorizer(bloquear_view)
        with pytest.raises(sqlite3.DatabaseError):
            con.executescript((RAIZ / "migracao.sql").read_text(encoding="utf-8"))
        con.set_authorizer(None)
        con.rollback()

        assert con.execute("SELECT * FROM pedidos_v1 ORDER BY id").fetchall() == originais
        tabelas = {nome for (nome,) in con.execute("SELECT name FROM sqlite_schema WHERE type = 'table'")}
        assert tabelas.isdisjoint({"clientes", "itens_cardapio", "pedidos", "itens_pedido"})


def test_precos_em_centavos_acima_da_precisao_de_real():
    seed = """
    INSERT INTO pedidos_v1 VALUES
      (91, 'P1', 'A', NULL, 'Prato', 'Cat', 'R$ 90071992547409,93', 2, 'aberto', '2026-01-01'),
      (92, 'P1', 'A', NULL, 'Extra', 'Cat', '0.01', 1, 'aberto', '2026-01-01');
    """
    con = _migrar(seed_sql=seed)
    assert con.execute("SELECT preco_unitario_centavos FROM itens_pedido WHERE id = 91").fetchone()[0] == 9007199254740993
    assert con.execute("SELECT total_centavos FROM pedidos WHERE codigo = 'P1'").fetchone()[0] == 18014398509481987
