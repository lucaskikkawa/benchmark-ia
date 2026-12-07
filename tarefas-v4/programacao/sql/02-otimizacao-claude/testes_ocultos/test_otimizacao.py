import random
import re
import sqlite3
from datetime import date, timedelta
from pathlib import Path

import pytest

AQUI = Path(__file__).resolve().parent
TRABALHO = AQUI.parent


def ler(caminho):
    return caminho.read_text(encoding="utf-8").strip().rstrip(";")


def gerar_dados(con, seed, n=60_000):
    rng = random.Random(seed)
    con.executemany("INSERT INTO unidades VALUES (?, ?)", [(i, f"Unidade {i}") for i in range(1, 5)])
    nomes = ["Ana", "Bruno", "Carla", "Davi", "Elisa", "Fábio", "Gabi", "Heitor"]
    con.executemany("INSERT INTO leitores VALUES (?, ?)",
                    [(i, f"{rng.choice(nomes)} {i % 37}") for i in range(1, 1501)])
    con.executemany("INSERT INTO livros VALUES (?, ?)", [(i, f"Livro {i}") for i in range(1, 2001)])
    inicio = date(2024, 11, 1)
    linhas = []
    for i in range(1, n + 1):
        d = inicio + timedelta(days=rng.randint(0, 600))
        prevista = d + timedelta(days=14)
        r = rng.random()
        devolvido = None if r < 0.1 else (d + timedelta(days=rng.randint(0, 30))).isoformat()
        linhas.append((i, rng.randint(1, 4), rng.randint(1, 1500), rng.randint(1, 2000),
                       d.isoformat(), prevista.isoformat(), devolvido))
    con.executemany("INSERT INTO emprestimos VALUES (?, ?, ?, ?, ?, ?, ?)", linhas)


@pytest.fixture(scope="module")
def banco_indices():
    con = sqlite3.connect(":memory:")
    con.executescript((AQUI / "esquema.sql").read_text(encoding="utf-8"))
    gerar_dados(con, 2026)
    con.executescript((TRABALHO / "indices.sql").read_text(encoding="utf-8"))
    con.execute("ANALYZE")
    return con


@pytest.fixture(scope="module")
def banco():
    con = sqlite3.connect(":memory:")
    con.executescript((AQUI / "esquema.sql").read_text(encoding="utf-8"))
    gerar_dados(con, 2026)
    con.executescript((TRABALHO / "indices.sql").read_text(encoding="utf-8"))
    con.executescript((TRABALHO / "views.sql").read_text(encoding="utf-8"))
    con.execute("ANALYZE")
    return con


@pytest.fixture(scope="module")
def banco_original():
    """Mesmos dados, sem índices, com as views e consultas originais (para comparar)."""
    con = sqlite3.connect(":memory:")
    con.executescript((AQUI / "esquema.sql").read_text(encoding="utf-8"))
    gerar_dados(con, 2026)
    con.executescript((AQUI / "original_views.sql").read_text(encoding="utf-8"))
    return con


def plano(con, sql, params):
    return [r[3] for r in con.execute("EXPLAIN QUERY PLAN " + sql, params)]


def instrucoes(con, sql, params):
    contador = [0]

    def passo():
        contador[0] += 1
        return 0

    con.set_progress_handler(passo, 100)
    try:
        con.execute(sql, params).fetchall()
    finally:
        con.set_progress_handler(None, 0)
    return contador[0]


PARAMS_REL = [{"unidade": u, "mes": m} for u in (1, 3, 4) for m in ("2024-11", "2025-02", "2025-12", "2026-06", "2023-01")]
PARAMS_ULT = [{"leitor": l} for l in (1, 7, 500, 1499, 1500, 9999)]


def test_indices_so_cria_indices_no_maximo_tres():
    con = sqlite3.connect(":memory:")
    con.executescript((AQUI / "esquema.sql").read_text(encoding="utf-8"))
    antes = set(con.execute("SELECT type, name, sql FROM sqlite_master"))
    con.executescript((TRABALHO / "indices.sql").read_text(encoding="utf-8"))
    depois = set(con.execute("SELECT type, name, sql FROM sqlite_master"))
    assert antes <= depois
    novos = depois - antes
    assert novos and all(tipo == "index" for tipo, _, _ in novos)
    assert 1 <= len(novos) <= 3, novos


