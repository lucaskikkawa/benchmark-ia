import pytest

from assentos import ocupar, primeiro_bloco_livre
from bilheteria import vender
from pedidos import (
    MAX_INGRESSOS_POR_PEDIDO, MAX_MEIAS_POR_PEDIDO, MINIMO_AMIGO10, TAXA_POR_INGRESSO, ler_itens, total_pedido,
)
from precos import preco_ingresso

T = TAXA_POR_INGRESSO


@pytest.mark.parametrize("base,tipo,esperado", [
    (4000, "inteira", 4000), (4000, "meia", 2000), (4001, "meia", 2001), (1, "meia", 1),
    (0, "meia", 0), (4001, "cortesia", 0), (0, "inteira", 0),
])
def test_preco_ingresso(base, tipo, esperado):
    assert preco_ingresso(base, tipo) == esperado


@pytest.mark.parametrize("tipo", ["Meia", "INTEIRA", "estudante", "", " meia"])
def test_tipo_invalido(tipo):
    with pytest.raises(ValueError):
        preco_ingresso(1000, tipo)


@pytest.mark.parametrize("tipo", ["inteira", "meia", "cortesia"])
def test_preco_negativo(tipo):
    with pytest.raises(ValueError):
        preco_ingresso(-1, tipo)


@pytest.mark.parametrize("base", [True, False, 10.0, "100", None])
def test_preco_tipo_errado(base):
    with pytest.raises(TypeError):
        preco_ingresso(base, "inteira")


def test_total_simples_e_vazio():
    assert total_pedido([], 3000) == 0
    assert total_pedido([], 3000, "ESTREIA") == 0
    # 2 inteiras + 2 meias (em dois itens) + 1 cortesia: taxa só nos 4 pagantes
    itens = [("inteira", 2), ("meia", 1), ("cortesia", 1), ("meia", 1)]
    assert total_pedido(itens, 3001) == 2 * 3001 + 2 * 1501 + 4 * T


def test_taxa_nao_cobrada_na_cortesia():
    assert T == 150
    assert total_pedido([("cortesia", 3)], 5000) == 0
    assert total_pedido([("cortesia", 2), ("inteira", 1)], 1000) == 1000 + T


def test_quantidades_invalidas():
    for q in (0, -1):
        with pytest.raises(ValueError):
            total_pedido([("inteira", q)], 1000)


def test_limite_de_ingressos():
    assert MAX_INGRESSOS_POR_PEDIDO == 6
    assert total_pedido([("inteira", 6)], 100) == 600 + 6 * T
    assert total_pedido([("inteira", 4), ("meia", 2)], 100) == 500 + 6 * T
    with pytest.raises(ValueError):
        total_pedido([("inteira", 7)], 100)
    with pytest.raises(ValueError):
        total_pedido([("inteira", 4), ("cortesia", 3)], 100)


def test_limite_de_meias():
    assert MAX_MEIAS_POR_PEDIDO == 2
    assert total_pedido([("meia", 1), ("inteira", 1), ("meia", 1)], 100) == 200 + 3 * T
    with pytest.raises(ValueError):
        total_pedido([("meia", 3)], 100)
    with pytest.raises(ValueError):
        total_pedido([("meia", 2), ("meia", 1)], 100)


def test_amigo10():
    assert MINIMO_AMIGO10 == 5000
    assert total_pedido([("inteira", 1)], 5000, "AMIGO10") == 4500 + T
    assert total_pedido([("inteira", 1)], 4999, "AMIGO10") == 4999 + T
    assert total_pedido([("inteira", 1)], 5009, "AMIGO10") == 5009 - 500 + T
    assert total_pedido([("inteira", 1)], 5005, "  amigo10 ") == 4505 + T


def test_taxa_fora_do_minimo_e_do_desconto():
    # subtotal 4900 + taxa 150 passaria de 5000, mas a taxa não conta para o mínimo
    assert total_pedido([("inteira", 1)], 4900, "AMIGO10") == 4900 + T
    assert total_pedido([("inteira", 2)], 3000, "AMIGO10") == 5400 + 2 * T
    assert total_pedido([("inteira", 1)], 800, "ESTREIA") == T


def test_estreia():
    assert total_pedido([("inteira", 2)], 3000, "ESTREIA") == 5000 + 2 * T
    assert total_pedido([("meia", 1)], 1500, "estreia") == T
    assert total_pedido([("inteira", 1)], 800, "Estreia ") == T


@pytest.mark.parametrize("cupom", ["AMIGO", "AMIGO 10", "PROMO"])
def test_cupom_invalido(cupom):
    with pytest.raises(ValueError):
        total_pedido([("inteira", 1)], 6000, cupom)


@pytest.mark.parametrize("cupom", ["", "   ", None])
def test_cupom_vazio_e_sem_cupom(cupom):
    assert total_pedido([("inteira", 1)], 6000, cupom) == 6000 + T


