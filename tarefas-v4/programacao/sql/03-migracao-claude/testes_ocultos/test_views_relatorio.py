import random
import sqlite3
from pathlib import Path

import pytest

from test_migracao import CARTOES, VIAGENS, banco_antigo, esperado, migrar

AQUI = Path(__file__).resolve().parent
TRABALHO = AQUI.parent
COLUNAS_V = ["id", "cartao", "tipo", "codigo", "linha", "tarifa_centavos", "momento", "dia", "hora"]
COLUNAS_D = ["dia", "codigo", "linha", "viagens", "cartoes", "receita_centavos", "gratuidades"]
COLUNAS_R = ["codigo", "linha", "viagens", "receita", "dias", "media_diaria_centavos", "dia_pico"]


def ler(nome, base=TRABALHO):
    return (base / nome).read_text(encoding="utf-8")


def banco_novo(linhas, cartoes, viagens, views="solucao"):
    """Banco já no esquema NOVO, populado pelo próprio teste."""
    con = sqlite3.connect(":memory:")
    con.execute("CREATE TABLE cartoes (numero TEXT PRIMARY KEY, tipo TEXT NOT NULL)")
    con.executescript(ler("esquema_novo.sql", AQUI))
    con.executemany("INSERT INTO cartoes VALUES (?, ?)", cartoes)
    con.executemany("INSERT INTO linhas VALUES (?, ?, ?)", linhas)
    con.executemany("INSERT INTO viagens VALUES (?, ?, ?, ?, ?)", viagens)
    con.executescript(ler("views.sql") if views == "solucao" else ler("ref_views.sql", AQUI))
    return con


def relatorio(con, inicio, fim):
    cur = con.execute(ler("relatorio.sql").strip().rstrip(";"), {"inicio": inicio, "fim": fim})
    assert [d[0] for d in cur.description] == COLUNAS_R
    return cur.fetchall()


LINHAS = [(1, "101", "Centro"), (2, "B7", "Bosque"), (3, "300", "Praia")]
CARTOES_N = [("1", "comum"), ("2", "estudante"), ("3", "idoso")]
VIAGENS_N = [
    (1, "1", 1, 450, "2026-03-01 07:40"), (2, "2", 1, 225, "2026-03-01 08:00"), (3, "1", 1, 450, "2026-03-01 18:05"),
    (4, "3", 2, 0, "2026-03-01 09:10"), (5, "1", 2, 500, "2026-03-02 00:05"), (6, "2", 2, 250, "2026-03-02 23:59"),
    (7, "3", 1, 0, "2026-03-02 10:00"), (8, "1", 1, 450, "2026-03-03 10:00"), (9, "2", 1, 450, "2026-03-03 11:00"),
    (10, "1", 3, 123450, "2026-02-28 12:00"),
]


# ------------------------------------------------------------ etapa: views (sobre esquema novo populado pelo teste)

def test_views_cria_exatamente_as_duas():
    con = banco_novo([], [], [])
    assert sorted(r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'view'")) == [
        "v_receita_diaria", "v_viagens"]
    assert {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")} == {
        "cartoes", "linhas", "viagens"}


def test_v_viagens_conteudo():
    con = banco_novo(LINHAS, CARTOES_N, VIAGENS_N)
    cur = con.execute("SELECT * FROM v_viagens ORDER BY id")
    assert [d[0] for d in cur.description] == COLUNAS_V
    linhas = cur.fetchall()
    assert linhas[0] == (1, "1", "comum", "101", "Centro", 450, "2026-03-01 07:40", "2026-03-01", 7)
    assert linhas[4] == (5, "1", "comum", "B7", "Bosque", 500, "2026-03-02 00:05", "2026-03-02", 0)
    assert linhas[5][-1] == 23 and len(linhas) == 10


def test_v_receita_diaria_conteudo():
    con = banco_novo(LINHAS, CARTOES_N, VIAGENS_N)
    cur = con.execute("SELECT * FROM v_receita_diaria ORDER BY dia, codigo")
    assert [d[0] for d in cur.description] == COLUNAS_D
    assert cur.fetchall() == [
        ("2026-02-28", "300", "Praia", 1, 1, 123450, 0),
        ("2026-03-01", "101", "Centro", 3, 2, 1125, 0),
        ("2026-03-01", "B7", "Bosque", 1, 1, 0, 1),
        ("2026-03-02", "101", "Centro", 1, 1, 0, 1),
        ("2026-03-02", "B7", "Bosque", 2, 2, 750, 0),
        ("2026-03-03", "101", "Centro", 2, 2, 900, 0),
    ]


