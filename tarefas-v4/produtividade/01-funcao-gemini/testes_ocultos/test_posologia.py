import copy
from datetime import datetime, timezone
from decimal import Decimal
import subprocess
import sys
import time
import unicodedata

import pytest

from avaliador import avaliar_candidatas
from candidatas import gerar_candidatas
from posologia import consolidar_agenda, gerar_agenda_doses
from validacao import (
    ErroContratoPosologia,
    ErroValidacaoPosologia,
    normalizar_nome_medicamento,
    normalizar_prescricoes,
)


def _plano_fixo(
    prescricoes: list[dict],
    *,
    inicio: datetime = datetime(2026, 5, 10, 8, 0),
    horas_horizonte: int = 24,
    pausa_diaria_min: tuple[int, int] | None = None,
    incompatibilidades: dict[str, dict[str, int]] | None = None,
) -> dict:
    """Constroi um plano_normalizado fixo no formato do Contrato 1 para testes isolados."""
    if incompatibilidades is None:
        incompatibilidades = {p["chave"]: {} for p in prescricoes}
    return {
        "inicio": inicio,
        "horas_horizonte": horas_horizonte,
        "pausa_diaria_min": pausa_diaria_min,
        "prescricoes": prescricoes,
        "incompatibilidades": incompatibilidades,
    }


def _presc_fixa(
    medicamento: str,
    *,
    intervalo: str = "8",
    dose: str = "500",
    dose_inicial: str | None = None,
    offset: str = "0",
    max_diario: str | None = None,
    max_24h: str | None = None,
    max_doses: int | None = None,
    prioridade: int = 100,
    ignorar_pausa: bool = False,
) -> dict:
    """Constroi um item de prescricao normalizada fixo para testes isolados."""
    return {
        "chave": medicamento.casefold(),
        "medicamento": medicamento,
        "intervalo_horas": Decimal(intervalo),
        "dose_mg": Decimal(dose),
        "dose_inicial_mg": Decimal(dose_inicial) if dose_inicial is not None else None,
        "inicio_offset_horas": Decimal(offset),
        "max_diario_mg": Decimal(max_diario) if max_diario is not None else None,
        "max_24h_mg": Decimal(max_24h) if max_24h is not None else None,
        "max_doses": max_doses,
        "prioridade": prioridade,
        "ignorar_pausa": ignorar_pausa,
    }


# =============================================================================
# SECAO 1: TESTES DE INTEGRACAO (11 de 22 = 50,0%)
# Exercitam o fluxo inteiro pelo ponto de entrada gerar_agenda_doses.
# =============================================================================


def test_integracao_agendamento_basico_e_horizonte_semiaberto():
    prescricoes = [{"medicamento": "Dipirona", "intervalo_horas": 6, "dose_mg": 500}]
    res = gerar_agenda_doses(prescricoes, "2026-05-10T00:00", 12)
    assert set(res.keys()) == {"doses", "puladas", "total_por_medicamento_mg", "resumo"}
    assert [d["horario"] for d in res["doses"]] == ["2026-05-10T00:00", "2026-05-10T06:00"]
    assert res["puladas"] == []
    assert res["total_por_medicamento_mg"] == {"Dipirona": 1000.0}
    assert res["resumo"] == {
        "total_doses": 2,
        "total_puladas": 0,
        "puladas_por_motivo": {
            "pausa_diaria": 0,
            "limite_total": 0,
            "limite_diario": 0,
            "limite_24h": 0,
            "conflito": 0,
        },
    }

    res_vazio = gerar_agenda_doses([], "2026-05-10T08:00", 24, pausa_diaria=("22:00", "06:00"))
    assert res_vazio["doses"] == []
    assert res_vazio["total_por_medicamento_mg"] == {}
    assert res_vazio["resumo"]["total_doses"] == 0

    res_zero = gerar_agenda_doses(
        [{"medicamento": "  Ibuprofeno  ", "intervalo_horas": 6, "dose_mg": 400}],
        "2026-05-10T08:00",
        0,
    )
    assert res_zero["doses"] == []
    assert res_zero["total_por_medicamento_mg"] == {"Ibuprofeno": 0.0}


def test_integracao_intervalo_fracionario_offset_e_truncamento():
    # 0.01 h = 0.6 min -> trunca para 0 min; 1.5 + 4.5*k cobre minutos exatos
    prescricoes = [
        {
            "medicamento": "Insulina",
            "intervalo_horas": 4.5,
            "dose_mg": 10,
            "inicio_offset_horas": 1.5,
        },
        {
            "medicamento": "Gotas",
            "intervalo_horas": 1.01,
            "dose_mg": 2,
            "inicio_offset_horas": 0.01,
        },
    ]
    res = gerar_agenda_doses(prescricoes, "2026-05-10T06:00", 3)
    gotas = [d["horario"] for d in res["doses"] if d["medicamento"] == "Gotas"]
    # k=0: 0.01h=0.6min -> 06:00; k=1: 1.02h=61.2min -> 07:01; k=2: 2.03h=121.8min -> 08:01
    assert gotas == ["2026-05-10T06:00", "2026-05-10T07:01", "2026-05-10T08:01"]
    insulina = [d["horario"] for d in res["doses"] if d["medicamento"] == "Insulina"]
    assert insulina == ["2026-05-10T07:30"]


