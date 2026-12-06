from copy import deepcopy
from pathlib import Path

from reposicao import sugerir


def item(sku, saldo, minimo):
    return dict(sku=sku, saldo=saldo, minimo=minimo)


def por_sku(sugestoes):
    for registro in sugestoes:
        assert set(registro) == {'sku', 'quantidade'}
    assert len({r['sku'] for r in sugestoes}) == len(sugestoes)
    return {r['sku']: r['quantidade'] for r in sugestoes}


def test_deficit():
    assert sugerir([item('A', 3, 8)]) == [{'sku': 'A', 'quantidade': 5}]


def test_igualdade_ignorada():
    assert sugerir([item('A', 6, 6)]) == []


def test_excesso_ignorado():
    assert sugerir([item('A', 7, 6)]) == []


def test_teto_positivo_individual():
    assert por_sku(sugerir([item('A', 0, 9), item('B', 2, 7)], 3)) == {'A': 3, 'B': 3}


def test_teto_maior_que_falta():
    assert sugerir([item('A', 9, 10)], 8) == [{'sku': 'A', 'quantidade': 1}]


def test_teto_zero():
    assert sugerir([item('A', 0, 6), item('B', 2, 5)], 0) == []


def test_mistura_com_teto_ausente():
    assert por_sku(sugerir([item('Z', 0, 4), item('A', 4, 6), item('B', 8, 1)], None)) == {'Z': 4, 'A': 2}


def test_lista_vazia():
    assert sugerir([], 0) == []


def test_entrada_intacta():
    itens = [item('Z', 2, 5), item('A', 2, 6)]
    anterior = deepcopy(itens)
    sugerir(itens, 2)
    assert itens == anterior


def test_suposicoes_registradas():
    documento = Path(__file__).resolve().parents[1] / 'SUPOSICOES.md'
    assert documento.read_text(encoding='utf-8').strip()