# ------------------------------------------------------------ etapa: relatório (sobre as views de referência)

def test_relatorio_dados_fixos():
    con = banco_novo(LINHAS, CARTOES_N, VIAGENS_N, views="referencia")
    assert relatorio(con, "2026-03-01", "2026-03-03") == [
        ("101", "Centro", 6, "R$ 20,25", 3, 675, "2026-03-01"),
        ("B7", "Bosque", 3, "R$ 7,50", 2, 375, "2026-03-02"),
    ]
    assert relatorio(con, "2026-02-01", "2026-03-01") == [
        ("300", "Praia", 1, "R$ 1.234,50", 1, 123450, "2026-02-28"),
        ("101", "Centro", 3, "R$ 11,25", 1, 1125, "2026-03-01"),
        ("B7", "Bosque", 1, "R$ 0,00", 1, 0, "2026-03-01"),
    ]


def test_relatorio_bordas_pico_e_arredondamento():
    viagens = [(1, "1", 1, 100, "2026-01-01 10:00"), (2, "1", 1, 100, "2026-01-02 10:00"),
               (3, "1", 1, 101, "2026-01-03 10:00"), (4, "2", 1, 0, "2026-01-03 11:00"),
               (5, "1", 1, 0, "2026-01-02 12:00"), (6, "1", 2, 100000000, "2026-01-05 00:00"),
               (7, "2", 2, 1, "2026-01-06 00:00")]
    con = banco_novo(LINHAS, CARTOES_N, viagens, views="referencia")
    # 101: dias 01(1), 02(2), 03(2) -> pico no dia 02 (empate com 03 -> mais antigo); 301/3 = 100.33 -> 100
    # B7: 100000001 / 2 = 50000000.5 -> 50000001 (meio para cima)
    assert relatorio(con, "2026-01-01", "2026-01-06") == [
        ("B7", "Bosque", 2, "R$ 1.000.000,01", 2, 50000001, "2026-01-05"),
        ("101", "Centro", 5, "R$ 3,01", 3, 100, "2026-01-02"),
    ]
    assert relatorio(con, "2026-01-03", "2026-01-03") == [("101", "Centro", 2, "R$ 1,01", 1, 101, "2026-01-03")]


def test_relatorio_periodo_sem_movimento_e_invertido():
    con = banco_novo(LINHAS, CARTOES_N, VIAGENS_N, views="referencia")
    assert relatorio(con, "2027-01-01", "2027-12-31") == []
    assert relatorio(con, "2026-03-03", "2026-03-01") == []


# ------------------------------------------------------------ integração: banco antigo -> migração -> views -> relatório

def pipeline(viagens, cartoes=CARTOES):
    con = migrar(banco_antigo(viagens, cartoes))
    con.executescript(ler("views.sql"))
    return con


