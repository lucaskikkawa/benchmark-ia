import random
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path

import pytest

AQUI = Path(__file__).resolve().parent
TRABALHO = AQUI.parent
COLUNAS = ["posicao", "time", "pontos", "jogos", "aproveitamento", "artilheiro", "gols_artilheiro", "forma"]

# ---- dados (versão 1 do esquema) -------------------------------------------------

BASE = {
    "times": [(1, "Bahia", "Salvador"), (2, "América", "Natal"), (3, "Coritiba", "Curitiba"),
              (4, "Ypiranga", "Erechim"), (5, "bahia FC", "Salvador"), (6, "Zeta", "Zurique")],
    "jogadores": [(1, "Rui", 1), (2, "Ana", 1), (3, "Zeca", 2), (4, "Bia", 2), (5, "Caio", 3),
                  (6, "Duda", 3), (7, "Rui", 5), (8, "Eli", 4)],
    # id, rodada, mandante, visitante, placar
    "partidas": [(1, 1, 1, 2, "2x1"), (2, 1, 3, 5, "1x1"), (3, 2, 2, 3, "0x3"), (4, 2, 5, 1, "WO-M"),
                 (5, 3, 1, 3, None), (6, 3, 2, 4, "4x1"), (7, 4, 4, 1, "WO-V"), (8, 4, 3, 5, "0x0"),
                 (9, 5, 1, 2, "1x1")],
    # id, partida, jogador, minuto, contra
    "gols": [(1, 1, 1, 10, 0), (2, 1, 1, 30, 0), (3, 1, 3, 50, 0), (4, 2, 5, 5, 0), (5, 2, 7, 80, 0),
             (6, 3, 5, 1, 0), (7, 3, 6, 2, 0), (8, 3, 6, 3, 0), (9, 4, 7, 10, 0), (10, 4, 1, 20, 0),
             (11, 6, 3, 10, 0), (12, 6, 3, 20, 0), (13, 6, 4, 30, 0), (14, 6, 4, 40, 0), (15, 6, 8, 60, 0),
             (16, 7, 8, 10, 0), (17, 7, 8, 20, 0), (18, 9, 4, 10, 1), (19, 9, 3, 70, 0)],
    "punicoes": [(1, 1, 2, "escalação irregular")],
}

RELATORIO_BASE = [
    (1, "Bahia", 5, 4, 58, "Rui", 2, "VDE"),
    (2, "Coritiba", 5, 3, 56, "Caio", 2, "EVE"),
    (3, "América", 4, 4, 33, "Zeca", 4, "DVE"),
    (4, "Ypiranga", 3, 2, 50, "Eli", 1, "DV"),
    (5, "bahia FC", 2, 3, 22, "Rui", 1, "EDE"),
    (6, "Zeta", 0, 0, None, None, None, None),
]


def dados_aleatorios(seed, p_wo=0.12, p_nulo=0.12, max_gols=4, punicoes=3):
    rng = random.Random(seed)
    nomes_times = ["Alvorada", "Bangu", "Cruzeiro", "Douradense", "Esportivo", "Ferroviário", "Grêmio Sul", "itabuna"]
    times = [(i + 1, n, "Cidade") for i, n in enumerate(nomes_times)]
    nomes = ["Ana", "Bruno", "Carla", "Davi", "Edu", "Fábio", "Gil", "Hugo", "Iara"]
    jogadores = []
    for t in times[:-1]:  # último time sem jogadores
        for nome in rng.sample(nomes, rng.randint(1, 5)):
            jogadores.append((len(jogadores) + 1, nome, t[0]))
    partidas, gols = [], []
    ids = [t[0] for t in times]
    rodadas = list(range(1, 11))
    rng.shuffle(rodadas)  # ids das partidas fora da ordem das rodadas
    for rodada in rodadas:
        rng.shuffle(ids)
        for a, b in zip(ids[0::2], ids[1::2]):
            pid = len(partidas) + 1
            sorteio = rng.random()
            if sorteio < p_nulo:
                partidas.append((pid, rodada, a, b, None))
                continue
            gm, gv = rng.randint(0, max_gols), rng.randint(0, max_gols)
            if sorteio < p_nulo + p_wo:
                partidas.append((pid, rodada, a, b, rng.choice(["WO-M", "WO-V"])))
            else:
                partidas.append((pid, rodada, a, b, f"{gm}x{gv}"))
            for marcou, adversario, n in ((a, b, gm), (b, a, gv)):
                proprios = [j for j in jogadores if j[2] == marcou]
                rivais = [j for j in jogadores if j[2] == adversario]
                for _ in range(n):
                    if rivais and (rng.random() < 0.1 or not proprios):
                        gols.append((len(gols) + 1, pid, rng.choice(rivais)[0], rng.randint(1, 90), 1))
                    elif proprios:
                        gols.append((len(gols) + 1, pid, rng.choice(proprios)[0], rng.randint(1, 90), 0))
    pun = [(i + 1, rng.choice(ids), rng.randint(1, 4), "motivo") for i in range(punicoes)]
    return {"times": times, "jogadores": jogadores, "partidas": partidas, "gols": gols, "punicoes": pun}


