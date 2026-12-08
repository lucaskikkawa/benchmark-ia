import copy
from decimal import Decimal, ROUND_HALF_EVEN, ROUND_HALF_UP
import os
import random
import subprocess
import sys
import unicodedata
import pytest

import iqa
import relatorio
import sensores
import subindices


# ==============================================================================
# TESTES POR ETAPA (11 testes = 50%) — módulos isolados com entradas fixas
# ==============================================================================


def test_etapa_sensores_normalizar_poluente_e_estacao_nfc_idempotencia():
    assert sensores.POLUENTES_CANONICOS == ("PM25", "PM10", "O3", "NO2", "CO")
    casos = [
        ("PM2.5", "PM25"),
        ("  pm_2-5 ", "PM25"),
        ("PM 2.5", "PM25"),
        ("pm-10", "PM10"),
        ("O_3", "O3"),
        ("No-2", "NO2"),
        (" c.o ", "CO"),
    ]
    for bruto, esperado in casos:
        norm = sensores.normalizar_poluente(bruto)
        assert norm == esperado
        assert sensores.normalizar_poluente(norm) == esperado  # idempotência

    est = sensores.normalizar_estacao("  Estac\u0327a\u0303o\t   Sul ")
    assert est == "Estação Sul"
    assert unicodedata.is_normalized("NFC", est)
    assert sensores.normalizar_estacao(est) == est  # idempotência

    for ruim in ("SO2", "", "   ", 123, None):
        with pytest.raises(ValueError) as ei:
            sensores.normalizar_poluente(ruim)
        assert type(ei.value) is ValueError

    for est_ruim in ("", "   \t\n ", 42, None):
        with pytest.raises(ValueError) as ei:
            sensores.normalizar_estacao(est_ruim)
        assert type(ei.value) is ValueError


def test_etapa_sensores_normalizar_concentracao_unidades_e_contrato_canonico():
    # Conversão exata em Decimal SEM truncamento (responsabilidade de subindices.py)
    assert sensores.normalizar_concentracao("PM25", (0.01209, "mg/m3")) == Decimal("12.09")
    assert sensores.normalizar_concentracao("PM25", (12.0, "µg/m3")) == Decimal("12.0")
    assert sensores.normalizar_concentracao("PM25", (12.0, "μg/m3")) == Decimal("12.0")
    assert sensores.normalizar_concentracao("PM10", (0.0549, " MG/M3 ")) == Decimal("54.9")
    assert sensores.normalizar_concentracao("O3", (54.9, "ppb")) == Decimal("0.0549")
    assert sensores.normalizar_concentracao("NO2", (0.0539, "PPM")) == Decimal("53.9")
    assert sensores.normalizar_concentracao("CO", (4490, "ppb")) == Decimal("4.490")
    # Idempotência ao receber Decimal já normalizado
    val = sensores.normalizar_concentracao("O3", (54.9, "ppb"))
    assert sensores.normalizar_concentracao("O3", val) == val

    # Contrato de junção: exige poluente já canônico e rejeita unidades/tuplas/valores inválidos
    for pol, conc in [
        ("PM2.5", 10.0),
        ("pm25", 10.0),
        ("SO2", 10.0),
        ("PM25", (10.0, "ppm")),
        ("PM10", (10.0, "ppb")),
        ("O3", (0.05, "ug/m3")),
        ("NO2", (10.0, "mg/m3")),
        ("CO", (1.0, "ug/m3")),
        ("PM25", (10.0, "")),
        ("PM25", (10.0, 123)),
        ("PM25", (10.0,)),
        ("PM25", (10.0, "ug/m3", "extra")),
        ("PM25", [10.0, "ug/m3"]),
        ("PM25", True),
        ("PM25", (True, "ug/m3")),
        ("PM25", -0.1),
        ("PM25", float("nan")),
        ("PM25", float("inf")),
        ("PM25", Decimal("NaN")),
        ("PM25", Decimal("-1")),
    ]:
        with pytest.raises(ValueError) as ei:
            sensores.normalizar_concentracao(pol, conc)
        assert type(ei.value) is ValueError


