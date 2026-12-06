import random
import sqlite3
from pathlib import Path

AQUI = Path(__file__).resolve().parent
TRABALHO = AQUI.parent

CARTOES = [("0042", "comum"), ("0099", "estudante"), ("7777", "idoso")]
VIAGENS = [
    (7, " 0042 ", "101 - Centro - Via Norte", "R$4,50", "05/03/2026 07:40"),
    (3, "0099", "  202 -  Rodoviária ", "R$ 10,00", "31/12/2025 23:59"),
    (12, "0042", "101 - Centro (nome novo)", "R$ 4,50", "01/01/2026 00:00"),
    (5, "7777", "050 - Circular", "R$ 0,00", "15/07/2026 12:05"),
    (20, "0099 ", "1010 - Expresso", "R$ 123,45", "09/09/2026 09:09"),
    (1, "0042", "A1 - Aeroporto", "R$4,05", "28/02/2026 18:30"),
]


def banco_antigo(viagens, cartoes=CARTOES):
    con = sqlite3.connect(":memory:")
    con.executescript((AQUI / "esquema_antigo.sql").read_text(encoding="utf-8"))
    con.executemany("INSERT INTO cartoes VALUES (?, ?)", cartoes)
    con.executemany("INSERT INTO viagens VALUES (?, ?, ?, ?, ?)", viagens)
    con.commit()
    return con


def migrar(con):
    con.executescript((TRABALHO / "migracao.sql").read_text(encoding="utf-8"))
    return con


def esperado(viagens):
    """Oráculo em Python: (linhas, viagens) esperadas."""
    nomes = {}
    for vid, _, linha, _, _ in sorted(viagens):
        codigo, nome = linha.split(" - ", 1)
        nomes.setdefault(codigo.strip(), nome.strip())
    ids = {codigo: i for i, codigo in enumerate(sorted(nomes), 1)}
    linhas = [(ids[c], c, nomes[c]) for c in sorted(nomes)]
    novas = []
    for vid, cartao, linha, tarifa, dh in sorted(viagens):
        centavos = int(tarifa.replace("R$", "").replace(",", "").strip())
        momento = f"{dh[6:10]}-{dh[3:5]}-{dh[0:2]} {dh[11:16]}"
        novas.append((vid, cartao.strip(), ids[linha.split(" - ", 1)[0].strip()], centavos, momento))
    return linhas, novas


def test_tabelas_finais():
    con = migrar(banco_antigo(VIAGENS))
    tabelas = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert tabelas == {"cartoes", "linhas", "viagens"}
    assert list(con.execute("SELECT name FROM sqlite_temp_master")) == []
    assert not con.in_transaction


def test_colunas_do_esquema_novo():
    con = migrar(banco_antigo(VIAGENS))
    info = lambda t: [tuple(r[1:]) for r in con.execute(f"PRAGMA table_info({t})")]
    assert info("linhas") == [("id", "INTEGER", 0, None, 1), ("codigo", "TEXT", 1, None, 0), ("nome", "TEXT", 1, None, 0)]
    assert info("viagens") == [("id", "INTEGER", 0, None, 1), ("cartao", "TEXT", 1, None, 0),
                               ("linha_id", "INTEGER", 1, None, 0), ("tarifa_centavos", "INTEGER", 1, None, 0),
                               ("momento", "TEXT", 1, None, 0)]


def test_restricoes_unique_check_e_fk():
    con = migrar(banco_antigo(VIAGENS))
    fks = [(r[2], r[3], r[4]) for r in con.execute("PRAGMA foreign_key_list(viagens)")]
    assert fks == [("linhas", "linha_id", "id")]
    assert list(con.execute("PRAGMA foreign_key_check")) == []
    try:
        con.execute("INSERT INTO linhas (codigo, nome) VALUES ('101', 'dup')")
        assert False, "codigo deveria ser UNIQUE"
    except sqlite3.IntegrityError:
        pass
    try:
        con.execute("INSERT INTO viagens (cartao, linha_id, tarifa_centavos, momento) VALUES ('1', 1, -5, '2026-01-01 00:00')")
        assert False, "CHECK tarifa_centavos >= 0 ausente"
    except sqlite3.IntegrityError:
        pass


def test_indice():
    con = migrar(banco_antigo(VIAGENS))
    indices = {r[1]: r for r in con.execute("PRAGMA index_list(viagens)")}
    assert "idx_viagens_cartao_momento" in indices
    colunas = [r[2] for r in con.execute("PRAGMA index_info(idx_viagens_cartao_momento)")]
    assert colunas == ["cartao", "momento"]


def test_linhas_convertidas():
    con = migrar(banco_antigo(VIAGENS))
    assert list(con.execute("SELECT id, codigo, nome FROM linhas ORDER BY id")) == [
        (1, "050", "Circular"), (2, "101", "Centro - Via Norte"), (3, "1010", "Expresso"),
        (4, "202", "Rodoviária"), (5, "A1", "Aeroporto"),
    ]


def test_viagens_convertidas():
    con = migrar(banco_antigo(VIAGENS))
    assert list(con.execute("SELECT * FROM viagens ORDER BY id")) == [
        (1, "0042", 5, 405, "2026-02-28 18:30"),
        (3, "0099", 4, 1000, "2025-12-31 23:59"),
        (5, "7777", 1, 0, "2026-07-15 12:05"),
        (7, "0042", 2, 450, "2026-03-05 07:40"),
        (12, "0042", 2, 450, "2026-01-01 00:00"),
        (20, "0099", 3, 12345, "2026-09-09 09:09"),
    ]


def test_cartoes_intocados():
    con = banco_antigo(VIAGENS)
    sql_antes = con.execute("SELECT sql FROM sqlite_master WHERE name = 'cartoes'").fetchone()
    migrar(con)
    assert con.execute("SELECT sql FROM sqlite_master WHERE name = 'cartoes'").fetchone() == sql_antes
    assert list(con.execute("SELECT * FROM cartoes ORDER BY numero")) == CARTOES


def test_banco_vazio():
    con = migrar(banco_antigo([], []))
    assert list(con.execute("SELECT * FROM linhas")) == []
    assert list(con.execute("SELECT * FROM viagens")) == []


def test_banco_gerado_maior():
    rng = random.Random(99)
    nomes = ["Centro", "Bairro Alto", "Terminal - Sul", "Hospital", "Universidade", "Praia"]
    viagens = []
    ids = rng.sample(range(1, 50_000), 3000)
    for vid in ids:
        codigo = rng.choice(["1", "10", "100", "2", "20", "300", "B7", "b7", "045"])
        nome = rng.choice(nomes)
        espaco = rng.choice(["", " ", "  "])
        tarifa = f"R${rng.choice(['', ' '])}{rng.randint(0, 15)},{rng.randint(0, 99):02d}"
        dh = f"{rng.randint(1, 28):02d}/{rng.randint(1, 12):02d}/{rng.choice([2025, 2026])} {rng.randint(0, 23):02d}:{rng.randint(0, 59):02d}"
        cartao = espaco + f"{rng.randint(0, 300):04d}" + rng.choice(["", " "])
        viagens.append((vid, cartao, f"{espaco}{codigo} - {nome}{espaco}", tarifa, dh))
    con = migrar(banco_antigo(viagens))
    linhas, novas = esperado(viagens)
    assert list(con.execute("SELECT id, codigo, nome FROM linhas ORDER BY id")) == linhas
    assert list(con.execute("SELECT * FROM viagens ORDER BY id")) == novas
