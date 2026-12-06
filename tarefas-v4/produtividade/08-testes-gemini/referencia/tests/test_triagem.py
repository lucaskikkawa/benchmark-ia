import copy
import pytest
from triagem import classificar_triagem


def _base(**overrides) -> dict:
    p = {
        "idade": 35,
        "spo2": 98,
        "fc": 75,
        "pa_sistolica": 120,
        "temperatura": 36.6,
        "dor": 0,
    }
    p.update(overrides)
    return p


def test_nao_urgente_e_pouco_urgente():
    r0 = classificar_triagem(_base(dor=1))
    assert r0 == {"nivel": "nao_urgente", "cor": "azul", "tempo_max_min": 240, "ajuste_idade": False}
    r2 = classificar_triagem(_base(dor=2))
    assert r2 == {"nivel": "pouco_urgente", "cor": "verde", "tempo_max_min": 120, "ajuste_idade": False}
    r4 = classificar_triagem(_base(dor=4))
    assert r4["nivel"] == "pouco_urgente"


def test_fronteiras_spo2():
    assert classificar_triagem(_base(spo2=89.9))["nivel"] == "emergencia"
    assert classificar_triagem(_base(spo2=90.0))["nivel"] == "muito_urgente"
    assert classificar_triagem(_base(spo2=93.9))["nivel"] == "muito_urgente"
    assert classificar_triagem(_base(spo2=94.0))["nivel"] == "nao_urgente"


def test_fronteiras_pa_fc_temperatura_dor():
    assert classificar_triagem(_base(pa_sistolica=79))["nivel"] == "emergencia"
    assert classificar_triagem(_base(pa_sistolica=80))["nivel"] == "nao_urgente"
    assert classificar_triagem(_base(pa_sistolica=199))["nivel"] == "nao_urgente"
    assert classificar_triagem(_base(pa_sistolica=200))["nivel"] == "emergencia"

    assert classificar_triagem(_base(fc=39))["nivel"] == "emergencia"
    assert classificar_triagem(_base(fc=40))["nivel"] == "muito_urgente"
    assert classificar_triagem(_base(fc=50))["nivel"] == "nao_urgente"
    assert classificar_triagem(_base(fc=120))["nivel"] == "nao_urgente"
    assert classificar_triagem(_base(fc=121))["nivel"] == "muito_urgente"
    assert classificar_triagem(_base(fc=140))["nivel"] == "muito_urgente"
    assert classificar_triagem(_base(fc=141))["nivel"] == "emergencia"

    assert classificar_triagem(_base(temperatura=34.9))["nivel"] == "muito_urgente"
    assert classificar_triagem(_base(temperatura=35.0))["nivel"] == "nao_urgente"
    assert classificar_triagem(_base(temperatura=38.4))["nivel"] == "nao_urgente"
    assert classificar_triagem(_base(temperatura=38.5))["nivel"] == "urgente"
    assert classificar_triagem(_base(temperatura=39.9))["nivel"] == "urgente"
    assert classificar_triagem(_base(temperatura=40.0))["nivel"] == "muito_urgente"

    assert classificar_triagem(_base(dor=5))["nivel"] == "urgente"
    assert classificar_triagem(_base(dor=7))["nivel"] == "urgente"
    assert classificar_triagem(_base(dor=8))["nivel"] == "muito_urgente"


def test_flags_clinicas_e_precedencia():
    assert classificar_triagem(_base(dor_toracica=True))["nivel"] == "muito_urgente"
    assert classificar_triagem(_base(sangramento_ativo=True))["nivel"] == "muito_urgente"
    assert classificar_triagem(_base(alteracao_consciencia=True))["nivel"] == "emergencia"
    # Emergência prevalece sobre muito_urgente
    res = classificar_triagem(_base(spo2=85, dor=9, dor_toracica=True))
    assert res == {"nivel": "emergencia", "cor": "vermelho", "tempo_max_min": 0, "ajuste_idade": False}


def test_modificador_idade_extrema():
    # Bebê (< 2) e idoso (>= 75) elevam nao_urgente e pouco_urgente
    assert classificar_triagem(_base(idade=1, dor=0)) == {
        "nivel": "pouco_urgente", "cor": "verde", "tempo_max_min": 120, "ajuste_idade": True,
    }
    assert classificar_triagem(_base(idade=2, dor=0))["ajuste_idade"] is False
    assert classificar_triagem(_base(idade=74, dor=0))["ajuste_idade"] is False
    assert classificar_triagem(_base(idade=75, dor=0)) == {
        "nivel": "pouco_urgente", "cor": "verde", "tempo_max_min": 120, "ajuste_idade": True,
    }
    assert classificar_triagem(_base(idade=80, dor=3)) == {
        "nivel": "urgente", "cor": "amarelo", "tempo_max_min": 60, "ajuste_idade": True,
    }
    # Urgente ou maior não sobe nem marca ajuste_idade=True
    assert classificar_triagem(_base(idade=80, dor=6)) == {
        "nivel": "urgente", "cor": "amarelo", "tempo_max_min": 60, "ajuste_idade": False,
    }
    assert classificar_triagem(_base(idade=80, spo2=85)) == {
        "nivel": "emergencia", "cor": "vermelho", "tempo_max_min": 0, "ajuste_idade": False,
    }


def test_validacoes_e_imutabilidade():
    p = _base(dor=3)
    copia = copy.deepcopy(p)
    classificar_triagem(p)
    assert p == copia

    for invalido in [
        _base(spo2=101),
        _base(spo2=-1),
        _base(idade=-1),
        _base(idade=131),
        _base(idade=True),
        _base(fc=0),
        _base(pa_sistolica=0),
        _base(temperatura=24.0),
        _base(temperatura=46.0),
        _base(dor=11),
        _base(dor_toracica="sim"),
    ]:
        with pytest.raises(ValueError):
            classificar_triagem(invalido)