# ---- execução dos arquivos do candidato ------------------------------------------

def ler(nome):
    return (TRABALHO / nome).read_text(encoding="utf-8")


def banco_v1(dados):
    con = sqlite3.connect(":memory:")
    con.executescript((AQUI / "esquema.sql").read_text(encoding="utf-8"))
    con.executemany("INSERT INTO times VALUES (?, ?, ?)", dados["times"])
    con.executemany("INSERT INTO jogadores VALUES (?, ?, ?)", dados["jogadores"])
    con.executemany("INSERT INTO partidas VALUES (?, ?, ?, ?, ?)", dados["partidas"])
    con.executemany("INSERT INTO gols VALUES (?, ?, ?, ?, ?)", dados["gols"])
    return con


def migrar(con, origem="solucao"):
    con.executescript(ler("migracao.sql") if origem == "solucao" else (AQUI / "ref_migracao.sql").read_text(encoding="utf-8"))
    return con


def preparar(dados, migracao="solucao", views="solucao"):
    """esquema v1 + dados + migração + punições + views.

    Nos testes de uma etapa, as etapas anteriores vêm da referência (ref_*.sql), para um erro
    numa etapa não derrubar os testes das outras; nos testes de integração, tudo é da solução.
    """
    con = migrar(banco_v1(dados), migracao)
    con.executemany("INSERT INTO punicoes VALUES (?, ?, ?, ?)", dados.get("punicoes", []))
    con.commit()
    con.executescript(ler("views.sql") if views == "solucao" else (AQUI / "ref_views.sql").read_text(encoding="utf-8"))
    return con


def ref(dados):
    """Migração e views da referência: para testar relatorio.sql e artilharia.sql isolados."""
    return preparar(dados, migracao="referencia", views="referencia")


def relatorio(con):
    cur = con.execute(ler("relatorio.sql").strip().rstrip(";"))
    assert [d[0] for d in cur.description] == COLUNAS
    return [tuple(r) for r in cur.fetchall()]


def consultar(con, sql):
    return sorted(tuple(r) for r in con.execute(sql).fetchall())


# ---- oráculo em Python -------------------------------------------------------------

def placar_oficial(partida):
    _, _, m, v, placar = partida
    if placar is None:
        return None
    if placar == "WO-M":
        return 0, 3, m
    if placar == "WO-V":
        return 3, 0, v
    a, b = placar.split("x")
    return int(a), int(b), None


def oraculo_jogos(dados):
    linhas = []
    for p in dados["partidas"]:
        oficial = placar_oficial(p)
        if oficial is None:
            continue
        gm, gv, _ = oficial
        for tid, pro, contra in ((p[2], gm, gv), (p[3], gv, gm)):
            linhas.append((tid, p[0], p[1], pro, contra, 3 if pro > contra else 1 if pro == contra else 0))
    return sorted(linhas)


