from random import Random

import pytest

from distribuicao import distribuir


@pytest.mark.parametrize(
    ("unidades", "numero", "carencia", "fim", "esperado"),
    [
        (0, 1, 0, False, [0]),
        (0, 4, 3, True, [0, 0, 0, 0]),
        (1, 4, 0, False, [1, 0, 0, 0]),
        (1, 4, 0, True, [0, 0, 0, 1]),
        (2, 5, 2, False, [0, 0, 1, 1, 0]),
        (2, 5, 2, True, [0, 0, 0, 1, 1]),
        (7, 5, 1, False, [0, 2, 2, 2, 1]),
        (7, 5, 1, True, [0, 1, 2, 2, 2]),
        (9, 4, 1, True, [0, 3, 3, 3]),
        (100, 5, 4, False, [0, 0, 0, 0, 100]),
    ],
)
def test_ordem_e_carencia(unidades, numero, carencia, fim, esperado):
    assert distribuir(unidades, numero, carencia=carencia, sobra_no_fim=fim) == esperado


@pytest.mark.parametrize(
    ("unidades", "numero", "carencia"),
    [
        (-1, 2, 0),
        (8, 0, 0),
        (8, -1, 0),
        (8, 3, -1),
        (8, 3, 3),
        (0, 3, 4),
        (0, 0, 0),
    ],
)
def test_fronteiras_invalidas(unidades, numero, carencia):
    with pytest.raises(ValueError):
        distribuir(unidades, numero, carencia=carencia)


def test_resto_e_primeiras_parcelas_por_padrao():
    assert distribuir(11, 4) == [3, 3, 3, 2]


def test_resto_em_parcelas_pagantes_preserva_soma_e_tamanho():
    sorteio = Random(82)
    for _ in range(240):
        numero = sorteio.randrange(1, 40)
        carencia = sorteio.randrange(numero)
        unidades = sorteio.randrange(2**58, 2**63)
        inicio = distribuir(unidades, numero, carencia=carencia)
        fim = distribuir(unidades, numero, carencia=carencia, sobra_no_fim=True)
        assert len(inicio) == len(fim) == numero
        assert inicio[:carencia] == fim[:carencia] == [0] * carencia
        assert sum(inicio) == sum(fim) == unidades
        assert fim[carencia:] == inicio[carencia:][::-1]
        assert fim[carencia:] == sorted(fim[carencia:])
        assert fim[-1] - fim[carencia] <= 1


def test_divisivel_e_mesmo_resultado_em_ambas_direcoes():
    for carencia in range(10):
        unidades = 17 * (11 - carencia)
        esperado = [0] * carencia + [17] * (11 - carencia)
        assert distribuir(unidades, 11, carencia=carencia) == esperado
        assert distribuir(unidades, 11, sobra_no_fim=True, carencia=carencia) == esperado


def test_resultados_independentes():
    primeiro = distribuir(18, 6)
    primeiro[0] = 0
    assert distribuir(18, 6) == [3] * 6
