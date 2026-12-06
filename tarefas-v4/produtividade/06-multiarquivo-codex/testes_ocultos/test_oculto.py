from copy import deepcopy

from estoque.lotes import indexar
from estoque.operacao import planejar
from estoque.reserva import reservar


def lote(codigo, quantidade, dia='2027-01-01', sku='A'):
    return dict(sku=sku, lote=codigo, validade=dia, quantidade=quantidade)


def pedido(id_, quantidade, sku='A'):
    return dict(id=id_, sku=sku, quantidade=quantidade)


def parte(codigo, quantidade):
    return dict(lote=codigo, quantidade=quantidade)


def test_indice_agrupa_e_ordena():
    late = lote('L0', 1, '2027-01-02')
    a, b, outro = lote('L1', 0), lote('L2', 3), lote('L3', 9, sku='B')
    assert indexar([late, b, outro, a]) == {'A': [a, b, late], 'B': [outro]}


def test_indice_copia_registros():
    original = lote('L1', 3)
    indice = indexar([original])
    indice['A'][0]['quantidade'] = 0
    assert original['quantidade'] == 3


def test_consume_em_ordem_e_atualiza_saldo():
    indice = indexar([lote('L1', 3), lote('L2', 5)])
    assert reservar(indice, 'A', 5) == [parte('L1', 3), parte('L2', 2)]
    assert [x['quantidade'] for x in indice['A']] == [0, 3]


def test_pula_lote_zerado():
    indice = indexar([lote('L1', 0), lote('L2', 2)])
    assert reservar(indice, 'A', 2) == [parte('L2', 2)]


def test_falta_de_saldo_e_atomica():
    indice = indexar([lote('L1', 3), lote('L2', 2)])
    anterior = deepcopy(indice)
    assert reservar(indice, 'A', 6) is None
    assert indice == anterior


def test_sku_desconhecido():
    indice = indexar([lote('L1', 3)])
    assert reservar(indice, 'B', 1) is None
    assert list(indice) == ['A']


def test_pedidos_compartilham_saldo_na_ordem_de_entrada():
    assert planejar([lote('L1', 4)], [pedido('Z', 3), pedido('A', 2), pedido('C', 1)]) == [
        {'id': 'Z', 'lotes': [parte('L1', 3)]},
        {'id': 'A', 'lotes': None},
        {'id': 'C', 'lotes': [parte('L1', 1)]},
    ]


def test_skus_separados():
    saida = planejar([lote('L1', 2), lote('L2', 2, sku='B')],
                     [pedido('P1', 2, 'B'), pedido('P2', 2)])
    assert saida == [{'id': 'P1', 'lotes': [parte('L2', 2)]}, {'id': 'P2', 'lotes': [parte('L1', 2)]}]


def test_planejar_preserva_entradas_e_pode_repetir():
    lotes, pedidos = [lote('L1', 3)], [pedido('P1', 3)]
    snapshot = deepcopy((lotes, pedidos))
    primeira = planejar(lotes, pedidos)
    assert (lotes, pedidos) == snapshot
    assert planejar(lotes, pedidos) == primeira


def test_planejamento_sem_lotes():
    assert planejar([], [pedido('P1', 1)]) == [{'id': 'P1', 'lotes': None}]


def test_desempate_por_codigo_e_esgotamento_exato():
    indice = indexar([lote('L9', 1, '2026-12-31'), lote('L5', 2), lote('L3', 1)])
    assert reservar(indice, 'A', 4) == [parte('L9', 1), parte('L3', 1), parte('L5', 2)]
    anterior = deepcopy(indice)
    assert reservar(indice, 'A', 1) is None
    assert indice == anterior
