import copy
from decimal import Decimal
import random
import subprocess
import sys
import time
import unicodedata
import pytest

from comanda import dividir_conta, fechar_comanda


# =============================================================================
# TESTES DE INTEGRAÇÃO (11 testes — fluxo completo via comanda.py)
# =============================================================================


def test_integracao_fechamento_basico_e_reexport_dividir_conta():
    itens = [
        {"nome": "Risoto", "categoria": "prato", "preco_unitario": 60.0, "quantidade": 2, "desconto_pct": 10},
        {"nome": "Suco", "categoria": "bebida", "preco_unitario": 12.0, "quantidade": 1},
    ]
    res = fechar_comanda(itens, taxa_servico_pct=10.0, pessoas=3)
    assert res == {
        "subtotal_bruto": 132.0,
        "desconto_itens": 12.0,
        "desconto_cupom": 0.0,
        "taxa_servico": 12.0,
        "couvert_total": 0.0,
        "total": 132.0,
        "itens_cancelados": 0,
        "cupom_aplicado": False,
        "divisao": [44.0, 44.0, 44.0],
    }
    assert dividir_conta(100.0, 3) == [33.34, 33.33, 33.33]


def test_integracao_cupom_nfc_multiplas_categorias_e_sem_estado_global():
    cat_nfd = unicodedata.normalize("NFD", "Café  Especial")
    cat_nfc = unicodedata.normalize("NFC", "café especial")
    assert cat_nfd != cat_nfc
    itens = [
        {"nome": "Expresso", "categoria": f"  {cat_nfd}\t ", "preco_unitario": 20.0, "quantidade": 2},
        {"nome": "Bolo", "categoria": "  DOCE  FINO ", "preco_unitario": 30.0, "quantidade": 1},
        {"nome": "Água", "categoria": "bebida", "preco_unitario": 10.0, "quantidade": 1},
    ]
    cupom = {
        "tipo": "percentual",
        "valor": 20.0,
        "categorias": [f" {cat_nfc.upper()} ", "doce fino", "DOCE   FINO"],
    }
    # Base elegível = 40 + 30 = 70 -> 20% = 14.00; liq = 66.00; taxa 10% = 6.60; total = 72.60
    res1 = fechar_comanda(itens, taxa_servico_pct=10.0, cupom=cupom)
    res2 = fechar_comanda(itens, taxa_servico_pct=10.0, cupom=cupom)
    assert res1 == res2
    assert res1["desconto_cupom"] == 14.0
    assert res1["cupom_aplicado"] is True
    assert res1["taxa_servico"] == 6.6
    assert res1["total"] == 72.6


def test_integracao_cupom_valor_minimo_min_qtd_teto_e_nao_cumulativo():
    itens = [
        {"nome": "Chopp", "categoria": "bebida", "preco_unitario": 10.0, "quantidade": 2, "cancelado": True},
        {"nome": "Suco Promo", "categoria": "bebida", "preco_unitario": 50.0, "quantidade": 2, "desconto_pct": 10},
        {"nome": "Suco", "categoria": "bebida", "preco_unitario": 40.0, "quantidade": 2},
    ]
    # nao_cumulativo=True exclui Suco Promo -> elegível só Suco (base 80, qtd 2)
    res_min_qtd = fechar_comanda(
        itens,
        taxa_servico_pct=0.0,
        cupom={"tipo": "valor_fixo", "valor": 15.0, "nao_cumulativo": True, "min_quantidade_elegivel": 3},
    )
    assert res_min_qtd["cupom_aplicado"] is False
    assert res_min_qtd["desconto_cupom"] == 0.0

    res_min_val = fechar_comanda(
        itens,
        taxa_servico_pct=0.0,
        cupom={"tipo": "percentual", "valor": 20.0, "nao_cumulativo": True, "valor_minimo": 80.01},
    )
    assert res_min_val["cupom_aplicado"] is False

    # Com nao_cumulativo=False: base elegível = 90 + 80 = 170, qtd = 4 >= 3 -> 20% = 34, limitado ao teto 25
    res_teto = fechar_comanda(
        itens,
        taxa_servico_pct=10.0,
        cupom={
            "tipo": "percentual",
            "valor": 20.0,
            "valor_minimo": 150.0,
            "min_quantidade_elegivel": 3,
            "teto_desconto": 25.0,
        },
    )
    assert res_teto["desconto_itens"] == 10.0
    assert res_teto["desconto_cupom"] == 25.0
    assert res_teto["cupom_aplicado"] is True
    assert res_teto["taxa_servico"] == 14.5
    assert res_teto["total"] == 159.5


