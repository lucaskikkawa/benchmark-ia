import copy
from decimal import Decimal
import pytest
from comanda import dividir_conta, fechar_comanda


def test_fechamento_basico_e_taxa_sobre_liquido():
    itens = [
        {"nome": "Risoto", "categoria": "prato", "preco_unitario": 60.0, "quantidade": 2, "desconto_pct": 10},
        {"nome": "Suco", "categoria": "bebida", "preco_unitario": 12.0, "quantidade": 1},
    ]
    # Bruto: 120 + 12 = 132.00; desconto item: 12.00; apos_itens: 120.00
    # Taxa 10% sobre 120.00 = 12.00; total = 132.00
    res = fechar_comanda(itens, taxa_servico_pct=10.0, pessoas=3)
    assert res["subtotal_bruto"] == 132.0
    assert res["desconto_itens"] == 12.0
    assert res["desconto_cupom"] == 0.0
    assert res["taxa_servico"] == 12.0
    assert res["total"] == 132.0
    assert res["itens_cancelados"] == 0
    assert res["divisao"] == [44.0, 44.0, 44.0]


def test_divisao_igualitaria_exata_em_centavos():
    partes = dividir_conta(100.0, 3)
    assert partes == [33.34, 33.33, 33.33]
    assert sum(Decimal(str(p)) for p in partes) == Decimal("100.00")

    partes2 = dividir_conta(10.01, 4)
    assert partes2 == [2.51, 2.5, 2.5, 2.5]


def test_divisao_ponderada_maiores_restos_e_desempate():
    # Total 1.00 (100 centavos), pesos [1, 1, 1] -> [0.34, 0.33, 0.33] (desempate por menor índice)
    assert dividir_conta(1.00, 3, pesos=[1, 1, 1]) == [0.34, 0.33, 0.33]

    # Total 10.00 (1000 centavos), pesos [1, 2, 3] -> exatos: 166.666..., 333.333..., 500.0
    # Pisos: 166, 333, 500 (soma 999); maior resto é índice 0 (0.666...) -> 167, 333, 500
    assert dividir_conta(10.00, 3, pesos=[1, 2, 3]) == [1.67, 3.33, 5.0]

    # Peso zero permitido
    assert dividir_conta(50.0, 3, pesos=[0, 1, 1]) == [0.0, 25.0, 25.0]


def test_cupom_categoria_e_valor_fixo_limitado_a_base():
    itens = [
        {"nome": "Vinho", "categoria": "bebida", "preco_unitario": 80.0, "quantidade": 1},
        {"nome": "Lasanha", "categoria": "prato", "preco_unitario": 50.0, "quantidade": 1},
    ]
    # Cupom fixo de R$ 100 apenas para 'prato' -> limitado a R$ 50 (base elegível de prato)
    res = fechar_comanda(
        itens,
        taxa_servico_pct=10.0,
        cupom={"tipo": "valor_fixo", "valor": 100.0, "categoria": "prato"},
    )
    assert res["desconto_cupom"] == 50.0
    assert res["taxa_servico"] == 8.0
    assert res["total"] == 88.0


def test_cupom_percentual_sem_estado_global_entre_chamadas():
    itens = [{"nome": "Pizza", "categoria": "prato", "preco_unitario": 90.0, "quantidade": 1}]
    cupom = {"tipo": "percentual", "valor": 20.0}
    res1 = fechar_comanda(itens, taxa_servico_pct=10.0, cupom=cupom)
    res2 = fechar_comanda(itens, taxa_servico_pct=10.0, cupom=cupom)
    assert res1 == res2
    assert res1["desconto_cupom"] == 18.0
    assert res1["taxa_servico"] == 7.2
    assert res1["total"] == 79.2


def test_itens_cancelados_ignorados_e_contabilizados():
    itens = [
        {"nome": "Entrada", "categoria": "entrada", "preco_unitario": 30.0, "quantidade": 1, "cancelado": True},
        {"nome": "Sobremesa", "categoria": "sobremesa", "preco_unitario": 25.0, "quantidade": 2},
        {"nome": "Água", "categoria": "bebida", "preco_unitario": 6.0, "quantidade": 1, "cancelado": True},
    ]
    res = fechar_comanda(itens, taxa_servico_pct=0.0, pessoas=2)
    assert res["itens_cancelados"] == 2
    assert res["subtotal_bruto"] == 50.0
    assert res["total"] == 50.0
    assert res["divisao"] == [25.0, 25.0]


