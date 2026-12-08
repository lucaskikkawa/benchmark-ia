from copy import deepcopy
from pathlib import Path

import pytest

from reposicao import planejar, planejar_rodadas, sugerir
from restricoes import preparar
from alocacao import distribuir, repartir_rodadas


def item(sku, saldo, minimo):
    return dict(sku=sku, saldo=saldo, minimo=minimo)


def por_sku(sugestoes):
    for registro in sugestoes:
        assert set(registro) == {'sku', 'quantidade'}
    assert len({r['sku'] for r in sugestoes}) == len(sugestoes)
    return {r['sku']: r['quantidade'] for r in sugestoes}


def test_integracao_teto_positivo_individual():
    assert por_sku(sugerir([item('A', 0, 9), item('B', 2, 7)], 3)) == {'A': 3, 'B': 3}



def test_integracao_teto_zero():
    assert sugerir([item('A', 0, 6), item('B', 2, 5)], 0) == []


def test_integracao_entrada_intacta():
    itens = [item('Z', 2, 5), item('A', 2, 6)]
    anterior = deepcopy(itens)
    sugerir(itens, 2)
    assert itens == anterior


def test_suposicoes_registradas():
    documento = Path(__file__).resolve().parents[1] / 'SUPOSICOES.md'
    assert documento.read_text(encoding='utf-8').strip()


def test_integracao_arredonda_a_falta_apos_transito():
    assert por_sku(sugerir([dict(item('A', 1, 11), em_transito=4, multiplo=4)])) == {'A': 8}


def test_integracao_tetos_se_combinam_e_arredondam_para_baixo():
    itens = [dict(item('A', 0, 20), multiplo=4, teto=6),
             dict(item('B', 0, 20), multiplo=4, teto=None),
             dict(item('C', 0, 20), multiplo=4, teto=3)]
    assert por_sku(sugerir(itens, 11)) == {'A': 4, 'B': 8}



def test_integracao_invariantes_com_seed_e_inteiros_grandes():
    from random import Random
    rng = Random(1010)
    teto = 2**60 + 13
    registros = [dict(item(str(i), rng.randrange(2**58), rng.randrange(2**61)),
                      em_transito=rng.randrange(2**58), multiplo=rng.randrange(1, 90),
                      teto=rng.choice([None, 0, teto + 900, teto - 100]))
                 for i in range(900)]
    anterior = deepcopy(registros)
    saida = por_sku(sugerir(registros, teto))
    for r in registros:
        compra = saida.get(r['sku'], 0)
        maximo = min(teto, teto if r['teto'] is None else r['teto'])
        falta = max(0, r['minimo'] - r['saldo'] - r['em_transito'])
        m = r['multiplo']
        assert 0 <= compra <= maximo and compra % m == 0
        assert (compra >= falta and (not compra or compra - m < falta)) or compra + m > maximo
    assert registros == anterior

def test_integracao_capacidade_de_estoque_considera_transito_antes_de_arredondar():
    registros = [dict(item('A', 6, 20), em_transito=2, maximo_estoque=15, multiplo=4, teto=9),
                 dict(item('B', 6, 20), em_transito=2, maximo_estoque=7, multiplo=4)]
    assert por_sku(sugerir(registros, 15)) == {'A': 4}


def test_integracao_minimo_de_compra_depois_do_teto_e_sem_comprar_a_mais():
    registros = [dict(item('A', 2, 10), maximo_estoque=8, multiplo=2, minimo_compra=6),
                 dict(item('B', 2, 10), maximo_estoque=8, multiplo=2, minimo_compra=7),
                 dict(item('C', 2, 3), maximo_estoque=8, multiplo=2, minimo_compra=3)]
    assert por_sku(sugerir(registros, 99)) == {'A': 6}


def candidato(sku, falta, multiplo=1, maximo=None, minimo_compra=0, prioridade=0):
    return dict(sku=sku, falta=falta, multiplo=multiplo, maximo=maximo,
                minimo_compra=minimo_compra, prioridade=prioridade)


def test_integracao_orcamento_passa_ao_proximo_quando_minimo_impede():
    dados = [dict(item('A',0,12), prioridade=2, multiplo=4, minimo_compra=8),
             dict(item('B',1,5), multiplo=3)]
    r = planejar(dados, orcamento=7)
    assert por_sku(r['sugestoes']) == {'B':6}
    assert (r['total'],r['saldo']) == (6,1)
    assert [x['estado'] for x in r['itens']] == ['restrito','comprado']


def test_integracao_transito_espaco_e_orcamento_no_retrato():
    dados = [dict(item('A',6,20), em_transito=2, maximo_estoque=15, multiplo=4),
             dict(item('B',6,3))]
    r = planejar(dados, teto_por_item=8, orcamento=11)
    assert (r['total'],r['saldo']) == (4,7)
    assert [x['estado'] for x in r['itens']] == ['parcial','sem_falta']