def test_integracao_isento_taxa_e_rateio_cupom_indice_vs_maior_peso():
    # Item 0 (tributável, 10.00) e Item 1 (isento, 30.00), cupom fixo 0.02 (2 cents)
    # Cotas exatas: 0.5 e 1.5 -> empate de resto 0.5!
    itens = [
        {"nome": "A", "categoria": "c", "preco_unitario": 10.0, "quantidade": 1, "isento_taxa": False},
        {"nome": "B", "categoria": "c", "preco_unitario": 30.0, "quantidade": 1, "isento_taxa": True},
    ]
    res_idx = fechar_comanda(
        itens, taxa_servico_pct=100.0, cupom={"tipo": "valor_fixo", "valor": 0.02}, criterio_desempate="indice"
    )
    assert res_idx["taxa_servico"] == 9.99

    res_peso = fechar_comanda(
        itens, taxa_servico_pct=100.0, cupom={"tipo": "valor_fixo", "valor": 0.02}, criterio_desempate="maior_peso"
    )
    assert res_peso["taxa_servico"] == 10.0


def test_integracao_couvert_isentas_taxa_sobre_couvert_e_sem_ativos():
    itens = [{"nome": "Prato", "categoria": "prato", "preco_unitario": 100.0, "quantidade": 1, "isento_taxa": True}]
    # 4 pessoas, 1 isenta -> 3 * 20 = 60.00; cupom 50% só sobre o prato (50.00)
    # taxa_servico_sobre_couvert=True: prato isento -> base taxa = 60.00 -> taxa 10% = 6.00
    res = fechar_comanda(
        itens,
        taxa_servico_pct=10.0,
        cupom={"tipo": "percentual", "valor": 50.0},
        pessoas=4,
        couvert_por_pessoa=20.0,
        pessoas_isentas_couvert=1,
        taxa_servico_sobre_couvert=True,
    )
    assert res["desconto_cupom"] == 50.0
    assert res["couvert_total"] == 60.0
    assert res["taxa_servico"] == 6.0
    assert res["total"] == 116.0
    assert res["divisao"] == [29.0, 29.0, 29.0, 29.0]

    # Sem itens ativos: couvert e taxa sobre couvert zeram
    res_vazio = fechar_comanda(
        [{"nome": "X", "categoria": "prato", "preco_unitario": 50.0, "quantidade": 1, "cancelado": True}],
        taxa_servico_pct=10.0,
        pessoas=3,
        couvert_por_pessoa=20.0,
        pessoas_isentas_couvert=1,
        taxa_servico_sobre_couvert=True,
    )
    assert res_vazio["itens_cancelados"] == 1
    assert res_vazio["couvert_total"] == 0.0
    assert res_vazio["taxa_servico"] == 0.0
    assert res_vazio["total"] == 0.0


def test_integracao_arredondamento_half_up_vs_half_even_ponta_a_ponta():
    # preco 0.50, desconto 7% -> liq 46.5 cents (half_up=47 desc 0.03; half_even=46 desc 0.04)
    # couvert 0.005 * 5 = 0.025 (half_up=0.03; half_even=0.02)
    itens = [{"nome": "Pão", "categoria": "padaria", "preco_unitario": 0.50, "quantidade": 1, "desconto_pct": 7}]
    res_up = fechar_comanda(itens, taxa_servico_pct=5.0, pessoas=5, couvert_por_pessoa=0.005, arredondamento="half_up")
    res_ev = fechar_comanda(itens, taxa_servico_pct=5.0, pessoas=5, couvert_por_pessoa=0.005, arredondamento="half_even")
    assert res_up["desconto_itens"] == 0.03
    assert res_up["couvert_total"] == 0.03
    assert res_ev["desconto_itens"] == 0.04
    assert res_ev["couvert_total"] == 0.02

    # Taxa 5% sobre 0.50 = 2.5 cents -> half_up=0.03, half_even=0.02
    item_t = [{"nome": "Chá", "categoria": "bebida", "preco_unitario": 0.50, "quantidade": 1}]
    assert fechar_comanda(item_t, taxa_servico_pct=5.0, arredondamento="half_up")["taxa_servico"] == 0.03
    assert fechar_comanda(item_t, taxa_servico_pct=5.0, arredondamento="half_even")["taxa_servico"] == 0.02


