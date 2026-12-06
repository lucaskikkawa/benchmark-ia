import subprocess
import sys
from pathlib import Path

from movimentos import contar_janelas


def test_ambos_os_limites_inclusivos():
    assert contar_janelas([0, 2, 3, 7, 8], [(2, 7)]) == [3]


def test_ponto_com_repeticoes():
    assert contar_janelas([2, 4, 2, 3, 2], [(2, 2), (3, 3)]) == [3, 1]


def test_janelas_invertidas():
    assert contar_janelas([1, 2], [(2, 1), (3, -3)]) == [0, 0]


def test_instantes_negativos():
    assert contar_janelas([-2, -3, -1, 0], [(-99, -1), (-3, -2)]) == [3, 2]


def test_janelas_fora_dos_dados():
    assert contar_janelas([0, 1], [(-3, -1), (2, 3)]) == [0, 0]


def test_instantes_vazios():
    assert contar_janelas([], [(1, 2), (3, 2)]) == [0, 0]


def test_consultas_vazias():
    assert contar_janelas([2, 1], []) == []


def test_preserva_ordem_e_repeticao_das_consultas():
    assert contar_janelas([3, 2, 5, 1], [(1, 5), (3, 3), (1, 5), (4, 5)]) == [4, 1, 4, 1]


def test_nao_modifica_entradas():
    instantes, janelas = [4, 1, 3], [(3, 4), (-1, 2)]
    contar_janelas(instantes, janelas)
    assert instantes == [4, 1, 3]
    assert janelas == [(3, 4), (-1, 2)]


def test_grande_volume_em_subprocesso():
    script = """
from movimentos import contar_janelas
n = 100_000
instantes = [i // 2 for i in range(n - 1, -1, -1)]
janelas = [(i, i + 3) for i in range(-25_000, 75_000)]
esperado = [2 * max(0, min(i + 3, 49_999) - max(0, i) + 1)
            for i in range(-25_000, 75_000)]
assert contar_janelas(instantes, janelas) == esperado
"""
    subprocess.run([sys.executable, '-c', script], check=True, timeout=10,
                   cwd=Path(__file__).resolve().parents[1])


def test_janelas_largas_em_subprocesso():
    script = """
import random
from movimentos import contar_janelas
rnd = random.Random(7)
instantes = [rnd.randrange(-10**9, 10**9) for _ in range(100_000)]
janelas = [(-10**9 + i, 10**9 - i) for i in range(100_000)]
ordenados = sorted(instantes)
res = contar_janelas(instantes, janelas)
assert res[0] == 100_000
assert res == sorted(res, reverse=True)
assert res[-1] == sum(-10**9 + 99_999 <= t <= 10**9 - 99_999 for t in ordenados)
"""
    subprocess.run([sys.executable, '-c', script], check=True, timeout=10,
                   cwd=Path(__file__).resolve().parents[1])
