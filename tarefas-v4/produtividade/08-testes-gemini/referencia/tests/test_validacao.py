import copy
from decimal import Decimal
import unicodedata
import pytest

from validacao import (
    ErroValidacao,
    calcular_idade_por_datas,
    normalizar_id,
    normalizar_paciente,
)


def _paciente_bruto(**overrides) -> dict:
    dados = {"idade": 35, "spo2": 98, "fc": 75, "pa_sistolica": 120, "temperatura": 36.6, "dor": 0}
    dados.update(overrides)
    return dados


def test_normalizar_id_nfc_espacos_e_erros():
    bruto = unicodedata.normalize("NFD", "  José   da   Silva\t")
    assert normalizar_id(bruto) == unicodedata.normalize("NFC", "José da Silva")

    for invalido in ("", "   \t\n ", None, 123):
        with pytest.raises(ErroValidacao):
            normalizar_id(invalido)


def test_calcular_idade_por_datas_bissexto_e_limites():
    # Nascido em 29/02 só completa aniversário em 01/03 em anos não bissextos
    assert calcular_idade_por_datas("1952-02-29", "2027-02-28") == 74
    assert calcular_idade_por_datas("1952-02-29", "2027-03-01") == 75
    assert calcular_idade_por_datas(" 2024-02-29 ", "2024-02-29") == 0

    for nasc, ref in [
        ("2025-02-29", "2026-01-01"),
        ("2026-04-31", "2026-05-01"),
        ("2026-05-02", "2026-05-01"),
        ("1890-01-01", "2026-01-01"),
        ("2020/01/01", "2026-01-01"),
        ("2020-01-01T00:00:00", "2026-01-01"),
    ]:
        with pytest.raises(ErroValidacao):
            calcular_idade_por_datas(nasc, ref)


def test_normalizar_paciente_contrato_decimal_imutabilidade_e_extras():
    bruto = _paciente_bruto(fc=99.5, pa_sistolica=100, id="P-1", tempo_espera_min=10)
    copia = copy.deepcopy(bruto)
    norm = normalizar_paciente(bruto)

    assert bruto == copia
    assert type(norm["fc"]) is Decimal and norm["fc"] == Decimal("99.5")
    assert type(norm["pa_sistolica"]) is Decimal and norm["pa_sistolica"] == Decimal("100")
    assert type(norm["idade"]) is int and norm["idade"] == 35
    assert type(norm["spo2"]) is float and norm["spo2"] == 98.0
    assert norm["gestante"] is False and norm["imunossuprimido"] is False
    assert "id" not in norm and "tempo_espera_min" not in norm


def test_normalizar_paciente_conflito_idade_datas_e_ausencias():
    conflito = _paciente_bruto(idade=30, data_nascimento="1995-01-01", data_referencia="2025-01-01")
    with pytest.raises(ErroValidacao):
        normalizar_paciente(conflito)

    sem_idade = _paciente_bruto()
    del sem_idade["idade"]
    with pytest.raises(ErroValidacao):
        normalizar_paciente(sem_idade)
    with pytest.raises(ErroValidacao):
        normalizar_paciente({**sem_idade, "data_nascimento": "1995-01-01"})

    via_datas = normalizar_paciente(
        {**sem_idade, "data_nascimento": "1952-02-29", "data_referencia": "2027-03-01"}
    )
    assert via_datas["idade"] == 75


def test_normalizar_paciente_validacao_cruzada_gestante_e_faixas():
    assert normalizar_paciente(_paciente_bruto(idade=10, gestante=True))["gestante"] is True
    assert normalizar_paciente(_paciente_bruto(idade=60, gestante=True))["gestante"] is True

    sem_idade = _paciente_bruto(gestante=True)
    del sem_idade["idade"]
    invalidos = [
        _paciente_bruto(idade=9, gestante=True),
        _paciente_bruto(idade=61, gestante=True),
        {**sem_idade, "data_nascimento": "2018-01-01", "data_referencia": "2026-01-01"},
        _paciente_bruto(spo2=101),
        _paciente_bruto(spo2=-0.1),
        _paciente_bruto(spo2=float("nan")),
        _paciente_bruto(idade=-1),
        _paciente_bruto(idade=131),
        _paciente_bruto(idade=True),
        _paciente_bruto(fc=0),
        _paciente_bruto(pa_sistolica=0),
        _paciente_bruto(temperatura=24.9),
        _paciente_bruto(temperatura=45.1),
        _paciente_bruto(dor=11),
        _paciente_bruto(dor_toracica="sim"),
        _paciente_bruto(imunossuprimido=1),
    ]
    for caso in invalidos:
        with pytest.raises(ErroValidacao):
            normalizar_paciente(caso)