def test_relatorio_plano(banco_indices):
    sql = ler(TRABALHO / "relatorio_mensal.sql")
    for p in (PARAMS_REL[0], PARAMS_REL[1]):
        detalhes = plano(banco_indices, sql, p)
        assert any(d.startswith("SEARCH") and "unidade_id=?" in d
                   and ("data_emprestimo>?" in d or "data_emprestimo<?" in d) for d in detalhes), detalhes
        assert not _scans_proibidos(sql, detalhes), detalhes
        acesso = [d for d in detalhes if "unidade_id=?" in d]
        assert acesso and all("COVERING INDEX" in d for d in acesso), detalhes


def test_relatorio_mesmo_resultado(banco_indices):
    original = ler(AQUI / "original_relatorio_mensal.sql")
    novo = ler(TRABALHO / "relatorio_mensal.sql")
    for p in PARAMS_REL:
        cur = banco_indices.execute(novo, p)
        assert [d[0] for d in cur.description] == ["leitor", "emprestimos", "devolvidos_com_atraso"]
        assert cur.fetchall() == banco_indices.execute(original, p).fetchall(), p


def test_relatorio_bordas_do_mes():
    con = sqlite3.connect(":memory:")
    con.executescript((AQUI / "esquema.sql").read_text(encoding="utf-8"))
    con.execute("INSERT INTO unidades VALUES (1, 'U')")
    con.executemany("INSERT INTO leitores VALUES (?, ?)", [(1, "Zé"), (2, "Ana"), (3, "Ana")])
    con.execute("INSERT INTO livros VALUES (1, 'L')")
    datas = ["2024-02-28", "2024-02-29", "2024-03-01", "2025-11-30", "2025-12-01", "2025-12-15", "2025-12-31", "2026-01-01", "2026-02-28", "2026-03-01"]
    for i, d in enumerate(datas, 1):
        for leitor in (1, 2, 3)[: 1 + i % 3]:
            con.execute("INSERT INTO emprestimos (unidade_id, leitor_id, livro_id, data_emprestimo, data_prevista, devolvido_em)"
                        " VALUES (1, ?, 1, ?, ?, ?)", (leitor, d, d, None if i % 2 else "2099-01-01"))
    original = ler(AQUI / "original_relatorio_mensal.sql")
    novo = ler(TRABALHO / "relatorio_mensal.sql")
    for mes in ("2024-02", "2024-03", "2025-11", "2025-12", "2026-01", "2026-02", "2026-03"):
        p = {"unidade": 1, "mes": mes}
        assert con.execute(novo, p).fetchall() == con.execute(original, p).fetchall(), mes


def test_ultimos_mesmo_resultado(banco_indices):
    original = ler(AQUI / "original_ultimos_do_leitor.sql")
    novo = ler(TRABALHO / "ultimos_do_leitor.sql")
    for p in PARAMS_ULT:
        cur = banco_indices.execute(novo, p)
        assert [d[0] for d in cur.description] == ["titulo", "data_emprestimo"]
        assert cur.fetchall() == banco_indices.execute(original, p).fetchall(), p


def test_ultimos_empate_de_data():
    con = sqlite3.connect(":memory:")
    con.executescript((AQUI / "esquema.sql").read_text(encoding="utf-8"))
    con.execute("INSERT INTO unidades VALUES (1, 'U')")
    con.execute("INSERT INTO leitores VALUES (1, 'Ana')")
    con.executemany("INSERT INTO livros VALUES (?, ?)", [(i, f"L{i}") for i in range(1, 9)])
    for i, d in zip(range(1, 9), ["2026-01-02", "2026-01-05", "2026-01-05", "2026-01-01", "2026-01-05", "2026-01-03", "2026-01-04", "2026-01-05"]):
        con.execute("INSERT INTO emprestimos VALUES (?, 1, 1, ?, ?, ?, NULL)", (i * 10, i, d, d))
    novo = ler(TRABALHO / "ultimos_do_leitor.sql")
    assert con.execute(novo, {"leitor": 1}).fetchall() == [
        ("L8", "2026-01-05"), ("L5", "2026-01-05"), ("L3", "2026-01-05"), ("L2", "2026-01-05"), ("L7", "2026-01-04")]