def test_etapa_sensores_validar_data_e_janela_bissextos():
    assert sensores.validar_data("2000-02-29") == "2000-02-29"
    assert sensores.validar_data("2024-02-29") == "2024-02-29"
    assert sensores.validar_janela_datas("2024-02-29", "2024-02-29") == ("2024-02-29", "2024-02-29")
    assert sensores.validar_janela_datas(None, "2024-03-01") == (None, "2024-03-01")

    for dt_bad in ("2023-02-29", "1900-02-29", "2026-04-31", "2024-2-29", "٢٠٢٤-٠٢-٢٩", None, 20240229):
        with pytest.raises(ValueError) as ei:
            sensores.validar_data(dt_bad)
        assert type(ei.value) is ValueError

    with pytest.raises(ValueError) as ei:
        sensores.validar_janela_datas("2024-03-02", "2024-03-01")
    assert type(ei.value) is ValueError


def test_etapa_sensores_normalizar_medicoes_e_registro_idempotencia():
    bruto_med = {"pm2.5": (0.01209, "mg/m3"), "O_3": None, "NO-2": (0.053, "ppm")}
    copia_med = copy.deepcopy(bruto_med)
    norm_med = sensores.normalizar_medicoes(bruto_med)
    assert bruto_med == copia_med
    assert norm_med == {"PM25": Decimal("12.09"), "NO2": Decimal("53.000")}
    assert all(isinstance(v, Decimal) for v in norm_med.values())
    assert sensores.normalizar_medicoes(norm_med) == norm_med  # idempotência

    bruto_reg = {"estacao": "  Estac\u0327a\u0303o  Sul ", "data": "2024-02-29", "medicoes": bruto_med}
    copia_reg = copy.deepcopy(bruto_reg)
    norm_reg = sensores.normalizar_registro(bruto_reg)
    assert bruto_reg == copia_reg
    assert norm_reg == {"estacao": "Estação Sul", "data": "2024-02-29", "medicoes": norm_med}
    assert sensores.normalizar_registro(norm_reg) == norm_reg  # idempotência

    reg_sem_data = sensores.normalizar_registro({"estacao": "Centro", "medicoes": {"CO": 4.4}})
    assert "data" not in reg_sem_data and reg_sem_data["medicoes"] == {"CO": Decimal("4.4")}

    # Alias duplicado mesmo com None, desconhecido com None, ou registro malformado -> ValueError puro
    for bad_med in (
        {"PM2.5": 10.0, "pm_2-5": 20.0},
        {"o-3": None, "O3": 0.05},
        {"SO2": None, "PM25": 10.0},
        "nao_dict",
    ):
        with pytest.raises(ValueError) as ei:
            sensores.normalizar_medicoes(bad_med)
        assert type(ei.value) is ValueError

    for bad_reg in ({}, {"estacao": "A"}, {"medicoes": {}}, "nao_dict"):
        with pytest.raises(ValueError) as ei:
            sensores.normalizar_registro(bad_reg)
        assert type(ei.value) is ValueError


def test_etapa_subindices_truncamento_e_interpolacao_5_poluentes():
    # Entradas fixas em Decimal diretamente para subindices.py (sem chamar sensores.py)
    assert subindices.calcular_subindice_normalizado("PM25", Decimal("12.09")) == 50
    assert subindices.calcular_subindice_normalizado("PM25", Decimal("12.1")) == 51
    assert subindices.calcular_subindice_normalizado("PM10", Decimal("54.9")) == 50
    assert subindices.calcular_subindice_normalizado("PM10", Decimal("55.0")) == 51
    assert subindices.calcular_subindice_normalizado("O3", Decimal("0.0549")) == 50
    assert subindices.calcular_subindice_normalizado("O3", Decimal("0.055")) == 51
    assert subindices.calcular_subindice_normalizado("NO2", Decimal("53.9")) == 50
    assert subindices.calcular_subindice_normalizado("NO2", Decimal("54.0")) == 51
    assert subindices.calcular_subindice_normalizado("CO", Decimal("4.49")) == 50
    assert subindices.calcular_subindice_normalizado("CO", Decimal("4.5")) == 51

    # Interpolação intermediária e ROUND_HALF_UP
    assert subindices.calcular_subindice_normalizado("PM25", Decimal("6.0")) == 25
    assert subindices.calcular_subindice_normalizado("PM10", Decimal("105")) == 76
    assert subindices.calcular_subindice_normalizado("O3", Decimal("0.078")) == 126
    assert subindices.calcular_subindice_normalizado("NO2", Decimal("650")) == 201
    assert subindices.calcular_subindice_normalizado("CO", Decimal("2.2")) == 25
    assert subindices.calcular_subindice_normalizado("CO", Decimal("6.9")) == 75
    assert subindices.calcular_subindice_normalizado("CO", Decimal("30.4")) == 300
    assert subindices.calcular_subindice_normalizado("CO", Decimal("50.4")) == 500