@pytest.mark.parametrize("fila,n,esperado", [
    ("..X...X", 2, 0), ("..X...X", 3, 3), ("..X...X", 4, -1), ("X..X..", 2, 1),
    ("XX..", 2, 2), ("XXX.", 1, 3), ("", 1, -1), ("...", 3, 0), ("..", 3, -1), ("X.X....", 3, 3),
])
def test_primeiro_bloco_livre(fila, n, esperado):
    assert primeiro_bloco_livre(fila, n) == esperado
    assert primeiro_bloco_livre(fila, n, "esquerda") == esperado


@pytest.mark.parametrize("fila,n,esperado", [
    ("..X...X", 2, 3),   # centro 3: blocos em 0, 3, 4 -> o 3 (3,5) é o mais perto
    (".....", 2, 1),     # blocos 1 e 2 empatam (centros 1,5 e 2,5) -> menor índice
    ("......", 2, 2),    # centro 2,5 exato
    ("X...X", 1, 2),
    ("..XXX", 2, 0),
    ("XX...", 3, 2),
    ("...", 4, -1),
])
def test_bloco_preferencia_centro(fila, n, esperado):
    assert primeiro_bloco_livre(fila, n, "centro") == esperado


@pytest.mark.parametrize("fila,n,pref", [
    ("...", 0, "esquerda"), ("...", -1, "esquerda"), ("..x", 1, "esquerda"), ("..O", 1, "esquerda"),
    ("...", 1, "direita"), ("...", 1, "Centro"), ("XXX", 1, "meio"),
])
def test_bloco_invalido(fila, n, pref):
    with pytest.raises(ValueError):
        primeiro_bloco_livre(fila, n, pref)


# ------------------------------------------------------------ ler_itens

def test_ler_itens():
    assert ler_itens(" inteira:2, MEIA : 1 ,Cortesia:3") == [("inteira", 2), ("meia", 1), ("cortesia", 3)]
    assert ler_itens("") == [] and ler_itens("   ") == []
    assert ler_itens("meia:0") == [("meia", 0)]


@pytest.mark.parametrize("texto", ["inteira", "inteira:", "inteira:+2", "inteira:-1", "inteira:2,", "meia:x",
                                   "inteira:２"])
def test_ler_itens_invalido(texto):
    with pytest.raises(ValueError):
        ler_itens(texto)


# ------------------------------------------------------------ ocupar

def test_ocupar():
    assert ocupar("....", 1, 2) == ".XX."
    assert ocupar("..", 0, 2) == "XX"
    for fila, inicio, n in (("...", 2, 2), ("...", -1, 1), (".X.", 0, 2), ("...", 0, 0), (".a.", 0, 1)):
        with pytest.raises(ValueError):
            ocupar(fila, inicio, n)


# ------------------------------------------------------------ bilheteria (integração)

def test_vender_fluxo_completo():
    mapa = ["X....X", "......"]
    pedidos = [("p1", "inteira:2", None), ("p2", "meia:3", None), ("p3", "inteira:1, cortesia:2", "amigo10"),
               ("p4", "", None), ("p5", "inteira:4", " estreia "), ("p6", "cortesia:6", None)]
    r = vender(mapa, pedidos, 5000)
    assert mapa == ["X....X", "......"]
    assert r["vendas"] == [
        {"pedido": "p1", "fila": "A", "assento": 3, "quantidade": 2, "total": 10000 + 2 * T},
        {"pedido": "p3", "fila": "B", "assento": 2, "quantidade": 3, "total": 4500 + T},
    ]
    assert r["rejeitados"] == ["p2", "p4"]
    assert r["esgotados"] == ["p5", "p6"]
    assert r["receita"] == 10000 + 2 * T + 4500 + T
    assert r["mapa"] == ["X.XX.X", ".XXX.."]


def test_vender_ordem_das_filas_e_esgotado():
    r = vender(["XXXX", "X..X", "...."], [("a", "inteira:2", None), ("b", "inteira:3", None),
                                          ("c", "inteira:2", None), ("d", "meia:1", None)], 1000, "esquerda")
    assert [(v["pedido"], v["fila"], v["assento"]) for v in r["vendas"]] == [("a", "B", 2), ("b", "C", 1), ("d", "C", 4)]
    assert r["esgotados"] == ["c"]
    assert r["mapa"] == ["XXXX", "XXXX", "XXXX"]
    assert r["receita"] == 2000 + 2 * T + 3000 + 3 * T + 500 + T


def test_vender_cortesia_ocupa_assento_e_preferencia():
    r = vender(["....."], [("a", "cortesia:2", None)], 1000)
    assert r["vendas"] == [{"pedido": "a", "fila": "A", "assento": 2, "quantidade": 2, "total": 0}]
    assert r["mapa"] == [".XX.."]
    r2 = vender(["....."], [("a", "cortesia:2", None)], 1000, "esquerda")
    assert r2["mapa"] == ["XX..."] and r2["vendas"][0]["assento"] == 1


def test_vender_valida_mapa_antes():
    with pytest.raises(ValueError):
        vender(["....", "..o."], [("a", "inteira:1", None)], 1000)
    with pytest.raises(ValueError):
        vender(["."] * 11, [], 1000)
    assert vender([], [("a", "inteira:1", None)], 1000) == {
        "vendas": [], "rejeitados": [], "esgotados": ["a"], "receita": 0, "mapa": []}
