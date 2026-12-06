import json
import random
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

from disponibilidade import ativos_por_dia, pico

RAIZ = Path(__file__).resolve().parent.parent
LIMITE_S = 2.0


def ingenuo_ativos(emprestimos, consultas):
    return [sum(1 for i, f in emprestimos if i <= d and (f is None or d < f)) for d in consultas]


def ingenuo_pico(emprestimos):
    melhor, dia_m = 0, None
    for d in sorted({i for i, _ in emprestimos}):
        t = ingenuo_ativos(emprestimos, [d])[0]
        if t > melhor:
            melhor, dia_m = t, d
    return melhor, dia_m


def aleatorios(rng, n, faixa=30):
    out = []
    for _ in range(n):
        i = rng.randint(-faixa, faixa)
        r = rng.random()
        f = None if r < 0.15 else i if r < 0.25 else i + rng.randint(1, faixa)
        out.append((i, f))
    return out


def test_exemplo_basico():
    emp = [(1, 5), (3, None), (5, 6), (2, 2)]
    assert ativos_por_dia(emp, [0, 1, 3, 4, 5, 6, 100, 3]) == [0, 1, 2, 2, 2, 1, 1, 2]
    assert pico(emp) == (2, 3)


def test_vazios():
    assert ativos_por_dia([], [1, 2]) == [0, 0]
    assert ativos_por_dia([(1, 3)], []) == []
    assert pico([]) == (0, None)
    assert pico([(4, 4), (7, 7)]) == (0, None)


def test_devolucao_e_emprestimo_no_mesmo_dia():
    # no dia 5 um sai e outro entra: nunca há 2 ao mesmo tempo
    emp = [(1, 5), (5, 9)]
    assert ativos_por_dia(emp, [4, 5, 8, 9]) == [1, 1, 1, 0]
    assert pico(emp) == (1, 1)
    assert pico([(5, 9), (1, 5), (5, 6)]) == (2, 5)


def test_dias_negativos_e_grandes():
    emp = [(-10**9, 10**9), (-5, None), (10**9 - 1, 10**9)]
    assert ativos_por_dia(emp, [-10**9, -6, -5, 10**9 - 1, 10**9]) == [1, 1, 2, 3, 1]
    assert pico(emp) == (3, 10**9 - 1)


def test_fim_menor_que_inicio():
    with pytest.raises(ValueError):
        ativos_por_dia([(1, 3), (5, 4)], [])
    with pytest.raises(ValueError):
        pico([(1, 3), (5, 4)])


def test_comparacao_com_ingenuo():
    rng = random.Random(42)
    for _ in range(300):
        emp = aleatorios(rng, rng.randint(0, 25))
        consultas = [rng.randint(-40, 70) for _ in range(rng.randint(0, 20))]
        assert ativos_por_dia(emp, consultas) == ingenuo_ativos(emp, consultas)
        assert pico(emp) == ingenuo_pico(emp)


def test_nao_modifica_entradas():
    rng = random.Random(1)
    emp = aleatorios(rng, 50)
    consultas = [rng.randint(-40, 70) for _ in range(50)]
    c_emp, c_cons = list(emp), list(consultas)
    ativos_por_dia(emp, consultas)
    pico(emp)
    assert emp == c_emp and consultas == c_cons


CODIGO_DESEMPENHO = textwrap.dedent("""
    import json, random, sys, time
    sys.path.insert(0, sys.argv[1])
    from disponibilidade import ativos_por_dia, pico
    rng = random.Random(int(sys.argv[3]))
    n = 200_000
    emp = []
    for _ in range(n):
        i = rng.randint(-10**9, 10**9)
        r = rng.random()
        emp.append((i, None if r < 0.1 else i + rng.randint(0, 10**8)))
    consultas = [rng.randint(-10**9, 10**9) for _ in range(n)]
    t0 = time.perf_counter()
    if sys.argv[2] == "ativos":
        r = ativos_por_dia(emp, consultas)
        chk = [len(r), sum(r), r[0], r[-1]]
    else:
        chk = list(pico(emp))
    print(json.dumps({"t": time.perf_counter() - t0, "chk": chk}))
""")


def medir(funcao, seed):
    try:
        p = subprocess.run([sys.executable, "-c", CODIGO_DESEMPENHO, str(RAIZ), funcao, str(seed)],
                           capture_output=True, text=True, timeout=20)
    except subprocess.TimeoutExpired:
        pytest.fail("timeout (muito lento)")
    assert p.returncode == 0, p.stderr[-2000:]
    return json.loads(p.stdout)


def test_desempenho_ativos_por_dia():
    r = medir("ativos", 7)
    assert r["chk"][0] == 200_000
    assert r["t"] < LIMITE_S, f"{r['t']:.2f}s"


def test_desempenho_pico():
    r = medir("pico", 8)
    assert r["chk"][0] > 0
    assert r["t"] < LIMITE_S, f"{r['t']:.2f}s"


def test_desempenho_pico_muitos_no_mesmo_dia():
    codigo = textwrap.dedent("""
        import sys, time
        sys.path.insert(0, sys.argv[1])
        from disponibilidade import pico, ativos_por_dia
        emp = [(0, 10)] * 100_000 + [(10, 20)] * 100_000 + [(5, None)]
        t0 = time.perf_counter()
        r = pico(emp)
        a = ativos_por_dia(emp, list(range(-5, 25)) * 1000)
        print(r[0], r[1], sum(a[:30]), time.perf_counter() - t0)
    """)
    try:
        p = subprocess.run([sys.executable, "-c", codigo, str(RAIZ)], capture_output=True, text=True, timeout=20)
    except subprocess.TimeoutExpired:
        pytest.fail("timeout (muito lento)")
    assert p.returncode == 0, p.stderr[-2000:]
    maximo, dia, soma, t = p.stdout.split()
    assert (int(maximo), int(dia)) == (100_001, 5)
    assert int(soma) == 5 * 100_000 + 5 * 100_001 + 10 * 100_001 + 5 * 1
    assert float(t) < 2 * LIMITE_S, t