def test_etapa_subindices_extremos_teto_500_e_contrato_estrito():
    for pol in ("PM25", "PM10", "O3", "NO2", "CO"):
        assert subindices.calcular_subindice_normalizado(pol, Decimal("0")) == 0
    assert subindices.calcular_subindice_normalizado("O3", Decimal("1e-40")) == 0
    assert subindices.calcular_subindice_normalizado("PM25", Decimal("1e40")) == 500
    assert subindices.calcular_subindice_normalizado("PM10", Decimal("1200")) == 500
    assert subindices.calcular_subindice_normalizado("O3", Decimal("0.9")) == 500
    assert subindices.calcular_subindice_normalizado("NO2", Decimal("3000")) == 500
    assert subindices.calcular_subindice_normalizado("CO", Decimal("99.9")) == 500

    # Contrato estrito na junção: rejeita aliases, floats, ints, tuplas, bool, NaN, Inf e negativos
    for pol, conc in [
        ("PM2.5", Decimal("12.0")),
        ("pm25", Decimal("12.0")),
        ("SO2", Decimal("12.0")),
        ("PM25", 12.0),
        ("PM25", 12),
        ("PM25", (12.0, "ug/m3")),
        ("PM25", True),
        ("PM25", Decimal("-0.1")),
        ("PM25", Decimal("NaN")),
        ("PM25", Decimal("Infinity")),
    ]:
        with pytest.raises(ValueError) as ei:
            subindices.calcular_subindice_normalizado(pol, conc)
        assert type(ei.value) is ValueError


def test_etapa_subindices_calcular_subindices_e_classificar_iqa():
    entrada = {"PM25": Decimal("35.4"), "NO2": Decimal("53")}
    copia = dict(entrada)
    assert subindices.calcular_subindices(entrada) == {"PM25": 100, "NO2": 50}
    assert entrada == copia

    for bad in ("nao_dict", {"pm25": Decimal("10")}, {"PM25": 10.0}):
        with pytest.raises(ValueError) as ei:
            subindices.calcular_subindices(bad)
        assert type(ei.value) is ValueError

    esperados = [
        (0, "boa", "baixo"),
        (50, "boa", "baixo"),
        (51, "moderada", "moderado"),
        (100, "moderada", "moderado"),
        (101, "ruim_sensiveis", "alto_grupos_sensiveis"),
        (150, "ruim_sensiveis", "alto_grupos_sensiveis"),
        (151, "ruim", "alto"),
        (200, "ruim", "alto"),
        (201, "muito_ruim", "muito_alto"),
        (300, "muito_ruim", "muito_alto"),
        (301, "pessima", "emergencia"),
        (500, "pessima", "emergencia"),
    ]
    for indice, cat, risco in esperados:
        assert subindices.classificar_iqa(indice) == {"categoria": cat, "risco": risco}

    for ruim in (-1, 501, True, 50.0, "50"):
        with pytest.raises(ValueError) as ei:
            subindices.classificar_iqa(ruim)
        assert type(ei.value) is ValueError


def test_etapa_relatorio_montar_avaliacao_desempate_e_precedencia():
    assert issubclass(relatorio.DadosInsuficientesError, ValueError)
    subs = {"PM25": 50, "PM10": 50, "CO": 50, "O3": 25}
    copia = dict(subs)
    aval = relatorio.montar_avaliacao(subs, min_poluentes=2)
    assert subs == copia
    assert aval == {
        "iqa": 50,
        "categoria": "boa",
        "risco": "baixo",
        "poluente_dominante": "CO",
        "poluentes_empatados": ["CO", "PM10", "PM25"],
        "subindices": {"PM25": 50, "PM10": 50, "CO": 50, "O3": 25},
    }
    aval["subindices"]["CO"] = 999
    assert subs["CO"] == 50  # sem compartilhamento mutável

    with pytest.raises(relatorio.DadosInsuficientesError):
        relatorio.montar_avaliacao({"PM25": 50}, min_poluentes=2)
    with pytest.raises(relatorio.DadosInsuficientesError):
        relatorio.montar_avaliacao({}, min_poluentes=1)

    # Precedência: erro de contrato/tipo -> ValueError puro mesmo quando len(subs) < min_poluentes
    for bad_subs, min_p in [
        ({"PM2.5": 50}, 3),
        ({"SO2": 50}, 3),
        ({"PM25": 501}, 3),
        ({"PM25": True}, 3),
        ({}, 0),
        ({}, True),
        ("nao_dict", 1),
    ]:
        with pytest.raises(ValueError) as ei:
            relatorio.montar_avaliacao(bad_subs, min_poluentes=min_p)
        assert type(ei.value) is ValueError