def test_integracao_combinacao_completa_todas_camadas():
    cat_nfd = unicodedata.normalize("NFD", "Pão  Artesanal")
    itens = [
        {"nome": "Pão", "categoria": f" {cat_nfd} ", "preco_unitario": 10.0, "quantidade": 1, "isento_taxa": False},
        {"nome": "Café", "categoria": "café", "preco_unitario": 15.0, "quantidade": 2, "isento_taxa": True},
        {"nome": "Bolo Promo", "categoria": "café", "preco_unitario": 20.0, "quantidade": 1, "desconto_pct": 10},
        {"nome": "Suco", "categoria": "café", "preco_unitario": 10.0, "quantidade": 1, "cancelado": True},
    ]
    cupom = {
        "tipo": "valor_fixo",
        "valor": 0.02,
        "categorias": ["Pão Artesanal", "CAFÉ"],
        "nao_cumulativo": True,
        "min_quantidade_elegivel": 3,
    }
    res = fechar_comanda(
        itens,
        taxa_servico_pct=10.0,
        cupom=cupom,
        pessoas=3,
        couvert_por_pessoa=10.0,
        pesos=[1, 3, 1],
        pessoas_isentas_couvert=1,
        taxa_servico_sobre_couvert=True,
        criterio_desempate="maior_peso",
        arredondamento="half_even",
    )
    assert res == {
        "subtotal_bruto": 60.0,
        "desconto_itens": 2.0,
        "desconto_cupom": 0.02,
        "taxa_servico": 4.8,
        "couvert_total": 20.0,
        "total": 82.78,
        "itens_cancelados": 1,
        "cupom_aplicado": True,
        "divisao": [16.56, 49.67, 16.55],
    }


def test_integracao_comanda_vazia_cancelados_e_pesos():
    res = fechar_comanda([], taxa_servico_pct=10.0, pessoas=3, couvert_por_pessoa=20.0, pesos=[1, 2, 3])
    assert res == {
        "subtotal_bruto": 0.0,
        "desconto_itens": 0.0,
        "desconto_cupom": 0.0,
        "taxa_servico": 0.0,
        "couvert_total": 0.0,
        "total": 0.0,
        "itens_cancelados": 0,
        "cupom_aplicado": False,
        "divisao": [0.0, 0.0, 0.0],
    }

    itens = [{"nome": "Churrasco", "categoria": "prato", "preco_unitario": 100.0, "quantidade": 1}]
    res_pesos = fechar_comanda(itens, taxa_servico_pct=10.0, pessoas=3, pesos=[1, 2, 3])
    assert res_pesos["total"] == 110.0
    assert res_pesos["divisao"] == [18.33, 36.67, 55.0]


def test_integracao_imutabilidade_e_propagacao_erros_entre_camadas():
    itens = [{"nome": "Prato", "categoria": "prato", "preco_unitario": 35.5, "quantidade": 2}]
    cupom = {"tipo": "percentual", "valor": 15.0, "teto_desconto": 20.0, "nao_cumulativo": True}
    pesos = [1.0, 2.0]
    c_itens, c_cupom, c_pesos = copy.deepcopy(itens), copy.deepcopy(cupom), copy.deepcopy(pesos)

    fechar_comanda(itens, cupom=cupom, pessoas=2, couvert_por_pessoa=5.0, pesos=pesos)
    assert (itens, cupom, pesos) == (c_itens, c_cupom, c_pesos)

    # Erros em camadas diferentes propagam ValueError mesmo com itens=[] e sem mutar entradas
    for kwargs in [
        {"itens": itens, "cupom": cupom, "pessoas": 2, "pessoas_isentas_couvert": 3, "pesos": pesos},
        {"itens": [], "pessoas": 2, "pesos": [1.0]},
        {"itens": [], "cupom": {"tipo": "percentual", "valor": 10, "categoria": "a", "categorias": ["b"]}},
        {"itens": [], "criterio_desempate": "invalido"},
        {"itens": [], "arredondamento": "floor"},
        {"itens": [], "taxa_servico_sobre_couvert": 1},
    ]:
        with pytest.raises(ValueError):
            fechar_comanda(**kwargs)
    assert (itens, cupom, pesos) == (c_itens, c_cupom, c_pesos)


