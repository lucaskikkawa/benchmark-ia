import pytest
from datetime import date

from carteira import agrupar, fechar, fechar_lotes, resumir
from leitura import Lancamento, ler
from livro import Livro, conciliar


def csv(*linhas):
    return 'id,data,categoria,tipo,centavos\n' + '\n'.join(linhas)


def grupo(categoria, credito=0, debito=0, mes='2024-02'):
    return dict(mes=mes, categoria=categoria, credito=credito, debito=debito, saldo=credito-debito)


def test_integracao_agregacao_e_saldo():
    assert resumir(csv('1,2024-02-01,A,credito,50', '2,2024-02-20,A,debito,70',
                       '3,2024-02-25,A,debito,2')) == [grupo('A', 50, 72)]


def test_integracao_ordem_e_caixa():
    assert resumir(csv('1,2024-03-02,A,debito,2', '2,2024-02-01,a,credito,3',
                       '3,2024-02-01,A,credito,4')) == [grupo('A', 4), grupo('a', 3), grupo('A', debito=2, mes='2024-03')]



def test_integracao_primeiro_id_valido_global():
    assert resumir(csv(' 1 ,2024-02-30,A,credito,5', '1,2024-02-28,B,debito,17',
                       ' 1,2024-03-01,C,credito,1')) == [grupo('B', debito=17)]


def test_integracao_estorna_no_mes_do_original_e_preserva_outros():
    assert resumir(csv('a,2024-02-01,A,credito,8', 'b,2024-02-01,A,debito,2',
                       'c,2024-03-02,A,estorno:a,8')) == [grupo('A', debito=2)]


def test_integracao_estorno_invalido_permite_reuso_do_id_e_normaliza_categoria():
    assert resumir(csv('a,2024-02-10,Café,debito,8', 'b,2024-02-09,Cafe\u0301,estorno:a,8',
                       'b,2024-02-10,café,estorno:a,8', 'b,2024-02-10,Café,estorno:a,9',
                       'b,2024-02-10,Cafe\u0301,estorno:a,8')) == []


def test_integracao_ids_estornados_e_de_estorno_continuam_consumidos():
    assert resumir(csv('a,2024-02-01,A,credito,8', 'b,2024-02-01,A,estorno:a,8',
                       'a,2024-02-02,A,credito,8', 'b,2024-02-02,A,credito,8',
                       'c,2024-02-02,A,estorno:b,8', 'c,2024-02-03,A,credito,3')) == [grupo('A', 3)]



def test_integracao_saldos_seed_com_cancelamento_e_repeticoes():
    from random import Random
    rng = Random(404)
    linhas = []
    esperados = {}
    for i in range(720):
        categoria = rng.choice(('A', 'B', 'é'))
        tipo = rng.choice(('credito', 'debito'))
        valor = rng.randrange(1, 10**18)
        linhas.extend((f'{i},2024-02-01,{categoria},{tipo},{valor}',
                       f'{i},2024-02-02,{categoria},{tipo},1'))
        if rng.randrange(3):
            linhas.append(f'x{i},2024-03-02,{categoria},estorno:{i},{valor}')
        else:
            totais = esperados.setdefault(categoria, dict(credito=0, debito=0))
            totais[tipo] += valor
    assert resumir(csv(*linhas)) == [grupo(c, **v) for c, v in sorted(esperados.items())]

def test_integracao_limite_de_estorno_em_dias_corridos_e_virada_de_ano():
    assert resumir(csv('1,2024-12-15,A,credito,8', '2,2024-12-15,B,credito,9',
                       '3,2025-01-14,A,estorno:1,8', '4,2025-01-15,B,estorno:2,9',
                       '4,2025-01-15,C,credito,2')) == [
        grupo('B', 9, mes='2024-12'), grupo('C', 2, mes='2025-01')]


def reg(id_, categoria='A', valor=10, tipo='credito', alvo=None, dia=1):
    return Lancamento(id_, date(2024, 2, dia), categoria, tipo, valor, alvo)


def test_integracao_mes_nao_esconde_estorno_posterior():
    r = fechar(csv('a,2024-02-20,A,credito,40', 'b,2024-03-20,A,estorno:a,40',
                   'c,2024-02-22,B,debito,3'), mes='2024-02')
    assert r['grupos'] == [grupo('B', debito=3)]
    assert r['totais'] == {'credito': 0, 'debito': 3, 'saldo': -3}
    assert [e['estado'] for e in r['eventos']] == ['aceito', 'estornado', 'aceito']