def test_etapa_relatorio_filtrar_e_ordenar_6_chaves_e_janela_fechada():
    def _mk(est, iqa_v, dom, emp, dt=None):
        d = {
            "estacao": est,
            "iqa": iqa_v,
            "categoria": "boa" if iqa_v <= 50 else "ruim_sensiveis",
            "risco": "baixo" if iqa_v <= 50 else "alto_grupos_sensiveis",
            "poluente_dominante": dom,
            "poluentes_empatados": emp,
            "subindices": {dom: iqa_v},
        }
        if dt is not None:
            d["data"] = dt
        return d

    itens = [
        _mk("Zebra", 50, "PM25", ["PM25"], "2024-02-29"),
        _mk("Beta", 50, "CO", ["CO"], "2024-02-29"),
        _mk("Álamo", 50, "CO", ["CO", "PM25"], "2024-03-01"),  # idx=2
        _mk("álamo", 50, "CO", ["CO", "PM10"], "2024-02-29"),  # data menor vence!
        _mk("Álamo", 50, "CO", ["CO", "O3"], "2024-03-01"),    # idx=4 (> idx=2)
        _mk("SemData", 150, "CO", ["CO"]),
    ]
    copia = copy.deepcopy(itens)
    ord_todos = relatorio.filtrar_e_ordenar(itens, ordenar_por_gravidade=True)
    assert itens == copia
    assert [(x["estacao"], x.get("data", ""), x["poluentes_empatados"]) for x in ord_todos] == [
        ("SemData", "", ["CO"]),
        ("álamo", "2024-02-29", ["CO", "PM10"]),
        ("Álamo", "2024-03-01", ["CO", "PM25"]),
        ("Álamo", "2024-03-01", ["CO", "O3"]),
        ("Beta", "2024-02-29", ["CO"]),
        ("Zebra", "2024-02-29", ["PM25"]),
    ]

    janela = relatorio.filtrar_e_ordenar(itens, ordenar_por_gravidade=False, data_inicio="2024-02-29", data_fim="2024-02-29")
    assert [x["estacao"] for x in janela] == ["Zebra", "Beta", "álamo"]


def test_etapa_relatorio_resumir_avaliacoes_arredondamentos_e_vazio():
    def _mk(est, iqa_v, cat, dom):
        return {
            "estacao": est,
            "iqa": iqa_v,
            "categoria": cat,
            "risco": "alto" if iqa_v >= 151 else "baixo",
            "poluente_dominante": dom,
            "poluentes_empatados": [dom],
            "subindices": {dom: iqa_v},
        }

    # 32 itens: 1 com 151 (alerta) e 31 com 0 -> media 4.71875 (HALF_UP=4.72), taxa 3.125 (HALF_EVEN=3.12)
    lista_32 = [_mk("Alerta1", 151, "ruim", "PM25")] + [_mk(f"Ok{i}", 0, "boa", "CO") for i in range(31)]
    res = relatorio.resumir_avaliacoes(lista_32)
    assert res["total_estacoes"] == 32
    assert res["iqa_maximo"] == 151
    assert res["iqa_medio"] == 4.72
    assert res["iqa_mediano"] == 0
    assert res["taxa_alerta_pct"] == 3.12
    assert res["estacao_critica"] == "Alerta1"
    assert res["contagem_categorias"] == {
        "boa": 31, "moderada": 0, "ruim_sensiveis": 0, "ruim": 1, "muito_ruim": 0, "pessima": 0,
    }
    assert res["poluente_mais_frequente"] == "CO"

    # Mediana ROUND_HALF_EVEN: [50, 51] -> 50; [51, 52] -> 52; empate poluente_mais_frequente -> alfabético
    r_baixo = relatorio.resumir_avaliacoes([_mk("A", 50, "boa", "PM25"), _mk("B", 51, "moderada", "CO")])
    assert r_baixo["iqa_mediano"] == 50 and r_baixo["poluente_mais_frequente"] == "CO"
    r_cima = relatorio.resumir_avaliacoes([_mk("A", 51, "moderada", "PM10"), _mk("B", 52, "moderada", "O3")])
    assert r_cima["iqa_mediano"] == 52 and r_cima["poluente_mais_frequente"] == "O3"

    with pytest.raises(relatorio.DadosInsuficientesError):
        relatorio.resumir_avaliacoes([])