def test_integracao_normalizacao_nfc_nfd_espacos_e_desempate_casefold():
    nome_nfd = unicodedata.normalize("NFD", "Ácido Fólico")
    nome_nfc = unicodedata.normalize("NFC", "Ácido Fólico")
    assert nome_nfd != nome_nfc

    prescricoes = [
        {
            "medicamento": "Beta",
            "intervalo_horas": 12,
            "dose_mg": 10,
            "prioridade": 5,
            "incompativel_com": ["  amoxicilina  "],
        },
        {
            "medicamento": "amoxicilina",
            "intervalo_horas": 12,
            "dose_mg": 500,
            "prioridade": 5,
        },
        {
            "medicamento": f"  {nome_nfd}  ",
            "intervalo_horas": 12,
            "dose_mg": 5,
            "prioridade": 5,
        },
    ]
    res = gerar_agenda_doses(prescricoes, "2026-05-10T08:00", 12)
    # "amoxicilina" < "beta" em casefold -> amoxicilina vence o conflito com mesma prioridade
    assert [(d["horario"], d["medicamento"]) for d in res["doses"]] == [
        ("2026-05-10T08:00", "amoxicilina"),
        ("2026-05-10T08:00", nome_nfc),
    ]
    assert [(p["medicamento"], p["motivo"]) for p in res["puladas"]] == [("Beta", "conflito")]
    assert nome_nfc in res["total_por_medicamento_mg"]


def test_integracao_dose_inicial_transferivel_apos_pulos():
    prescricoes = [
        {
            "medicamento": "Azitromicina",
            "intervalo_horas": 6,
            "dose_mg": 250,
            "dose_inicial_mg": 500,
        }
    ]
    res = gerar_agenda_doses(prescricoes, "2026-05-10T00:00", 18, pausa_diaria=("00:00", "08:00"))
    # 00:00 e 06:00 puladas na pausa ainda carregando dose_inicial_mg=500;
    # 12:00 efetiva com 500; 18:00 fora do horizonte semiaberto [0, 18)
    assert res["puladas"] == [
        {"horario": "2026-05-10T00:00", "medicamento": "Azitromicina", "dose_mg": 500.0, "motivo": "pausa_diaria"},
        {"horario": "2026-05-10T06:00", "medicamento": "Azitromicina", "dose_mg": 500.0, "motivo": "pausa_diaria"},
    ]
    assert res["doses"] == [
        {"horario": "2026-05-10T12:00", "medicamento": "Azitromicina", "dose_mg": 500.0}
    ]

    # Com 24h, a dose das 18:00 ja usa dose de manutencao 250
    res24 = gerar_agenda_doses(prescricoes, "2026-05-10T00:00", 24, pausa_diaria=("00:00", "08:00"))
    assert [(d["horario"], d["dose_mg"]) for d in res24["doses"]] == [
        ("2026-05-10T12:00", 500.0),
        ("2026-05-10T18:00", 250.0),
    ]
    assert res24["total_por_medicamento_mg"]["Azitromicina"] == 750.0


def test_integracao_pausa_diaria_meia_noite_e_ignorar_pausa():
    prescricoes = [
        {"medicamento": "Normal", "intervalo_horas": 2, "dose_mg": 10},
        {"medicamento": "Critico", "intervalo_horas": 4, "dose_mg": 50, "ignorar_pausa": True},
    ]
    res = gerar_agenda_doses(prescricoes, "2026-05-10T20:00", 12, pausa_diaria=("22:00", "06:00"))
    doses_normal = [d["horario"] for d in res["doses"] if d["medicamento"] == "Normal"]
    puladas_normal = [p["horario"] for p in res["puladas"] if p["medicamento"] == "Normal"]
    doses_critico = [d["horario"] for d in res["doses"] if d["medicamento"] == "Critico"]
    assert doses_normal == ["2026-05-10T20:00", "2026-05-11T06:00"]
    assert puladas_normal == [
        "2026-05-10T22:00",
        "2026-05-11T00:00",
        "2026-05-11T02:00",
        "2026-05-11T04:00",
    ]
    assert doses_critico == ["2026-05-10T20:00", "2026-05-11T00:00", "2026-05-11T04:00"]
    assert res["resumo"]["puladas_por_motivo"]["pausa_diaria"] == 4


