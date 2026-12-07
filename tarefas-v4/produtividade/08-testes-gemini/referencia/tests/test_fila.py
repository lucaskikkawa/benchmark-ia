import copy
from decimal import Decimal
import random
import unicodedata
import pytest

from fila import ErroFila, escalonar_por_espera, ordenar_fila_triagem
from validacao import ErroValidacao


def _classif(**overrides) -> dict:
    dados = {
        "nivel": "urgente",
        "cor": "amarelo",
        "tempo_max_min": 60,
        "ajuste_idade": False,
        "ajuste_gestante": False,
        "escore_choque": 0.63,
        "choque_exato": Decimal("0.625"),
    }
    dados.update(overrides)
    return dados


def _item_fila(pid: str, espera: int, **overrides) -> dict:
    item = {
        "id": pid,
        "tempo_espera_min": espera,
        "idade": 35,
        "spo2": 98,
        "fc": 75,
        "pa_sistolica": 120,
        "temperatura": 36.6,
        "dor": 0,
    }
    item.update(overrides)
    return item


def test_escalonar_por_espera_fronteira_emergencia_e_validacao():
    c = _classif(nivel="urgente", cor="amarelo", tempo_max_min=60)
    copia = copy.deepcopy(c)

    r_igual = escalonar_por_espera(c, 60)
    assert c == copia
    assert r_igual["nivel"] == "urgente" and r_igual["escalado_por_espera"] is False

    r_acima = escalonar_por_espera(c, 61)
    assert r_acima["nivel"] == "muito_urgente" and r_acima["cor"] == "laranja"
    assert r_acima["tempo_max_min"] == 10 and r_acima["escalado_por_espera"] is True

    em = _classif(nivel="emergencia", cor="vermelho", tempo_max_min=0)
    assert escalonar_por_espera(em, 999)["escalado_por_espera"] is False

    for espera_inv in (-1, True, 1.5):
        with pytest.raises(ErroFila):
            escalonar_por_espera(c, espera_inv)


def test_ordenar_fila_escalonamento_pos_modificadores_e_desempates():
    pacientes = [
        _item_fila("P-EXATO", 60, dor=5),
        _item_fila("P-IDOSO", 121, idade=80, dor=0),
        _item_fila("B-01", 15, dor=5, fc=99.1, pa_sistolica=100),
        _item_fila("a-02", 15, dor=5, fc=99.1, pa_sistolica=100),
        _item_fila("Z-99", 15, dor=5, fc=99.4, pa_sistolica=100),
    ]
    copia = copy.deepcopy(pacientes)
    fila = ordenar_fila_triagem(pacientes)
    assert pacientes == copia

    assert [p["id"] for p in fila] == ["P-IDOSO", "P-EXATO", "Z-99", "a-02", "B-01"]
    idoso = fila[0]
    assert idoso["nivel"] == "urgente" and idoso["ajuste_idade"] is True
    assert idoso["escalado_por_espera"] is True and "choque_exato" not in idoso


def test_ordenar_fila_contratos_erro_id_nfc_casefold_e_propagacao():
    id_nfd = unicodedata.normalize("NFD", "  José   Silva ")
    id_nfc = unicodedata.normalize("NFC", "josé silva")
    with pytest.raises(ErroFila) as exc_dup:
        ordenar_fila_triagem([_item_fila(id_nfd, 5), _item_fila(id_nfc, 10)])
    assert type(exc_dup.value) is ErroFila

    # Erro de metadado da fila (id vazio) converte ErroValidacao -> ErroFila
    with pytest.raises(ErroFila) as exc_id:
        ordenar_fila_triagem([_item_fila("   ", 5)])
    assert type(exc_id.value) is ErroFila

    # Erro clínico propaga ErroValidacao sem converter em ErroFila
    with pytest.raises(ErroValidacao) as exc_clin:
        ordenar_fila_triagem([_item_fila("P-1", 5, spo2=101)])
    assert type(exc_clin.value) is ErroValidacao

    for entrada_inv in ("nao-lista", [_item_fila("P-1", -1)]):
        with pytest.raises(ErroFila):
            ordenar_fila_triagem(entrada_inv)


def test_invariante_fila_grande_seed_fixa():
    rng = random.Random(202608)
    ordem = {"emergencia": 4, "muito_urgente": 3, "urgente": 2, "pouco_urgente": 1, "nao_urgente": 0}
    lote = [
        _item_fila(
            f"PAC-{i:03d}", rng.randint(0, 180), idade=rng.randint(0, 95),
            spo2=rng.randint(86, 100), fc=rng.randint(45, 145),
            pa_sistolica=rng.randint(75, 205), temperatura=round(rng.uniform(35.0, 40.5), 1),
            dor=rng.randint(0, 10), imunossuprimido=rng.choice([False, True]),
        )
        for i in range(25)
    ]
    fila = ordenar_fila_triagem(lote)
    assert len(fila) == 25 and {x["id"] for x in fila} == {x["id"] for x in lote}
    assert all(ordem[a["nivel"]] >= ordem[b["nivel"]] for a, b in zip(fila, fila[1:]))