def test_etapa_relatorio_contratos_validacao_itens_invalidos():
    valido = {
        "estacao": "A",
        "iqa": 50,
        "categoria": "boa",
        "poluente_dominante": "CO",
        "poluentes_empatados": ["CO"],
    }
    for fn in [
        lambda: relatorio.filtrar_e_ordenar("nao_lista"),
        lambda: relatorio.filtrar_e_ordenar([valido], ordenar_por_gravidade=1),
        lambda: relatorio.filtrar_e_ordenar([valido], data_inicio="2024-03-02", data_fim="2024-03-01"),
        lambda: relatorio.filtrar_e_ordenar([{**valido, "data": "2023-02-29"}]),
        lambda: relatorio.filtrar_e_ordenar([{**valido, "iqa": 501}]),
        lambda: relatorio.filtrar_e_ordenar([{**valido, "categoria": "inexistente"}]),
        lambda: relatorio.filtrar_e_ordenar([{**valido, "poluente_dominante": "SO2"}]),
        lambda: relatorio.resumir_avaliacoes("nao_lista"),
        lambda: relatorio.resumir_avaliacoes([{}]),
        lambda: relatorio.resumir_avaliacoes([{**valido, "poluentes_empatados": []}]),
    ]:
        with pytest.raises(ValueError) as ei:
            fn()
        assert type(ei.value) is ValueError


# ==============================================================================
# TESTES DE INTEGRAÇÃO (11 testes = 50%) — fluxo completo via fachada iqa.py
# ==============================================================================


def test_integracao_calcular_subindice_aliases_unidades_teto():
    assert iqa.calcular_subindice("PM2.5", (0.01209, "mg/m3")) == 50
    assert iqa.calcular_subindice("  pm_2-5 ", (0.0121, " MG/M3 ")) == 51
    assert iqa.calcular_subindice("PM25", (12.0, "µg/m3")) == 50
    assert iqa.calcular_subindice("PM25", (12.0, "μg/m3")) == 50
    assert iqa.calcular_subindice("pm-10", (0.0549, "mg/m3")) == 50
    assert iqa.calcular_subindice("O_3", (54.9, "ppb")) == 50
    assert iqa.calcular_subindice("No-2", (0.0539, "ppm")) == 50
    assert iqa.calcular_subindice(" c.o ", (4490, "ppb")) == 50
    assert iqa.calcular_subindice("CO", (4500, "ppb")) == 51
    assert iqa.calcular_subindice("PM25", (1e40, "mg/m3")) == 500
    assert iqa.calcular_subindice("NO2", (3.0, "ppm")) == 500


def test_integracao_avaliar_qualidade_ar_parcial_desempate_e_imutabilidade():
    med = {"pm2.5": 35.4, "O3": None, "NO-2": (0.053, "ppm")}
    copia = copy.deepcopy(med)
    res = iqa.avaliar_qualidade_ar(med, min_poluentes=2)
    assert med == copia
    assert res == {
        "iqa": 100,
        "categoria": "moderada",
        "risco": "moderado",
        "poluente_dominante": "PM25",
        "poluentes_empatados": ["PM25"],
        "subindices": {"PM25": 100, "NO2": 50},
    }
    with pytest.raises(iqa.DadosInsuficientesError):
        iqa.avaliar_qualidade_ar(med, min_poluentes=3)

    emp = iqa.avaliar_qualidade_ar({"PM2.5": 12.0, "PM10": 54, "O3": 0.054, "NO2": 53, "CO": 4.4})
    assert emp["iqa"] == 50
    assert emp["poluente_dominante"] == "CO"
    assert emp["poluentes_empatados"] == ["CO", "NO2", "O3", "PM10", "PM25"]


def test_integracao_sem_vazamento_estado_global_entre_chamadas():
    r1 = iqa.avaliar_qualidade_ar({"PM25": 250.4})
    assert r1["iqa"] == 300
    r2 = iqa.avaliar_qualidade_ar({"PM10": 10})
    assert r2["poluente_dominante"] == "PM10"
    assert r2["poluentes_empatados"] == ["PM10"]
    assert set(r2["subindices"].keys()) == {"PM10"}
    assert r2["iqa"] < 20