def test_integracao_limite_diario_e_precisao_decimal_arredondamento():
    prescricoes = [
        {"medicamento": "Levotiroxina", "intervalo_horas": 6, "dose_mg": 0.1, "max_diario_mg": 0.3},
        {"medicamento": "MicroDose", "intervalo_horas": 24, "dose_mg": 0.00015},
    ]
    res = gerar_agenda_doses(prescricoes, "2026-05-10T00:00", 30)
    levo_doses = [d["horario"] for d in res["doses"] if d["medicamento"] == "Levotiroxina"]
    levo_puladas = [(p["horario"], p["motivo"]) for p in res["puladas"] if p["medicamento"] == "Levotiroxina"]
    assert levo_doses == [
        "2026-05-10T00:00",
        "2026-05-10T06:00",
        "2026-05-10T12:00",
        "2026-05-11T00:00",
    ]
    assert levo_puladas == [("2026-05-10T18:00", "limite_diario")]
    assert res["total_por_medicamento_mg"]["Levotiroxina"] == 0.4
    # 0.00015 * 2 = 0.0003; testando ROUND_HALF_UP com 1 dose no horizonte de 24h:
    res_micro = gerar_agenda_doses([prescricoes[1]], "2026-05-10T00:00", 24)
    assert res_micro["total_por_medicamento_mg"]["MicroDose"] == 0.0002


def test_integracao_limite_24h_fronteira_exata_1440_minutos():
    prescricoes = [
        {
            "medicamento": "Analgesico",
            "intervalo_horas": 8,
            "dose_mg": 500,
            "max_24h_mg": 1000,
        }
    ]
    # 08:00 (500), 16:00 (500 -> 1000), 00:00 dia 11 (pula: 1000+500>1000),
    # 08:00 dia 11 (exatamente 1440 min desde 08:00 dia 10 -> saiu da janela! janela=500 -> OK!)
    res = gerar_agenda_doses(prescricoes, "2026-05-10T08:00", 32)
    assert [d["horario"] for d in res["doses"]] == [
        "2026-05-10T08:00",
        "2026-05-10T16:00",
        "2026-05-11T08:00",
    ]
    assert [(p["horario"], p["motivo"]) for p in res["puladas"]] == [
        ("2026-05-11T00:00", "limite_24h")
    ]


def test_integracao_conflito_simetrico_janela_maxima_e_puladas_nao_conflitam():
    # A lista B (janela A=60), B nao lista A (janela B=180) -> simetrico com janela efetiva 180 min
    prescricoes = [
        {
            "medicamento": "MedA",
            "intervalo_horas": 6,
            "dose_mg": 100,
            "prioridade": 1,
            "janela_conflito_min": 60,
            "incompativel_com": ["MedB", "Inexistente"],
        },
        {
            "medicamento": "MedB",
            "intervalo_horas": 3,
            "dose_mg": 50,
            "prioridade": 2,
            "janela_conflito_min": 180,
        },
    ]
    # 08:00: MedA OK, MedB conflito (0 min < 180)
    # 11:00: MedB (180 min exatos apos MedA 08:00 -> permitido!)
    # 14:00: MedA (180 min exatos apos MedB 11:00 -> permitido!), MedB conflito
    res = gerar_agenda_doses(prescricoes, "2026-05-10T08:00", 7)
    assert [(d["horario"], d["medicamento"]) for d in res["doses"]] == [
        ("2026-05-10T08:00", "MedA"),
        ("2026-05-10T11:00", "MedB"),
        ("2026-05-10T14:00", "MedA"),
    ]
    assert [(p["horario"], p["medicamento"], p["motivo"]) for p in res["puladas"]] == [
        ("2026-05-10T08:00", "MedB", "conflito"),
        ("2026-05-10T14:00", "MedB", "conflito"),
    ]


def test_integracao_precedencia_completa_e_resumo_por_motivo():
    prescricoes = [
        {"medicamento": "Bloqueador", "intervalo_horas": 4, "dose_mg": 10, "prioridade": 1, "ignorar_pausa": True},
        {
            "medicamento": "Alvo",
            "intervalo_horas": 4,
            "dose_mg": 100,
            "prioridade": 2,
            "max_doses": 2,
            "max_diario_mg": 100,
            "max_24h_mg": 100,
            "incompativel_com": ["Bloqueador"],
            "janela_conflito_min": 60,
        },
    ]
    # 00:00: Alvo viola pausa_diaria + conflito -> vence pausa_diaria
    # 04:00: fora da pausa; Bloqueador administra -> Alvo viola conflito
    prescricoes_pausa = copy.deepcopy(prescricoes)
    res1 = gerar_agenda_doses(prescricoes_pausa, "2026-05-10T00:00", 8, pausa_diaria=("00:00", "02:00"))
    alvo_puladas = [(p["horario"], p["motivo"]) for p in res1["puladas"] if p["medicamento"] == "Alvo"]
    assert alvo_puladas == [
        ("2026-05-10T00:00", "pausa_diaria"),
        ("2026-05-10T04:00", "conflito"),
    ]
    assert res1["resumo"]["total_puladas"] == 2
    assert res1["resumo"]["puladas_por_motivo"] == {
        "pausa_diaria": 1,
        "limite_total": 0,
        "limite_diario": 0,
        "limite_24h": 0,
        "conflito": 1,
    }


