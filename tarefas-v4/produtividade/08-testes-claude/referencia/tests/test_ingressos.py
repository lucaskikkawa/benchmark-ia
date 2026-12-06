import pytest

from ingressos import MAX_INGRESSOS_POR_PEDIDO, MINIMO_AMIGO10, preco_ingresso, primeiro_bloco_livre, total_pedido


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
    assert total_pedido([("inteira", 2), ("meia", 1), ("cortesia", 1), ("meia", 1)], 3001) == 2 * 3001 + 2 * 1501


def test_quantidades_invalidas():
    for q in (0, -1):
        with pytest.raises(ValueError):
            total_pedido([("inteira", q)], 1000)


def test_limite_de_ingressos():
    assert MAX_INGRESSOS_POR_PEDIDO == 6
    assert total_pedido([("inteira", 6)], 100) == 600
    assert total_pedido([("inteira", 3), ("meia", 3)], 100) == 450
    with pytest.raises(ValueError):
        total_pedido([("inteira", 7)], 100)
    with pytest.raises(ValueError):
        total_pedido([("inteira", 4), ("meia", 3)], 100)


def test_amigo10():
    assert MINIMO_AMIGO10 == 5000
    assert total_pedido([("inteira", 1)], 5000, "AMIGO10") == 4500
    assert total_pedido([("inteira", 1)], 4999, "AMIGO10") == 4999
    assert total_pedido([("inteira", 1)], 5009, "AMIGO10") == 5009 - 500
    assert total_pedido([("inteira", 1)], 5005, "  amigo10 ") == 4505


def test_estreia():
    assert total_pedido([("inteira", 2)], 3000, "ESTREIA") == 5000
    assert total_pedido([("meia", 1)], 1500, "estreia") == 0
    assert total_pedido([("inteira", 1)], 800, "Estreia ") == 0


@pytest.mark.parametrize("cupom", ["AMIGO", "AMIGO 10", "", "PROMO"])
def test_cupom_invalido(cupom):
    with pytest.raises(ValueError):
        total_pedido([("inteira", 1)], 6000, cupom)


@pytest.mark.parametrize("fila,n,esperado", [
    ("..X...X", 2, 0), ("..X...X", 3, 3), ("..X...X", 4, -1), ("X..X..", 2, 1),
    ("XX..", 2, 2), ("XXX.", 1, 3), ("", 1, -1), ("...", 3, 0), ("..", 3, -1), ("X.X....", 3, 3),
])
def test_primeiro_bloco_livre(fila, n, esperado):
    assert primeiro_bloco_livre(fila, n) == esperado


@pytest.mark.parametrize("fila,n", [("...", 0), ("...", -1), ("..x", 1), ("..O", 1)])
def test_bloco_invalido(fila, n):
    with pytest.raises(ValueError):
        primeiro_bloco_livre(fila, n)