def test_ultimos_plano_sem_scan_nem_temp_btree(banco_indices):
    sql = ler(TRABALHO / "ultimos_do_leitor.sql")
    detalhes = plano(banco_indices, sql, PARAMS_ULT[0])
    assert any(d.startswith("SEARCH") and "leitor_id=?" in d for d in detalhes), detalhes
    assert not _scans_proibidos(sql, detalhes) and not [d for d in detalhes if "TEMP B-TREE" in d], detalhes


PARAMS_ATR = [{"unidade": u, "hoje": h, "min_dias": d} for u in (1, 2, 4)
              for h in ("2024-10-01", "2024-11-15", "2025-06-30", "2025-12-31", "2026-01-01", "2026-08-01")
              for d in (0, 1, 30)]


def test_atrasados_mesmo_resultado(banco_indices):
    original = ler(AQUI / "original_atrasados_abertos.sql")
    novo = ler(TRABALHO / "atrasados_abertos.sql")
    for p in PARAMS_ATR:
        cur = banco_indices.execute(novo, p)
        assert [d[0] for d in cur.description] == ["id", "leitor", "dias_atraso"]
        assert cur.fetchall() == banco_indices.execute(original, p).fetchall(), p


def test_atrasados_bordas():
    con = sqlite3.connect(":memory:")
    con.executescript((AQUI / "esquema.sql").read_text(encoding="utf-8"))
    con.executemany("INSERT INTO unidades VALUES (?, ?)", [(1, "U1"), (2, "U2")])
    con.executemany("INSERT INTO leitores VALUES (?, ?)", [(1, "Zé"), (2, "Ana")])
    con.execute("INSERT INTO livros VALUES (1, 'L')")
    linhas = [  # id, unidade, leitor, emprestimo, prevista, devolvido
        (9, 1, 1, "2025-12-01", "2025-12-31", None),
        (3, 1, 2, "2025-12-01", "2025-12-31", None),
        (5, 1, 1, "2025-12-01", "2026-01-01", None),
        (7, 1, 2, "2025-11-01", "2025-11-15", "2025-12-20"),
        (8, 2, 2, "2025-11-01", "2025-11-15", None),
        (4, 1, 1, "2024-02-01", "2024-02-29", None),
    ]
    con.executemany("INSERT INTO emprestimos VALUES (?, ?, ?, 1, ?, ?, ?)", linhas)
    original = ler(AQUI / "original_atrasados_abertos.sql")
    novo = ler(TRABALHO / "atrasados_abertos.sql")
    for hoje in ("2024-02-29", "2024-03-01", "2025-12-31", "2026-01-01", "2026-01-02", "2027-01-01"):
        p = {"unidade": 1, "hoje": hoje, "min_dias": 0}
        assert con.execute(novo, p).fetchall() == con.execute(original, p).fetchall(), hoje
    assert con.execute(novo, {"unidade": 1, "hoje": "2026-01-01", "min_dias": 0}).fetchall() == [
        (4, "Zé", 672), (3, "Ana", 1), (9, "Zé", 1)]


def test_atrasados_plano(banco_indices):
    sql = ler(TRABALHO / "atrasados_abertos.sql")
    for p in (PARAMS_ATR[2], {"unidade": 2, "hoje": "2025-06-30", "min_dias": 10}):
        detalhes = plano(banco_indices, sql, p)
        assert any(d.startswith("SEARCH") and "unidade_id=?" in d and "data_prevista<?" in d for d in detalhes), detalhes
        assert not _scans_proibidos(sql, detalhes) and not [d for d in detalhes if "TEMP B-TREE" in d], detalhes


