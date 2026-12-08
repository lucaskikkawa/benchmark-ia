import json
import random
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

import disponibilidade
import painel
import ranking
import registros

RAIZ = Path(__file__).resolve().parent.parent
LIMITE_S = 3.0


# ------------------------------------------------------------ oráculos ingênuos (só para entradas pequenas)

def _tripla(e):
    return e if len(e) == 3 else (*e, 1)


def ingenuo_ativos(emprestimos, consultas):
    trip = [_tripla(e) for e in emprestimos]
    return [sum(c for i, f, c in trip if i <= d and (f is None or d < f)) for d in consultas]


def ingenuo_pico(emprestimos):
    melhor, dia_m = 0, None
    for d in sorted({e[0] for e in emprestimos}):
        t = ingenuo_ativos(emprestimos, [d])[0]
        if t > melhor:
            melhor, dia_m = t, d
    return melhor, dia_m


def ingenuo_dias_acima(emprestimos, limite, lo=-80, hi=200):
    ativos = ingenuo_ativos(emprestimos, range(lo, hi + 1))
    if ativos[-1] > limite:
        return None
    return sum(1 for a in ativos if a > limite)


def ingenuo_log(linhas):
    emp, rej = [], []
    for n, linha in enumerate(linhas, 1):
        if not linha.strip():
            continue
        c = linha.split(";")
        try:
            assert len(c) == 4
            d = c[0].strip()
            assert (d[1:] if d.startswith("-") else d).isdigit()
            b, l, ev = c[1].strip().upper(), c[2].strip().upper(), c[3].strip().upper()
            assert b and l and ev in ("S", "D")
        except AssertionError:
            rej.append(n)
            continue
        if ev == "S":
            emp.append([b, l, int(d), None])
            continue
        abertos = [e for e in emp if e[0] == b and e[1] == l and e[3] is None]
        if not abertos or abertos[0][2] > int(d):
            rej.append(n)
        else:
            abertos[0][3] = int(d)
    return [tuple(e) for e in emp], rej


def log_aleatorio(rng, n):
    linhas = []
    for _ in range(n):
        if rng.random() < 0.06:
            linhas.append(rng.choice(["", "x;y", "1;A;B;Q", "a;A;B;S", "1; ;B;S", "1;A;B;S;5", "+3;A;B;S"]))
            continue
        linhas.append(f"{rng.randint(-5, 25)};{rng.choice(['a', 'A ', 'b', ' c'])};"
                      f"{rng.choice(['l1', 'L1', 'l2', 'l3'])};{rng.choice('SDsd')}")
    return linhas


def intervalos_aleatorios(rng, n, faixa=30):
    out = []
    for _ in range(n):
        i = rng.randint(-faixa, faixa)
        r = rng.random()
        f = None if r < 0.15 else i if r < 0.25 else i + rng.randint(1, faixa)
        out.append((i, f) if rng.random() < 0.5 else (i, f, rng.randint(1, 4)))
    return out


# ------------------------------------------------------------ medição em subprocesso

GERADORES = textwrap.dedent("""
    import json, random, sys, time
    sys.path.insert(0, sys.argv[1])
    rng = random.Random(int(sys.argv[3]))
    def log_grande(n_pares, repeticoes, n_bib):
        pares = [(f"B{rng.randrange(n_bib)}", f"L{p}") for p in range(n_pares)]
        saidas = [f"{rng.randint(0, 1000)};{b};{l};S" for _ in range(repeticoes) for b, l in pares]
        devol = [f"{2000 + rng.randint(0, 10**6)};{b};{l};d" for _ in range(repeticoes) for b, l in pares]
        return saidas + devol
    def emprestimos_grandes(n, n_livros, n_bib):
        out = []
        for _ in range(n):
            i = rng.randint(-10**9, 10**9)
            out.append((f"B{rng.randrange(n_bib)}", f"L{rng.randrange(n_livros)}", i,
                        None if rng.random() < 0.1 else i + rng.randint(0, 10**8)))
        return out
""")

