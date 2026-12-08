from datetime import date

import pytest

import coletas


def maio(dia):
    return date(2024, 5, dia)



def test_integracao_calendario_de_fim_de_semana():
    cal = coletas.CalendarioColetas([6, 5], [maio(4)])
    assert cal.proxima(maio(3)) == maio(5)
    assert cal.entre(maio(3), maio(13)) == [maio(5), maio(11), maio(12)]


def test_integracao_intervalo_invertido_e_data_maxima():
    cal = coletas.CalendarioColetas([date.max.weekday()])
    assert cal.entre(maio(3), maio(2)) == []
    assert cal.entre(date.max, date.max) == [date.max]


def test_integracao_funcoes_legadas_delegam(monkeypatch):
    assert hasattr(coletas, 'CalendarioColetas')
    chamadas = []

    def proxima(self, dia, **_opcoes):
        chamadas.append(('proxima', dia))
        return maio(8)

    def entre(self, inicio, fim, **_opcoes):
        chamadas.append(('entre', inicio, fim))
        return [maio(9)]

    monkeypatch.setattr(coletas.CalendarioColetas, 'proxima', proxima)
    monkeypatch.setattr(coletas.CalendarioColetas, 'entre', entre)
    assert coletas.proxima_coleta(maio(4)) == maio(8)
    assert coletas.datas_de_coleta(maio(3), maio(7)) == [maio(9)]
    assert chamadas == [('proxima', maio(4)), ('entre', maio(3), maio(7))]

def test_integracao_precedencia_fechamento_abertura_feriado_e_dia():
    cal = coletas.CalendarioColetas([4], [maio(3), maio(4)],
                                    aberturas=[maio(3), maio(4), maio(5)], fechamentos=[maio(3), maio(5)])
    assert cal.entre(maio(2), maio(10)) == [maio(4), maio(10)]


def test_integracao_calendario_com_oraculo_e_seed():
    from datetime import timedelta
    from random import Random
    rng = Random(313)
    datas = [maio(1) + timedelta(days=i) for i in range(900)]
    feriados, abertas, fechadas = [set(rng.sample(datas, 180)) for _ in range(3)]
    cal = coletas.CalendarioColetas([0, 5], feriados, aberturas=abertas, fechamentos=fechadas)
    esperadas = [d for d in datas if (d in abertas or (d not in feriados and d.weekday() in (0, 5)))
                 and d not in fechadas]
    assert cal.entre(datas[0], datas[-1]) == esperadas
    for i in range(0, 880, 10):
        assert cal.proxima(datas[i], ate=datas[i + 7]) == next(
            (d for d in esperadas if datas[i] <= d <= datas[i + 7]), None)

def test_integracao_proxima_exclusiva_com_abertura_previa_e_limite_inclusivo():
    cal = coletas.CalendarioColetas([0], aberturas=[maio(4), maio(5)], fechamentos=[maio(5)])
    assert cal.proxima(maio(4), ate=maio(5), inclusiva=False) is None
    assert cal.proxima(maio(4), ate=maio(6), inclusiva=False) == maio(6)
    assert cal.proxima(date.max, inclusiva=False) is None


def test_integracao_salta_apenas_datas_disponiveis_antes_de_truncar():
    cal = coletas.CalendarioColetas([4], aberturas=[maio(4)], fechamentos=[maio(3), maio(17)])
    assert cal.entre(maio(1), maio(25), saltar=1, limite=2) == [maio(10), maio(24)]
    assert cal.entre(maio(1), maio(25), saltar=3) == []
    with pytest.raises(ValueError):
        cal.entre(maio(3), maio(1), saltar=-1, limite=0)


from buscas import alocar, selecionar
from regras import DiasColeta


def ped(id_, inicio, fim, quantidade):
    return dict(id=id_, inicio=maio(inicio), fim=maio(fim), quantidade=quantidade)


def test_regras_rejeitam_semana_vazia_e_invalida():
    for dias in ([],[7],[-1,2]):
        with pytest.raises(ValueError):
            DiasColeta(dias)


def test_regras_copiam_dados_e_aceitam_geradores():
    dias, abertas = [0], [maio(4)]
    r = DiasColeta(iter(dias), aberturas=abertas)
    dias.clear()
    abertas.clear()
    assert r.disponivel(maio(4)) and r.disponivel(maio(6))


def test_regras_fechamento_acima_de_abertura():
    r = DiasColeta([4], [maio(3),maio(10)], aberturas=[maio(3),maio(10)], fechamentos=[maio(3)])
    assert not r.disponivel(maio(3)) and r.disponivel(maio(10))


def test_busca_salta_so_volumes_elegiveis():
    assert selecionar(maio(1),maio(7),lambda d:d.day%2==1,saltar=2,limite=1)==[maio(5)]


def test_busca_limite_zero_nao_chama_predicado():
    assert selecionar(maio(1),maio(7),lambda _:pytest.fail(),limite=0)==[]


