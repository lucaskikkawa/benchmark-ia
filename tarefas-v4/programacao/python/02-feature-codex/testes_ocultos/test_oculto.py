import pytest

from carrinho import Carrinho


def carrinho(preco=1000):
    c = Carrinho()
    c.adicionar('A', preco)
    return c


def test_sem_cupom():
    c = carrinho()
    assert c.total() == c.subtotal() == 1000


def test_arredonda_o_desconto_para_baixo():
    c = carrinho(999)
    c.aplicar_cupom(10)
    assert c.total() == 900
    assert c.subtotal() == 999


def test_minimo_inclusivo_e_vigente():
    c = carrinho(100)
    c.aplicar_cupom(10, 150)
    assert c.total() == 100
    c.adicionar('B', 25, 2)
    assert c.total() == 135
    c.remover('A')
    assert c.total() == 50


def test_substitui_sem_empilhar_cupons():
    c = carrinho()
    c.aplicar_cupom(10)
    c.aplicar_cupom(25)
    assert c.total() == 750


def test_cupom_invalido_preserva_o_anterior():
    c = carrinho()
    c.aplicar_cupom(20)
    for args in ((0,), (101,), (30, -1)):
        with pytest.raises(ValueError):
            c.aplicar_cupom(*args)
        assert c.total() == 800


def test_cupom_integral():
    c = carrinho(53)
    c.aplicar_cupom(100)
    assert c.total() == 0


def test_limpar_e_idempotente():
    c = carrinho(100)
    c.aplicar_cupom(50)
    c.limpar_cupom()
    c.limpar_cupom()
    assert c.total() == 100


def test_cupom_isolado_por_instancia():
    a, b = carrinho(), carrinho()
    a.aplicar_cupom(10)
    assert a.total() == 900
    assert b.total() == 1000


def test_preserva_substituicao_e_remocao_do_codigo_existente():
    c = carrinho(99)
    c.adicionar('A', 21, 3)
    c.remover('inexistente')
    c.aplicar_cupom(5)
    assert (c.subtotal(), c.total()) == (63, 60)


def test_cupom_em_carrinho_vazio_continua_disponivel():
    c = Carrinho()
    c.aplicar_cupom(10, 10)
    assert c.total() == 0
    c.adicionar('A', 20)
    assert c.total() == 18


def test_limites_validos_de_percentual_e_minimo():
    c = carrinho(99)
    c.aplicar_cupom(1, minimo_centavos=0)
    assert c.total() == 99
    c.aplicar_cupom(100, minimo_centavos=99)
    assert c.total() == 0
    with pytest.raises(ValueError):
        c.aplicar_cupom(101, 0)
    assert c.total() == 0
