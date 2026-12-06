from datetime import date, timedelta

import pytest

import multas
from multas import calcular_multa, dias_de_atraso, resumo_multas

D = date(2026, 3, 10)


def test_dias_de_atraso():
    assert dias_de_atraso(D, D) == 0
    assert dias_de_atraso(D, D - timedelta(days=5)) == 0
    assert dias_de_atraso(D, D + timedelta(days=1)) == 1
    assert dias_de_atraso(date(2026, 2, 27), date(2026, 3, 2)) == 3


def test_sem_multa_ate_a_data_prevista():
    assert calcular_multa(D, D) == 0
    assert calcular_multa(D, D - timedelta(days=3), "estudante") == 0


def test_multa_simples_por_tipo():
    assert calcular_multa(D, D + timedelta(days=3)) == 450
    assert calcular_multa(D, D + timedelta(days=3), "estudante") == 300
    assert calcular_multa(D, D + timedelta(days=3), "professor") == 150


def test_carencia_inclusiva():
    assert calcular_multa(D, D + timedelta(days=2), carencia_dias=2) == 0
    assert calcular_multa(D, D + timedelta(days=3), carencia_dias=2) == 450


def test_teto_pelo_tipo_do_usuario():
    assert calcular_multa(D, D + timedelta(days=100)) == 20 * 150
    assert calcular_multa(D, D + timedelta(days=100), "professor") == 20 * 50
    assert calcular_multa(D, D + timedelta(days=25), "estudante") == 20 * 100
    assert calcular_multa(D, D + timedelta(days=20), "estudante") == 2000
    assert calcular_multa(D, D + timedelta(days=19), "professor") == 950


def test_tipo_desconhecido():
    with pytest.raises(ValueError):
        calcular_multa(D, D + timedelta(days=3), "visitante")
    with pytest.raises(ValueError):
        calcular_multa(D, D, "Comum")


def test_carencia_negativa():
    with pytest.raises(ValueError):
        calcular_multa(D, D + timedelta(days=3), carencia_dias=-1)


def test_resumo_soma_por_usuario_e_omite_zerados():
    devolucoes = [
        ("ana", D, D + timedelta(days=2), "comum"),
        ("bia", D, D, "estudante"),
        ("ana", D, D + timedelta(days=1), "comum"),
        ("caio", D, D + timedelta(days=4), "professor"),
    ]
    assert resumo_multas(devolucoes) == {"ana": 450, "caio": 200}
    assert resumo_multas(devolucoes, carencia_dias=2) == {"caio": 200}


def test_resumo_chamadas_independentes():
    primeira = resumo_multas([("ana", D, D + timedelta(days=1), "comum")])
    segunda = resumo_multas([("bia", D, D + timedelta(days=1), "estudante")])
    assert primeira == {"ana": 150}
    assert segunda == {"bia": 100}
    assert resumo_multas([]) == {}


def test_constantes_preservadas():
    assert multas.VALOR_DIARIO == {"comum": 150, "estudante": 100, "professor": 50}
    assert multas.DIAS_TETO == 20
    assert isinstance(calcular_multa(D, D + timedelta(days=7), "estudante"), int)


def test_validacao_com_atraso_zero_e_carencia_no_teto():
    with pytest.raises(ValueError):
        calcular_multa(D, D, carencia_dias=-1)
    assert calcular_multa(D, D + timedelta(days=20), "professor", carencia_dias=20) == 0
    assert calcular_multa(D, D + timedelta(days=25), "professor", carencia_dias=20) == 1000


def test_resumo_com_totais_iniciais_retorna_dict_novo():
    base = {"ana": 100, "zero": 0}
    res = resumo_multas([("ana", D, D + timedelta(days=1), "comum")], totais=base)
    assert res == {"ana": 250}
    assert res is not base
    assert base == {"ana": 100, "zero": 0}