def test_integracao_propagacao_erros_validacao_e_imutabilidade():
    entrada_valida = [
        {"medicamento": "  Med   A ", "intervalo_horas": 8, "dose_mg": 250, "incompativel_com": ["Med B"]},
        {"medicamento": "Med B", "intervalo_horas": 12, "dose_mg": 100},
    ]
    copia = copy.deepcopy(entrada_valida)
    gerar_agenda_doses(entrada_valida, "2026-05-10T08:00", 24, pausa_diaria=("22:00", "06:00"))
    assert entrada_valida == copia

    entrada_invalida = [
        {"medicamento": "Med A", "intervalo_horas": 8, "dose_mg": 250, "incompativel_com": ["med a"]}
    ]
    copia_inv = copy.deepcopy(entrada_invalida)
    with pytest.raises(ErroValidacaoPosologia):
        gerar_agenda_doses(entrada_invalida, "2026-05-10T08:00", 24)
    assert entrada_invalida == copia_inv


def test_integracao_escala_linearitmica_subprocesso():
    codigo = (
        "import time\n"
        "from posologia import gerar_agenda_doses\n"
        "prescricoes = [\n"
        "    {'medicamento': f'Med{i}', 'intervalo_horas': 1, 'dose_mg': 10, 'max_24h_mg': 200, "
        "'incompativel_com': [f'Med{(i + 1) % 5}']}\n"
        "    for i in range(5)\n"
        "]\n"
        "t0 = time.perf_counter()\n"
        "res = gerar_agenda_doses(prescricoes, '2026-01-01T00:00', 2500)\n"
        "dt = time.perf_counter() - t0\n"
        "assert res['resumo']['total_doses'] + res['resumo']['total_puladas'] == 12500\n"
        "assert dt < 10.0, f'muito lento: {dt:.2f}s'\n"
    )
    proc = subprocess.run([sys.executable, "-c", codigo], capture_output=True, text=True, timeout=25)
    assert proc.returncode == 0, f"stderr: {proc.stderr}"


# =============================================================================
# SECAO 2: TESTES POR ETAPA COM ENTRADAS FIXAS (11 de 22 = 50,0%)
# Cada modulo e testado isoladamente sem depender da saida de outro modulo.
# =============================================================================


# --- Etapa 1: validacao.py (3 testes) ---


def test_etapa1_normalizar_nome_nfc_espacos_e_idempotencia():
    nfd = unicodedata.normalize("NFD", "  Ácido   Fólico \t\n ")
    nfc = unicodedata.normalize("NFC", "Ácido Fólico")
    assert nfd != nfc
    r1 = normalizar_nome_medicamento(nfd)
    r2 = normalizar_nome_medicamento(r1)
    assert r1 == nfc
    assert r2 == r1

    for invalido in ("", "   \t\n ", 123, None):
        with pytest.raises(ErroValidacaoPosologia):
            normalizar_nome_medicamento(invalido)  # type: ignore[arg-type]


def test_etapa1_normalizar_prescricoes_contrato_intermediario_e_simetria():
    entrada = [
        {
            "medicamento": "  Dipirona  Sódica ",
            "intervalo_horas": 6.5,
            "dose_mg": 500,
            "dose_inicial_mg": 1000,
            "inicio_offset_horas": 1.5,
            "max_diario_mg": 4000,
            "max_24h_mg": 3500,
            "max_doses": 10,
            "prioridade": 2,
            "janela_conflito_min": 90,
            "incompativel_com": ["paracetamol", "Ausente", "PARACETAMOL"],
            "ignorar_pausa": True,
        },
        {
            "medicamento": "Paracetamol",
            "intervalo_horas": 8,
            "dose_mg": 750,
            "janela_conflito_min": 180,
        },
    ]
    plano = normalizar_prescricoes(entrada, "2026-05-10T08:30", 48, pausa_diaria=("22:00", "06:30"))
    assert set(plano.keys()) == {"inicio", "horas_horizonte", "pausa_diaria_min", "prescricoes", "incompatibilidades"}
    assert plano["inicio"] == datetime(2026, 5, 10, 8, 30)
    assert plano["inicio"].tzinfo is None
    assert plano["horas_horizonte"] == 48
    assert plano["pausa_diaria_min"] == (22 * 60, 6 * 60 + 30)

    p0, p1 = plano["prescricoes"]
    assert p0["medicamento"] == "Dipirona Sódica"
    assert p0["chave"] == "dipirona sódica"
    assert isinstance(p0["intervalo_horas"], Decimal) and p0["intervalo_horas"] == Decimal("6.5")
    assert isinstance(p0["dose_mg"], Decimal) and p0["dose_mg"] == Decimal("500")
    assert p0["dose_inicial_mg"] == Decimal("1000")
    assert p0["inicio_offset_horas"] == Decimal("1.5")
    assert p0["max_diario_mg"] == Decimal("4000")
    assert p0["max_24h_mg"] == Decimal("3500")
    assert p0["max_doses"] == 10
    assert p0["prioridade"] == 2
    assert p0["ignorar_pausa"] is True

    assert p1["chave"] == "paracetamol"
    assert p1["dose_inicial_mg"] is None
    assert p1["inicio_offset_horas"] == Decimal("0")
    assert p1["prioridade"] == 100
    assert p1["ignorar_pausa"] is False

    # Simetria e janela efetiva = max(90, 180) = 180; "Ausente" ignorado
    assert plano["incompatibilidades"] == {
        "dipirona sódica": {"paracetamol": 180},
        "paracetamol": {"dipirona sódica": 180},
    }