CASOS = {
    "registros": """
from registros import ler_log
linhas = log_grande(1000, 100, 50)
t0 = time.perf_counter(); emp, rej = ler_log(linhas)
chk = [len(emp), len(rej), sum(1 for e in emp if e[3] is None)]
""",
    "ativos": """
from disponibilidade import ativos_por_dia
emp = [(i, f) for _, _, i, f in emprestimos_grandes(200_000, 10, 10)]
consultas = [rng.randint(-10**9, 10**9) for _ in range(200_000)]
t0 = time.perf_counter(); r = ativos_por_dia(emp, consultas)
chk = [len(r), sum(r)]
""",
    "pico_acima": """
from disponibilidade import pico, dias_acima
emp = [(i, f, rng.randint(1, 5)) for _, _, i, f in emprestimos_grandes(200_000, 10, 10)]
t0 = time.perf_counter(); chk = [list(pico(emp)), dias_acima(iter(emp), 3), dias_acima(emp, 0)]
""",
    "ranking": """
from ranking import mais_emprestados, mais_tempo_emprestado, por_biblioteca
emp = emprestimos_grandes(200_000, 60_000, 20_000)
t0 = time.perf_counter()
chk = [mais_emprestados(emp, 5), mais_tempo_emprestado(emp, 0, 5), len(por_biblioteca(emp))]
""",
    "painel": """
from painel import gerar_painel
linhas = log_grande(20_000, 5, 15_000)
dias = [rng.randint(-10, 10**6) for _ in range(50_000)]
t0 = time.perf_counter(); p = gerar_painel(linhas, dias, 3, 5)
chk = [p["emprestimos"], p["pico"], len(p["bibliotecas"]), sum(p["ativos"])]
""",
}


def medir(caso, seed=7, limite=LIMITE_S):
    codigo = GERADORES + textwrap.dedent(CASOS[caso]) + "\nprint(json.dumps({'t': time.perf_counter() - t0, 'chk': chk}))\n"
    try:
        p = subprocess.run([sys.executable, "-c", codigo, str(RAIZ), caso, str(seed)],
                           capture_output=True, text=True, timeout=30)
    except subprocess.TimeoutExpired:
        pytest.fail("timeout (muito lento)")
    assert p.returncode == 0, p.stderr[-2000:]
    r = json.loads(p.stdout)
    assert r["t"] < limite, f"{caso}: {r['t']:.2f}s"
    return r["chk"]


# ------------------------------------------------------------ etapas isoladas: corretude

def test_registros_fifo_normalizacao_e_rejeicoes():
    linhas = ["1;Centro;L1;S", "2; centro ;l1 ;s", "", "5;CENTRO;L1;D", "4;Norte;L1;S", "3;NORTE;L1;D",
              "6;centro;l1;D", "7;centro;l1;D", "x;centro;l1;S", "-2;Sul;L9;S", "8;Sul;;S", "9;Sul;L9;X;1"]
    assert registros.ler_log(linhas) == ([("CENTRO", "L1", 1, 5), ("CENTRO", "L1", 2, 6), ("NORTE", "L1", 4, None),
                                ("SUL", "L9", -2, None)], [6, 8, 9, 11, 12])


def test_registros_compara_com_ingenuo():
    rng = random.Random(3)
    for _ in range(400):
        linhas = log_aleatorio(rng, rng.randint(0, 30))
        assert registros.ler_log(linhas) == ingenuo_log(linhas), linhas
    assert registros.ler_log(iter(["1;a;b;S", "3;a;b;D"])) == ([("A", "B", 1, 3)], [])


def test_disponibilidade_exemplos_e_bordas():
    emp = [(1, 5), (3, None, 2), (5, 5), (5, 8)]
    assert disponibilidade.ativos_por_dia(emp, [0, 1, 3, 5, 7, 8, 100, 3]) == [0, 1, 3, 3, 3, 2, 2, 3]
    assert disponibilidade.pico(emp) == (3, 3)
    assert disponibilidade.pico([(0, 5), (5, 10)]) == (1, 0)
    assert disponibilidade.pico([]) == (0, None) and disponibilidade.pico([(4, 4)]) == (0, None)
    assert disponibilidade.dias_acima(emp, 1) is None
    assert disponibilidade.dias_acima([(0, 10), (5, 15)], 1) == 5
    assert disponibilidade.dias_acima([], 0) == 0
    with pytest.raises(ValueError):
        disponibilidade.dias_acima(emp, -1)