def test_integracao_audita_so_registros_sintaticamente_validos():
    r = fechar(csv('b,2024-02-30,A,credito,2', 'b,2024-02-20,A,estorno:a,4',
                   'b,2024-02-22,A,credito,3', 'b,2024-02-23,A,credito,4'))
    assert r['grupos'] == [grupo('A', 3)]
    assert r['eventos'] == [dict(id='b', estado=e) for e in ('sem_origem', 'aceito', 'duplicado')]


def test_leitor_campos_citados_e_fronteiras_unicode():
    [s] = ler(csv('x,2024-02-01,"Cafe\u0301,   Sul",credito,00012'))
    assert s == reg('x', 'Café, Sul', 12)


def test_leitor_preserva_alvo_literal_e_ids_repetidos():
    assert ler(csv('a,2024-02-01,A,estorno:x:y,1', 'a,2024-02-01,A,debito,2')) == [
        reg('a', valor=1, tipo='estorno', alvo='x:y'), reg('a', valor=2, tipo='debito')]


def test_leitor_rejeita_cabecalho_incorreto():
    assert ler('') == []
    with pytest.raises(ValueError):
        ler('id,categoria\na,b')


def test_leitor_valida_apenas_campos_presentes_e_digitos_ascii():
    assert ler(csv('a,2024-02-01,A,debito,１', 'b,2024-02-30,A,credito,2', 'a,extra', 
                   'x,2024-02-01,A,estorno:,7')) == []


def test_livro_origem_ausente_deixa_id_reutilizavel():
    r = conciliar(iter([reg('b', tipo='estorno', alvo='a'), reg('b')]))
    assert r['ativos'] == [reg('b')]
    assert [e['estado'] for e in r['eventos']] == ['sem_origem', 'aceito']


def test_livro_rejeita_categoria_distinta_e_alvo_ja_removido():
    r = conciliar([reg('a'), reg('e', 'a', tipo='estorno', alvo='a'),
                   reg('e', tipo='estorno', alvo='a'), reg('f', tipo='estorno', alvo='a')])
    assert not r['ativos']
    assert [e['estado'] for e in r['eventos']] == ['aceito', 'incompativel', 'estornado', 'sem_origem']


def test_livro_compara_data_calendario_e_conserva_ordem_dos_ativos():
    r = conciliar([reg('z', dia=20), reg('a'), reg('t', tipo='estorno', alvo='z', dia=19)])
    assert r['ativos'] == [reg('z', dia=20), reg('a')]
    assert r['eventos'][-1] == {'id': 't', 'estado': 'incompativel'}


def test_grupos_ordem_caixa_e_totais_exatos():
    assert agrupar([reg('1', 'a', 2), reg('2', 'A', 10**60),
                   reg('3', 'A', 5, 'debito')]) == [grupo('A', 10**60, 5), grupo('a', 2)]


def test_grupos_rejeitam_ano_ou_mes_invalidos_mesmo_vazio():
    for mes in ['0000-01', '2024-13', '2024-2']:
        with pytest.raises(ValueError):
            agrupar([], mes)


def test_grupos_filtram_com_iteravel_de_uma_passagem():
    d = Lancamento('a', date(2024, 3, 1), 'A', 'credito', 5)
    assert agrupar(iter([reg('b', 'É', 3), d]), mes='2024-03') == [grupo('A', 5, mes='2024-03')]


def test_etapa_livro_reverte_consumo_e_preserva_o_retrato():
    livro = Livro()
    origem = Lancamento('o', date(2024,1,10), 'A', 'credito', 10)
    antes = livro.aplicar_lote([origem])
    estorno = Lancamento('e', date(2024,1,15), 'A', 'estorno', 10, 'o')
    invalido = Lancamento('x', date(2024,1,15), 'A', 'estorno', 10, 'o')
    negado = livro.aplicar_lote([estorno,invalido],atomico=True)
    assert negado == {'ativos':[origem],'eventos':[{'id':'e','estado':'estornado'},{'id':'x','estado':'sem_origem'}], 'aplicado':False}
    assert livro.aplicar_lote([estorno],atomico=True)['aplicado']
    assert antes['ativos'] == [origem]


def test_etapa_livro_duplicata_nao_cancela_um_lote_valido():
    livro = Livro()
    x = Lancamento('x', date(2024,1,1), 'A', 'credito', 1)
    y = Lancamento('y', date(2024,1,2), 'A', 'debito', 4)
    livro.aplicar_lote([x])
    saida = livro.aplicar_lote([x,y],atomico=True)
    assert [evento['estado'] for evento in saida['eventos']] == ['duplicado','aceito']
    assert saida['aplicado'] and saida['ativos'] == [x,y]


