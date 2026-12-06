from pedidos import ratear_desconto


def test_centavo_pendente_vai_para_maior_sobra():
    assert ratear_desconto([1, 8, 3], 1) == [0, 1, 0]


def test_empate_premia_primeira_linha():
    assert ratear_desconto([10, 10, 10], 2) == [1, 1, 0]


def test_sobra_priorizada_independentemente_da_parte_inteira():
    assert ratear_desconto([5, 4, 1], 4) == [2, 2, 0]


def test_linha_zerada_sem_desconto():
    assert ratear_desconto([0, 1, 1], 1) == [0, 1, 0]


def test_desconto_limitado_ao_total():
    assert ratear_desconto([5, 0, 2], 100) == [5, 0, 2]


def test_zero_total():
    assert ratear_desconto([0, 0], 100) == [0, 0]


def test_pedido_vazio():
    assert ratear_desconto([], 170) == []


def test_desconto_zero():
    assert ratear_desconto([1, 3, 2], 0) == [0, 0, 0]


def test_exatidao_acima_da_precisao_de_float():
    n = 2**60
    assert ratear_desconto([n, n + 1], n + 1) == [n // 2, n // 2 + 1]


def test_listas_de_entrada_e_saida_independentes():
    valores = [2, 1, 4]
    rateio = ratear_desconto(valores, 3)
    assert rateio == [1, 0, 2]
    assert valores == [2, 1, 4]
    rateio[0] = 99
    assert valores == [2, 1, 4]