def test_disponibilidade_validacao_e_gerador():
    for ruim in ([(5, 4)], [(1, 2, 0)], [(1, 2, True)], [(1, 2, 1.0)]):
        with pytest.raises(ValueError):
            disponibilidade.ativos_por_dia(ruim, [])
        with pytest.raises(ValueError):
            disponibilidade.pico(ruim)
    gerador = (e for e in [(0, 3), (1, None, 2)])
    assert disponibilidade.ativos_por_dia(gerador, [2, 5]) == [3, 2]
    lista = [(0, 3), (1, None, 2)]
    disponibilidade.ativos_por_dia(lista, [1])
    assert lista == [(0, 3), (1, None, 2)]


def test_disponibilidade_compara_com_ingenuo():
    rng = random.Random(5)
    for _ in range(300):
        emp = intervalos_aleatorios(rng, rng.randint(0, 25))
        consultas = [rng.randint(-40, 70) for _ in range(20)]
        assert disponibilidade.ativos_por_dia(emp, consultas) == ingenuo_ativos(emp, consultas)
        assert disponibilidade.pico(emp) == ingenuo_pico(emp)
        limite = rng.randint(0, 6)
        assert disponibilidade.dias_acima(emp, limite) == ingenuo_dias_acima(emp, limite)


def test_ranking_com_entradas_fixas():
    emp = [("A", "L2", 0, 10), ("B", "L1", 5, None), ("A", "L1", 0, 2), ("C", "L3", 20, 30), ("A", "L2", 8, 9),
           ("B", "L3", 1, 4)]
    assert ranking.mais_emprestados(emp, 2) == [("L1", 2), ("L2", 2)]
    assert ranking.mais_emprestados(emp, 10) == [("L1", 2), ("L2", 2), ("L3", 2)]
    assert ranking.mais_emprestados(emp, 0) == []
    assert ranking.mais_tempo_emprestado(emp, 12, 3) == [("L2", 11), ("L1", 9), ("L3", 3)]
    assert ranking.mais_tempo_emprestado(emp, 3, 3) == [("L2", 3), ("L1", 2), ("L3", 2)]
    for f in (lambda: ranking.mais_emprestados(emp, -1), lambda: ranking.mais_tempo_emprestado(emp, 0, -1)):
        with pytest.raises(ValueError):
            f()


def test_ranking_por_biblioteca():
    emp = [("A", "L2", 0, 10), ("B", "L1", 5, None), ("A", "L2", 0, None), ("A", "L1", 3, 4)]
    assert ranking.por_biblioteca(emp) == {"A": {"total": 3, "abertos": 1, "livros": 2},
                                   "B": {"total": 1, "abertos": 1, "livros": 1}}
    assert ranking.por_biblioteca([]) == {}


# ------------------------------------------------------------ etapas isoladas: desempenho

def test_desempenho_registros():
    assert medir("registros") == [100_000, 0, 0]


def test_desempenho_ativos_por_dia():
    assert medir("ativos")[0] == 200_000


def test_desempenho_pico_e_dias_acima():
    chk = medir("pico_acima", limite=2 * LIMITE_S)
    assert chk[0][0] > 0 and chk[2] is None


def test_desempenho_ranking():
    chk = medir("ranking")
    assert len(chk[0]) == 5 and chk[2] > 19_000


# ------------------------------------------------------------ integração

def rodar(tmp_path, linhas, *args):
    (tmp_path / "log.csv").write_text("\n".join(linhas) + "\n", encoding="utf-8")
    r = subprocess.run([sys.executable, str(RAIZ / "painel.py"), str(tmp_path / "log.csv"), *args],
                       capture_output=True, text=True, encoding="utf-8", timeout=60)
    return r.returncode, r.stdout, r.stderr


LOG = ["1;Centro;L1;S", "2;centro;L2;S", "3;Norte;L1;S", "4;CENTRO;l1;D", "6;Norte;L1;D", "6;Norte;L3;S",
       "9;centro;l2;d"]


def test_cli_painel_completo(tmp_path):
    codigo, saida, erro = rodar(tmp_path, LOG, "--dias", "0,3,4,6,10", "--limite", "1", "--top", "2")
    assert codigo == 0, erro
    assert json.loads(saida) == {
        "emprestimos": 4, "rejeitadas": [], "ativos": [0, 3, 2, 2, 1], "pico": [3, 3], "dias_acima": 7,
        "top": [["L1", 2], ["L2", 1]], "ultimo_dia": 9, "top_tempo": [["L2", 7], ["L1", 6]],
        "bibliotecas": {"CENTRO": {"total": 2, "abertos": 0, "livros": 2, "pico": [2, 2]},
                        "NORTE": {"total": 2, "abertos": 1, "livros": 2, "pico": [1, 3]}},
    }