def banco_pequeno():
    con = sqlite3.connect(":memory:")
    con.executescript((AQUI / "esquema.sql").read_text(encoding="utf-8"))
    return con


def test_atrasados_min_dias_limite_exclusivo_e_virada_de_mes():
    con = banco_pequeno()
    con.execute("INSERT INTO unidades VALUES (1, 'U')")
    con.execute("INSERT INTO leitores VALUES (1, 'Zé')")
    con.execute("INSERT INTO livros VALUES (1, 'L')")
    previstas = ["2024-02-28", "2024-02-29", "2024-03-01", "2024-03-02", "2024-03-03", "2023-12-31", "2024-01-31"]
    con.executemany("INSERT INTO emprestimos VALUES (?, 1, 1, 1, '2023-12-01', ?, NULL)",
                    [(i, d) for i, d in enumerate(previstas, 1)])
    original = ler(AQUI / "original_atrasados_abertos.sql")
    novo = ler(TRABALHO / "atrasados_abertos.sql")
    for hoje in ("2024-03-01", "2024-03-03", "2024-03-04", "2024-03-31", "2025-03-01"):
        for d in (0, 1, 2, 3, 29, 30, 31, 400):
            p = {"unidade": 1, "hoje": hoje, "min_dias": d}
            assert con.execute(novo, p).fetchall() == con.execute(original, p).fetchall(), p
    # em 2024-03-03 com min_dias=2: só atrasos de 3 dias ou mais (prevista <= 2024-02-29)
    assert [r[0] for r in con.execute(novo, {"unidade": 1, "hoje": "2024-03-03", "min_dias": 2})] == [6, 7, 1, 2]


PARAMS_POP = [{"unidade": u, "inicio": i, "fim": f} for u in (1, 4)
              for i, f in (("2025-01-01", "2025-03-31"), ("2024-11-01", "2024-11-01"), ("2025-06-15", "2025-07-14"),
                           ("2026-03-01", "2026-02-01"), ("2023-01-01", "2023-12-31"), ("2024-12-31", "2025-01-01"))]


def test_populares_mesmo_resultado(banco_indices):
    original = ler(AQUI / "original_livros_populares.sql")
    novo = ler(TRABALHO / "livros_populares.sql")
    for p in PARAMS_POP:
        cur = banco_indices.execute(novo, p)
        assert [d[0] for d in cur.description] == ["titulo", "emprestimos", "leitores"]
        assert cur.fetchall() == banco_indices.execute(original, p).fetchall(), p


def test_populares_bordas_inclusivas_e_desempates():
    con = banco_pequeno()
    con.executemany("INSERT INTO unidades VALUES (?, ?)", [(1, "U1"), (2, "U2")])
    con.executemany("INSERT INTO leitores VALUES (?, ?)", [(i, f"R{i}") for i in range(1, 5)])
    con.executemany("INSERT INTO livros VALUES (?, ?)", [(1, "Beta"), (2, "Alfa"), (3, "Alfa"), (4, "Gama"),
                                                         (5, "Delta"), (6, "Épsilon"), (7, "Zeta")])
    linhas = [  # unidade, leitor, livro, data
        (1, 1, 1, "2025-01-31"), (1, 1, 1, "2025-02-01"), (1, 2, 2, "2025-01-31"), (1, 3, 2, "2025-02-28"),
        (1, 1, 3, "2025-02-10"), (1, 2, 3, "2025-02-11"), (1, 4, 4, "2025-03-01"), (1, 4, 4, "2025-01-30"),
        (2, 1, 5, "2025-02-05"), (1, 3, 6, "2025-02-05"), (1, 3, 7, "2025-02-06"), (1, 1, 5, "2025-02-07"),
    ]
    con.executemany("INSERT INTO emprestimos (unidade_id, leitor_id, livro_id, data_emprestimo, data_prevista)"
                    " VALUES (?, ?, ?, ?, ?)", [(*l, l[3]) for l in linhas])
    original = ler(AQUI / "original_livros_populares.sql")
    novo = ler(TRABALHO / "livros_populares.sql")
    for ini, fim in (("2025-01-31", "2025-02-28"), ("2025-02-01", "2025-03-01"), ("2025-01-30", "2025-01-31"),
                     ("2025-02-28", "2025-01-31"), ("2025-01-01", "2025-12-31")):
        p = {"unidade": 1, "inicio": ini, "fim": fim}
        assert con.execute(novo, p).fetchall() == con.execute(original, p).fetchall(), p
    assert con.execute(novo, {"unidade": 1, "inicio": "2025-01-31", "fim": "2025-02-28"}).fetchall() == [
        ("Alfa", 2, 2), ("Alfa", 2, 2), ("Beta", 2, 1), ("Delta", 1, 1), ("Zeta", 1, 1)]


