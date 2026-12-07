import copy
from decimal import Decimal
import pytest

from classificador import (
    ErroClassificacao,
    calcular_choque,
    classificar_normalizado,
    classificar_triagem,
)
from validacao import ErroValidacao


def _norm(**overrides) -> dict:
    dados = {
        "idade": 35,
        "spo2": 98.0,
        "fc": Decimal("75"),
        "pa_sistolica": Decimal("120"),
        "temperatura": 36.6,
        "dor": 0,
        "alteracao_consciencia": False,
        "dor_toracica": False,
        "sangramento_ativo": False,
        "imunossuprimido": False,
        "gestante": False,
    }
    dados.update(overrides)
    return dados


def test_calcular_choque_half_up_e_contrato_decimal():
    exato, escore = calcular_choque(Decimal("75"), Decimal("120"))
    assert exato == Decimal("0.625") and escore == 0.63

    for fc, pa in [(75.0, Decimal("120")), (Decimal("75"), 120), (Decimal("0"), Decimal("120"))]:
        with pytest.raises(ErroClassificacao):
            calcular_choque(fc, pa)


def test_classificar_normalizado_contrato_e_imutabilidade():
    entrada = _norm(dor=3)
    copia = copy.deepcopy(entrada)
    res = classificar_normalizado(entrada)
    assert entrada == copia
    assert res["nivel"] == "pouco_urgente" and res["cor"] == "verde" and res["tempo_max_min"] == 120
    assert type(res["choque_exato"]) is Decimal

    for ruim in (_norm(fc=75.0), _norm(pa_sistolica=120.0), {k: v for k, v in _norm().items() if k != "spo2"}):
        with pytest.raises(ErroClassificacao):
            classificar_normalizado(ruim)


def test_fronteiras_sinais_vitais_e_choque_exato_vs_arredondado():
    assert classificar_normalizado(_norm(spo2=89.9))["nivel"] == "emergencia"
    assert classificar_normalizado(_norm(spo2=90.0))["nivel"] == "muito_urgente"
    assert classificar_normalizado(_norm(spo2=93.9))["nivel"] == "muito_urgente"
    assert classificar_normalizado(_norm(spo2=94.0))["nivel"] == "nao_urgente"

    assert classificar_normalizado(_norm(pa_sistolica=Decimal("79")))["nivel"] == "emergencia"
    assert classificar_normalizado(_norm(pa_sistolica=Decimal("200")))["nivel"] == "emergencia"
    assert classificar_normalizado(_norm(fc=Decimal("39")))["nivel"] == "emergencia"
    assert classificar_normalizado(_norm(fc=Decimal("141"), pa_sistolica=Decimal("150")))["nivel"] == "emergencia"
    assert classificar_normalizado(_norm(temperatura=38.5))["nivel"] == "urgente"
    assert classificar_normalizado(_norm(temperatura=40.0))["nivel"] == "muito_urgente"
    assert classificar_normalizado(_norm(dor=8))["nivel"] == "muito_urgente"

    # Choque exato 0.995 arredonda para 1.0, mas NÃO dispara muito_urgente
    r_quase = classificar_normalizado(_norm(fc=Decimal("99.5"), pa_sistolica=Decimal("100")))
    assert r_quase["escore_choque"] == 1.0 and r_quase["nivel"] == "nao_urgente"
    assert classificar_normalizado(_norm(fc=Decimal("100"), pa_sistolica=Decimal("100")))["nivel"] == "muito_urgente"

    # Imunossuprimido febril >= 37.8
    assert classificar_normalizado(_norm(imunossuprimido=True, temperatura=37.8))["nivel"] == "muito_urgente"
    assert classificar_normalizado(_norm(imunossuprimido=True, temperatura=37.7))["nivel"] == "nao_urgente"


def test_modificadores_idade_extrema_gestante_e_precedencia():
    assert classificar_normalizado(_norm(idade=74, dor=0))["ajuste_idade"] is False
    r75 = classificar_normalizado(_norm(idade=75, dor=0))
    assert r75["nivel"] == "pouco_urgente" and r75["ajuste_idade"] is True
    r80_u = classificar_normalizado(_norm(idade=80, dor=6))
    assert r80_u["nivel"] == "urgente" and r80_u["ajuste_idade"] is False

    r_gu = classificar_normalizado(_norm(idade=28, gestante=True, dor=6))
    assert r_gu["nivel"] == "muito_urgente" and r_gu["ajuste_gestante"] is True
    r_gpa = classificar_normalizado(_norm(idade=28, gestante=True, pa_sistolica=Decimal("160")))
    assert r_gpa["nivel"] == "muito_urgente" and r_gpa["ajuste_gestante"] is False
    # Gestante NUNCA promove muito_urgente para emergencia
    r_gmu = classificar_normalizado(_norm(idade=28, gestante=True, dor=8))
    assert r_gmu["nivel"] == "muito_urgente" and r_gmu["ajuste_gestante"] is False


def test_classificar_triagem_juncao_publica_e_propagacao_erro():
    bruto = {
        "data_nascimento": "1952-02-29",
        "data_referencia": "2027-03-01",
        "spo2": 98,
        "fc": 75,
        "pa_sistolica": 120,
        "temperatura": 36.6,
        "dor": 0,
    }
    copia = copy.deepcopy(bruto)
    res = classificar_triagem(bruto)
    assert bruto == copia and "choque_exato" not in res
    assert res == {
        "nivel": "pouco_urgente",
        "cor": "verde",
        "tempo_max_min": 120,
        "ajuste_idade": True,
        "ajuste_gestante": False,
        "escore_choque": 0.63,
    }

    with pytest.raises(ErroValidacao) as exc_info:
        classificar_triagem({**bruto, "spo2": 101})
    assert type(exc_info.value) is ErroValidacao
