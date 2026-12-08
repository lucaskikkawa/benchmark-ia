import random
import sqlite3
from pathlib import Path

import pytest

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
    (30, " 1234", "b7 - Bosque", "R$ 1.234,50", "5/3/2026 07:40"),
    (31, "1234 ", "B7 - Bosque Novo", "R$ 2,00", "05/03/2026 07:40"),
    (32, "1234", "B7 - Bosque", "R$ 2,00", "5/03/2026 07:41"),
    (33, "0042", "101 - Centro", "R$ 4,50", "1/1/2026 00:00"),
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


def momento_iso(dh):
    data, hora = dh.split(" ")
    dia, mes, ano = data.split("/")
    h, m = hora.split(":")
    return f"{ano}-{int(mes):02d}-{int(dia):02d} {int(h):02d}:{m}"


def centavos_de(tarifa):
    valor = tarifa.replace("R$", "").replace(".", "").strip()
    reais, _, decimais = valor.partition(",")
    return int(reais) * 100 + int((decimais + "00")[:2])


def esperado(viagens, cartoes=CARTOES):
    """Oráculo em Python: (linhas, viagens, cartoes) esperados."""
    nomes = {}
    for vid, _, linha, _, _ in sorted(viagens):
        codigo, nome = linha.split(" - ", 1)
        nomes.setdefault(codigo.strip().upper(), nome.strip())
    ids = {codigo: i for i, codigo in enumerate(sorted(nomes), 1)}
    linhas = [(ids[c], c, nomes[c]) for c in sorted(nomes)]
    novas, vistas = [], set()
    for vid, cartao, linha, tarifa, dh in sorted(viagens):
        centavos = centavos_de(tarifa)
        chave = (cartao.strip(), ids[linha.split(" - ", 1)[0].strip().upper()], momento_iso(dh))
        if chave in vistas:
            continue
        vistas.add(chave)
        novas.append((vid, chave[0], chave[1], centavos, chave[2]))
    tipos = dict(cartoes)
    for v in viagens:
        tipos.setdefault(v[1].strip(), "desconhecido")
    return linhas, novas, sorted(tipos.items())


def test_esquema_final():
    con = migrar(banco_antigo(VIAGENS))
    tabelas = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert tabelas == {"cartoes", "linhas", "viagens"}
    assert list(con.execute("SELECT name FROM sqlite_temp_master")) == []
    assert not con.in_transaction
    info = lambda t: [tuple(r[1:]) for r in con.execute(f"PRAGMA table_info({t})")]
    assert info("linhas") == [("id", "INTEGER", 0, None, 1), ("codigo", "TEXT", 1, None, 0), ("nome", "TEXT", 1, None, 0)]
    assert info("viagens") == [("id", "INTEGER", 0, None, 1), ("cartao", "TEXT", 1, None, 0),
                               ("linha_id", "INTEGER", 1, None, 0), ("tarifa_centavos", "INTEGER", 1, None, 0),
                               ("momento", "TEXT", 1, None, 0)]
    fks = {(r[2], r[3], r[4]) for r in con.execute("PRAGMA foreign_key_list(viagens)")}
    assert fks == {("linhas", "linha_id", "id"), ("cartoes", "cartao", "numero")}
    assert list(con.execute("PRAGMA foreign_key_check")) == []
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("INSERT INTO linhas (codigo, nome) VALUES ('101', 'dup')")
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("INSERT INTO viagens (cartao, linha_id, tarifa_centavos, momento) VALUES ('1', 1, -5, '2026-01-01 00:00')")
    assert [r[2] for r in con.execute("PRAGMA index_info(idx_viagens_cartao_momento)")] == ["cartao", "momento"]


def test_linhas_convertidas():
    con = migrar(banco_antigo(VIAGENS))
    assert list(con.execute("SELECT id, codigo, nome FROM linhas ORDER BY id")) == [
        (1, "050", "Circular"), (2, "101", "Centro - Via Norte"), (3, "1010", "Expresso"),
        (4, "202", "Rodoviária"), (5, "A1", "Aeroporto"), (6, "B7", "Bosque"),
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
        (30, "1234", 6, 123450, "2026-03-05 07:40"),
        (32, "1234", 6, 200, "2026-03-05 07:41"),
    ]


def test_cartoes_esquema_intocado_e_desconhecidos_cadastrados():
    con = banco_antigo(VIAGENS)
    sql_antes = con.execute("SELECT sql FROM sqlite_master WHERE name = 'cartoes'").fetchone()
    migrar(con)
    assert con.execute("SELECT sql FROM sqlite_master WHERE name = 'cartoes'").fetchone() == sql_antes
    assert list(con.execute("SELECT * FROM cartoes ORDER BY numero")) == sorted(CARTOES + [("1234", "desconhecido")])


def test_banco_vazio():
    con = migrar(banco_antigo([], []))
    assert list(con.execute("SELECT * FROM linhas")) == []
    assert list(con.execute("SELECT * FROM viagens")) == []