def test_populares_plano_covering_sem_scan(banco_indices):
    sql = ler(TRABALHO / "livros_populares.sql")
    detalhes = plano(banco_indices, sql, PARAMS_POP[0])
    acesso = [d for d in detalhes if "unidade_id=?" in d]
    assert any(d.startswith("SEARCH") and ("data_emprestimo>?" in d or "data_emprestimo<?" in d) for d in acesso), detalhes
    assert acesso and all("COVERING INDEX" in d for d in acesso), detalhes
    assert not _scans_proibidos(sql, detalhes), detalhes


def test_instrucoes_das_consultas_caem(banco_indices, banco_original):
    # originais medidas no banco sem índices; as otimizadas, com indices.sql
    for arquivo, p in (("relatorio_mensal", {"unidade": 2, "mes": "2025-06"}),
                       ("atrasados_abertos", {"unidade": 3, "hoje": "2025-03-10", "min_dias": 2}),
                       ("livros_populares", {"unidade": 2, "inicio": "2025-04-01", "fim": "2025-04-30"})):
        original = instrucoes(banco_original, ler(AQUI / f"original_{arquivo}.sql"), p)
        novo = instrucoes(banco_indices, ler(TRABALHO / f"{arquivo}.sql"), p)
        assert novo * 4 < original, (arquivo, novo, original)


# ---- views e painel (etapa final que encadeia as views) ----

def test_views_so_cria_as_duas_views():
    con = sqlite3.connect(":memory:")
    con.executescript((AQUI / "esquema.sql").read_text(encoding="utf-8"))
    antes = set(con.execute("SELECT type, name FROM sqlite_master"))
    con.executescript((TRABALHO / "views.sql").read_text(encoding="utf-8"))
    novos = set(con.execute("SELECT type, name FROM sqlite_master")) - antes
    assert novos == {("view", "v_emprestimos"), ("view", "v_abertos")}


def test_views_mesmo_conteudo(banco, banco_original):
    for view in ("v_emprestimos", "v_abertos"):
        cur = banco.execute(f"SELECT * FROM {view} ORDER BY id")
        colunas = [d[0] for d in cur.description]
        assert colunas == ["id", "unidade_id", "leitor_id", "livro_id", "data_emprestimo", "data_prevista",
                           "devolvido_em", "mes", "atrasou"]
        assert cur.fetchall() == banco_original.execute(f"SELECT * FROM {view} ORDER BY id").fetchall(), view


def test_views_conteudo_fixo():
    con = banco_pequeno()
    con.executescript((TRABALHO / "views.sql").read_text(encoding="utf-8"))
    con.execute("INSERT INTO unidades VALUES (1, 'U')")
    con.execute("INSERT INTO leitores VALUES (1, 'Zé')")
    con.execute("INSERT INTO livros VALUES (1, 'L')")
    con.executemany("INSERT INTO emprestimos VALUES (?, 1, 1, 1, ?, ?, ?)", [
        (1, "2025-12-31", "2026-01-14", "2026-01-14"), (2, "2026-01-01", "2026-01-15", "2026-01-16"),
        (3, "2026-02-28", "2026-03-14", None)])
    assert con.execute("SELECT id, mes, atrasou FROM v_emprestimos ORDER BY id").fetchall() == [
        (1, "2025-12", 0), (2, "2026-01", 1), (3, "2026-02", 0)]
    assert con.execute("SELECT id FROM v_abertos").fetchall() == [(3,)]