def oraculo_relatorio(viagens, cartoes, inicio, fim):
    linhas, novas, _ = esperado(viagens, cartoes)
    nome = {i: (c, n) for i, c, n in linhas}
    por_dia = {}
    for _, _, linha_id, centavos, momento in novas:
        dia = momento[:10]
        if inicio <= dia <= fim:
            d = por_dia.setdefault(linha_id, {}).setdefault(dia, [0, 0])
            d[0] += 1
            d[1] += centavos
    saida = []
    for linha_id, dias in por_dia.items():
        receita = sum(v[1] for v in dias.values())
        viagens_l = sum(v[0] for v in dias.values())
        pico = sorted(dias.items(), key=lambda kv: (-kv[1][0], kv[0]))[0][0]
        reais = f"{receita // 100:,}".replace(",", ".")
        saida.append((nome[linha_id][0], nome[linha_id][1], viagens_l, f"R$ {reais},{receita % 100:02d}",
                      len(dias), (2 * receita + len(dias)) // (2 * len(dias)), pico))
    return sorted(saida, key=lambda r: (-int(r[3][3:].replace(".", "").replace(",", "")), r[0]))


def test_pipeline_relatorio_com_viagens_de_exemplo():
    con = pipeline(VIAGENS)
    assert relatorio(con, "2025-01-01", "2026-12-31") == [
        ("B7", "Bosque", 2, "R$ 1.236,50", 1, 123650, "2026-03-05"),
        ("1010", "Expresso", 1, "R$ 123,45", 1, 12345, "2026-09-09"),
        ("202", "Rodoviária", 1, "R$ 10,00", 1, 1000, "2025-12-31"),
        ("101", "Centro - Via Norte", 2, "R$ 9,00", 2, 450, "2026-01-01"),
        ("A1", "Aeroporto", 1, "R$ 4,05", 1, 405, "2026-02-28"),
        ("050", "Circular", 1, "R$ 0,00", 1, 0, "2026-07-15"),
    ]


def test_pipeline_v_viagens_apos_migracao():
    con = pipeline(VIAGENS)
    assert con.execute("SELECT id, cartao, tipo, codigo, linha, tarifa_centavos, dia, hora FROM v_viagens "
                       "WHERE id IN (7, 30, 32) ORDER BY id").fetchall() == [
        (7, "0042", "comum", "101", "Centro - Via Norte", 450, "2026-03-05", 7),
        (30, "1234", "desconhecido", "B7", "Bosque", 123450, "2026-03-05", 7),
        (32, "1234", "desconhecido", "B7", "Bosque", 200, "2026-03-05", 7),
    ]
    assert con.execute("SELECT COUNT(*) FROM v_viagens").fetchone() == (8,)


def test_pipeline_duplicatas_nao_contam_na_receita_diaria():
    viagens = [(1, " 9", "b7 - X", "R$ 2", "5/3/2026 7:40"), (2, "9 ", "B7 - Y", "R$ 3", "05/03/2026 07:40"),
               (3, "9", "B7 - X", "R$ 0", "05/03/2026 17:40"), (4, "8", "B7 - X", "R$ 0,5", "05/03/2026 17:40")]
    con = pipeline(viagens, [("9", "comum")])
    assert con.execute("SELECT * FROM v_receita_diaria").fetchall() == [("2026-03-05", "B7", "X", 3, 2, 250, 1)]
    assert relatorio(con, "2026-03-05", "2026-03-05") == [("B7", "X", 3, "R$ 2,50", 1, 250, "2026-03-05")]


def test_pipeline_banco_vazio():
    con = pipeline([], [])
    assert con.execute("SELECT * FROM v_receita_diaria").fetchall() == []
    assert relatorio(con, "2000-01-01", "2100-01-01") == []


def gerar(seed, n):
    rng = random.Random(seed)
    viagens = []
    for vid in rng.sample(range(1, 100_000), n):
        codigo = rng.choice(["1", "10", "b7", "B7", "045", "300"])
        reais = rng.choice([0, 4, 5, 12, 1500])
        tarifa = f"R${rng.choice(['', ' '])}{reais:,}".replace(",", ".") + rng.choice(["", ",5", ",50", ",05"])
        dh = f"{rng.randint(1, 5)}/3/2026 {rng.randint(0, 23)}:{rng.choice(['00', '30'])}"
        viagens.append((vid, rng.choice(["", " "]) + f"{rng.randint(1, 40):03d}", f"{codigo} - Nome {codigo.upper()}",
                        tarifa, dh))
    return viagens


@pytest.mark.parametrize("seed, inicio, fim", [(1, "2026-03-01", "2026-03-05"), (2, "2026-03-02", "2026-03-03"),
                                               (3, "2026-03-05", "2026-03-05")])
def test_pipeline_banco_gerado_confere_com_oraculo(seed, inicio, fim):
    viagens = gerar(seed, 1500)
    cartoes = [("001", "comum"), ("002", "estudante")]
    con = pipeline(viagens, cartoes)
    assert relatorio(con, inicio, fim) == oraculo_relatorio(viagens, cartoes, inicio, fim)


def test_pipeline_receita_diaria_bate_com_viagens_migradas():
    viagens = gerar(7, 800)
    con = pipeline(viagens, [])
    _, novas, _ = esperado(viagens, [])
    total = {}
    for _, cartao, linha_id, centavos, momento in novas:
        t = total.setdefault((momento[:10], linha_id), [0, set(), 0, 0])
        t[0] += 1
        t[1].add(cartao)
        t[2] += centavos
        t[3] += centavos == 0
    codigo = dict(con.execute("SELECT id, codigo FROM linhas"))
    obtido = {(d, c): (v, k, r, g) for d, c, _, v, k, r, g in con.execute("SELECT * FROM v_receita_diaria")}
    assert obtido == {(d, codigo[l]): (t[0], len(t[1]), t[2], t[3]) for (d, l), t in total.items()}