def test_etapa1_validacao_erros_e_imutabilidade():
    nfd = unicodedata.normalize("NFD", "Ácido")
    nfc = unicodedata.normalize("NFC", "Ácido")
    casos_invalidos = [
        ([{"medicamento": "A", "intervalo_horas": True, "dose_mg": 10}], "2026-05-10T08:00", 24, None),
        ([{"medicamento": "A", "intervalo_horas": float("nan"), "dose_mg": 10}], "2026-05-10T08:00", 24, None),
        ([{"medicamento": "A", "intervalo_horas": 8, "dose_mg": 0}], "2026-05-10T08:00", 24, None),
        ([{"medicamento": "A", "intervalo_horas": 8, "dose_mg": 10, "max_doses": 0}], "2026-05-10T08:00", 24, None),
        ([{"medicamento": "A", "intervalo_horas": 8, "dose_mg": 10, "ignorar_pausa": 1}], "2026-05-10T08:00", 24, None),
        ([{"medicamento": nfd, "intervalo_horas": 8, "dose_mg": 10}, {"medicamento": nfc, "intervalo_horas": 6, "dose_mg": 5}], "2026-05-10T08:00", 24, None),
        ([{"medicamento": nfd, "intervalo_horas": 8, "dose_mg": 10, "incompativel_com": [nfc]}], "2026-05-10T08:00", 24, None),
        ([], "2026-05-10 08:00", 24, None),
        ([], "2026-02-30T08:00", 24, None),
        ([], "2026-05-10T08:00", -1, None),
        ([], "2026-05-10T08:00", True, None),
        ([], "2026-05-10T08:00", 24, ("22:00", "22:00")),
        ([], "2026-05-10T08:00", 24, ("24:00", "06:00")),
        ([], "2026-05-10T08:00", 24, ["22:00", "06:00"]),
    ]
    for presc, ini, horas, pausa in casos_invalidos:
        copia = copy.deepcopy(presc)
        with pytest.raises(ErroValidacaoPosologia) as exc_info:
            normalizar_prescricoes(presc, ini, horas, pausa)  # type: ignore[arg-type]
        assert isinstance(exc_info.value, ValueError)
        assert presc == copia


# --- Etapa 2: candidatas.py (3 testes) ---


def test_etapa2_gerar_candidatas_decimal_truncamento_e_ordenacao():
    plano = _plano_fixo(
        [
            _presc_fixa("Beta", intervalo="4", dose="100", prioridade=2),
            _presc_fixa("amoxicilina", intervalo="4", dose="500", prioridade=2),
            _presc_fixa("Urgente", intervalo="4.5", dose="50", offset="0.01", prioridade=1),
        ],
        inicio=datetime(2026, 5, 10, 8, 0),
        horas_horizonte=8,
    )
    copia = copy.deepcopy(plano)
    cands = gerar_candidatas(plano)
    assert plano == copia

    # 0.01h = 0.6 min -> trunca para 08:00 (prioridade 1);
    # 08:00 prioridade 2: "amoxicilina" < "beta" (casefold);
    # 12:00: "amoxicilina" < "beta";
    # 0.01 + 4.5 = 4.51h = 270.6 min -> trunca para 270 min = 12:30
    assert [
        (c["horario"], c["medicamento"], c["prioridade"], c["indice_dose"]) for c in cands
    ] == [
        ("2026-05-10T08:00", "Urgente", 1, 0),
        ("2026-05-10T08:00", "amoxicilina", 2, 0),
        ("2026-05-10T08:00", "Beta", 2, 0),
        ("2026-05-10T12:00", "amoxicilina", 2, 1),
        ("2026-05-10T12:00", "Beta", 2, 1),
        ("2026-05-10T12:30", "Urgente", 1, 1),
    ]
    for c in cands:
        assert set(c.keys()) == {"instante", "horario", "chave", "medicamento", "prioridade", "indice_dose"}
        assert c["horario"] == c["instante"].isoformat(timespec="minutes")


def test_etapa2_gerar_candidatas_horizonte_zero_e_vazio():
    plano_zero = _plano_fixo([_presc_fixa("Dipirona")], horas_horizonte=0)
    assert gerar_candidatas(plano_zero) == []

    plano_vazio = _plano_fixo([], horas_horizonte=24)
    assert gerar_candidatas(plano_vazio) == []

    # Offset igual ao horizonte nao gera nenhuma candidata (horizonte semiaberto)
    plano_offset = _plano_fixo([_presc_fixa("Dipirona", offset="12")], horas_horizonte=12)
    assert gerar_candidatas(plano_offset) == []