def oraculo_artilharia(dados):
    com_wo = {p[0] for p in dados["partidas"] if p[4] in ("WO-M", "WO-V")}
    time_de = {j[0]: j[2] for j in dados["jogadores"]}
    cont = Counter(g[2] for g in dados["gols"] if g[4] == 0 and g[1] not in com_wo)
    return sorted((jid, time_de[jid], n) for jid, n in cont.items())


def oraculo_classificacao(dados):
    tab = {t[0]: [0, 0, 0, 0, 0] for t in dados["times"]}  # pontos, jogos, vitorias, saldo, gols_pro
    for tid, _, _, pro, contra, pts in oraculo_jogos(dados):
        tab[tid][0] += pts
        tab[tid][1] += 1
        tab[tid][2] += pro > contra
        tab[tid][3] += pro - contra
        tab[tid][4] += pro
    for _, tid, pts, _ in dados.get("punicoes", []):
        tab[tid][0] -= pts
    chave = {tid: (v[0], v[2], v[3], v[4]) for tid, v in tab.items()}
    return sorted((1 + sum(chave[o] > chave[tid] for o in tab), tid, *v) for tid, v in tab.items())


def oraculo_relatorio(dados):
    nomes = {t[0]: t[1] for t in dados["times"]}
    jogador = {j[0]: j[1] for j in dados["jogadores"]}
    por_time = defaultdict(list)
    for tid, _, rodada, _, _, pts in oraculo_jogos(dados):
        por_time[tid].append((rodada, pts))
    melhores = defaultdict(list)
    for jid, tid, n in oraculo_artilharia(dados):
        melhores[tid].append((-n, jogador[jid]))
    linhas = []
    for posicao, tid, pontos, jogos, *_ in oraculo_classificacao(dados):
        jogos_t = sorted(por_time[tid])
        campo = sum(p for _, p in jogos_t)
        aprov = (200 * campo + 3 * jogos) // (6 * jogos) if jogos else None
        forma = "".join({3: "V", 1: "E", 0: "D"}[p] for _, p in jogos_t[-3:]) or None
        art = min(melhores[tid]) if melhores[tid] else None
        linhas.append((posicao, nomes[tid], pontos, jogos, aprov, art and art[1], art and -art[0], forma))
    return sorted(linhas, key=lambda r: (r[0], r[1]))


# ---- contratos: migração e views ---------------------------------------------------

def test_migracao_estrutura():
    con = migrar(banco_v1(BASE))
    assert [r[1] for r in con.execute("PRAGMA table_info(partidas)")] == [
        "id", "rodada", "mandante_id", "visitante_id", "gols_mandante", "gols_visitante", "wo"]
    assert [r[1] for r in con.execute("PRAGMA table_info(punicoes)")] == ["id", "time_id", "pontos", "motivo"]
    assert con.execute("SELECT COUNT(*) FROM partidas").fetchone()[0] == len(BASE["partidas"])


def test_migracao_converte_placares():
    dados = dict(BASE, partidas=[(1, 1, 1, 2, "2x1"), (2, 1, 3, 4, "10x0"), (3, 2, 2, 1, "0x12"),
                                 (4, 2, 4, 3, "WO-M"), (5, 3, 1, 3, "WO-V"), (6, 3, 2, 4, None),
                                 (7, 4, 5, 6, "13x11")], gols=[])
    con = migrar(banco_v1(dados))
    assert consultar(con, "SELECT * FROM partidas") == [
        (1, 1, 1, 2, 2, 1, None), (2, 1, 3, 4, 10, 0, None), (3, 2, 2, 1, 0, 12, None),
        (4, 2, 4, 3, 0, 3, 4), (5, 3, 1, 3, 3, 0, 3), (6, 3, 2, 4, None, None, None),
        (7, 4, 5, 6, 13, 11, None)]
    tipos = {r[0] for r in con.execute("SELECT typeof(gols_mandante) FROM partidas WHERE gols_mandante IS NOT NULL")}
    assert tipos == {"integer"}