def test_integracao_lotes_estorno_cruza_mes_e_falha_nao_prende_id():
    a = csv('a,2024-02-20,A,credito,20')
    b = csv('e,2024-03-01,A,estorno:a,19','d,2024-02-28,A,debito,5')
    c = csv('d,2024-02-28,A,debito,5','e,2024-03-02,A,estorno:a,20')
    r = fechar_lotes([a,b,c],mes='2024-02',atomico=True)
    assert [lote['aplicado'] for lote in r] == [True,False,True]
    assert [lote['totais']['saldo'] for lote in r] == [20,20,-5]
    assert [evento['estado'] for evento in r[-1]['eventos']] == ['aceito','estornado']


def test_integracao_lote_sem_atomicidade_persiste_bons_e_aceita_reenvio():
    r = fechar_lotes([csv('x,2024-02-02,A,estorno:o,7','o,2024-02-01,A,credito,7'),
                     csv('o,2024-02-01,A,credito,7','x,2024-02-02,A,estorno:o,7'),csv()])
    assert [a['aplicado'] for a in r] == [True,True,True]
    assert [a['totais']['saldo'] for a in r] == [7,0,0]
    assert r[-1]['eventos'] == []
    with pytest.raises(ValueError):
        fechar_lotes([],mes='0000-01')


def test_etapa_leitura_distingue_os_dois_estornos_e_preserva_alvo_literal():
    r = ler(csv('X,2024-02-01,A,estorno_parcial:A:b,9','Y,2024-02-01,A,estorno:A:b,2',
                'Z,2024-02-01,A,estorno_parcial:,2'))
    assert [(x.id,x.tipo,x.alvo) for x in r] == [
        ('X','estorno_parcial','A:b'),('Y','estorno','A:b')]


def test_etapa_parcial_preserva_ordem_competencia_e_retrato_anterior():
    livro = Livro()
    dia = date(2024,2,1)
    a = Lancamento('a',dia,'A','debito',18)
    b = Lancamento('b',dia,'B','credito',6)
    anterior = livro.aplicar_lote([a,b])
    envio = Lancamento('p',dia,'A','estorno_parcial',5,'a')
    atual = livro.aplicar_lote([envio,envio])
    assert atual['ativos'] == [Lancamento('a',dia,'A','debito',13),b]
    assert [x['estado'] for x in atual['eventos']] == ['estornado_parcial','duplicado']
    assert anterior['ativos'] == [a,b]


def test_etapa_lote_atomico_reverte_parcial_apos_integral_incompativel():
    livro = Livro()
    dia = date(2024,2,1)
    livro.aplicar_lote([Lancamento('a',dia,'A','credito',12)])
    parcial = Lancamento('p',dia,'A','estorno_parcial',8,'a')
    r = livro.aplicar_lote([parcial,Lancamento('q',dia,'A','estorno',5,'a')],atomico=True)
    assert not r['aplicado'] and r['ativos'][0].centavos == 12
    assert [x['estado'] for x in r['eventos']] == ['estornado_parcial','incompativel']
    assert livro.aplicar_lote([parcial],atomico=True)['ativos'][0].centavos == 4


def test_integracao_acumula_parciais_sem_mudar_mes_ou_categoria_de_origem():
    r = fechar_lotes([csv('a,2024-01-31,Café,debito,9'),
                     csv('p,2024-02-29,Café,estorno_parcial:a,3'),
                     csv('q,2024-03-01,Café,estorno:a,6')],mes='2024-01')
    assert [x['totais']['saldo'] for x in r] == [-9,-6,0]
    assert [x['eventos'][0]['estado'] for x in r] == ['aceito','estornado_parcial','estornado']


def test_integracao_lote_atualiza_o_residuo_apenas_apos_confirmacao():
    r = fechar_lotes([csv('a,2024-02-01,A,credito,15'),
                     csv('p,2024-02-03,A,estorno_parcial:a,9','q,2024-02-03,A,estorno_parcial:a,9'),
                     csv('p,2024-02-03,A,estorno_parcial:a,9','q,2024-02-03,A,estorno_parcial:a,6')],atomico=True)
    assert [x['aplicado'] for x in r] == [True,False,True]
    assert [x['totais']['credito'] for x in r] == [15,15,0]
    assert [x['estado'] for x in r[-1]['eventos']] == ['estornado_parcial','estornado']


def test_integracao_saldo_residual_nao_reinicia_janela_nem_libera_id():
    r = fechar(csv('a,2024-01-31,A,credito,9','p,2024-02-29,A,estorno_parcial:a,3',
                   'q,2024-03-02,A,estorno_parcial:a,2','q,2024-03-01,A,estorno_parcial:a,6',
                   'a,2024-03-03,A,credito,8'))
    assert [x['estado'] for x in r['eventos']] == [
        'aceito','estornado_parcial','incompativel','estornado','duplicado']
    assert r['grupos'] == []