def test_integracao_avaliar_lote_nfc_datas_bissextos_e_janela_fechada():
    regs = [
        {"estacao": "  Estac\u0327a\u0303o\t 2000 ", "data": "2000-02-29", "medicoes": {"PM2.5": 12.0}},
        {"estacao": "Bissexto2024", "data": "2024-02-29", "medicoes": {"PM25": 35.4}},
        {"estacao": "Marco2024", "data": "2024-03-01", "medicoes": {"CO": 9.4}},
        {"estacao": "SemData", "medicoes": {"PM10": 200}},
    ]
    copia = copy.deepcopy(regs)
    todos = iqa.avaliar_lote(regs)
    assert regs == copia
    assert todos[0]["estacao"] == "Estação 2000" and unicodedata.is_normalized("NFC", todos[0]["estacao"])
    assert "data" not in todos[3] and todos[0]["data"] == "2000-02-29"

    filtrados = iqa.avaliar_lote(regs, data_inicio="2024-02-29", data_fim="2024-03-01")
    assert [(x["estacao"], x["data"]) for x in filtrados] == [
        ("Bissexto2024", "2024-02-29"),
        ("Marco2024", "2024-03-01"),
    ]

    # Registro inválido FORA da janela ainda deve levantar ValueError puro
    with pytest.raises(ValueError) as ei:
        iqa.avaliar_lote(
            [
                {"estacao": "Fora", "data": "2020-01-01", "medicoes": {"SO2": 10.0}},
                {"estacao": "Dentro", "data": "2024-02-29", "medicoes": {"PM25": 10.0}},
            ],
            data_inicio="2024-02-01",
            data_fim="2024-03-01",
        )
    assert type(ei.value) is ValueError


def test_integracao_avaliar_lote_ordenacao_gravidade_6_chaves():
    regs = [
        {"estacao": "Zebra", "data": "2026-05-02", "medicoes": {"PM25": 12.0}},
        {"estacao": "Beta", "data": "2026-05-02", "medicoes": {"CO": 4.4}},
        {"estacao": "A\u0301lamo", "data": "2026-05-02", "medicoes": {"PM25": 12.0, "CO": 4.4}},
        {"estacao": "álamo", "data": "2026-05-01", "medicoes": {"PM10": 54, "CO": 4.4}},
        {"estacao": "Álamo", "data": "2026-05-02", "medicoes": {"O3": 0.054, "CO": 4.4}},
        {"estacao": "Alpha", "medicoes": {"NO2": 53, "PM25": 12.0}},
        {"estacao": "Crítica", "medicoes": {"CO": 12.4}},
    ]
    saida = iqa.avaliar_lote(regs, ordenar_por_gravidade=True)
    assert [(x["estacao"], x.get("data", ""), x["poluente_dominante"]) for x in saida] == [
        ("Crítica", "", "CO"),
        ("álamo", "2026-05-01", "CO"),
        ("Álamo", "2026-05-02", "CO"),
        ("Álamo", "2026-05-02", "CO"),
        ("Alpha", "", "NO2"),
        ("Beta", "2026-05-02", "CO"),
        ("Zebra", "2026-05-02", "PM25"),
    ]
    assert saida[2]["subindices"] == {"PM25": 50, "CO": 50}
    assert saida[3]["subindices"] == {"O3": 50, "CO": 50}


def test_integracao_resumir_lote_round_half_up_vs_half_even_e_filtros():
    # media = 0.125 -> ROUND_HALF_UP = 0.13 (HALF_EVEN daria 0.12)
    regs_8 = [{"estacao": "E1", "medicoes": {"PM10": 1}}] + [
        {"estacao": f"E{i}", "medicoes": {"CO": 0}} for i in range(2, 9)
    ]
    assert iqa.resumir_lote(regs_8)["iqa_medio"] == 0.13

    # 3 alertas em 32 -> 9.375% -> ROUND_HALF_EVEN = 9.38; 1 alerta -> 3.125% -> 3.12
    regs_32 = [{"estacao": "A1", "data": "2024-02-29", "medicoes": {"PM25": 55.5}}] + [
        {"estacao": f"Ok{i}", "data": "2024-02-29", "medicoes": {"CO": 0}} for i in range(31)
    ]
    copia = copy.deepcopy(regs_32)
    r1 = iqa.resumir_lote(regs_32, data_inicio="2024-02-29", data_fim="2024-02-29")
    assert regs_32 == copia
    assert r1["taxa_alerta_pct"] == 3.12 and r1["iqa_medio"] == 4.72

    regs_32[1]["medicoes"] = {"PM25": 55.5}
    regs_32[2]["medicoes"] = {"PM25": 55.5}
    assert iqa.resumir_lote(regs_32)["taxa_alerta_pct"] == 9.38

    with pytest.raises(iqa.DadosInsuficientesError):
        iqa.resumir_lote(regs_32, data_inicio="2024-03-01")