def test_punicoes_restricoes():
    con = migrar(banco_v1(BASE))
    con.execute("INSERT INTO punicoes (time_id, pontos, motivo) VALUES (1, 3, 'ok')")
    for valores in [(1, 0, "zero"), (1, -2, "negativo"), (1, 2, None), (1, None, "x")]:
        with pytest.raises(sqlite3.IntegrityError):
            con.execute("INSERT INTO punicoes (time_id, pontos, motivo) VALUES (?, ?, ?)", valores)


def test_views_existem_e_v_jogos():
    con = preparar(BASE, migracao="referencia")
    tipos = dict(con.execute(
        "SELECT name, type FROM sqlite_master WHERE name IN ('v_jogos', 'v_artilharia', 'v_classificacao')"
    ))
    assert tipos == {"v_jogos": "view", "v_artilharia": "view", "v_classificacao": "view"}
    assert consultar(con, "SELECT time_id, partida_id, rodada, gols_pro, gols_contra, pontos FROM v_jogos") \
        == oraculo_jogos(BASE)


def test_v_artilharia():
    for dados in (BASE, dados_aleatorios(5)):
        con = preparar(dados, migracao="referencia")
        assert consultar(con, "SELECT jogador_id, time_id, gols FROM v_artilharia") == oraculo_artilharia(dados)


def test_v_classificacao():
    for dados in (BASE, dados_aleatorios(11, punicoes=6)):
        con = preparar(dados, migracao="referencia")
        sql = "SELECT posicao, time_id, pontos, jogos, vitorias, saldo, gols_pro FROM v_classificacao"
        assert consultar(con, sql) == oraculo_classificacao(dados)


# ---- integração: esquema v1 -> migração -> views -> relatório (tudo da solução) -------------

def test_relatorio_base():
    assert relatorio(preparar(BASE)) == RELATORIO_BASE


def test_relatorio_aleatorio_padrao():
    dados = dados_aleatorios(1)
    assert relatorio(preparar(dados)) == oraculo_relatorio(dados)


def test_relatorio_aleatorio_muitos_wo():
    dados = dados_aleatorios(7, p_wo=0.45, p_nulo=0.05)
    assert relatorio(preparar(dados)) == oraculo_relatorio(dados)


def test_relatorio_aleatorio_placares_altos_e_punicoes():
    dados = dados_aleatorios(42, max_gols=14, punicoes=10)
    assert relatorio(preparar(dados)) == oraculo_relatorio(dados)


def test_relatorio_punicao_inserida_depois_das_views():
    con = preparar(BASE)
    con.execute("INSERT INTO punicoes (time_id, pontos, motivo) VALUES (2, 5, 'a'), (2, 1, 'b'), (3, 1, 'c')")
    linhas = {r[1]: r for r in relatorio(con)}
    assert linhas["América"][:5] == (6, "América", -2, 4, 33)      # aproveitamento ignora punição
    assert linhas["Coritiba"][:3] == (2, "Coritiba", 4)
    assert linhas["Bahia"][0] == 1
    assert linhas["Zeta"][:3] == (5, "Zeta", 0)


def test_relatorio_reflete_partidas_inseridas_depois_das_views():
    con = preparar(BASE)
    con.execute("INSERT INTO partidas VALUES (10, 6, 6, 1, 2, 0, NULL)")
    con.execute("INSERT INTO jogadores VALUES (9, 'Zé', 6)")
    con.execute("INSERT INTO gols VALUES (20, 10, 9, 5, 0), (21, 10, 9, 9, 0)")
    linhas = {r[1]: r for r in relatorio(con)}
    assert linhas["Zeta"][2:] == (3, 1, 100, "Zé", 2, "V")
    assert linhas["Bahia"][2:] == (5, 5, 47, "Rui", 2, "DED")


# ---- etapa: relatorio.sql (sobre migração e views da referência) ---------------------------