def test_integracao_invariantes_lote_aleatorio_seed_fixa():
    rng = random.Random(1234)
    for _ in range(100):
        itens = [
            {
                "nome": f"N{j}",
                "categoria": rng.choice(["prato", "bebida", "sobremesa", "  PRATO "]),
                "preco_unitario": rng.choice([0.0, 1.99, 10.0, 23.45, 50.0]),
                "quantidade": rng.randint(1, 4),
                "desconto_pct": rng.choice([0, 0, 5, 10, 25]),
                "cancelado": rng.choice([False, False, False, True]),
                "isento_taxa": rng.choice([False, False, True]),
            }
            for j in range(rng.randint(0, 12))
        ]
        pessoas = rng.randint(1, 6)
        pesos = None if rng.random() < 0.5 else [rng.choice([0, 1, 2, 3]) for _ in range(pessoas)]
        if pesos is not None and sum(pesos) == 0:
            pesos[0] = 1
        cupom = None
        if rng.random() < 0.7:
            tipo = rng.choice(["percentual", "valor_fixo"])
            cupom = {
                "tipo": tipo,
                "valor": rng.choice([0, 5, 15, 50]) if tipo == "percentual" else rng.choice([0, 10, 30, 200]),
                "valor_minimo": rng.choice([0, 20, 100]),
                "min_quantidade_elegivel": rng.choice([0, 2, 5]),
                "teto_desconto": rng.choice([None, 5, 25]),
                "nao_cumulativo": rng.choice([False, True]),
            }
            if rng.choice([False, True]):
                cupom["categorias"] = rng.choice([["prato", "bebida"], ["SOBREMESA"]])
            else:
                cupom["categoria"] = rng.choice([None, "prato", "BEBIDA"])

        params = dict(
            taxa_servico_pct=rng.choice([0.0, 5.0, 10.0, 12.5]),
            cupom=cupom,
            pessoas=pessoas,
            couvert_por_pessoa=rng.choice([0.0, 5.0, 12.75]),
            pesos=pesos,
            pessoas_isentas_couvert=rng.randint(0, pessoas),
            taxa_servico_sobre_couvert=rng.choice([False, True]),
            criterio_desempate=rng.choice(["indice", "maior_peso"]),
            arredondamento=rng.choice(["half_up", "half_even"]),
        )
        res1 = fechar_comanda(itens, **params)
        res2 = fechar_comanda(itens, **params)
        assert res1 == res2

        d = lambda k: Decimal(str(res1[k]))
        assert d("subtotal_bruto") - d("desconto_itens") - d("desconto_cupom") + d("taxa_servico") + d("couvert_total") == d("total")
        assert sum(Decimal(str(x)) for x in res1["divisao"]) == d("total")
        assert len(res1["divisao"]) == pessoas
        assert res1["itens_cancelados"] == sum(1 for it in itens if it["cancelado"])
        assert (res1["desconto_cupom"] > 0) == res1["cupom_aplicado"]


def test_integracao_desempenho_comanda_grande_subprocesso():
    script = """
import time
from decimal import Decimal
from comanda import fechar_comanda

itens = [
    {
        "nome": f"Item {i}",
        "categoria": "prato" if i % 2 == 0 else "bebida",
        "preco_unitario": 19.99,
        "quantidade": 2,
        "isento_taxa": (i % 5 == 0),
    }
    for i in range(20000)
]
t0 = time.perf_counter()
res = fechar_comanda(
    itens,
    taxa_servico_pct=10.0,
    cupom={"tipo": "percentual", "valor": 5.0, "teto_desconto": 5000.0},
    pessoas=11,
    couvert_por_pessoa=10.0,
    pesos=[1, 2, 3, 1, 2, 3, 1, 2, 3, 1, 2],
)
dt = time.perf_counter() - t0
assert sum(Decimal(str(x)) for x in res["divisao"]) == Decimal(str(res["total"]))
assert res["cupom_aplicado"] is True
print(f"OK {dt:.4f}")
"""
    proc = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, timeout=20.0)
    assert proc.returncode == 0, f"Falhou: {proc.stderr}"
    assert proc.stdout.strip().startswith("OK "), proc.stdout


# =============================================================================
# TESTES POR ETAPA (11 testes — módulos isolados com entradas fixas)
# =============================================================================


