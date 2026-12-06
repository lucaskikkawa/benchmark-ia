import random
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path

import pytest

AQUI = Path(__file__).resolve().parent
TRABALHO = AQUI.parent
COLUNAS = {
    "artilheiros": ["jogador", "time", "gols"],
    "classificacao": ["time", "pontos", "jogos", "vitorias", "saldo"],
    "artilheiro_por_time": ["time", "jogador", "gols"],
    "pontos_acumulados": ["time", "rodada", "pontos", "acumulado"],
}

# ---- dados ------------------------------------------------------------------

BASE = {
    "times": [(1, "Bahia", "Salvador"), (2, "América", "Natal"), (3, "Coritiba", "Curitiba"),
              (4, "Ypiranga", "Erechim"), (5, "bahia FC", "Salvador")],
    "jogadores": [(1, "Rui", 1), (2, "Ana", 1), (3, "Zeca", 2), (4, "Bia", 2), (5, "Caio", 3),
                  (6, "Duda", 3), (7, "Rui", 5), (8, "Eli", 4)],
    # rodada, mandante, visitante, gols
    "partidas": [(1, 1, 1, 2, 2, 1), (2, 1, 3, 5, 1, 1), (3, 2, 2, 3, 0, 3), (4, 2, 5, 1, 0, 0),
                 (5, 3, 1, 3, None, None), (6, 3, 2, 5, 4, 1)],
    "gols": [(1, 1, 1, 10, 0), (2, 1, 2, 30, 0), (3, 1, 3, 50, 0),
             (4, 2, 6, 5, 0), (5, 2, 7, 80, 0),
             (6, 3, 5, 1, 0), (7, 3, 6, 2, 0), (8, 3, 4, 3, 1),
             (9, 6, 3, 10, 0), (10, 6, 4, 20, 0), (11, 6, 3, 30, 0), (12, 6, 7, 40, 1), (13, 6, 4, 60, 0)],
}


def dados_aleatorios(seed):
    rng = random.Random(seed)
    nomes_times = ["Alvorada", "Bangu", "Cruzeiro", "Douradense", "Esportivo", "Ferroviário", "Grêmio Sul", "Itabuna"]
    times = [(i + 1, n, "Cidade") for i, n in enumerate(nomes_times)]
    nomes = ["Ana", "Bruno", "Carla", "Davi", "Edu", "Fábio", "Gil", "Hugo", "Iara"]
    jogadores = []
    for t in times[:-1]:  # último time sem jogadores
        for nome in rng.sample(nomes, rng.randint(1, 5)):
            jogadores.append((len(jogadores) + 1, nome, t[0]))
    partidas, gols = [], []
    ids = [t[0] for t in times]
    for rodada in range(1, 9):
        rng.shuffle(ids)
        for a, b in zip(ids[0::2], ids[1::2]):
            if rng.random() < 0.15:
                partidas.append((len(partidas) + 1, rodada, a, b, None, None))
                continue
            gm, gv = rng.randint(0, 4), rng.randint(0, 4)
            pid = len(partidas) + 1
            partidas.append((pid, rodada, a, b, gm, gv))
            for time_marcou, adversario, n in ((a, b, gm), (b, a, gv)):
                for _ in range(n):
                    proprios = [j for j in jogadores if j[2] == time_marcou]
                    rivais = [j for j in jogadores if j[2] == adversario]
                    if rivais and (rng.random() < 0.1 or not proprios):
                        gols.append((len(gols) + 1, pid, rng.choice(rivais)[0], rng.randint(1, 90), 1))
                    elif proprios:
                        gols.append((len(gols) + 1, pid, rng.choice(proprios)[0], rng.randint(1, 90), 0))
    return {"times": times, "jogadores": jogadores, "partidas": partidas, "gols": gols}


def criar_banco(dados):
    con = sqlite3.connect(":memory:")
    con.executescript((AQUI / "esquema.sql").read_text(encoding="utf-8"))
    con.executemany("INSERT INTO times VALUES (?, ?, ?)", dados["times"])
    con.executemany("INSERT INTO jogadores VALUES (?, ?, ?)", dados["jogadores"])
    con.executemany("INSERT INTO partidas VALUES (?, ?, ?, ?, ?, ?)", dados["partidas"])
    con.executemany("INSERT INTO gols VALUES (?, ?, ?, ?, ?)", dados["gols"])
    return con


def executar(nome, dados):
    sql = (TRABALHO / "consultas" / f"{nome}.sql").read_text(encoding="utf-8")
    con = criar_banco(dados)
    cur = con.execute(sql.strip().rstrip(";"))
    colunas = [d[0] for d in cur.description]
    return colunas, [tuple(r) for r in cur.fetchall()]


# ---- oráculos em Python ---------------------------------------------------------

def nome_time(dados):
    return {t[0]: t[1] for t in dados["times"]}


def gols_validos(dados):
    return Counter(g[2] for g in dados["gols"] if g[4] == 0)


def oraculo_artilheiros(dados):
    times = nome_time(dados)
    jog = {j[0]: j for j in dados["jogadores"]}
    linhas = [(jog[jid][1], times[jog[jid][2]], n) for jid, n in gols_validos(dados).items()]
    return sorted(linhas, key=lambda r: (-r[2], r[0], r[1]))