def test_relatorio_wo_placar_oficial_e_gols_ignorados():
    dados = {
        "times": [(1, "Alfa", "x"), (2, "Beta", "x")],
        "jogadores": [(1, "Ana", 1), (2, "Bob", 2)],
        "partidas": [(1, 1, 1, 2, "WO-M"), (2, 2, 2, 1, "WO-M"), (3, 3, 1, 2, "1x0")],
        "gols": [(1, 1, 1, 10, 0), (2, 1, 1, 20, 0), (3, 2, 2, 5, 0), (4, 3, 1, 7, 0)],
        "punicoes": [],
    }
    assert relatorio(ref(dados)) == [
        (1, "Alfa", 6, 3, 67, "Ana", 1, "DVV"),
        (2, "Beta", 3, 3, 33, None, None, "VDD"),
    ]


def test_relatorio_forma_por_rodada():
    dados = {
        "times": [(1, "Alfa", "x"), (2, "Beta", "x"), (3, "Gama", "x")],
        "jogadores": [],
        # ids fora da ordem de rodada; partida não realizada no meio
        "partidas": [(1, 5, 1, 2, "0x1"), (2, 1, 1, 2, "3x0"), (3, 3, 1, 3, None), (4, 2, 2, 1, "2x2"),
                     (5, 4, 3, 1, "0x4"), (6, 6, 2, 3, "1x1")],
        "gols": [],
        "punicoes": [],
    }
    linhas = {r[1]: r for r in relatorio(ref(dados))}
    assert linhas["Alfa"][-1] == "EVD"
    assert linhas["Beta"][-1] == "EVE"
    assert linhas["Gama"][-1] == "DE"


def test_relatorio_aproveitamento_arredondado():
    times = [(1, "A", "x"), (2, "B", "x"), (3, "C", "x"), (4, "D", "x")]
    # A: 3 pontos em 8 jogos (12,5 -> 13); B: 1 em 2 (16,67 -> 17); C: 2 em 3 (22,2 -> 22)
    partidas = [(1, 1, 1, 3, "1x0")] + [(i, i, 1, 4, "0x1") for i in range(2, 9)]
    partidas += [(9, 9, 2, 3, "0x0"), (10, 10, 2, 4, "0x1"), (11, 11, 3, 4, "2x2")]
    dados = {"times": times, "jogadores": [], "partidas": partidas, "gols": [], "punicoes": []}
    aprov = {r[1]: r[4] for r in relatorio(ref(dados))}
    assert (aprov["A"], aprov["B"], aprov["C"]) == (13, 17, 22)
    assert aprov == {r[1]: r[4] for r in oraculo_relatorio(dados)}


def test_relatorio_artilheiro_empate_homonimos_e_gol_contra():
    dados = {
        "times": [(1, "Alfa", "x"), (2, "Beta", "x")],
        "jogadores": [(1, "Rui", 1), (2, "Bia", 1), (3, "Rui", 2), (4, "Ana", 2)],
        "partidas": [(1, 1, 1, 2, "3x2"), (2, 2, 2, 1, "1x2")],
        # Alfa: Rui 2, Bia 2 (+1 gol contra de Ana); Beta: Rui 2, Ana 1 (o gol contra não conta)
        "gols": [(1, 1, 1, 1, 0), (2, 1, 2, 2, 0), (3, 1, 4, 3, 1), (4, 1, 3, 4, 0), (5, 1, 3, 5, 0),
                 (6, 2, 2, 6, 0), (7, 2, 1, 7, 0), (8, 2, 4, 8, 0)],
        "punicoes": [],
    }
    linhas = {r[1]: r for r in relatorio(ref(dados))}
    assert linhas["Alfa"][5:7] == ("Bia", 2)
    assert linhas["Beta"][5:7] == ("Rui", 2)