PARAMS_PAINEL = [{"unidade": u, "mes": m, "hoje": h} for u in (1, 4)
                 for m, h in (("2024-11", "2024-11-20"), ("2025-06", "2025-07-01"), ("2025-12", "2026-01-01"),
                              ("2026-06", "2026-06-23"), ("2023-02", "2023-03-01"))]
COLUNAS_PAINEL = ["emprestimos_mes", "leitores_mes", "devolvidos_com_atraso", "atrasados_abertos", "livro_do_mes"]


def test_painel_mesmo_resultado(banco, banco_original):
    original = ler(AQUI / "original_painel.sql")
    novo = ler(TRABALHO / "painel.sql")
    for p in PARAMS_PAINEL:
        cur = banco.execute(novo, p)
        assert [d[0] for d in cur.description] == COLUNAS_PAINEL
        assert cur.fetchall() == banco_original.execute(original, p).fetchall(), p


def _scans_proibidos(sql, detalhes):
    # SCAN só é aceito para "CONSTANT ROW" e CTEs materializadas (nome do CTE ou apelido dele)
    ctes = set(re.findall(r"(\w+)\s*(?:\([^)]*\))?\s+AS\s+(?:NOT\s+)?(?:MATERIALIZED\s+)?\(", sql, re.I))
    for cte in list(ctes):
        ctes |= set(re.findall(rf"\b{cte}\s+(?:AS\s+)?(\w+)", sql, re.I))
    return [d for d in detalhes if d.startswith("SCAN ") and d.split()[1] not in ctes | {"CONSTANT"}]


def test_painel_plano(banco):
    sql = ler(TRABALHO / "painel.sql")
    for p in (PARAMS_PAINEL[1], PARAMS_PAINEL[7]):
        detalhes = plano(banco, sql, p)
        assert not _scans_proibidos(sql, detalhes), detalhes
        assert any(d.startswith("SEARCH") and "COVERING INDEX" in d and "unidade_id=?" in d
                   and ("data_emprestimo>?" in d or "data_emprestimo<?" in d) for d in detalhes), detalhes
        assert any(d.startswith("SEARCH") and "unidade_id=?" in d and "data_prevista<?" in d for d in detalhes), detalhes


def test_painel_executa_menos_instrucoes(banco, banco_original):
    p = {"unidade": 3, "mes": "2025-04", "hoje": "2025-05-02"}
    original = instrucoes(banco_original, ler(AQUI / "original_painel.sql"), p)
    novo = instrucoes(banco, ler(TRABALHO / "painel.sql"), p)
    assert novo * 4 < original, (novo, original)


def _banco_painel():
    con = banco_pequeno()
    con.executescript((TRABALHO / "views.sql").read_text(encoding="utf-8"))
    con.executemany("INSERT INTO unidades VALUES (?, ?)", [(1, "U1"), (2, "U2")])
    con.executemany("INSERT INTO leitores VALUES (?, ?)", [(i, f"R{i}") for i in range(1, 5)])
    con.executemany("INSERT INTO livros VALUES (?, ?)", [(1, "Beta"), (2, "Alfa"), (3, "Alfa"), (4, "Gama")])
    linhas = [  # id, unidade, leitor, livro, emprestimo, prevista, devolvido
        (1, 1, 1, 1, "2025-11-30", "2025-12-14", None),
        (2, 1, 1, 1, "2025-12-01", "2025-12-15", "2025-12-20"),
        (3, 1, 2, 3, "2025-12-31", "2026-01-14", None),
        (4, 1, 3, 2, "2025-12-15", "2025-12-29", "2025-12-29"),
        (5, 1, 2, 2, "2025-12-02", "2025-12-16", None),
        (6, 1, 4, 3, "2025-12-03", "2025-12-17", "2026-01-30"),
        (7, 2, 1, 4, "2025-12-03", "2025-12-17", None),
        (8, 1, 4, 1, "2026-01-01", "2026-01-15", None),
    ]
    con.executemany("INSERT INTO emprestimos VALUES (?, ?, ?, ?, ?, ?, ?)", linhas)
    return con