def test_etapa_normalizacao_texto_e_arredondamento_centavos():
    import normalizacao

    nfd = unicodedata.normalize("NFD", "  Café\t\n  Especial ")
    assert normalizacao.normalizar_texto(nfd) == unicodedata.normalize("NFC", "Café Especial")
    assert normalizacao.arredondar_centavos(0.025, "half_up") == 3
    assert normalizacao.arredondar_centavos(0.025, "half_even") == 2
    assert normalizacao.arredondar_centavos(Decimal("12.345"), "half_up") == 1235
    assert normalizacao.arredondar_centavos(Decimal("12.345"), "half_even") == 1234
    assert normalizacao.centavos_para_reais(1234) == 12.34

    for invalido in ("   ", 123, None):
        with pytest.raises(ValueError):
            normalizacao.normalizar_texto(invalido)
    for valor_bad in (True, float("nan"), float("inf"), "10"):
        with pytest.raises(ValueError):
            normalizacao.arredondar_centavos(valor_bad)
    with pytest.raises(ValueError):
        normalizacao.arredondar_centavos(1.0, "ceil")
    with pytest.raises(ValueError):
        normalizacao.centavos_para_reais(True)


def test_etapa_preparar_itens_contrato_e_imutabilidade():
    import normalizacao

    cat_nfd = unicodedata.normalize("NFD", "  Prato  Quente ")
    itens = [
        {"nome": "  Risoto  Funghi ", "categoria": cat_nfd, "preco_unitario": 0.50, "quantidade": 1, "desconto_pct": 7},
        {"nome": "Água", "categoria": "Bebida", "preco_unitario": 5.0, "quantidade": 2, "cancelado": True},
        {"nome": "Vinho", "categoria": " BEBIDA ", "preco_unitario": 40.0, "quantidade": 1, "isento_taxa": True},
    ]
    copia = copy.deepcopy(itens)
    out = normalizacao.preparar_itens(itens, arredondamento="half_even")
    assert itens == copia
    assert out == {
        "ativos": [
            {
                "idx": 0,
                "nome": "Risoto Funghi",
                "categoria": unicodedata.normalize("NFC", "prato quente"),
                "quantidade": 1,
                "bruto_centavos": 50,
                "liquido_centavos": 46,
                "desconto_pct": Decimal("7"),
                "isento_taxa": False,
            },
            {
                "idx": 2,
                "nome": "Vinho",
                "categoria": "bebida",
                "quantidade": 1,
                "bruto_centavos": 4000,
                "liquido_centavos": 4000,
                "desconto_pct": Decimal("0.0"),
                "isento_taxa": True,
            },
        ],
        "itens_cancelados": 1,
        "subtotal_bruto_centavos": 4050,
        "subtotal_apos_itens_centavos": 4046,
        "desconto_itens_centavos": 4,
    }
    assert isinstance(out["ativos"][0]["desconto_pct"], Decimal)

    with pytest.raises(ValueError):
        normalizacao.preparar_itens([{"nome": "A", "categoria": "c", "preco_unitario": -1, "quantidade": 1}])
    with pytest.raises(ValueError):
        normalizacao.preparar_itens([{"nome": "A", "categoria": "c", "preco_unitario": 10, "quantidade": True}])
    with pytest.raises(ValueError):
        normalizacao.preparar_itens([{"nome": "A", "categoria": "c", "preco_unitario": 10, "quantidade": 1, "isento_taxa": 1}])


def test_etapa_normalizar_cupom_contrato_e_conflito_categorias():
    import normalizacao

    assert normalizacao.normalizar_cupom(None, "half_even") is None
    with pytest.raises(ValueError):
        normalizacao.normalizar_cupom(None, "invalido")

    cat_nfd = unicodedata.normalize("NFD", "Café  Gelado")
    bruto = {
        "tipo": "percentual",
        "valor": 15.0,
        "categorias": [f"  {cat_nfd} ", "CAFÉ GELADO", "  Bebida "],
        "valor_minimo": 0.025,
        "min_quantidade_elegivel": 2,
        "teto_desconto": 25.005,
        "nao_cumulativo": True,
    }
    copia = copy.deepcopy(bruto)
    norm = normalizacao.normalizar_cupom(bruto, arredondamento="half_even")
    assert bruto == copia
    assert norm == {
        "tipo": "percentual",
        "valor": Decimal("15.0"),
        "categorias": frozenset({unicodedata.normalize("NFC", "café gelado"), "bebida"}),
        "valor_minimo_centavos": 2,
        "min_quantidade_elegivel": 2,
        "teto_centavos": 2500,
        "nao_cumulativo": True,
    }
    assert isinstance(norm["categorias"], frozenset)
    assert isinstance(norm["valor"], Decimal)

    # Conflitos e erros de contrato
    for invalido in [
        {"tipo": "percentual", "valor": 10, "categoria": "a", "categorias": ["b"]},
        {"tipo": "percentual", "valor": 10, "categorias": []},
        {"tipo": "percentual", "valor": 10, "categorias": ["  "]},
        {"tipo": "percentual", "valor": 101},
        {"tipo": "valor_fixo", "valor": -5},
        {"tipo": "valor_fixo", "valor": 5, "min_quantidade_elegivel": True},
        {"tipo": "valor_fixo", "valor": 5, "teto_desconto": -1},
        {"tipo": "valor_fixo", "valor": 5, "nao_cumulativo": "sim"},
    ]:
        with pytest.raises(ValueError):
            normalizacao.normalizar_cupom(invalido)