def test_relatorio_empates_de_posicao():
    times = [(1, "Delta", "x"), (2, "alfa", "x"), (3, "Beta", "x"), (4, "Ceará", "x"), (5, "Épsilon", "x")]
    # Delta e alfa idênticos (2 vitórias por 1x0); Beta 6 pontos com saldo maior; Ceará e Épsilon idênticos
    partidas = [(1, 1, 1, 4, "1x0"), (2, 2, 1, 5, "1x0"), (3, 1, 2, 5, "1x0"), (4, 2, 2, 4, "1x0"),
                (5, 3, 3, 4, "2x0"), (6, 4, 3, 5, "2x0")]
    dados = {"times": times, "jogadores": [], "partidas": partidas, "gols": [], "punicoes": []}
    assert [r[:4] for r in relatorio(ref(dados))] == [
        (1, "Beta", 6, 2), (2, "Delta", 6, 2), (2, "alfa", 6, 2), (4, "Ceará", 0, 3), (4, "Épsilon", 0, 3)]


def test_relatorio_sem_partidas_realizadas():
    dados = {"times": [(1, "Zulu", "x"), (2, "Alfa", "x")], "jogadores": [(1, "Ana", 1)],
             "partidas": [(1, 1, 1, 2, None)], "gols": [], "punicoes": [(1, 1, 1, "multa")]}
    assert relatorio(ref(dados)) == [
        (1, "Alfa", 0, 0, None, None, None, None),
        (2, "Zulu", -1, 0, None, None, None, None),
    ]


# ---- etapa: artilharia.sql (sobre migração e views da referência) ------------------------

COLUNAS_ART = ["posicao", "jogador", "time", "gols", "participacao"]


def artilharia(con):
    cur = con.execute(ler("artilharia.sql").strip().rstrip(";"))
    assert [d[0] for d in cur.description] == COLUNAS_ART
    return [tuple(r) for r in cur.fetchall()]


def oraculo_artilharia_ranking(dados):
    nomes_t = {t[0]: t[1] for t in dados["times"]}
    jog = {j[0]: j[1] for j in dados["jogadores"]}
    linhas = oraculo_artilharia(dados)
    total = Counter()
    for _, tid, n in linhas:
        total[tid] += n
    saida = [(1 + sum(o[2] > n for o in linhas), jog[jid], nomes_t[tid], n, (200 * n + total[tid]) // (2 * total[tid]))
             for jid, tid, n in linhas]
    return sorted(saida, key=lambda r: (r[0], r[1], r[2]))


def test_artilharia_base():
    assert artilharia(ref(BASE)) == [
        (1, "Zeca", "América", 4, 67), (2, "Bia", "América", 2, 33), (2, "Caio", "Coritiba", 2, 50),
        (2, "Duda", "Coritiba", 2, 50), (2, "Rui", "Bahia", 2, 100), (6, "Eli", "Ypiranga", 1, 100),
        (6, "Rui", "bahia FC", 1, 100)]


def test_artilharia_empates_e_participacao_arredondada():
    dados = {
        "times": [(1, "Alfa", "x"), (2, "Beta", "x")],
        "jogadores": [(1, "Rui", 1), (2, "Bia", 1), (3, "Caê", 1), (4, "Rui", 2), (5, "Ana", 2)],
        "partidas": [(1, 1, 1, 2, "5x3"), (2, 2, 2, 1, "WO-V")],
        # Alfa: Rui 2, Bia 1, Caê 1 (+ gol contra de Ana); Beta: Rui 3; gols do W.O. não contam
        "gols": [(1, 1, 1, 1, 0), (2, 1, 1, 2, 0), (3, 1, 2, 3, 0), (4, 1, 5, 4, 1), (5, 1, 4, 5, 0),
                 (6, 1, 4, 6, 0), (7, 1, 4, 7, 0), (8, 2, 3, 8, 0), (9, 2, 5, 9, 0), (10, 1, 3, 10, 0)],
        "punicoes": [],
    }
    assert artilharia(ref(dados)) == [
        (1, "Rui", "Beta", 3, 100), (2, "Rui", "Alfa", 2, 50), (3, "Bia", "Alfa", 1, 25), (3, "Caê", "Alfa", 1, 25)]


def test_integracao_artilharia_aleatoria_com_cadeia_da_solucao():
    for seed in (3, 8):
        dados = dados_aleatorios(seed, p_wo=0.2)
        assert artilharia(preparar(dados)) == oraculo_artilharia_ranking(dados)