def test_busca_limite_negativo_vence_intervalo_invertido():
    with pytest.raises(ValueError):
        selecionar(maio(7),maio(1),lambda _:True,saltar=-1,limite=0)


def test_busca_data_extrema():
    assert selecionar(date.max,date.max,lambda _:True)==[date.max]


def test_alocacao_predicado_fixo_e_capacidade_compartilhada():
    r=alocar([ped('a',1,7,2),ped('b',1,7,5),ped('c',1,7,1)],3,lambda d:d.day in (2,5))
    assert [p['data'] for p in r['pedidos']]==[maio(2),None,maio(2)]
    assert r['ocupacao']=={maio(2):3}


def test_alocacao_intervalo_invertido_nao_consume():
    r=alocar([ped('a',3,2,1)],1,lambda _:True)
    assert r=={'pedidos':[{'id':'a','data':None}],'ocupacao':{}}


def test_integracao_planeja_com_abertura_fechamento_e_limite():
    cal=coletas.CalendarioColetas([4],aberturas=[maio(4)],fechamentos=[maio(3)])
    r=coletas.planejar_coletas(cal,[ped('a',3,4,3),ped('b',3,10,1)],3)
    assert r['ocupacao']=={maio(4):3,maio(10):1}
    assert [p['data'] for p in r['pedidos']]==[maio(4),maio(10)]


def test_integracao_pedido_sem_capacidade_nao_pula_posteriores():
    cal=coletas.CalendarioColetas()
    r=coletas.planejar_coletas(cal,[ped('a',3,10,7),ped('b',3,3,2)],3)
    assert [p['data'] for p in r['pedidos']]==[None,maio(3)]


def test_integracao_capacidade_negativa_com_lote_vazio():
    with pytest.raises(ValueError):
        coletas.planejar_coletas(coletas.CalendarioColetas(),[],-1)


def test_etapa_relatorio_recebe_plano_pronto():
    plano = {"pedidos": [{"id": "z", "data": maio(4)}, {"id": "a", "data": None}, {"id": "b", "data": maio(3)}], "ocupacao": {maio(4): 1, maio(3): 7}}
    assert coletas.resumir_plano(plano, 7) == {"preenchidos": ["z", "b"], "pendentes": ["a"], "dias": [
        {"data": maio(3), "ocupacao": 7, "saldo": 0}, {"data": maio(4), "ocupacao": 1, "saldo": 6}]}


def test_integracao_relatorio_encadeia_calendario():
    dia = maio(3)
    pedidos = [{"id":"A", "inicio":dia, "fim":dia, "quantidade":3},
               {"id":"B", "inicio":dia, "fim":dia, "quantidade":1}]
    resultado = coletas.planejar_relatorio(coletas.CalendarioColetas(aberturas=[dia]), pedidos, 3)
    assert resultado == {"preenchidos":["A"], "pendentes":["B"], "dias":[{"data":dia, "ocupacao":3, "saldo":0}]}


def test_etapa_confirmacao_reserva_capacidade_antes_de_chegada():
    from buscas import alocar
    inicio = maio(3)
    fim = maio(4)
    pedidos = [dict(id='livre',inicio=inicio,fim=fim,quantidade=3),dict(id='confirmado',inicio=inicio,fim=fim,quantidade=2)]
    assert alocar(pedidos,1,lambda _:True,capacidades={inicio:4,fim:5},confirmadas={'confirmado':inicio}) == {
        'pedidos':[{'id':'livre','data':fim},{'id':'confirmado','data':inicio}],
        'ocupacao':{inicio:2,fim:3},
    }


def test_etapa_resumo_calcula_saldo_com_substituicoes_e_valida_ocupacao_previa():
    from buscas import alocar
    dia = maio(3)
    r = coletas.resumir_plano({'pedidos':[{'id':'x','data':dia}],'ocupacao':{dia:3}},2,capacidades={dia:4})
    assert r['dias'] == [{'data':dia,'ocupacao':3,'saldo':1}]
    pedidos = [dict(id=x,inicio=dia,fim=dia,quantidade=2) for x in ('a','b')]
    with pytest.raises(ValueError):
        alocar(pedidos,5,lambda _:True,capacidades={dia:3},confirmadas={'a':dia,'b':dia})


def test_integracao_confirmadas_respeitam_calendario_e_capacidade_especifica():
    a,b,c = maio(3),maio(4),maio(5)
    calendario = coletas.CalendarioColetas(feriados=[a],aberturas=[a,c],fechamentos=[b])
    pedidos = [dict(id='livre',inicio=a,fim=c,quantidade=3),dict(id='fixo',inicio=a,fim=b,quantidade=2)]
    r = coletas.planejar_relatorio(calendario,pedidos,4,capacidades={a:4,b:10,c:5},confirmadas={'fixo':a})
    assert r['preenchidos'] == ['livre','fixo']
    assert r['dias'] == [{'data':a,'ocupacao':2,'saldo':2},{'data':c,'ocupacao':3,'saldo':2}]
    with pytest.raises(ValueError):
        coletas.planejar_relatorio(calendario,pedidos,4,capacidades={b:9},confirmadas={'fixo':b})


