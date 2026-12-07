from copy import deepcopy

from estoque.lotes import indexar, saldos
from estoque.operacao import executar, planejar
from estoque.reserva import devolver, recompor, redimensionar, reservar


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
    indice = indice_fixo([lote('L1', 3), lote('L2', 5)])
    assert reservar(indice, 'A', 5) == [parte('L1', 3), parte('L2', 2)]
    assert [x['quantidade'] for x in indice['A']] == [0, 3]


def test_pula_lote_zerado():
    indice = indice_fixo([lote('L1', 0), lote('L2', 2)])
    assert reservar(indice, 'A', 2) == [parte('L2', 2)]


def test_falta_de_saldo_e_atomica():
    indice = indice_fixo([lote('L1', 3), lote('L2', 2)])
    anterior = deepcopy(indice)
    assert reservar(indice, 'A', 6) is None
    assert indice == anterior



def test_integracao_pedidos_compartilham_saldo_na_ordem_de_entrada():
    assert planejar([lote('L1', 4)], [pedido('Z', 3), pedido('A', 2), pedido('C', 1)]) == [
        {'id': 'Z', 'lotes': [parte('L1', 3)]},
        {'id': 'A', 'lotes': None},
        {'id': 'C', 'lotes': [parte('L1', 1)]},
    ]


def test_integracao_skus_separados():
    saida = planejar([lote('L1', 2), lote('L2', 2, sku='B')],
                     [pedido('P1', 2, 'B'), pedido('P2', 2)])
    assert saida == [{'id': 'P1', 'lotes': [parte('L2', 2)]}, {'id': 'P2', 'lotes': [parte('L1', 2)]}]


def test_integracao_planejar_preserva_entradas_e_pode_repetir():
    lotes, pedidos = [lote('L1', 3)], [pedido('P1', 3)]
    snapshot = deepcopy((lotes, pedidos))
    primeira = planejar(lotes, pedidos)
    assert (lotes, pedidos) == snapshot
    assert planejar(lotes, pedidos) == primeira


def test_integracao_planejamento_sem_lotes():
    assert planejar([], [pedido('P1', 1)]) == [{'id': 'P1', 'lotes': None}]



def test_validade_minima_inclusiva_na_reserva():
    indice = indice_fixo([lote('L0', 99, '2026-12-31'), lote('L1', 2), lote('L2', 2, '2027-01-02')])
    assert reservar(indice, 'A', 3, a_partir='2027-01-01') == [parte('L1', 2), parte('L2', 1)]
    assert reservar(indice, 'A', 1, a_partir='2028-01-01') is None


def test_lote_unico_pula_menores_e_desempata_por_codigo():
    indice = indice_fixo([lote('L1', 2), lote('L2', 5), lote('L9', 6)])
    assert reservar(indice, 'A', 5, lote_unico=True) == [parte('L2', 5)]
    assert reservar(indice, 'A', 2) == [parte('L1', 2)]


def test_integracao_regras_combinadas_e_pedidos_posteriores():
    lotes = [lote('V', 80, '2026-01-01', 'Café'), dict(lote('B', 90, sku='Café'), bloqueado=True),
             lote('R', 5, sku='Café'), lote('S', 4, sku='Café')]
    base = dict(pedido('1', 6, 'Café'), a_partir='2027-01-01', lote_unico=True)
    pedidos = [base, dict(base, id='2', lote_unico=False), pedido('3', 81, 'Café')]
    assert planejar(lotes, pedidos) == [
        {'id': '1', 'lotes': None}, {'id': '2', 'lotes': [parte('R', 5), parte('S', 1)]},
        {'id': '3', 'lotes': [parte('V', 80), parte('S', 1)]},
    ]


def test_prioridade_so_desempata_validade_antes_do_codigo():
    lotes = [dict(lote('Z', 3), prioridade=9), lote('A', 3),
             dict(lote('Y', 3, '2027-01-02'), prioridade=99), dict(lote('B', 3), prioridade=-9)]
    indice = indexar(lotes)
    assert [l['lote'] for l in indice['A']] == ['Z', 'A', 'B', 'Y']
    assert reservar(indice, 'A', 3, lote_unico=True) == [parte('Z', 3)]