def test_etapa_ratear_centavos_maiores_restos_e_desempates():
    import rateio

    # Total 2 centavos, pesos (1, idx 0) e (3, idx 1) -> cotas 0.5 e 1.5 (restos empatados em 0.5)
    assert rateio.ratear_centavos(2, [(Decimal("1"), 0), (Decimal("3"), 1)], "indice") == [1, 1]
    assert rateio.ratear_centavos(2, [(Decimal("1"), 0), (Decimal("3"), 1)], "maior_peso") == [0, 2]

    # Soma 8, total 4 -> cotas [0.5, 1.5, 1.5, 0.5], pisos [0, 1, 1, 0], faltam 2
    pesos = [(Decimal("1"), 10), (Decimal("3"), 20), (Decimal("3"), 5), (Decimal("1"), 30)]
    assert rateio.ratear_centavos(4, pesos, "indice") == [1, 1, 2, 0]
    assert rateio.ratear_centavos(4, pesos, "maior_peso") == [0, 2, 2, 0]

    # Empate no maior peso desempata pela menor chave (5 < 20)
    assert rateio.ratear_centavos(1, pesos, "maior_peso") == [0, 0, 1, 0]
    assert rateio.ratear_centavos(0, [(Decimal("0"), 0), (Decimal("2"), 1)], "indice") == [0, 0]


def test_etapa_dividir_conta_igualitaria_ponderada_e_arredondamento():
    import rateio

    assert rateio.dividir_conta(100.0, 3) == [33.34, 33.33, 33.33]
    assert rateio.dividir_conta(10.01, 4) == [2.51, 2.5, 2.5, 2.5]
    assert rateio.dividir_conta(0.025, 2, arredondamento="half_up") == [0.02, 0.01]
    assert rateio.dividir_conta(0.025, 2, arredondamento="half_even") == [0.01, 0.01]
    assert rateio.dividir_conta(0.04, 4, pesos=[1, 3, 3, 1], criterio_desempate="indice") == [0.01, 0.02, 0.01, 0.0]
    assert rateio.dividir_conta(0.04, 4, pesos=[1, 3, 3, 1], criterio_desempate="maior_peso") == [0.0, 0.02, 0.02, 0.0]
    assert rateio.dividir_conta(50.0, 3, pesos=[0, 1, 1]) == [0.0, 25.0, 25.0]


def test_etapa_rateio_validacoes_contrato():
    import rateio

    with pytest.raises(ValueError):
        rateio.ratear_centavos(-1, [(1, 0)])
    with pytest.raises(ValueError):
        rateio.ratear_centavos(True, [(1, 0)])
    with pytest.raises(ValueError):
        rateio.ratear_centavos(10, [])
    with pytest.raises(ValueError):
        rateio.ratear_centavos(10, [(0, 0), (0, 1)])
    with pytest.raises(ValueError):
        rateio.ratear_centavos(10, [(-1, 0), (2, 1)])
    with pytest.raises(ValueError):
        rateio.ratear_centavos(10, [(1, True)])
    with pytest.raises(ValueError):
        rateio.ratear_centavos(10, [(1, 0)], criterio_desempate="aleatorio")
    with pytest.raises(ValueError):
        rateio.dividir_conta(-1.0, 2)
    with pytest.raises(ValueError):
        rateio.dividir_conta(10.0, 0)
    with pytest.raises(ValueError):
        rateio.dividir_conta(10.0, 2, pesos=[1.0])
    with pytest.raises(ValueError):
        rateio.dividir_conta(10.0, 2, arredondamento="invalido")


