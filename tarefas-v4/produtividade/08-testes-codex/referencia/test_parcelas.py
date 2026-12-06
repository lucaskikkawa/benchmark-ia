import pytest

from parcelas import parcelar


def test_distribui_sobra_no_inicio_com_entrada():
    assert parcelar(11, 4, 1) == [3, 3, 2, 2]


def test_sem_entrada_preserva_as_parcelas_zeradas():
    assert parcelar(2, 5) == [1, 1, 0, 0, 0]


def test_uma_parcela():
    assert parcelar(10, 1, 3) == [7]


def test_total_zero():
    assert parcelar(0, 3) == [0, 0, 0]


def test_entrada_igual_ao_total():
    assert parcelar(15, 2, 15) == [0, 0]


@pytest.mark.parametrize('argumentos', [
    (-1, 2, 0), (3, 0, 0), (3, -1, 0), (3, 2, -1), (3, 2, 4),
])
def test_rejeita_argumentos_invalidos(argumentos):
    with pytest.raises(ValueError):
        parcelar(*argumentos)