def test_indivisivel_sem_rever_escolhas_e_rollback_da_tentativa():
    indice = indice_fixo([lote('A', 2), dict(lote('B', 4), fracionavel=False), lote('C', 1)])
    antes = deepcopy(indice)
    assert reservar(indice, 'A', 4) is None
    assert indice == antes
    assert reservar(indice, 'A', 3, lote_unico=True) is None
    assert reservar(indice, 'A', 4, lote_unico=True) == [parte('B', 4)]
    assert reservar(indice, 'A', 3) == [parte('A', 2), parte('C', 1)]


def indice_fixo(lotes):
    return {'A': lotes}


def op(id_, qtd, sku='A', **opcoes):
    return dict(pedido(id_, qtd, sku), tipo='reservar', **opcoes)


def cancelar(id_):
    return {'id': id_, 'tipo': 'cancelar'}


def test_devolucao_independente_preserva_ordem():
    indice = {'A': [lote('L1', 0), lote('L2', 1)]}
    devolver(indice, 'A', [parte('L2', 3), parte('L1', 2)])
    assert indice['A'] == [lote('L1', 2), lote('L2', 4)]


def test_saldo_fisico_inclui_bloqueados_e_zero():
    indice = {'A': [dict(lote('L1', 5), bloqueado=True)], 'B': [lote('L2', 0, sku='B')]}
    assert saldos(indice) == {'A': 5, 'B': 0}


def test_integracao_cancelamento_libera_id_e_retorna_lotes():
    r = executar([lote('A', 5)], [op('1', 3), cancelar('1'), op('1', 4)])
    assert [e['estado'] for e in r['eventos']] == ['reservado', 'cancelado', 'reservado']
    assert r['eventos'][1]['lotes'] == [parte('A', 3)]
    assert r['saldos'] == {'A': 1} and r['ativas'] == {'1': dict(sku='A', lotes=[parte('A', 4)])}


def test_integracao_falhas_nao_mudam_reserva_ativa():
    r = executar([lote('L', 3)], [op('x', 3), op('x', 2), cancelar('y'), op('y', 1)])
    assert [e['estado'] for e in r['eventos']] == ['reservado', 'duplicado', 'inexistente', 'insuficiente']
    assert all(e['lotes'] is None for e in r['eventos'][1:])
    assert r['saldos'] == {'A': 0}


def test_integracao_eventos_e_ativas_sao_retratos_independentes():
    dados = [lote('L', 3)]
    r = executar(dados, [op('x', 2)])
    r['eventos'][0]['lotes'][0]['quantidade'] = 99
    assert r['ativas']['x']['lotes'] == [parte('L', 2)]
    assert dados == [lote('L', 3)]


def test_integracao_devolucao_recompoe_indivisiveis():
    lotes = [dict(lote('L', 3), fracionavel=False), lote('M', 1)]
    r = executar(lotes, [op('x', 3, lote_unico=True), cancelar('x'), op('y', 4)])
    assert r['ativas'] == {'y': dict(sku='A', lotes=[parte('L', 3), parte('M', 1)])}


def test_integracao_saldos_combinam_prioridade_corte_e_devolucao():
    lotes = [lote('L', 20, '2026-01-01'), dict(lote('S', 2), prioridade=7), lote('P', 2)]
    r = executar(lotes, [op('x', 3, a_partir='2027-01-01'), cancelar('x'), op('z', 1)])
    assert r['eventos'][0]['lotes'] == [parte('S', 2), parte('P', 1)]
    assert r['ativas']['z']['lotes'] == [parte('L', 1)]
    assert r['saldos'] == {'A': 23}


def test_etapa_redimensionar_reutiliza_as_partes_antigas_antes_de_validar():
    indice = {'A':[lote('1',2,'2027-01-01'),lote('2',1,'2027-02-01')]}
    r = redimensionar(indice,'A',[parte('2',3)],4,lote_unico=True,a_partir='2027-02-01')
    assert r == [parte('2',4)]
    assert [x['quantidade'] for x in indice['A']] == [2,0]


def test_etapa_redimensionar_falha_ao_libertar_indivisivel_e_restaura():
    indice = {'A':[dict(lote('1',0),fracionavel=False),lote('2',1,'2027-02-01')]}
    antes = deepcopy(indice)
    assert redimensionar(indice,'A',[parte('1',4)],3) is None
    assert indice == antes


def test_integracao_alteracao_negada_mantem_partes_que_cancelamento_devolve():
    r = executar([lote('1',5),lote('2',4,'2027-03-01')],[
        dict(pedido('x',4),tipo='reservar'),
        dict(tipo='alterar',id='x',quantidade=5,a_partir='2027-03-01',lote_unico=True),
        dict(tipo='cancelar',id='x'),
    ])
    assert [e['estado'] for e in r['eventos']] == ['reservado','insuficiente','cancelado']
    assert r['eventos'][-1]['lotes'] == [parte('1',4)]
    assert r['saldos'] == {'A':9}


