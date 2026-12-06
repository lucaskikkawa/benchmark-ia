import copy
import importlib.util
import random
from pathlib import Path

import pytest

import tarifas

_spec = importlib.util.spec_from_file_location("original_tarifas", Path(__file__).with_name("original_tarifas.py"))
original = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(original)


def resultado(f, viagens):
    try:
        return ("ok", f(viagens))
    except Exception as e:  # compara só o tipo da exceção
        return ("erro", type(e))


def viagens_aleatorias(rng, n, invalidos=False):
    cartoes = ["A1", "B2", "C3", "a1", "Z9"][: rng.randint(1, 5)]
    modos = ["onibus", "metro", "trem"]
    tipos = ["comum", "estudante", "idoso"]
    minuto = rng.randint(0, 300)
    viagens = []
    for _ in range(n):
        minuto += rng.choice([0, 5, 30, 60, 90, 119, 120, 121, 200])
        v = {"cartao": rng.choice(cartoes), "tipo": rng.choice(tipos),
             "modo": rng.choice(modos), "minuto": minuto if rng.random() > 0.1 else minuto - 500}
        if invalidos and rng.random() < 0.08:
            escolha = rng.randint(0, 3)
            if escolha == 0:
                v["modo"] = rng.choice(["barca", "Metro", ""])
            elif escolha == 1:
                v["tipo"] = rng.choice(["vip", "Idoso"])
            else:
                del v[rng.choice(["cartao", "tipo", "modo", "minuto"])]
        viagens.append(v)
    return viagens


def test_equivalencia_aleatoria_sem_erros():
    rng = random.Random(2026)
    for _ in range(400):
        viagens = viagens_aleatorias(rng, rng.randint(0, 25))
        assert tarifas.gerar_relatorio(viagens) == original.gerar_relatorio(viagens)


def test_equivalencia_casos_de_borda():
    casos = [
        [],
        [{"cartao": "X", "tipo": "comum", "modo": "metro", "minuto": 0},
         {"cartao": "X", "tipo": "comum", "modo": "onibus", "minuto": 120},
         {"cartao": "X", "tipo": "comum", "modo": "trem", "minuto": 121}],
        [{"cartao": "X", "tipo": "estudante", "modo": "onibus", "minuto": 0},
         {"cartao": "X", "tipo": "estudante", "modo": "metro", "minuto": 10},
         {"cartao": "X", "tipo": "estudante", "modo": "trem", "minuto": 20},
         {"cartao": "X", "tipo": "estudante", "modo": "metro", "minuto": 30}],
        [{"cartao": "Y", "tipo": "idoso", "modo": "metro", "minuto": 0},
         {"cartao": "Y", "tipo": "comum", "modo": "metro", "minuto": 5},
         {"cartao": "B", "tipo": "comum", "modo": "onibus", "minuto": 1000},
         {"cartao": "B", "tipo": "comum", "modo": "metro", "minuto": 900}],
        [{"cartao": "C", "tipo": "comum", "modo": "onibus", "minuto": 10 * k} for k in range(40)],
    ]
    for viagens in casos:
        assert tarifas.gerar_relatorio(viagens) == original.gerar_relatorio(viagens)


def test_equivalencia_com_entradas_invalidas():
    rng = random.Random(7)
    for _ in range(400):
        viagens = viagens_aleatorias(rng, rng.randint(1, 15), invalidos=True)
        assert resultado(tarifas.gerar_relatorio, viagens) == resultado(original.gerar_relatorio, viagens)


def test_nao_modifica_entrada():
    viagens = viagens_aleatorias(random.Random(3), 30)
    copia = copy.deepcopy(viagens)
    tarifas.gerar_relatorio(viagens)
    assert viagens == copia


def test_preco_base():
    assert tarifas.TARIFAS == {"onibus": 500, "metro": 550, "trem": 550}
    assert [tarifas.preco_base(m) for m in ("onibus", "metro", "trem")] == [500, 550, 550]
    with pytest.raises(ValueError):
        tarifas.preco_base("barca")


def test_aplicar_tipo():
    assert tarifas.aplicar_tipo(550, "comum") == 550
    assert tarifas.aplicar_tipo(551, "estudante") == 275
    assert tarifas.aplicar_tipo(550, "idoso") == 0
    with pytest.raises(ValueError):
        tarifas.aplicar_tipo(550, "Comum")


def test_formatar_reais():
    assert tarifas.formatar_reais(1205) == "R$ 12,05"
    assert tarifas.formatar_reais(0) == "R$ 0,00"
    assert tarifas.formatar_reais(7) == "R$ 0,07"
    assert tarifas.formatar_reais(123456) == "R$ 1234,56"


def test_tarifas_consultadas_na_chamada(monkeypatch):
    monkeypatch.setitem(tarifas.TARIFAS, "onibus", 430)
    monkeypatch.setitem(tarifas.TARIFAS, "barca", 1000)
    viagens = [{"cartao": "A", "tipo": "comum", "modo": "onibus", "minuto": 0},
               {"cartao": "A", "tipo": "comum", "modo": "barca", "minuto": 10}]
    assert tarifas.gerar_relatorio(viagens) == "A: R$ 10,00 (2 viagens)\nTOTAL: R$ 10,00"


def test_janela_e_limite_consultados_na_chamada(monkeypatch):
    viagens = [{"cartao": "A", "tipo": "comum", "modo": "onibus", "minuto": m} for m in (0, 50, 100, 150)]
    assert tarifas.gerar_relatorio(viagens).endswith("TOTAL: R$ 10,00")
    monkeypatch.setattr(tarifas, "JANELA_INTEGRACAO", 30)
    assert tarifas.gerar_relatorio(viagens).endswith("TOTAL: R$ 20,00")
    monkeypatch.setattr(tarifas, "JANELA_INTEGRACAO", 200)
    monkeypatch.setattr(tarifas, "MAX_INTEGRACOES", 1)
    assert tarifas.gerar_relatorio(viagens).endswith("TOTAL: R$ 10,00")
    monkeypatch.setattr(tarifas, "MAX_INTEGRACOES", 0)
    assert tarifas.gerar_relatorio(viagens).endswith("TOTAL: R$ 20,00")


def test_gerar_relatorio_usa_funcoes_do_modulo(monkeypatch):
    viagens = [{"cartao": "A", "tipo": "estudante", "modo": "metro", "minuto": 0}]
    chamados = []
    orig_preco = tarifas.preco_base
    monkeypatch.setattr(tarifas, "preco_base", lambda m: (chamados.append(m), orig_preco(m))[1])
    monkeypatch.setattr(tarifas, "aplicar_tipo", lambda valor, tipo: 1)
    monkeypatch.setattr(tarifas, "formatar_reais", lambda c: f"<{c}>")
    assert tarifas.gerar_relatorio(viagens) == "A: <1> (1 viagens)\nTOTAL: <1>"
    assert "metro" in chamados