def resultados(dados):
    for _, rodada, m, v, gm, gv in dados["partidas"]:
        if gm is None:
            continue
        yield m, rodada, gm, gv
        yield v, rodada, gv, gm


def pontos(pro, contra):
    return 3 if pro > contra else 1 if pro == contra else 0


def oraculo_classificacao(dados):
    tab = {t[0]: [0, 0, 0, 0] for t in dados["times"]}
    for tid, _, pro, contra in resultados(dados):
        tab[tid][0] += pontos(pro, contra)
        tab[tid][1] += 1
        tab[tid][2] += pro > contra
        tab[tid][3] += pro - contra
    times = nome_time(dados)
    linhas = [(times[tid], p, j, v, s) for tid, (p, j, v, s) in tab.items()]
    return sorted(linhas, key=lambda r: (-r[1], -r[3], -r[4], r[0]))


def oraculo_artilheiro_por_time(dados):
    jog = {j[0]: j for j in dados["jogadores"]}
    por_time = defaultdict(list)
    for jid, n in gols_validos(dados).items():
        por_time[jog[jid][2]].append((-n, jog[jid][1]))
    times = nome_time(dados)
    linhas = [(times[tid], min(c)[1], -min(c)[0]) for tid, c in por_time.items()]
    return sorted(linhas)


def oraculo_pontos_acumulados(dados):
    por_time = defaultdict(list)
    for tid, rodada, pro, contra in resultados(dados):
        por_time[tid].append((rodada, pontos(pro, contra)))
    times = nome_time(dados)
    linhas = []
    for tid, lista in por_time.items():
        acc = 0
        for rodada, p in sorted(lista):
            acc += p
            linhas.append((times[tid], rodada, p, acc))
    return sorted(linhas, key=lambda r: (r[0], r[1]))


ORACULOS = {
    "artilheiros": oraculo_artilheiros,
    "classificacao": oraculo_classificacao,
    "artilheiro_por_time": oraculo_artilheiro_por_time,
    "pontos_acumulados": oraculo_pontos_acumulados,
}

# ---- testes -------------------------------------------------------------------


def test_nomes_das_colunas():
    for nome, esperadas in COLUNAS.items():
        colunas, _ = executar(nome, BASE)
        assert [c.lower() for c in colunas] == esperadas, nome


def test_artilheiros_base():
    # gol contra (Bia, Rui do bahia FC) não conta; Rui aparece duas vezes (times diferentes)
    _, linhas = executar("artilheiros", BASE)
    assert linhas == [("Zeca", "América", 3), ("Bia", "América", 2), ("Duda", "Coritiba", 2),
                      ("Ana", "Bahia", 1), ("Caio", "Coritiba", 1), ("Rui", "Bahia", 1), ("Rui", "bahia FC", 1)]


def test_classificacao_base():
    # partida 5 não realizada; Ypiranga sem jogos aparece zerado
    _, linhas = executar("classificacao", BASE)
    assert linhas == [
        ("Coritiba", 4, 2, 1, 3),
        ("Bahia", 4, 2, 1, 1),
        ("América", 3, 3, 1, -1),
        ("bahia FC", 2, 3, 0, -3),
        ("Ypiranga", 0, 0, 0, 0),
    ]


def test_artilheiro_por_time_base():
    # Coritiba: Duda (2) > Caio (1); Bahia: Ana e Rui com 1 -> Ana; Ypiranga sem gols não aparece
    _, linhas = executar("artilheiro_por_time", BASE)
    assert linhas == [("América", "Zeca", 3), ("Bahia", "Ana", 1), ("Coritiba", "Duda", 2), ("bahia FC", "Rui", 1)]


def test_pontos_acumulados_base():
    _, linhas = executar("pontos_acumulados", BASE)
    assert linhas == [
        ("América", 1, 0, 0), ("América", 2, 0, 0), ("América", 3, 3, 3),
        ("Bahia", 1, 3, 3), ("Bahia", 2, 1, 4),
        ("Coritiba", 1, 1, 1), ("Coritiba", 2, 3, 4),
        ("bahia FC", 1, 1, 1), ("bahia FC", 2, 1, 2), ("bahia FC", 3, 0, 2),
    ]


@pytest.mark.parametrize("nome", list(COLUNAS))
def test_dados_aleatorios(nome):
    for seed in (1, 2, 3):
        dados = dados_aleatorios(seed)
        _, linhas = executar(nome, dados)
        assert linhas == ORACULOS[nome](dados), (nome, seed)


def test_so_partidas_nao_realizadas_e_so_gols_contra():
    dados = {
        "times": [(1, "Beta", "C1"), (2, "Alfa", "C2")],
        "jogadores": [(1, "Leo", 1), (2, "Mia", 2)],
        "partidas": [(1, 1, 1, 2, None, None), (2, 2, 1, 2, 1, 0)],
        "gols": [(1, 2, 2, 15, 1)],  # apenas gol contra
    }
    assert executar("artilheiros", dados)[1] == []
    assert executar("artilheiro_por_time", dados)[1] == []
    assert executar("classificacao", dados)[1] == [("Beta", 3, 1, 1, 1), ("Alfa", 0, 1, 0, -1)]
    assert executar("pontos_acumulados", dados)[1] == [("Alfa", 2, 0, 0), ("Beta", 2, 3, 3)]