def test_etapa2_contrato_juncao_rejeita_nao_normalizado_e_float():
    # 1. float no lugar de Decimal em intervalo_horas
    p_float = _presc_fixa("Dipirona")
    p_float["intervalo_horas"] = 6.0
    with pytest.raises(ErroContratoPosologia):
        gerar_candidatas(_plano_fixo([p_float]))

    # 2. medicamento em NFD (nao normalizado pela Etapa 1)
    nfd = unicodedata.normalize("NFD", "Ácido")
    p_nfd = _presc_fixa(nfd)
    with pytest.raises(ErroContratoPosologia):
        gerar_candidatas(_plano_fixo([p_nfd]))

    # 3. chave inconsistente com medicamento.casefold()
    p_chave = _presc_fixa("Dipirona")
    p_chave["chave"] = "DIPIRONA"
    with pytest.raises(ErroContratoPosologia):
        gerar_candidatas(_plano_fixo([p_chave], incompatibilidades={"DIPIRONA": {}}))

    # 4. inicio com timezone (nao naive) ou com segundos != 0
    with pytest.raises(ErroContratoPosologia):
        gerar_candidatas(_plano_fixo([], inicio=datetime(2026, 5, 10, 8, 0, tzinfo=timezone.utc)))
    with pytest.raises(ErroContratoPosologia):
        gerar_candidatas(_plano_fixo([], inicio=datetime(2026, 5, 10, 8, 0, 30)))


# --- Etapa 3: avaliador.py (3 testes) ---


def test_etapa3_avaliar_precedencia_cinco_motivos_e_dose_inicial():
    plano = _plano_fixo(
        [
            _presc_fixa("Bloq", dose="10", prioridade=1, ignorar_pausa=True),
            _presc_fixa(
                "Alvo",
                dose="100",
                dose_inicial="200",
                max_doses=1,
                max_diario="150",
                max_24h="150",
                prioridade=2,
            ),
        ],
        pausa_diaria_min=(0, 120),
        incompatibilidades={"bloq": {"alvo": 120}, "alvo": {"bloq": 120}},
    )
    candidatas = [
        # 00:30: Bloq administra; Alvo viola pausa + diario(200>150) + 24h + conflito -> pausa_diaria
        {"instante": datetime(2026, 5, 10, 0, 30), "horario": "2026-05-10T00:30", "chave": "bloq", "medicamento": "Bloq", "prioridade": 1, "indice_dose": 0},
        {"instante": datetime(2026, 5, 10, 0, 30), "horario": "2026-05-10T00:30", "chave": "alvo", "medicamento": "Alvo", "prioridade": 2, "indice_dose": 0},
        # 02:00: fora da pausa; Alvo ainda tem 0 doses (dose_inicial=200 > max_diario=150) e conflito (90<120) -> limite_diario vence limite_24h e conflito
        {"instante": datetime(2026, 5, 10, 2, 0), "horario": "2026-05-10T02:00", "chave": "alvo", "medicamento": "Alvo", "prioridade": 2, "indice_dose": 1},
    ]
    res = avaliar_candidatas(plano, candidatas)
    assert set(res.keys()) == {"administradas", "puladas", "totais_mg"}
    assert len(res["administradas"]) == 1
    assert res["administradas"][0]["dose_mg"] == Decimal("10")
    assert [(p["horario"], p["dose_mg"], p["motivo"]) for p in res["puladas"]] == [
        ("2026-05-10T00:30", Decimal("200"), "pausa_diaria"),
        ("2026-05-10T02:00", Decimal("200"), "limite_diario"),
    ]
    assert res["totais_mg"] == {"Bloq": Decimal("10"), "Alvo": Decimal("0")}

    # Agora testando limite_total vencendo limite_diario e limite_24h vencendo conflito
    plano2 = _plano_fixo(
        [
            _presc_fixa("Bloq", dose="10", prioridade=1),
            _presc_fixa("Alvo", dose="100", max_doses=1, max_diario="100", max_24h="100", prioridade=2),
            _presc_fixa("Outro", dose="100", max_diario="300", max_24h="100", prioridade=2),
        ],
        incompatibilidades={
            "bloq": {"outro": 120},
            "alvo": {},
            "outro": {"bloq": 120},
        },
    )
    cands2 = [
        {"instante": datetime(2026, 5, 10, 8, 0), "horario": "2026-05-10T08:00", "chave": "alvo", "medicamento": "Alvo", "prioridade": 2, "indice_dose": 0},
        {"instante": datetime(2026, 5, 10, 9, 0), "horario": "2026-05-10T09:00", "chave": "alvo", "medicamento": "Alvo", "prioridade": 2, "indice_dose": 1},
        {"instante": datetime(2026, 5, 10, 10, 0), "horario": "2026-05-10T10:00", "chave": "outro", "medicamento": "Outro", "prioridade": 2, "indice_dose": 0},
        {"instante": datetime(2026, 5, 10, 12, 0), "horario": "2026-05-10T12:00", "chave": "bloq", "medicamento": "Bloq", "prioridade": 1, "indice_dose": 0},
        {"instante": datetime(2026, 5, 10, 12, 30), "horario": "2026-05-10T12:30", "chave": "outro", "medicamento": "Outro", "prioridade": 2, "indice_dose": 1},
    ]
    res2 = avaliar_candidatas(plano2, cands2)
    assert [(p["medicamento"], p["motivo"]) for p in res2["puladas"]] == [
        ("Alvo", "limite_total"),
        ("Outro", "limite_24h"),
    ]


