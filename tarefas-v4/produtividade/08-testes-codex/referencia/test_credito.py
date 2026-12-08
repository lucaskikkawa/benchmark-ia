from random import Random

import pytest

from credito import financiar


@pytest.mark.parametrize(
    ("total", "entrada", "multiplo", "unidades"),
    [
        (0, 0, 1, 0),
        (0, 0, 7, 0),
        (33, 33, 7, 0),
        (1, 0, 1, 1),
        (5, 0, 5, 1),
        (12, 2, 5, 2),
        (12, 0, 4, 3),
        (32, 2, 10, 3),
        (33, 3, 10, 3),
        (108, 8, 25, 4),
        (10**80 + 7, 7, 10**50, 10**30),
    ],
)
def test_converte_so_o_valor_financiado(total, entrada, multiplo, unidades):
    assert financiar(total, entrada, multiplo) == unidades


@pytest.mark.parametrize(
    ("total", "entrada", "multiplo"),
    [
        (-1, 0, 1),
        (-5, -5, 1),
        (0, -1, 1),
        (5, -1, 2),
        (5, 6, 1),
        (0, 1, 1),
        (1, 0, 0),
        (0, 0, 0),
        (2, 2, -4),
        (5, 0, 2),
        (8, 1, 4),
        (100, 9, 7 - 1),
    ],
)
def test_rejeita_valores_e_resto(total, entrada, multiplo):
    with pytest.raises(ValueError):
        financiar(total, entrada, multiplo)


def test_parametros_padrao():
    assert financiar(101) == 101
    assert financiar(101, 4) == 97
    assert financiar(101, multiplo=1) == 101


def test_incrementos_na_entrada_e_total_preservam_resultado():
    gerador = Random(81)
    for _ in range(120):
        multiplo = gerador.randint(1, 50)
        entrada = gerador.randrange(10**12)
        financiadas = gerador.randrange(10**18)
        total = entrada + financiadas * multiplo
        acrescimo = gerador.randrange(10**24)
        assert financiar(total, entrada, multiplo) == financiadas
        assert financiar(total + acrescimo, entrada + acrescimo, multiplo) == financiadas


def test_unidade_superior_ao_financiado():
    with pytest.raises(ValueError):
        financiar(3, 1, 50)
    assert financiar(3, 3, 50) == 0


def test_entrada_positiva_depois_de_uma_falha():
    with pytest.raises(ValueError):
        financiar(9, 0, 2)
    assert financiar(9, 1, 2) == 4