def test_banco_gerado_maior():
    rng = random.Random(99)
    nomes = ["Centro", "Bairro Alto", "Terminal - Sul", "Hospital", "Universidade", "Praia"]
    viagens = []
    ids = rng.sample(range(1, 50_000), 3000)
    ids += [vid + 50_000 for vid in ids[:300]]  # repetições (mesmo cartão/linha/momento) com id maior
    for vid in ids:
        codigo = rng.choice(["1", "10", "100", "2", "20", "300", "B7", "b7", "045"])
        nome = rng.choice(nomes)
        espaco = rng.choice(["", " ", "  "])
        reais = rng.choice([rng.randint(0, 15), rng.randint(1000, 25000)])
        reais_txt = f"{reais:,}".replace(",", ".")
        decimais = rng.choice([f",{rng.randint(0, 99):02d}", f",{rng.randint(0, 9)}", ""])
        tarifa = f"R${rng.choice(['', ' '])}{reais_txt}{decimais}"
        dia, mes = rng.randint(1, 28), rng.randint(1, 12)
        dia_txt = rng.choice([f"{dia}", f"{dia:02d}"])
        mes_txt = rng.choice([f"{mes}", f"{mes:02d}"])
        hora = rng.randint(0, 23)
        hora_txt = rng.choice([f"{hora}", f"{hora:02d}"])
        dh = f"{dia_txt}/{mes_txt}/{rng.choice([2025, 2026])} {hora_txt}:{rng.choice([0, 30]):02d}"
        cartao = espaco + f"{rng.randint(0, 300):04d}" + rng.choice(["", " "])
        if vid > 50_000:  # duplicata de uma viagem já sorteada (só muda espaços/zeros/tarifa)
            _, c0, l0, _, d0 = next(v for v in viagens if v[0] == vid - 50_000)
            dd, mm, resto = d0.split("/")
            ano, hm = resto.split(" ")
            hh, mi = hm.split(":")
            viagens.append((vid, f" {c0.strip()}", l0.upper(), tarifa,
                            f"{int(dd):02d}/{int(mm)}/{ano} {rng.choice([str(int(hh)), hh.zfill(2)])}:{mi}"))
            continue
        viagens.append((vid, cartao, f"{espaco}{codigo} - {nome}{espaco}", tarifa, dh))
    con = migrar(banco_antigo(viagens))
    linhas, novas, cartoes = esperado(viagens)
    assert list(con.execute("SELECT id, codigo, nome FROM linhas ORDER BY id")) == linhas
    assert list(con.execute("SELECT * FROM viagens ORDER BY id")) == novas
    assert list(con.execute("SELECT * FROM cartoes ORDER BY numero")) == cartoes


def viagem_por_id(con, vid):
    return con.execute("SELECT * FROM viagens WHERE id = ?", (vid,)).fetchone()


def test_codigo_sem_diferenciar_maiusculas():
    viagens = [(1, "1", "b7 - Bosque", "R$ 1,00", "01/01/2026 10:00"),
               (2, "1", "B7 - Outro", "R$ 1,00", "01/01/2026 11:00"),
               (3, "1", "a9 - Ana", "R$ 1,00", "01/01/2026 12:00")]
    con = migrar(banco_antigo(viagens, [("1", "comum")]))
    assert list(con.execute("SELECT id, codigo, nome FROM linhas ORDER BY id")) == [(1, "A9", "Ana"), (2, "B7", "Bosque")]
    assert [r[2] for r in con.execute("SELECT * FROM viagens ORDER BY id")] == [2, 2, 1]


def test_tarifa_com_separador_de_milhar():
    viagens = [(1, "1", "1 - X", "R$ 1.234,50", "01/01/2026 10:00"),
               (2, "1", "1 - X", "R$1.000.000,01", "01/01/2026 10:01"),
               (3, "1", "1 - X", "R$ 999,99", "01/01/2026 10:02")]
    con = migrar(banco_antigo(viagens, [("1", "comum")]))
    assert [r[0] for r in con.execute("SELECT tarifa_centavos FROM viagens ORDER BY id")] == [123450, 100000001, 99999]


def test_data_com_dia_e_mes_sem_zero():
    viagens = [(1, "1", "1 - X", "R$ 1,00", "5/3/2026 07:40"),
               (2, "1", "1 - X", "R$ 1,00", "15/3/2026 07:40"),
               (3, "1", "1 - X", "R$ 1,00", "5/11/2025 23:59"),
               (4, "1", "1 - X", "R$ 1,00", "31/12/2025 00:00")]
    con = migrar(banco_antigo(viagens, [("1", "comum")]))
    assert [r[0] for r in con.execute("SELECT momento FROM viagens ORDER BY id")] == [
        "2026-03-05 07:40", "2026-03-15 07:40", "2025-11-05 23:59", "2025-12-31 00:00"]