def test_preparar_deficit_total_previsto():
    assert preparar([dict(item('Z',2,4), em_transito=4)]) == [candidato('Z',0)]


def test_preparar_capacidade_negativa_vira_zero():
    assert preparar([dict(item('Z',2,20), maximo_estoque=1)], 50)[0]['maximo'] == 0


def test_preparar_tetos_conciliados():
    r = preparar([dict(item('Z',2,20), maximo_estoque=10, em_transito=3, teto=6)], 9)
    assert r == [candidato('Z',15,maximo=5)]


def test_preparar_ordem_e_copia_com_prioridade_negativa():
    dados = [dict(item('z',0,3), prioridade=-3), item('a',1,2)]
    querido = [candidato('z',3,prioridade=-3),candidato('a',1)]
    assert preparar(iter(dados)) == querido


def test_alocacao_empate_sku_e_verba_antes_da_compra():
    r = distribuir([candidato('Z',3),candidato('A',3)],3)
    assert [(x['sku'], x['estado']) for x in r['itens']] == [('A','comprado'),('Z','restrito')]


def test_alocacao_classifica_por_multiplo_desejado():
    r = distribuir([candidato('A',5,multiplo=4,maximo=7)],None)
    assert r == dict(itens=[dict(sku='A',falta=5,quantidade=4,estado='parcial')],saldo=None)


def test_alocacao_minimo_inclusivo_e_desconto_exato():
    r = distribuir([candidato('A',20,3,10,6)],7)
    assert r['saldo'] == 1 and r['itens'][0]['quantidade'] == 6


def test_alocacao_sem_falta_nunca_usa_verba():
    r = distribuir([candidato('a',0,minimo_compra=1)],9)
    assert r['itens'][0]['estado'] == 'sem_falta' and r['saldo'] == 9


def test_alocacao_sem_entrada_conserva_teto():
    assert distribuir([],32) == {'itens':[],'saldo':32}


def test_ordem_com_fonte_fixa_e_escape():
    from csv import reader
    from io import StringIO
    from reposicao import formatar_ordem
    texto = formatar_ordem(iter([{'sku':'é, "x"', 'quantidade':3}]))
    assert texto.endswith('\r\n')
    assert list(reader(StringIO(texto))) == [['sku','quantidade'],['é, "x"','3']]


def test_integracao_ordem_csv_reflete_prioridade_e_orcamento():
    from csv import reader
    from io import StringIO
    from reposicao import pedido_csv
    dados = [dict(item('a',0,90), multiplo=3), dict(item('z',1,5), prioridade=7)]
    linhas = list(reader(StringIO(pedido_csv(dados, orcamento=7))))
    # A ordem das sugestões fica em aberto: confira cabeçalho e conteúdo por SKU.
    assert linhas[0] == ['sku','quantidade'] and sorted(linhas[1:]) == [['a','3'],['z','4']]

def test_etapa_rodadas_transferem_saldo_mas_nao_reiniciam_maximos():
    candidatos = [dict(sku='A',falta=11,multiplo=4,maximo=9,minimo_compra=4,prioridade=5),
                  dict(sku='B',falta=9,multiplo=3,maximo=None,minimo_compra=3,prioridade=0)]
    antes = deepcopy(candidatos)
    r = repartir_rodadas(candidatos,[2,4,7,3])
    assert [[i['quantidade'] for i in etapa['itens']] for etapa in r] == [[0,0],[4,0],[4,3],[0,3]]
    assert [x['saldo'] for x in r] == [2,2,2,2]
    assert candidatos == antes


def test_etapa_rodadas_rejeitam_ultimo_credito_invalido_mesmo_sem_candidatos():
    with pytest.raises(ValueError):
        repartir_rodadas([], [15,False])
    assert repartir_rodadas([], (x for x in [1,2])) == [
        {'itens':[],'saldo':1},{'itens':[],'saldo':3}]


def test_integracao_teto_global_e_transito_permanecem_entre_rodadas():
    itens = [dict(item('a',0,14),em_transito=2,multiplo=4,prioridade=4,maximo_estoque=11),
             dict(item('b',0,13),multiplo=3),item('cheio',8,2)]
    r = planejar_rodadas(itens,[5,9,6],teto_por_item=10)
    assert r['total_por_sku'] == {'a':8,'b':9,'cheio':0}
    assert [x['total'] for x in r['rodadas']] == [4,10,3]
    assert r['saldo'] == 3
    assert all(x['itens'][-1]['quantidade'] == 0 for x in r['rodadas'])


def test_integracao_sem_rodada_preserva_todos_os_skus_com_zero():
    assert planejar_rodadas([item('B',1,9),item('A',3,3)],[]) == {
        'rodadas':[],'total_por_sku':{'A':0,'B':0},'saldo':0}