def test_integracao_precedencia_valueerror_puro_sobre_dados_insuficientes():
    for fn in [
        lambda: iqa.avaliar_qualidade_ar({"SO2": None, "PM25": 10.0}, min_poluentes=3),
        lambda: iqa.avaliar_qualidade_ar({"PM25": -1.0}, min_poluentes=2),
        lambda: iqa.avaliar_qualidade_ar({"PM2.5": None, "pm25": None}, min_poluentes=2),
        lambda: iqa.resumir_lote([], min_poluentes=0),
        lambda: iqa.resumir_lote([], data_inicio="2023-02-29"),
        # Registro 0 insuficiente, mas registro 1 tem erro sintático -> ValueError puro vence!
        lambda: iqa.avaliar_lote(
            [
                {"estacao": "A", "medicoes": {"PM25": 10.0}},
                {"estacao": "B", "data": "2023-02-29", "medicoes": {"PM25": 10.0, "CO": 1.0}},
            ],
            min_poluentes=2,
        ),
    ]:
        with pytest.raises(ValueError) as ei:
            fn()
        assert type(ei.value) is ValueError

    # Registro insuficiente FORA da janela (mas sintaticamente válido) ainda levanta DadosInsuficientesError
    for fn in [
        lambda: iqa.avaliar_qualidade_ar({}),
        lambda: iqa.avaliar_qualidade_ar({"PM25": None, "O3": None}),
        lambda: iqa.resumir_lote([]),
        lambda: iqa.avaliar_lote(
            [
                {"estacao": "Fora", "data": "2020-01-01", "medicoes": {"PM25": 10.0}},
                {"estacao": "Dentro", "data": "2024-02-29", "medicoes": {"PM25": 10.0, "CO": 1.0}},
            ],
            min_poluentes=2,
            data_inicio="2024-02-01",
        ),
    ]:
        with pytest.raises(iqa.DadosInsuficientesError):
            fn()


def test_integracao_erros_entrada_e_reexportacao_fachada():
    assert iqa.DadosInsuficientesError is relatorio.DadosInsuficientesError
    assert iqa.classificar_iqa(0) == {"categoria": "boa", "risco": "baixo"}
    assert iqa.classificar_iqa(500) == {"categoria": "pessima", "risco": "emergencia"}

    for fn in [
        lambda: iqa.calcular_subindice("SO2", 10.0),
        lambda: iqa.calcular_subindice("PM25", float("nan")),
        lambda: iqa.calcular_subindice("PM25", (10.0, "ppm")),
        lambda: iqa.classificar_iqa(-1),
        lambda: iqa.classificar_iqa(True),
        lambda: iqa.avaliar_qualidade_ar({"PM25": 10.0}, min_poluentes=True),
        lambda: iqa.avaliar_lote([{"estacao": "  ", "medicoes": {"PM25": 5.0}}]),
        lambda: iqa.avaliar_lote([{"estacao": "A", "medicoes": {"PM25": 5.0}}], ordenar_por_gravidade=1),
        lambda: iqa.resumir_lote("nao_lista"),
    ]:
        with pytest.raises(ValueError) as ei:
            fn()
        assert type(ei.value) is ValueError


def test_integracao_invariante_monotonicidade_e_consistencia_unidades_seed():
    rng = random.Random(20260403)
    limites_e_alt = {
        "PM25": (600.0, "mg/m3", Decimal("0.001")),
        "PM10": (700.0, "mg/m3", Decimal("0.001")),
        "O3": (0.5, "ppb", Decimal("1000")),
        "NO2": (2200.0, "ppm", Decimal("0.001")),
        "CO": (60.0, "ppb", Decimal("1000")),
    }
    for pol, (lim, alt_u, mult_para_alt) in limites_e_alt.items():
        amostras = sorted(round(rng.uniform(0.0, lim), 4) for _ in range(40))
        anterior = -1
        for x in amostras:
            sub = iqa.calcular_subindice(pol, x)
            assert 0 <= sub <= 500
            assert sub >= anterior
            anterior = sub
            alt_val = float(Decimal(str(x)) * mult_para_alt)
            if Decimal(str(alt_val)) == Decimal(str(x)) * mult_para_alt:
                assert iqa.calcular_subindice(pol, (alt_val, alt_u)) == sub