def test_etapa_aplicar_cupom_elegibilidade_limites_teto_e_rateio():
    import precificacao

    ativos = [
        {"idx": 0, "nome": "Promo", "categoria": "prato", "quantidade": 1, "bruto_centavos": 10000, "liquido_centavos": 9000, "desconto_pct": Decimal("10"), "isento_taxa": False},
        {"idx": 2, "nome": "Prato A", "categoria": "prato", "quantidade": 2, "bruto_centavos": 6000, "liquido_centavos": 6000, "desconto_pct": Decimal("0"), "isento_taxa": False},
        {"idx": 5, "nome": "Vinho", "categoria": "bebida", "quantidade": 1, "bruto_centavos": 4000, "liquido_centavos": 4000, "desconto_pct": Decimal("0"), "isento_taxa": True},
    ]
    assert precificacao.aplicar_cupom(ativos, None) == {
        "desconto_cupom_centavos": 0,
        "cupom_aplicado": False,
        "rateio_por_idx": {},
    }

    # nao_cumulativo exclui idx 0; categorias={"prato"} exclui idx 5 -> só idx 2 (base 6000, qtd 2)
    cupom_ok = {
        "tipo": "valor_fixo",
        "valor": Decimal("80.00"),
        "categorias": frozenset({"prato"}),
        "valor_minimo_centavos": 5000,
        "min_quantidade_elegivel": 2,
        "teto_centavos": 7000,
        "nao_cumulativo": True,
    }
    # min(base=6000, min(8000, teto=7000)) = 6000
    assert precificacao.aplicar_cupom(ativos, cupom_ok) == {
        "desconto_cupom_centavos": 6000,
        "cupom_aplicado": True,
        "rateio_por_idx": {2: 6000},
    }

    # Não atinge min_quantidade_elegivel
    cupom_qtd = dict(cupom_ok, min_quantidade_elegivel=3)
    assert precificacao.aplicar_cupom(ativos, cupom_qtd)["cupom_aplicado"] is False


def test_etapa_aplicar_cupom_desempate_rateio_e_half_even():
    import precificacao

    ativos = [
        {"idx": 1, "nome": "A", "categoria": "prato", "quantidade": 1, "bruto_centavos": 1000, "liquido_centavos": 1000, "desconto_pct": Decimal("0"), "isento_taxa": False},
        {"idx": 4, "nome": "B", "categoria": "prato", "quantidade": 1, "bruto_centavos": 3000, "liquido_centavos": 3000, "desconto_pct": Decimal("0"), "isento_taxa": True},
    ]
    cupom_fixo = {
        "tipo": "valor_fixo",
        "valor": Decimal("0.02"),
        "categorias": None,
        "valor_minimo_centavos": 0,
        "min_quantidade_elegivel": 0,
        "teto_centavos": None,
        "nao_cumulativo": False,
    }
    assert precificacao.aplicar_cupom(ativos, cupom_fixo, criterio_desempate="indice")["rateio_por_idx"] == {1: 1, 4: 1}
    assert precificacao.aplicar_cupom(ativos, cupom_fixo, criterio_desempate="maior_peso")["rateio_por_idx"] == {1: 0, 4: 2}

    # Percentual: base=50 centavos, 5% = 2.5 centavos -> half_up=3, half_even=2
    ativo_50 = [{"idx": 0, "nome": "Pão", "categoria": "padaria", "quantidade": 1, "bruto_centavos": 50, "liquido_centavos": 50, "desconto_pct": Decimal("0"), "isento_taxa": False}]
    cupom_pct = {
        "tipo": "percentual",
        "valor": Decimal("5"),
        "categorias": None,
        "valor_minimo_centavos": 0,
        "min_quantidade_elegivel": 0,
        "teto_centavos": None,
        "nao_cumulativo": False,
    }
    assert precificacao.aplicar_cupom(ativo_50, cupom_pct, arredondamento="half_up")["desconto_cupom_centavos"] == 3
    assert precificacao.aplicar_cupom(ativo_50, cupom_pct, arredondamento="half_even")["desconto_cupom_centavos"] == 2