def test_duplicatas_mantem_menor_id():
    viagens = [(9, " 1", "b7 - X", "R$ 2,00", "5/3/2026 07:40"),
               (4, "1 ", "B7 - Y", "R$ 3,00", "05/03/2026 07:40"),
               (6, "1", "B7 - X", "R$ 2,00", "05/03/2026 07:41"),
               (8, "2", "B7 - X", "R$ 2,00", "05/03/2026 07:40"),
               (7, "1", "C1 - Z", "R$ 2,00", "05/03/2026 07:40")]
    con = migrar(banco_antigo(viagens, [("1", "comum"), ("2", "comum")]))
    assert [r[0] for r in con.execute("SELECT id FROM viagens ORDER BY id")] == [4, 6, 7, 8]
    assert viagem_por_id(con, 4) == (4, "1", 1, 300, "2026-03-05 07:40")
    assert con.execute("SELECT nome FROM linhas WHERE codigo = 'B7'").fetchone() == ("Y",)


def test_chaves_estrangeiras_validas_apos_migracao():
    con = migrar(banco_antigo(VIAGENS, [("0042", "comum")]))
    assert list(con.execute("PRAGMA foreign_key_check")) == []
    assert list(con.execute("SELECT numero, tipo FROM cartoes ORDER BY numero")) == [
        ("0042", "comum"), ("0099", "desconhecido"), ("1234", "desconhecido"), ("7777", "desconhecido")]


# ---- v4d: tarifa com 0/1 casa decimal, hora com 1 dígito, data inexistente aborta tudo ----

def test_tarifa_sem_centavos_ou_com_uma_casa():
    tarifas = ["R$ 4", "R$4,5", "R$ 1.234", "R$ 0,5", "R$ 10,05", "R$1.000.000,1", "R$ 0"]
    viagens = [(i, "1", "1 - X", t, f"01/01/2026 10:{i:02d}") for i, t in enumerate(tarifas, 1)]
    con = migrar(banco_antigo(viagens, [("1", "comum")]))
    assert [r[0] for r in con.execute("SELECT tarifa_centavos FROM viagens ORDER BY id")] == [
        400, 450, 123400, 50, 1005, 100000010, 0]


def test_hora_com_um_digito():
    viagens = [(1, "1", "1 - X", "R$ 1,00", "5/3/2026 7:40"),
               (2, "1", "1 - X", "R$ 1,00", "1/1/2026 0:05"),
               (3, "1", "1 - X", "R$ 1,00", "31/12/2025 23:59"),
               (4, "1", "1 - X", "R$ 1,00", "9/9/2026 09:09")]
    con = migrar(banco_antigo(viagens, [("1", "comum")]))
    assert [r[0] for r in con.execute("SELECT momento FROM viagens ORDER BY id")] == [
        "2026-03-05 07:40", "2026-01-01 00:05", "2025-12-31 23:59", "2026-09-09 09:09"]


def test_duplicata_detectada_depois_de_normalizar_a_hora():
    viagens = [(5, "1", "b7 - X", "R$ 2", "5/3/2026 7:40"),
               (3, " 1", "B7 - Y", "R$ 2,5", "05/03/2026 07:40"),
               (4, "1", "B7 - X", "R$ 2", "5/3/2026 17:40")]
    con = migrar(banco_antigo(viagens, [("1", "comum")]))
    assert list(con.execute("SELECT * FROM viagens ORDER BY id")) == [
        (3, "1", 1, 250, "2026-03-05 07:40"), (4, "1", 1, 200, "2026-03-05 17:40")]


def test_29_de_fevereiro_em_ano_bissexto_e_valido():
    viagens = [(1, "1", "1 - X", "R$ 1", "29/2/2024 7:00"), (2, "1", "1 - X", "R$ 1", "28/02/2025 07:00")]
    con = migrar(banco_antigo(viagens, [("1", "comum")]))
    assert [r[0] for r in con.execute("SELECT momento FROM viagens ORDER BY id")] == [
        "2024-02-29 07:00", "2025-02-28 07:00"]


def foto(con):
    return (sorted(con.execute("SELECT type, name, sql FROM sqlite_master")),
            list(con.execute("SELECT name FROM sqlite_temp_master")),
            list(con.execute("SELECT * FROM cartoes ORDER BY numero")),
            list(con.execute("SELECT * FROM viagens ORDER BY id")))


def test_data_inexistente_falha_e_rollback_restaura_tudo():
    for data in ("31/2/2026", "29/02/2025", "31/4/2026", "31/06/2026", "0/1/2026", "1/13/2026"):
        viagens = VIAGENS + [(99, "5555", "999 - Nova", "R$ 1", f"{data} 10:00")]
        con = banco_antigo(viagens)
        antes = foto(con)
        with pytest.raises(sqlite3.Error):
            migrar(con)
        con.rollback()
        assert foto(con) == antes, data


def test_data_inexistente_no_meio_de_banco_grande_tambem_aborta():
    viagens = [(i, f"{i % 50:04d}", f"{i % 7} - L{i % 7}", "R$ 4,50", f"{1 + i % 28}/{1 + i % 12}/2026 {i % 24}:00")
               for i in range(1, 2001)]
    viagens[1234] = (1235, "0001", "1 - L1", "R$ 4,50", "30/2/2026 10:00")
    con = banco_antigo(viagens)
    antes = foto(con)
    with pytest.raises(sqlite3.Error):
        migrar(con)
    con.rollback()
    assert foto(con) == antes
    assert list(con.execute("SELECT count(*) FROM viagens")) == [(2000,)]