def test_comanda_vazia_ou_todos_cancelados():
    res = fechar_comanda([], taxa_servico_pct=10.0, pessoas=3)
    assert res["total"] == 0.0
    assert res["divisao"] == [0.0, 0.0, 0.0]

    itens = [{"nome": "Café", "categoria": "bebida", "preco_unitario": 8.0, "quantidade": 1, "cancelado": True}]
    res2 = fechar_comanda(itens, taxa_servico_pct=10.0, cupom={"tipo": "valor_fixo", "valor": 10.0}, pessoas=2)
    assert res2["itens_cancelados"] == 1
    assert res2["desconto_cupom"] == 0.0
    assert res2["total"] == 0.0
    assert res2["divisao"] == [0.0, 0.0]


def test_imutabilidade_das_entradas():
    itens = [{"nome": "Prato Feito", "categoria": "prato", "preco_unitario": 35.5, "quantidade": 2}]
    cupom = {"tipo": "percentual", "valor": 15.0}
    pesos = [1.0, 2.0]
    c_itens, c_cupom, c_pesos = copy.deepcopy(itens), copy.deepcopy(cupom), copy.deepcopy(pesos)
    res = fechar_comanda(itens, cupom=cupom, pessoas=2)
    dividir_conta(res["total"], 2, pesos=pesos)
    assert itens == c_itens
    assert cupom == c_cupom
    assert pesos == c_pesos


def test_arredondamento_half_up_em_desconto_e_taxa():
    # Item R$ 1.01 com 5% desconto -> desconto 0.0505 -> liquido 0.9595 -> 0.96
    itens = [{"nome": "Pão", "categoria": "padaria", "preco_unitario": 1.01, "quantidade": 1, "desconto_pct": 5}]
    res = fechar_comanda(itens, taxa_servico_pct=5.0)
    # 0.96 * 5% = 0.048 -> 0.05
    assert res["subtotal_bruto"] == 1.01
    assert res["desconto_itens"] == 0.05
    assert res["taxa_servico"] == 0.05
    assert res["total"] == 1.01


def test_validacoes_entradas_invalidas():
    item_ok = [{"nome": "A", "categoria": "c", "preco_unitario": 10.0, "quantidade": 1}]
    with pytest.raises(ValueError):
        fechar_comanda(item_ok, pessoas=0)
    with pytest.raises(ValueError):
        fechar_comanda(item_ok, pessoas=True)
    with pytest.raises(ValueError):
        fechar_comanda(item_ok, taxa_servico_pct=-1)
    with pytest.raises(ValueError):
        fechar_comanda(item_ok, taxa_servico_pct=101)
    with pytest.raises(ValueError):
        fechar_comanda(item_ok, cupom={"tipo": "desconhecido", "valor": 10})
    with pytest.raises(ValueError):
        fechar_comanda(item_ok, cupom={"tipo": "percentual", "valor": 120})
    with pytest.raises(ValueError):
        fechar_comanda([{"nome": "A", "categoria": "c", "preco_unitario": -1, "quantidade": 1}])
    with pytest.raises(ValueError):
        fechar_comanda([{"nome": "A", "categoria": "c", "preco_unitario": 10, "quantidade": 0}])
    with pytest.raises(ValueError):
        dividir_conta(-5.0, 2)
    with pytest.raises(ValueError):
        dividir_conta(10.0, 2, pesos=[1.0])
    with pytest.raises(ValueError):
        dividir_conta(10.0, 2, pesos=[0.0, 0.0])
    with pytest.raises(ValueError):
        dividir_conta(10.0, 2, pesos=[-1.0, 2.0])


def test_divisao_arredonda_total_a_centavos_antes_do_rateio():
    assert dividir_conta(0.025, 2) == [0.02, 0.01]
    assert dividir_conta(0.025, 3, pesos=[0, 2, 1]) == [0.0, 0.02, 0.01]


def test_comanda_grande_sem_deriva():
    itens = [
        {"nome": f"Prato {i}", "categoria": "prato" if i % 2 == 0 else "bebida", "preco_unitario": 19.99, "quantidade": 2}
        for i in range(1000)
    ]
    res = fechar_comanda(itens, taxa_servico_pct=10.0, cupom={"tipo": "percentual", "valor": 5.0}, pessoas=7)
    soma_div = sum(Decimal(str(x)) for x in res["divisao"])
    assert soma_div == Decimal(str(res["total"]))
    assert len(res["divisao"]) == 7
