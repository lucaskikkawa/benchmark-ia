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
def banco():
    con = sqlite3.connect(":memory:")
    con.executescript((AQUI / "esquema.sql").read_text(encoding="utf-8"))
    gerar_dados(con, 2026)
    con.executescript((TRABALHO / "indices.sql").read_text(encoding="utf-8"))
    con.execute("ANALYZE")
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


def test_indices_so_cria_indices():
    con = sqlite3.connect(":memory:")
    con.executescript((AQUI / "esquema.sql").read_text(encoding="utf-8"))
    antes = set(con.execute("SELECT type, name, sql FROM sqlite_master"))
    con.executescript((TRABALHO / "indices.sql").read_text(encoding="utf-8"))
    depois = set(con.execute("SELECT type, name, sql FROM sqlite_master"))
    assert antes <= depois
    novos = depois - antes
    assert novos and all(tipo == "index" for tipo, _, _ in novos)


def test_relatorio_mesmo_resultado(banco):
    original = ler(AQUI / "original_relatorio_mensal.sql")
    novo = ler(TRABALHO / "relatorio_mensal.sql")
    for p in PARAMS_REL:
        cur = banco.execute(novo, p)
        assert [d[0] for d in cur.description] == ["leitor", "emprestimos", "devolvidos_com_atraso"]
        assert cur.fetchall() == banco.execute(original, p).fetchall(), p


def test_relatorio_bordas_do_mes():
    con = sqlite3.connect(":memory:")
    con.executescript((AQUI / "esquema.sql").read_text(encoding="utf-8"))
    con.executescript((TRABALHO / "indices.sql").read_text(encoding="utf-8"))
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


def test_relatorio_plano_usa_indice_com_intervalo(banco):
    detalhes = plano(banco, ler(TRABALHO / "relatorio_mensal.sql"), PARAMS_REL[0])
    assert any(d.startswith("SEARCH") and "unidade_id=?" in d
               and ("data_emprestimo>?" in d or "data_emprestimo<?" in d) for d in detalhes), detalhes


def test_relatorio_plano_sem_scan(banco):
    detalhes = plano(banco, ler(TRABALHO / "relatorio_mensal.sql"), PARAMS_REL[0])
    assert not [d for d in detalhes if re.match(r"SCAN ", d)], detalhes


def test_relatorio_executa_menos_instrucoes(banco):
    # original medida no banco como estava (sem índices); a otimizada, com indices.sql
    sem_indices = sqlite3.connect(":memory:")
    sem_indices.executescript((AQUI / "esquema.sql").read_text(encoding="utf-8"))
    gerar_dados(sem_indices, 2026)
    p = {"unidade": 2, "mes": "2025-06"}
    original = instrucoes(sem_indices, ler(AQUI / "original_relatorio_mensal.sql"), p)
    novo = instrucoes(banco, ler(TRABALHO / "relatorio_mensal.sql"), p)
    assert novo * 4 < original, (novo, original)


def test_ultimos_mesmo_resultado(banco):
    original = ler(AQUI / "original_ultimos_do_leitor.sql")
    novo = ler(TRABALHO / "ultimos_do_leitor.sql")
    for p in PARAMS_ULT:
        cur = banco.execute(novo, p)
        assert [d[0] for d in cur.description] == ["titulo", "data_emprestimo"]
        assert cur.fetchall() == banco.execute(original, p).fetchall(), p


def test_ultimos_empate_de_data():
    con = sqlite3.connect(":memory:")
    con.executescript((AQUI / "esquema.sql").read_text(encoding="utf-8"))
    con.executescript((TRABALHO / "indices.sql").read_text(encoding="utf-8"))
    con.execute("INSERT INTO unidades VALUES (1, 'U')")
    con.execute("INSERT INTO leitores VALUES (1, 'Ana')")
    con.executemany("INSERT INTO livros VALUES (?, ?)", [(i, f"L{i}") for i in range(1, 9)])
    for i, d in zip(range(1, 9), ["2026-01-02", "2026-01-05", "2026-01-05", "2026-01-01", "2026-01-05", "2026-01-03", "2026-01-04", "2026-01-05"]):
        con.execute("INSERT INTO emprestimos VALUES (?, 1, 1, ?, ?, ?, NULL)", (i * 10, i, d, d))
    novo = ler(TRABALHO / "ultimos_do_leitor.sql")
    assert con.execute(novo, {"leitor": 1}).fetchall() == [
        ("L8", "2026-01-05"), ("L5", "2026-01-05"), ("L3", "2026-01-05"), ("L2", "2026-01-05"), ("L7", "2026-01-04")]


def test_ultimos_plano_sem_scan_nem_temp_btree(banco):
    detalhes = plano(banco, ler(TRABALHO / "ultimos_do_leitor.sql"), PARAMS_ULT[0])
    assert any(d.startswith("SEARCH") and "leitor_id=?" in d for d in detalhes), detalhes
    assert not [d for d in detalhes if d.startswith("SCAN ") or "TEMP B-TREE" in d], detalhes