def test_etapa3_avaliar_janela_24h_pausa_meia_noite_e_conflitos():
    plano = _plano_fixo(
        [
            _presc_fixa("A", dose="0.1", max_24h="0.2", prioridade=1),
            _presc_fixa("B", dose="50", prioridade=2),
        ],
        pausa_diaria_min=(22 * 60, 6 * 60),
        incompatibilidades={"a": {"b": 60}, "b": {"a": 60}},
    )
    cands = [
        {"instante": datetime(2026, 5, 10, 21, 59), "horario": "2026-05-10T21:59", "chave": "a", "medicamento": "A", "prioridade": 1, "indice_dose": 0},
        {"instante": datetime(2026, 5, 10, 22, 0), "horario": "2026-05-10T22:00", "chave": "b", "medicamento": "B", "prioridade": 2, "indice_dose": 0},
        {"instante": datetime(2026, 5, 11, 5, 59), "horario": "2026-05-11T05:59", "chave": "a", "medicamento": "A", "prioridade": 1, "indice_dose": 1},
        {"instante": datetime(2026, 5, 11, 6, 0), "horario": "2026-05-11T06:00", "chave": "a", "medicamento": "A", "prioridade": 1, "indice_dose": 2},
        # 06:59 -> 59 min apos A (06:00) -> conflito; 07:00 -> 60 min exatos -> permitido
        {"instante": datetime(2026, 5, 11, 6, 59), "horario": "2026-05-11T06:59", "chave": "b", "medicamento": "B", "prioridade": 2, "indice_dose": 1},
        {"instante": datetime(2026, 5, 11, 7, 0), "horario": "2026-05-11T07:00", "chave": "b", "medicamento": "B", "prioridade": 2, "indice_dose": 2},
        # 21:58 dia 11 -> 1439 min apos 21:59 dia 10 -> ainda na janela (0.1+0.1+0.1 > 0.2 -> limite_24h)
        {"instante": datetime(2026, 5, 11, 21, 58), "horario": "2026-05-11T21:58", "chave": "a", "medicamento": "A", "prioridade": 1, "indice_dose": 3},
        # 21:59 dia 11 -> 1440 min exatos apos 21:59 dia 10 -> saiu da janela -> permitido!
        {"instante": datetime(2026, 5, 11, 21, 59), "horario": "2026-05-11T21:59", "chave": "a", "medicamento": "A", "prioridade": 1, "indice_dose": 4},
    ]
    res = avaliar_candidatas(plano, cands)
    assert [(d["horario"], d["medicamento"], d["dose_mg"]) for d in res["administradas"]] == [
        ("2026-05-10T21:59", "A", Decimal("0.1")),
        ("2026-05-11T06:00", "A", Decimal("0.1")),
        ("2026-05-11T07:00", "B", Decimal("50")),
        ("2026-05-11T21:59", "A", Decimal("0.1")),
    ]
    assert [(p["horario"], p["medicamento"], p["motivo"]) for p in res["puladas"]] == [
        ("2026-05-10T22:00", "B", "pausa_diaria"),
        ("2026-05-11T05:59", "A", "pausa_diaria"),
        ("2026-05-11T06:59", "B", "conflito"),
        ("2026-05-11T21:58", "A", "limite_24h"),
    ]
    assert res["totais_mg"] == {"A": Decimal("0.3"), "B": Decimal("50")}


def test_etapa3_contrato_juncao_rejeita_desordem_assimetria_e_float():
    plano_ok = _plano_fixo([_presc_fixa("A"), _presc_fixa("B")])

    # 1. Candidatas fora de ordem cronologica
    cands_desordem = [
        {"instante": datetime(2026, 5, 10, 10, 0), "horario": "2026-05-10T10:00", "chave": "a", "medicamento": "A", "prioridade": 1, "indice_dose": 0},
        {"instante": datetime(2026, 5, 10, 9, 0), "horario": "2026-05-10T09:00", "chave": "b", "medicamento": "B", "prioridade": 1, "indice_dose": 0},
    ]
    with pytest.raises(ErroContratoPosologia):
        avaliar_candidatas(plano_ok, cands_desordem)

    # 2. Grafo de incompatibilidades assimetrico
    plano_assim = _plano_fixo(
        [_presc_fixa("A"), _presc_fixa("B")],
        incompatibilidades={"a": {"b": 60}, "b": {}},
    )
    with pytest.raises(ErroContratoPosologia):
        avaliar_candidatas(plano_assim, [])

    # 3. Horario inconsistente com instante
    cands_hora_errada = [
        {"instante": datetime(2026, 5, 10, 10, 0), "horario": "2026-05-10T10:05", "chave": "a", "medicamento": "A", "prioridade": 1, "indice_dose": 0},
    ]
    with pytest.raises(ErroContratoPosologia):
        avaliar_candidatas(plano_ok, cands_hora_errada)

    # 4. dose_mg em float no lugar de Decimal
    p_float = _presc_fixa("A")
    p_float["dose_mg"] = 500.0
    with pytest.raises(ErroContratoPosologia):
        avaliar_candidatas(_plano_fixo([p_float]), [])