def test_cli_rejeitadas_codigo_1_e_padroes(tmp_path):
    codigo, saida, _ = rodar(tmp_path, LOG + ["2;Sul;L1;D", "lixo", "10;Sul;L5;S"])
    assert codigo == 1
    p = json.loads(saida)
    assert p["rejeitadas"] == [8, 9]
    assert p["ativos"] == [] and p["dias_acima"] is None and len(p["top"]) == 3
    assert p["ultimo_dia"] == 10 and p["top_tempo"] == [["L2", 7], ["L1", 6], ["L3", 4]]


def test_cli_erros_codigo_2(tmp_path):
    for args in (("--dias", "1,x"), ("--top", "-1"), ("--limite", "-2")):
        codigo, saida, _ = rodar(tmp_path, LOG, *args)
        assert codigo == 2 and saida == "", args
    r = subprocess.run([sys.executable, str(RAIZ / "painel.py"), str(tmp_path / "nao.csv")],
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 2 and r.stdout == ""


def test_cli_log_vazio(tmp_path):
    codigo, saida, erro = rodar(tmp_path, ["", "  "], "--dias", "5")
    assert codigo == 0, erro
    assert json.loads(saida) == {"emprestimos": 0, "rejeitadas": [], "ativos": [0], "pico": [0, None],
                                 "dias_acima": 0, "top": [], "ultimo_dia": None, "top_tempo": [], "bibliotecas": {}}


def test_painel_compara_com_composicao_ingenua():
    rng = random.Random(9)
    for _ in range(200):
        linhas = log_aleatorio(rng, rng.randint(0, 30))
        dias = [rng.randint(-6, 27) for _ in range(6)]
        p = painel.gerar_painel(linhas, dias, 1, 2)
        emp, rej = ingenuo_log(linhas)
        intervalos = [(i, f) for _, _, i, f in emp]
        assert p["rejeitadas"] == rej
        assert p["ativos"] == ingenuo_ativos(intervalos, dias)
        assert p["pico"] == list(ingenuo_pico(intervalos))
        assert p["dias_acima"] == ingenuo_dias_acima(intervalos, 1)
        for b, r in p["bibliotecas"].items():
            assert r["pico"] == list(ingenuo_pico([(i, f) for bb, _, i, f in emp if bb == b]))


def test_desempenho_painel_integrado():
    chk = medir("painel")
    assert chk[0] == 100_000 and chk[2] > 10_000


def test_desempenho_cli_ponta_a_ponta(tmp_path):
    rng = random.Random(4)
    linhas = [f"{rng.randint(0, 1000)};B{rng.randrange(8000)};L{p};S" for p in range(60_000)]
    linhas += [f"{2000 + rng.randint(0, 10**5)};{l.split(';')[1]};{l.split(';')[2]};D" for l in linhas[:50_000]]
    dias = ",".join(str(rng.randint(0, 10**5)) for _ in range(20_000))
    (tmp_path / "dias.txt").write_text(dias, encoding="utf-8")
    codigo = textwrap.dedent("""
        import sys, time, io, contextlib
        sys.path.insert(0, sys.argv[1])
        import painel
        dias = open(sys.argv[3], encoding="utf-8").read()
        buf = io.StringIO()
        t0 = time.perf_counter()
        with contextlib.redirect_stdout(buf):
            c = painel.main([sys.argv[2], "--dias", dias, "--top", "5"])
        print(c, len(buf.getvalue()), time.perf_counter() - t0)
    """)
    (tmp_path / "log.csv").write_text("\n".join(linhas), encoding="utf-8")
    try:
        p = subprocess.run([sys.executable, "-c", codigo, str(RAIZ), str(tmp_path / "log.csv"),
                            str(tmp_path / "dias.txt")], capture_output=True, text=True, timeout=30)
    except subprocess.TimeoutExpired:
        pytest.fail("timeout (muito lento)")
    assert p.returncode == 0, p.stderr[-2000:]
    c, tamanho, t = p.stdout.split()
    assert c == "0" and int(tamanho) > 1000
    assert float(t) < LIMITE_S, t