def test_integracao_capacidade_zero_ou_invalida_no_extremo_do_calendario():
    from datetime import date
    calendario = coletas.CalendarioColetas(aberturas=[date.max])
    r = coletas.planejar_relatorio(calendario,[dict(id='x',inicio=date.max,fim=date.max,quantidade=1)],99,capacidades={date.max:0})
    assert r == {'preenchidos':[],'pendentes':['x'],'dias':[]}
    with pytest.raises(ValueError):
        coletas.planejar_coletas(calendario,[],99,capacidades={date.max:True})


def test_etapa_troca_prefere_ultimo_anterior_com_destino_viavel():
    from buscas import encontrar_troca
    a,b,c = maio(4),maio(5),maio(6)
    p = dict(id='novo',inicio=a,fim=a,quantidade=3)
    flex = [(dict(id='antigo',inicio=a,fim=c,quantidade=2),a),
            (dict(id='recente',inicio=a,fim=b,quantidade=2),a)]
    ocupado = {a:4,b:3}
    assert encontrar_troca(p,flex,ocupado,lambda _:True,5,capacidades={b:4}) == (a,'antigo',c)
    assert ocupado == {a:4,b:3}
    assert encontrar_troca(p,flex,ocupado,lambda _:True,5) == (a,'recente',b)


def test_etapa_troca_prefere_dia_mais_cedo_e_nao_divide_ocupante():
    from buscas import encontrar_troca
    a,b,c,d = (maio(i) for i in (4,5,6,7))
    p = dict(id='novo',inicio=a,fim=b,quantidade=3)
    flex = [(dict(id='primeiro',inicio=a,fim=d,quantidade=4),a),
            (dict(id='ultimo',inicio=b,fim=d,quantidade=3),b)]
    ocupado = {a:4,b:4}
    assert encontrar_troca(p,flex,ocupado,lambda x:x != c,4) == (a,'primeiro',d)
    assert encontrar_troca(p,flex,ocupado,lambda x:x != c,4,capacidades={d:3}) == (b,'ultimo',d)


def test_etapa_troca_em_data_maxima_nao_avanca_o_calendario():
    from buscas import encontrar_troca
    from datetime import date
    dia=date.max
    p=dict(id='pedido',inicio=dia,fim=dia,quantidade=1)
    assert encontrar_troca(p,[(dict(p,id='antigo'),dia)],{dia:1},lambda _:True,1) is None


def test_integracao_remaneja_livre_e_conserva_confirmacao_e_ocupacao():
    a,b,c = maio(4),maio(5),maio(6)
    calendario = coletas.CalendarioColetas(aberturas=[a,c],fechamentos=[b])
    pedidos = [dict(id='flexivel',inicio=a,fim=c,quantidade=2),
               dict(id='novo',inicio=a,fim=a,quantidade=3),
               dict(id='fixo',inicio=a,fim=c,quantidade=2)]
    ajustes = dict(confirmadas={'fixo':a},capacidades={a:5,c:3})
    antes = coletas.planejar_relatorio(calendario,pedidos,4,**ajustes)
    depois = coletas.planejar_relatorio(calendario,pedidos,4,remanejar=True,**ajustes)
    assert antes['pendentes'] == ['novo'] and depois['pendentes'] == []
    assert depois['preenchidos'] == ['flexivel','novo','fixo']
    assert depois['dias'] == [{'data':a,'ocupacao':5,'saldo':0},{'data':c,'ocupacao':2,'saldo':1}]


def test_integracao_vaga_direta_precede_remanejamento_para_data_mais_cedo():
    a,b,c = maio(4),maio(5),maio(6)
    calendario = coletas.CalendarioColetas(aberturas=[a,b,c])
    pedidos = [dict(id='flexivel',inicio=a,fim=c,quantidade=3),dict(id='novo',inicio=a,fim=b,quantidade=3)]
    r = coletas.planejar_coletas(calendario,pedidos,3,remanejar=True)
    assert r['pedidos'] == [{'id':'flexivel','data':a},{'id':'novo','data':b}]


def test_integracao_remanejamentos_sucessivos_usam_as_datas_atualizadas():
    a,b,c = maio(4),maio(5),maio(6)
    calendario = coletas.CalendarioColetas(aberturas=[a,b,c])
    pedidos = [dict(id='flexivel',inicio=a,fim=c,quantidade=3),
               dict(id='apertado',inicio=a,fim=a,quantidade=3),
               dict(id='unico',inicio=b,fim=b,quantidade=3)]
    r = coletas.planejar_coletas(calendario,pedidos,3,remanejar=True)
    assert r['pedidos'] == [{'id':'flexivel','data':c},{'id':'apertado','data':a},{'id':'unico','data':b}]
    assert r['ocupacao'] == {a:3,b:3,c:3}