def test_painel_dados_fixos_e_desempate():
    con = _banco_painel()
    novo = ler(TRABALHO / "painel.sql")
    # dezembro na unidade 1: ids 2, 3, 4, 5, 6 -> livros Beta(1x), Alfa#3(2x), Alfa#2(2x): empate -> título, depois id 2
    assert con.execute(novo, {"unidade": 1, "mes": "2025-12", "hoje": "2025-12-16"}).fetchall() == [
        (5, 4, 2, 1, "Alfa")]
    original = ler(AQUI / "original_painel.sql")
    con_o = sqlite3.connect(":memory:")
    con_o.executescript((AQUI / "esquema.sql").read_text(encoding="utf-8"))
    con_o.executescript((AQUI / "original_views.sql").read_text(encoding="utf-8"))
    for tabela in ("unidades", "leitores", "livros", "emprestimos"):
        con_o.executemany(f"INSERT INTO {tabela} VALUES ({','.join('?' * len(con.execute(f'SELECT * FROM {tabela}').description))})",
                          con.execute(f"SELECT * FROM {tabela}").fetchall())
    for u in (1, 2, 3):
        for mes in ("2025-11", "2025-12", "2026-01", "2026-02"):
            for hoje in ("2025-12-14", "2025-12-15", "2026-01-14", "2026-01-15", "2026-03-01"):
                p = {"unidade": u, "mes": mes, "hoje": hoje}
                assert con.execute(novo, p).fetchall() == con_o.execute(original, p).fetchall(), p
    # painel.sql deve ler emprestimos apenas pelas views v_emprestimos e v_abertos
    con.executescript("""
        DROP VIEW v_emprestimos;
        DROP VIEW v_abertos;
        CREATE VIEW v_emprestimos AS
            SELECT id, unidade_id, leitor_id, livro_id, data_emprestimo, data_prevista, devolvido_em,
                   '' AS mes, 0 AS atrasou FROM emprestimos WHERE 0;
        CREATE VIEW v_abertos AS
            SELECT id, unidade_id, leitor_id, livro_id, data_emprestimo, data_prevista, devolvido_em,
                   '' AS mes, 0 AS atrasou FROM emprestimos WHERE 0;
    """)
    assert con.execute(novo, {"unidade": 1, "mes": "2025-12", "hoje": "2025-12-16"}).fetchall() == [(0, 0, 0, 0, None)]


def test_painel_mes_vazio_e_prevista_igual_a_hoje():
    con = _banco_painel()
    novo = ler(TRABALHO / "painel.sql")
    assert con.execute(novo, {"unidade": 3, "mes": "2025-12", "hoje": "2025-12-01"}).fetchall() == [(0, 0, 0, 0, None)]
    # prevista == hoje não está atrasada; no dia seguinte, está
    assert con.execute(novo, {"unidade": 1, "mes": "2026-02", "hoje": "2025-12-14"}).fetchall()[0][3] == 0
    assert con.execute(novo, {"unidade": 1, "mes": "2026-02", "hoje": "2025-12-15"}).fetchall()[0][3] == 1


def test_tudo_junto_mesmos_indices_e_views(banco):
    # as cinco consultas otimizadas convivem com no máximo 3 índices e as views, sem SCAN de tabela
    for arquivo, p in (("relatorio_mensal.sql", PARAMS_REL[2]), ("ultimos_do_leitor.sql", PARAMS_ULT[1]),
                       ("atrasados_abertos.sql", PARAMS_ATR[5]), ("livros_populares.sql", PARAMS_POP[2]),
                       ("painel.sql", PARAMS_PAINEL[3])):
        sql = ler(TRABALHO / arquivo)
        detalhes = plano(banco, sql, p)
        assert not _scans_proibidos(sql, detalhes), (arquivo, detalhes)
    abertos = plano(banco, "SELECT COUNT(*) FROM v_abertos WHERE unidade_id = ? AND data_prevista < ?", (1, "2025-05-01"))
    assert any(d.startswith("SEARCH") and "data_prevista<?" in d for d in abertos), abertos
