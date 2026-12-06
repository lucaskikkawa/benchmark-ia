import copy
import pytest
from iqa import avaliar_lote, avaliar_qualidade_ar, calcular_subindice, classificar_iqa


def test_truncamento_antes_da_interpolacao_pm25_pm10_o3_no2():
    # PM25 12.09 trunca para 12.0 -> exatamente 50 (se arredondasse viraria 12.1 -> 51!)
    assert calcular_subindice("PM25", 12.09) == 50
    assert calcular_subindice("PM25", 12.1) == 51
    # PM10 54.9 trunca para 54 -> 50 (se arredondasse viraria 55 -> 51!)
    assert calcular_subindice("PM10", 54.9) == 50
    assert calcular_subindice("PM10", 55.0) == 51
    # O3 0.0549 trunca para 0.054 -> 50
    assert calcular_subindice("O3", 0.0549) == 50
    assert calcular_subindice("O3", 0.055) == 51
    # NO2 53.9 trunca para 53 -> 50
    assert calcular_subindice("NO2", 53.9) == 50
    assert calcular_subindice("NO2", 54.0) == 51


def test_interpolacao_intermediaria_todos_poluentes():
    # PM25 6.0 -> metade de (0..12) = 25
    assert calcular_subindice("pm25", 6.0) == 25
    # PM10 105 -> ((100-51)/(154-55))*(105-55)+51 = 49/99 * 50 + 51 = 75.747 -> 76
    assert calcular_subindice("PM10", 105) == 76
    # O3 0.078 -> ((150-101)/(0.085-0.071))*(0.078-0.071)+101 = 49/0.014 * 0.007 + 101 = 125.5 -> 126 (ROUND_HALF_UP!)
    assert calcular_subindice("o3", 0.078) == 126
    # NO2 650 -> exatamente limite inferior de (201, 300) = 201
    assert calcular_subindice("No2", 650) == 201


def test_valores_extremos_zero_e_acima_do_teto():
    for pol in ("PM25", "PM10", "O3", "NO2"):
        assert calcular_subindice(pol, 0) == 0
    assert calcular_subindice("PM25", 500.4) == 500
    assert calcular_subindice("PM25", 999.9) == 500
    assert calcular_subindice("PM10", 1200) == 500
    assert calcular_subindice("O3", 0.9) == 500
    assert calcular_subindice("NO2", 3000) == 500


def test_concentracao_finita_muito_acima_da_faixa_retorna_teto():
    assert calcular_subindice("PM25", 1e40) == 500


def test_classificacao_todas_faixas_e_fronteiras():
    assert classificar_iqa(0) == {"categoria": "boa", "risco": "baixo"}
    assert classificar_iqa(50) == {"categoria": "boa", "risco": "baixo"}
    assert classificar_iqa(51) == {"categoria": "moderada", "risco": "moderado"}
    assert classificar_iqa(100) == {"categoria": "moderada", "risco": "moderado"}
    assert classificar_iqa(101) == {"categoria": "ruim_sensiveis", "risco": "alto_grupos_sensiveis"}
    assert classificar_iqa(150) == {"categoria": "ruim_sensiveis", "risco": "alto_grupos_sensiveis"}
    assert classificar_iqa(151) == {"categoria": "ruim", "risco": "alto"}
    assert classificar_iqa(200) == {"categoria": "ruim", "risco": "alto"}
    assert classificar_iqa(201) == {"categoria": "muito_ruim", "risco": "muito_alto"}
    assert classificar_iqa(300) == {"categoria": "muito_ruim", "risco": "muito_alto"}
    assert classificar_iqa(301) == {"categoria": "pessima", "risco": "emergencia"}
    assert classificar_iqa(500) == {"categoria": "pessima", "risco": "emergencia"}


def test_avaliar_qualidade_ar_parcial_ignora_none():
    res = avaliar_qualidade_ar({"pm25": 35.4, "O3": None, "NO2": 53})
    assert res == {
        "iqa": 100,
        "categoria": "moderada",
        "risco": "moderado",
        "poluente_dominante": "PM25",
        "subindices": {"PM25": 100, "NO2": 50},
    }


def test_desempate_alfabetico_poluente_dominante():
    # PM25=12.0 -> 50, PM10=54 -> 50, O3=0.054 -> 50, NO2=53 -> 50 -> vence NO2
    res = avaliar_qualidade_ar({"PM25": 12.0, "PM10": 54, "O3": 0.054, "NO2": 53})
    assert res["iqa"] == 50
    assert res["poluente_dominante"] == "NO2"

    res2 = avaliar_qualidade_ar({"PM25": 12.0, "PM10": 54})
    assert res2["poluente_dominante"] == "PM10"


def test_sem_vazamento_estado_global_entre_chamadas():
    r1 = avaliar_qualidade_ar({"PM25": 250.4})  # 300
    assert r1["iqa"] == 300
    r2 = avaliar_qualidade_ar({"PM10": 10})  # ~9 (não pode herdar PM25=300!)
    assert r2["poluente_dominante"] == "PM10"
    assert set(r2["subindices"].keys()) == {"PM10"}
    assert r2["iqa"] < 20


def test_avaliar_lote_ordem_e_isolamento():
    regs = [
        {"estacao": "Parque Ibirapuera", "medicoes": {"PM25": 10.0, "O3": None}},
        {"estacao": "Centro", "medicoes": {"PM10": 200, "NO2": 100}},
    ]
    copia = copy.deepcopy(regs)
    saida = avaliar_lote(regs)
    assert regs == copia
    assert len(saida) == 2
    assert saida[0]["estacao"] == "Parque Ibirapuera"
    assert saida[0]["categoria"] == "boa"
    assert saida[1]["estacao"] == "Centro"
    assert saida[1]["poluente_dominante"] == "PM10"


def test_imutabilidade_medicoes():
    med = {"PM25": 20.0, "O3": 0.06}
    copia = copy.deepcopy(med)
    avaliar_qualidade_ar(med)
    assert med == copia


def test_chaves_duplicadas_caixa_diferente_levantam_erro():
    with pytest.raises(ValueError):
        avaliar_qualidade_ar({"pm25": 10.0, "PM25": 20.0})
    with pytest.raises(ValueError):
        avaliar_qualidade_ar({"o3": None, "O3": 0.05})


def test_validacoes_erros_entrada():
    with pytest.raises(ValueError):
        calcular_subindice("SO2", 10.0)
    with pytest.raises(ValueError):
        calcular_subindice("PM25", -0.1)
    with pytest.raises(ValueError):
        calcular_subindice("PM25", float("nan"))
    with pytest.raises(ValueError):
        calcular_subindice("PM25", True)
    with pytest.raises(ValueError):
        classificar_iqa(-1)
    with pytest.raises(ValueError):
        classificar_iqa(501)
    with pytest.raises(ValueError):
        classificar_iqa(True)
    with pytest.raises(ValueError):
        avaliar_qualidade_ar({})
    with pytest.raises(ValueError):
        avaliar_qualidade_ar({"PM25": None, "O3": None})


def test_avaliar_lote_validacao_estacao_vazia():
    with pytest.raises(ValueError):
        avaliar_lote([{"estacao": "  ", "medicoes": {"PM25": 5.0}}])