def test_etapa_aplicar_cupom_rejeita_contrato_nao_normalizado():
    import precificacao

    item_ok = {"idx": 0, "nome": "X", "categoria": "prato", "quantidade": 1, "bruto_centavos": 1000, "liquido_centavos": 1000, "desconto_pct": Decimal("0"), "isento_taxa": False}
    cupom_ok = {
        "tipo": "percentual",
        "valor": Decimal("10"),
        "categorias": frozenset({"prato"}),
        "valor_minimo_centavos": 0,
        "min_quantidade_elegivel": 0,
        "teto_centavos": None,
        "nao_cumulativo": False,
    }

    # Categoria de item NÃO normalizada (maiúscula, espaço extra ou NFD) deve falhar na junção
    for cat_ruin in ("Prato", " prato ", unicodedata.normalize("NFD", "café")):
        with pytest.raises(ValueError):
            precificacao.aplicar_cupom([dict(item_ok, categoria=cat_ruin)], cupom_ok)

    # Cupom com categorias como list, frozenset vazio ou string não normalizada deve falhar na junção
    for cats_ruin in (["prato"], frozenset(), frozenset({"PRATO"}), frozenset({" prato "})):
        with pytest.raises(ValueError):
            precificacao.aplicar_cupom([item_ok], dict(cupom_ok, categorias=cats_ruin))

    # idx duplicado e tipos errados no contrato intermediário
    with pytest.raises(ValueError):
        precificacao.aplicar_cupom([item_ok, dict(item_ok)], cupom_ok)
    with pytest.raises(ValueError):
        precificacao.aplicar_cupom([dict(item_ok, desconto_pct=0.0)], cupom_ok)
    with pytest.raises(ValueError):
        precificacao.aplicar_cupom([item_ok], dict(cupom_ok, valor=10.0))


def test_etapa_calcular_encargos_isencao_couvert_e_taxa():
    import precificacao

    ativos = [
        {"idx": 0, "nome": "Filé", "categoria": "prato", "quantidade": 1, "bruto_centavos": 10000, "liquido_centavos": 10000, "desconto_pct": Decimal("0"), "isento_taxa": False},
        {"idx": 1, "nome": "Vinho", "categoria": "bebida", "quantidade": 1, "bruto_centavos": 5000, "liquido_centavos": 5000, "desconto_pct": Decimal("0"), "isento_taxa": True},
    ]
    # Rateio fixo: 1000 cents no Filé (tributável -> base 9000), 500 cents no Vinho (isento)
    # 4 pessoas, 1 isenta, couvert 10.00 -> 3000 cents; taxa 10% sobre couvert=True -> base 12000 -> taxa 1200
    res = precificacao.calcular_encargos(
        ativos,
        {0: 1000, 1: 500},
        taxa_servico_pct=10.0,
        pessoas=4,
        couvert_por_pessoa=10.0,
        pessoas_isentas_couvert=1,
        taxa_servico_sobre_couvert=True,
    )
    assert res == {
        "couvert_total_centavos": 3000,
        "base_taxa_centavos": 12000,
        "taxa_servico_centavos": 1200,
    }

    # Comanda sem itens ativos zera couvert e taxa mesmo com taxa_servico_sobre_couvert=True
    assert precificacao.calcular_encargos(
        [], {}, taxa_servico_pct=10.0, pessoas=3, couvert_por_pessoa=20.0, taxa_servico_sobre_couvert=True
    ) == {"couvert_total_centavos": 0, "base_taxa_centavos": 0, "taxa_servico_centavos": 0}

    # half_up vs half_even sobre base 50 centavos a 5% = 2.5 centavos
    ativo_50 = [{"idx": 0, "nome": "Chá", "categoria": "bebida", "quantidade": 1, "bruto_centavos": 50, "liquido_centavos": 50, "desconto_pct": Decimal("0"), "isento_taxa": False}]
    assert precificacao.calcular_encargos(ativo_50, {}, taxa_servico_pct=5.0, arredondamento="half_up")["taxa_servico_centavos"] == 3
    assert precificacao.calcular_encargos(ativo_50, {}, taxa_servico_pct=5.0, arredondamento="half_even")["taxa_servico_centavos"] == 2


def test_etapa_calcular_encargos_rejeita_rateio_invalido():
    import precificacao

    ativos = [
        {"idx": 2, "nome": "Prato", "categoria": "prato", "quantidade": 1, "bruto_centavos": 1000, "liquido_centavos": 1000, "desconto_pct": Decimal("0"), "isento_taxa": False}
    ]
    # idx inexistente, rateio maior que liquido_centavos, negativo, bool, ou rateio com ativos=[]
    for itens_in, rateio_in in [
        (ativos, {99: 100}),
        (ativos, {2: 1001}),
        (ativos, {2: -1}),
        (ativos, {2: True}),
        ([], {0: 10}),
    ]:
        with pytest.raises(ValueError):
            precificacao.calcular_encargos(itens_in, rateio_in)

    with pytest.raises(ValueError):
        precificacao.calcular_encargos(ativos, {}, pessoas=2, pessoas_isentas_couvert=3)
    with pytest.raises(ValueError):
        precificacao.calcular_encargos(ativos, {}, taxa_servico_pct=101)
