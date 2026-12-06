import copy
import pytest
from posologia import gerar_agenda_doses


def test_agendamento_basico_um_medicamento():
    prescricoes = [{"medicamento": "Amoxicilina", "intervalo_horas": 8, "dose_mg": 500}]
    res = gerar_agenda_doses(prescricoes, "2026-05-10T08:00", 24)
    assert [d["horario"] for d in res["doses"]] == [
        "2026-05-10T08:00",
        "2026-05-10T16:00",
        "2026-05-11T00:00",
    ]
    assert res["puladas"] == []
    assert res["total_por_medicamento_mg"] == {"Amoxicilina": 1500.0}


def test_horizonte_semiaberto_exclui_extremo_final():
    prescricoes = [{"medicamento": "Dipirona", "intervalo_horas": 6, "dose_mg": 500}]
    res = gerar_agenda_doses(prescricoes, "2026-05-10T00:00", 12)
    assert [d["horario"] for d in res["doses"]] == [
        "2026-05-10T00:00",
        "2026-05-10T06:00",
    ]
    assert res["total_por_medicamento_mg"]["Dipirona"] == 1000.0


def test_horizonte_zero_e_lista_vazia():
    res_vazio = gerar_agenda_doses([], "2026-05-10T08:00", 24)
    assert res_vazio == {"doses": [], "puladas": [], "total_por_medicamento_mg": {}}

    prescricoes = [{"medicamento": "Ibuprofeno", "intervalo_horas": 6, "dose_mg": 400}]
    res_zero = gerar_agenda_doses(prescricoes, "2026-05-10T08:00", 0)
    assert res_zero["doses"] == []
    assert res_zero["puladas"] == []
    assert res_zero["total_por_medicamento_mg"] == {"Ibuprofeno": 0.0}


def test_intervalo_fracionario_e_offset():
    prescricoes = [
        {
            "medicamento": "Insulina",
            "intervalo_horas": 4.5,
            "dose_mg": 10,
            "inicio_offset_horas": 1.5,
        }
    ]
    res = gerar_agenda_doses(prescricoes, "2026-05-10T06:00", 16)
    assert [d["horario"] for d in res["doses"]] == [
        "2026-05-10T07:30",
        "2026-05-10T12:00",
        "2026-05-10T16:30",
        "2026-05-10T21:00",
    ]
    assert res["total_por_medicamento_mg"]["Insulina"] == 40.0


def test_limite_diario_pula_excedente_e_reinicia_no_dia_seguinte():
    prescricoes = [
        {
            "medicamento": "Paracetamol",
            "intervalo_horas": 4,
            "dose_mg": 1000,
            "max_diario_mg": 3000,
        }
    ]
    res = gerar_agenda_doses(prescricoes, "2026-05-10T06:00", 30)
    # Dia 10: 06:00, 10:00, 14:00 (ok = 3000); 18:00 e 22:00 puladas
    # Dia 11: 02:00, 06:00, 10:00 (ok = 3000); 12:00 fora do horizonte (06:00+30h=12:00)
    assert [d["horario"] for d in res["doses"]] == [
        "2026-05-10T06:00",
        "2026-05-10T10:00",
        "2026-05-10T14:00",
        "2026-05-11T02:00",
        "2026-05-11T06:00",
        "2026-05-11T10:00",
    ]
    assert [p["horario"] for p in res["puladas"]] == [
        "2026-05-10T18:00",
        "2026-05-10T22:00",
    ]
    assert all(p["motivo"] == "limite_diario" for p in res["puladas"])
    assert res["total_por_medicamento_mg"]["Paracetamol"] == 6000.0


def test_precisao_decimal_no_limite_diario():
    prescricoes = [
        {
            "medicamento": "Levotiroxina",
            "intervalo_horas": 6,
            "dose_mg": 0.1,
            "max_diario_mg": 0.3,
        }
    ]
    res = gerar_agenda_doses(prescricoes, "2026-05-10T00:00", 24)
    # 00:00 (0.1), 06:00 (0.2), 12:00 (0.3 exatamente == limite -> aceito!), 18:00 (0.4 -> pulada)
    assert len(res["doses"]) == 3
    assert len(res["puladas"]) == 1
    assert res["puladas"][0]["horario"] == "2026-05-10T18:00"
    assert res["total_por_medicamento_mg"]["Levotiroxina"] == pytest.approx(0.3, abs=1e-6)


def test_multiplos_medicamentos_ordenacao_desempate_e_unicode():
    prescricoes = [
        {"medicamento": "Ácido Fólico", "intervalo_horas": 12, "dose_mg": 5},
        {"medicamento": "Azitromicina", "intervalo_horas": 12, "dose_mg": 500},
        {"medicamento": "Vitamina D3", "intervalo_horas": 12, "dose_mg": 25, "inicio_offset_horas": 6},
    ]
    res = gerar_agenda_doses(prescricoes, "2026-05-10T08:00", 24)
    pares = [(d["horario"], d["medicamento"]) for d in res["doses"]]
    assert pares == sorted(pares)
    assert pares[0] == ("2026-05-10T08:00", "Azitromicina")
    assert pares[1] == ("2026-05-10T08:00", "Ácido Fólico")
    assert pares[2] == ("2026-05-10T14:00", "Vitamina D3")


