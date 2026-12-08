from random import Random

import pytest

from parcelas import parcelar


@pytest.mark.parametrize(
    ("total", "numero", "entrada", "opcoes", "esperado"),
    [
        (11, 4, 1, {}, [3, 3, 2, 2]),
        (2, 5, 0, {}, [1, 1, 0, 0, 0]),
        (2, 5, 0, {"sobra_no_fim": True}, [0, 0, 0, 1, 1]),
        (10, 1, 3, {}, [7]),
        (0, 3, 0, {}, [0, 0, 0]),
        (15, 2, 15, {"teto_centavos": 0}, [0, 0]),
        (39, 5, 4, {"sobra_no_fim": True, "multiplo": 5, "carencia": 1}, [0, 5, 10, 10, 10]),
        (19, 5, 4, {"multiplo": 5, "carencia": 2, "teto_centavos": 5}, [0, 0, 5, 5, 5]),
        (39, 4, 4, {"multiplo": 5, "teto_centavos": 10}, [10, 10, 10, 5]),
        (200, 5, 0, {"multiplo": 4, "carencia": 3, "teto_centavos": 100}, [0, 0, 0, 100, 100]),
    ],
)
def test_encadeia_unidades_carencia_e_teto(total, numero, entrada, opcoes, esperado):
    assert parcelar(total, numero, entrada, **opcoes) == esperado


@pytest.mark.parametrize(
    ("total", "numero", "entrada", "opcoes"),
    [
        (-1, 2, 0, {}),
        (3, 0, 0, {}),
        (3, -1, 0, {}),
        (3, 2, -1, {}),
        (3, 2, 4, {}),
        (5, 3, 5, {"teto_centavos": -1}),
        (5, 3, 5, {"multiplo": 0}),
        (40, 4, 4, {"multiplo": 5}),
        (39, 4, 4, {"multiplo": 5, "teto_centavos": 9}),
        (39, 4, 4, {"multiplo": 5, "teto_centavos": 2}),
        (39, 5, 4, {"multiplo": 5, "teto_centavos": 5, "carencia": 1}),
        (39, 5, 4, {"multiplo": 5, "carencia": 5}),
    ],
)
def test_rejeita_depois_de_converter_e_distribuir(total, numero, entrada, opcoes):
    with pytest.raises(ValueError):
        parcelar(total, numero, entrada, **opcoes)


def test_integracao_resto_depende_de_entrada_e_lote():
    assert parcelar(91, 6, 7, multiplo=7, carencia=1) == [0, 21, 21, 14, 14, 14]
    assert parcelar(91, 6, 7, multiplo=7, carencia=1, sobra_no_fim=True) == [0, 14, 14, 14, 21, 21]


def test_integracao_multiplos_zeros_e_carencia_sao_observaveis():
    assert parcelar(7, 6, multiplo=7, carencia=2) == [0, 0, 7, 0, 0, 0]
    assert parcelar(7, 6, multiplo=7, carencia=2, sobra_no_fim=True) == [0, 0, 0, 0, 0, 7]


def test_integracao_exatidao_com_seed_e_teto_aplicado_apos_conversao():
    sorteio = Random(83)
    for _ in range(240):
        multiplo = sorteio.randrange(1, 100)
        entrada = sorteio.randrange(10**30)
        unidades = sorteio.randrange(2**53 + 1, 2**61)
        numero = sorteio.randrange(2, 40)
        carencia = sorteio.randrange(numero)
        pagantes = numero - carencia
        total = unidades * multiplo + entrada
        teto = -(-unidades // pagantes) * multiplo
        resultado = parcelar(total, numero, entrada, multiplo=multiplo, carencia=carencia,
                              teto_centavos=teto, sobra_no_fim=True)
        assert len(resultado) == numero
        assert sum(resultado) == total - entrada
        assert resultado[:carencia] == [0] * carencia
        pagas = resultado[carencia:]
        assert pagas == sorted(pagas)
        assert max(pagas) == teto
        assert min(pagas) >= teto - multiplo
        assert all(valor % multiplo == 0 for valor in pagas)
        with pytest.raises(ValueError):
            parcelar(total, numero, entrada, multiplo=multiplo, carencia=carencia,
                     teto_centavos=teto - 1, sobra_no_fim=True)


def test_erro_nao_muda_chamadas_futuras():
    argumentos = dict(multiplo=2, carencia=1, teto_centavos=8)
    primeiro = parcelar(15, 3, 1, **argumentos)
    with pytest.raises(ValueError):
        parcelar(15, 3, 2, **argumentos)
    assert parcelar(15, 3, 1, **argumentos) == primeiro == [0, 8, 6]


def test_carencia_com_um_unico_pagamento_e_entrada_integral():
    assert parcelar(10, 5, 9, carencia=4) == [0, 0, 0, 0, 1]
    assert parcelar(12, 5, 12, carencia=4, teto_centavos=0) == [0] * 5


def test_teto_zero_em_pedido_com_falta_de_um_centavo():
    assert parcelar(151, 9, 151, teto_centavos=0) == [0] * 9
    with pytest.raises(ValueError):
        parcelar(151, 9, 150, teto_centavos=0)