def test_integracao_invariantes_lote_grande_e_resumo_seed():
    rng = random.Random(20260404)
    aliases_por_pol = {
        "PM25": ["PM25", "PM2.5", "pm_2-5"],
        "PM10": ["PM10", "pm-10"],
        "O3": ["O3", "o_3"],
        "NO2": ["NO2", "no-2"],
        "CO": ["CO", "c.o"],
    }
    registros = []
    for i in range(64):
        med = {}
        for pol, aliases in aliases_por_pol.items():
            chave = rng.choice(aliases)
            if rng.random() < 0.2:
                med[chave] = None
            elif pol == "PM25":
                v = round(rng.uniform(0, 550), 2)
                med[chave] = (v, "ug/m3") if rng.random() < 0.5 else v
            elif pol == "PM10":
                med[chave] = round(rng.uniform(0, 650), 1)
            elif pol == "O3":
                v = round(rng.uniform(0, 450), 1)
                med[chave] = (v, "ppb") if rng.random() < 0.5 else round(v / 1000, 4)
            elif pol == "NO2":
                med[chave] = rng.randint(0, 2200)
            else:
                med[chave] = round(rng.uniform(0, 55), 2)
        if all(v is None for v in med.values()):
            med["CO"] = 2.0
        registros.append({
            "estacao": f"  Estac\u0327a\u0303o-{i % 15:02d} ",
            "data": f"2024-02-{(i % 29) + 1:02d}",
            "medicoes": med,
        })

    copia = copy.deepcopy(registros)
    orig = iqa.avaliar_lote(registros, min_poluentes=1, ordenar_por_gravidade=False)
    grav = iqa.avaliar_lote(registros, min_poluentes=1, ordenar_por_gravidade=True)
    resumo = iqa.resumir_lote(registros, min_poluentes=1)

    assert registros == copia
    assert len(orig) == len(grav) == 64
    assert resumo["total_estacoes"] == 64
    assert resumo["iqa_maximo"] == grav[0]["iqa"] == max(x["iqa"] for x in orig)
    assert resumo["estacao_critica"] == grav[0]["estacao"]
    assert sum(resumo["contagem_categorias"].values()) == 64

    iqas_ord = sorted(x["iqa"] for x in orig)
    assert resumo["iqa_medio"] == float((Decimal(sum(iqas_ord)) / Decimal(64)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
    assert resumo["iqa_mediano"] == int((Decimal(iqas_ord[31] + iqas_ord[32]) / 2).quantize(Decimal("1"), rounding=ROUND_HALF_EVEN))
    alertas = sum(1 for v in iqas_ord if v >= 151)
    assert resumo["taxa_alerta_pct"] == float((Decimal(alertas * 100) / Decimal(64)).quantize(Decimal("0.01"), rounding=ROUND_HALF_EVEN))

    for a, b in zip(grav, grav[1:]):
        assert (
            -a["iqa"], -len(a["poluentes_empatados"]), a["poluente_dominante"], a["estacao"].casefold(), a["data"],
        ) <= (
            -b["iqa"], -len(b["poluentes_empatados"]), b["poluente_dominante"], b["estacao"].casefold(), b["data"],
        )


def test_integracao_desempenho_pipeline_completo_subprocesso():
    script = """
import time
from iqa import avaliar_lote, resumir_lote

t0 = time.perf_counter()
registros = [
    {
        "estacao": f"Estação {i % 50:02d}",
        "data": f"2024-02-{(i % 29) + 1:02d}",
        "medicoes": {
            "PM2.5": (0.015 + (i % 40) * 0.002, "mg/m3"),
            "PM10": 40 + (i % 200),
            "O_3": (45 + (i % 90), "ppb"),
            "NO-2": 30 + (i % 300),
            "c.o": 2.0 + (i % 25) * 0.5,
        },
    }
    for i in range(4000)
]
avals = avaliar_lote(registros, min_poluentes=3, ordenar_por_gravidade=True)
res = resumir_lote(registros, min_poluentes=3)
elapsed = time.perf_counter() - t0
assert len(avals) == 4000 and res["total_estacoes"] == 4000
print(f"{elapsed:.4f}")
"""
    env = dict(os.environ)
    env["PYTHONPATH"] = os.getcwd()
    proc = subprocess.run(
        [sys.executable, "-c", script],
        capture_output=True,
        text=True,
        timeout=25.0,
        env=env,
        check=False,
    )
    assert proc.returncode == 0, f"Subprocesso falhou: {proc.stderr}"
    elapsed = float(proc.stdout.strip())
    assert elapsed < 10.0, f"Tempo excessivo ({elapsed:.3f}s)"