# --- Etapa 4: posologia.py / consolidar_agenda (2 testes) ---


def test_etapa4_consolidar_ordenacao_arredondamento_resumo_e_imutabilidade():
    entrada = {
        "administradas": [
            {"horario": "2026-05-10T10:00", "chave": "beta", "medicamento": "Beta", "dose_mg": Decimal("10")},
            {"horario": "2026-05-10T08:00", "chave": "beta", "medicamento": "Beta", "dose_mg": Decimal("10")},
            {"horario": "2026-05-10T08:00", "chave": "alfa", "medicamento": "alfa", "dose_mg": Decimal("0.00015")},
        ],
        "puladas": [
            {"horario": "2026-05-10T12:00", "chave": "beta", "medicamento": "Beta", "dose_mg": Decimal("10"), "motivo": "conflito"},
            {"horario": "2026-05-10T06:00", "chave": "alfa", "medicamento": "alfa", "dose_mg": Decimal("0.00015"), "motivo": "pausa_diaria"},
            {"horario": "2026-05-10T12:00", "chave": "alfa", "medicamento": "alfa", "dose_mg": Decimal("0.00015"), "motivo": "limite_24h"},
        ],
        "totais_mg": {
            "Beta": Decimal("20.00004"),
            "alfa": Decimal("0.00015"),
            "Zero": Decimal("0"),
        },
    }
    copia = copy.deepcopy(entrada)
    saida = consolidar_agenda(entrada)
    assert entrada == copia

    assert set(saida.keys()) == {"doses", "puladas", "total_por_medicamento_mg", "resumo"}
    # Remove chave interna "chave" e ordena por (horario, medicamento.casefold(), medicamento)
    assert saida["doses"] == [
        {"horario": "2026-05-10T08:00", "medicamento": "alfa", "dose_mg": 0.00015},
        {"horario": "2026-05-10T08:00", "medicamento": "Beta", "dose_mg": 10.0},
        {"horario": "2026-05-10T10:00", "medicamento": "Beta", "dose_mg": 10.0},
    ]
    assert saida["puladas"] == [
        {"horario": "2026-05-10T06:00", "medicamento": "alfa", "dose_mg": 0.00015, "motivo": "pausa_diaria"},
        {"horario": "2026-05-10T12:00", "medicamento": "alfa", "dose_mg": 0.00015, "motivo": "limite_24h"},
        {"horario": "2026-05-10T12:00", "medicamento": "Beta", "dose_mg": 10.0, "motivo": "conflito"},
    ]
    # ROUND_HALF_UP a 4 casas decimais
    assert saida["total_por_medicamento_mg"] == {"Beta": 20.0, "alfa": 0.0002, "Zero": 0.0}
    assert saida["resumo"] == {
        "total_doses": 3,
        "total_puladas": 3,
        "puladas_por_motivo": {
            "pausa_diaria": 1,
            "limite_total": 0,
            "limite_diario": 0,
            "limite_24h": 1,
            "conflito": 1,
        },
    }


def test_etapa4_contrato_juncao_rejeita_float_e_motivo_invalido():
    # 1. dose_mg como float em administradas
    with pytest.raises(ErroContratoPosologia):
        consolidar_agenda({
            "administradas": [{"horario": "2026-05-10T08:00", "medicamento": "A", "dose_mg": 500.0}],
            "puladas": [],
            "totais_mg": {"A": Decimal("500")},
        })

    # 2. motivo desconhecido em puladas
    with pytest.raises(ErroContratoPosologia):
        consolidar_agenda({
            "administradas": [],
            "puladas": [{"horario": "2026-05-10T08:00", "medicamento": "A", "dose_mg": Decimal("10"), "motivo": "estoque"}],
            "totais_mg": {"A": Decimal("0")},
        })

    # 3. total negativo ou float em totais_mg
    with pytest.raises(ErroContratoPosologia):
        consolidar_agenda({"administradas": [], "puladas": [], "totais_mg": {"A": Decimal("-1")}})
    with pytest.raises(ErroContratoPosologia):
        consolidar_agenda({"administradas": [], "puladas": [], "totais_mg": {"A": 0.0}})