def test_integracao_alteracao_confirmacao_e_reuso_nao_devolvem_mercadoria():
    r = executar([lote('1',4),lote('2',6,'2027-02-01')],[
        dict(pedido('x',2),tipo='reservar'),
        dict(tipo='alterar',id='x',quantidade=6,a_partir='2027-02-01',lote_unico=True),
        dict(tipo='confirmar',id='x'),
        dict(tipo='confirmar',id='x'),
        dict(pedido('x',3),tipo='reservar'),
    ])
    assert [e['estado'] for e in r['eventos']] == ['reservado','alterado','confirmado','inexistente','reservado']
    assert r['eventos'][2]['lotes'] == [parte('2',6)]
    assert r['ativas'] == {'x':{'sku':'A','lotes':[parte('1',3)]}}
    assert r['saldos'] == {'A':1}


def test_etapa_recomposicao_reune_unidades_dos_dois_lados_antes_de_reservar():
    indice = {'A':[lote('a',0),lote('b',0,'2027-02-01')]}
    r = recompor(indice,[('A',[parte('a',2)]),('A',[parte('a',3),parte('b',4)])],
                 [dict(sku='A',quantidade=5,lote_unico=True),dict(sku='A',quantidade=3)])
    assert r == [[parte('a',5)],[parte('b',3)]]
    assert [x['quantidade'] for x in indice['A']] == [0,1]


def test_etapa_recomposicao_reverte_primeira_reserva_quando_segunda_falha():
    indice = {'A':[lote('a',0)],'B':[dict(lote('b',1,sku='B'),bloqueado=True)]}
    antes = deepcopy(indice)
    assert recompor(indice,[('A',[parte('a',4)])],
                    [dict(sku='A',quantidade=3),dict(sku='B',quantidade=1)]) is None
    assert indice == antes


def test_etapa_recomposicao_execucao_vazia_so_devolve_as_retencoes():
    indice = {'A':[lote('a',0)]}
    assert recompor(indice,[('A',[parte('a',3)])],[]) == []
    assert indice == {'A':[lote('a',3)]}


def test_integracao_recompor_reserva_conjunta_e_libera_partes_novas_no_cancelamento():
    lotes = [lote('a',5),lote('b',7,'2027-02-01')]
    r = executar(lotes,[dict(pedido('x',2),tipo='reservar'),
        dict(pedido('y',5),tipo='reservar'),
        dict(tipo='recompor',id='x',outro_id='y',quantidade=5,quantidade_outro=3,lote_unico=True),
        dict(tipo='cancelar',id='y')])
    assert r['eventos'][2] == {'id':'x','outro_id':'y','estado':'recomposto','lotes':[parte('a',5)],
                              'outros_lotes':[parte('b',3)]}
    assert r['eventos'][-1]['lotes'] == [parte('b',3)]
    assert r['saldos'] == {'A':7}


def test_integracao_falha_conjunta_preserva_confirmacao_e_cancelamento_originais():
    lotes = [lote('a',4),lote('b',5,sku='B')]
    r = executar(lotes,[dict(pedido('x',3),tipo='reservar'),
        dict(pedido('y',2,sku='B'),tipo='reservar'),
        dict(tipo='recompor',id='x',outro_id='y',quantidade=1,quantidade_outro=6),
        dict(tipo='confirmar',id='x'),dict(tipo='cancelar',id='y')])
    assert r['eventos'][2] == {'id':'x','outro_id':'y','estado':'insuficiente','lotes':None,'outros_lotes':None}
    assert r['eventos'][3]['lotes'] == [parte('a',3)]
    assert r['eventos'][4]['lotes'] == [parte('b',2)]
    assert r['saldos'] == {'A':1,'B':5}


def test_integracao_ids_iguais_tem_precedencia_e_nao_geram_devolucao():
    operacao = dict(tipo='recompor',id='a',outro_id='a',quantidade=1,quantidade_outro=1)
    r = executar([], [operacao,{**operacao,'outro_id':'b'}])
    assert [x['estado'] for x in r['eventos']] == ['duplicado','inexistente']
    assert all(x['lotes'] is None and x['outros_lotes'] is None for x in r['eventos'])