def test_offset_maior_que_horizonte_zera_total_mas_mantem_chave():
    prescricoes = [
        {"medicamento": "Omeprazol", "intervalo_horas": 24, "dose_mg": 20, "inicio_offset_horas": 12},
    ]
    res = gerar_agenda_doses(prescricoes, "2026-05-10T08:00", 10)
    assert res["doses"] == []
    assert res["puladas"] == []
    assert res["total_por_medicamento_mg"] == {"Omeprazol": 0.0}


def test_dose_maior_que_max_diario_pula_todas():
    prescricoes = [
        {"medicamento": "Morfina", "intervalo_horas": 8, "dose_mg": 30, "max_diario_mg": 20},
    ]
    res = gerar_agenda_doses(prescricoes, "2026-05-10T00:00", 24)
    assert res["doses"] == []
    assert len(res["puladas"]) == 3
    assert res["total_por_medicamento_mg"] == {"Morfina": 0.0}


def test_imutabilidade_entrada():
    prescricoes = [
        {"medicamento": "Losartana", "intervalo_horas": 12, "dose_mg": 50, "max_diario_mg": 100},
    ]
    copia = copy.deepcopy(prescricoes)
    gerar_agenda_doses(prescricoes, "2026-05-10T08:00", 48)
    assert prescricoes == copia


def test_validacoes_erros_entrada():
    base = [{"medicamento": "A", "intervalo_horas": 6, "dose_mg": 100}]
    with pytest.raises(ValueError):
        gerar_agenda_doses(base, "2026-05-10 08:00", 12)
    with pytest.raises(ValueError):
        gerar_agenda_doses(base, "2026-05-10T08:00Z", 12)
    with pytest.raises(ValueError):
        gerar_agenda_doses(base, "2026-02-30T08:00", 12)
    with pytest.raises(ValueError):
        gerar_agenda_doses(base, "2026-05-10T08:00", -1)
    with pytest.raises(ValueError):
        gerar_agenda_doses(base, "2026-05-10T08:00", True)
    with pytest.raises(ValueError):
        gerar_agenda_doses([{"medicamento": "  ", "intervalo_horas": 6, "dose_mg": 10}], "2026-05-10T08:00", 12)
    with pytest.raises(ValueError):
        gerar_agenda_doses([{"medicamento": "A", "intervalo_horas": 0, "dose_mg": 10}], "2026-05-10T08:00", 12)
    with pytest.raises(ValueError):
        gerar_agenda_doses([{"medicamento": "A", "intervalo_horas": 6, "dose_mg": -5}], "2026-05-10T08:00", 12)
    with pytest.raises(ValueError):
        gerar_agenda_doses([{"medicamento": "A", "intervalo_horas": 6, "dose_mg": 5, "inicio_offset_horas": -1}], "2026-05-10T08:00", 12)
    with pytest.raises(ValueError):
        gerar_agenda_doses([{"medicamento": "A", "intervalo_horas": 6, "dose_mg": 5, "max_diario_mg": 0}], "2026-05-10T08:00", 12)
    with pytest.raises(ValueError):
        gerar_agenda_doses(
            [
                {"medicamento": "A", "intervalo_horas": 6, "dose_mg": 5},
                {"medicamento": "A", "intervalo_horas": 8, "dose_mg": 10},
            ],
            "2026-05-10T08:00",
            12,
        )


def test_horizonte_longo_virada_mes_sem_deriva():
    prescricoes = [
        {"medicamento": "Soro", "intervalo_horas": 0.5, "dose_mg": 2.5},
    ]
    # 30 dias = 720h -> 1440 doses exatas, atravessando fevereiro bissexto (2028-02-29)
    res = gerar_agenda_doses(prescricoes, "2028-02-20T00:00", 720)
    assert len(res["doses"]) == 1440
    assert res["doses"][0]["horario"] == "2028-02-20T00:00"
    assert res["doses"][-1]["horario"] == "2028-03-20T23:30"
    assert res["total_por_medicamento_mg"]["Soro"] == 3600.0


def test_intervalo_decimal_exclui_dose_no_fim_exato():
    prescricoes = [{"medicamento": "A", "intervalo_horas": 0.1, "dose_mg": 1}]
    res = gerar_agenda_doses(prescricoes, "2028-02-29T23:54", 1)
    assert len(res["doses"]) == 10
    assert res["doses"][1]["horario"] == "2028-03-01T00:00"
    assert res["doses"][-1]["horario"] == "2028-03-01T00:48"


def test_dose_fracionaria_quase_na_meia_noite_fica_no_dia_anterior():
    prescricoes = [{
        "medicamento": "A",
        "intervalo_horas": 1,
        "dose_mg": 1,
        "inicio_offset_horas": 0.99999999999,
    }]
    res = gerar_agenda_doses(prescricoes, "2026-05-10T23:00", 1)
    assert res["doses"] == [
        {"horario": "2026-05-10T23:59", "medicamento": "A", "dose_mg": 1.0}
    ]
