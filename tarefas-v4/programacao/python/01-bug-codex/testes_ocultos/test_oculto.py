import pytest
from pedidos import fechar_pedido, ratear_desconto
from linhas import preparar, preparar_grupos
from rateio import distribuir, distribuir_grupos



def test_integracao_empate_premia_primeira_linha():
    assert ratear_desconto([10, 10, 10], 2) == [1, 1, 0]


def test_integracao_desconto_limitado_ao_total():
    assert ratear_desconto([5, 0, 2], 100) == [5, 0, 2]


def test_integracao_desconto_zero():
    assert ratear_desconto([1, 3, 2], 0) == [0, 0, 0]


def test_integracao_exatidao_acima_da_precisao_de_float():
    n = 2**60
    assert ratear_desconto([n, n + 1], n + 1) == [n // 2, n // 2 + 1]



def test_integracao_saturacao_pode_ocorrer_em_rodadas_sucessivas():
    assert ratear_desconto([80, 10, 8, 2], 13, limites=[1, 3, 8, 2]) == [1, 3, 7, 2]



def test_integracao_valida_argumentos_opcionais_antes_de_retornos_triviais():
    import pytest
    for valores, opcoes in (([], {'limites': [0]}), ([0], {'limites': [-1]}),
                            ([2], {'prioridades': []})):
        with pytest.raises(ValueError):
            ratear_desconto(valores, 0, **opcoes)


def test_integracao_rateio_com_oraculo_racional_e_seed():
    from fractions import Fraction
    from random import Random

    rng = Random(311)
    for _ in range(240):
        valores = [rng.randrange(1, 12) * 2**55 + rng.randrange(3) for _ in range(22)]
        limites = [rng.randrange(6) * 2**54 + rng.randrange(3) for _ in valores]
        prioridades = [rng.randrange(-2, 3) for _ in valores]
        capacidades = list(map(min, valores, limites))
        desconto = rng.randrange(sum(capacidades) + 20)
        efetivo = min(desconto, sum(capacidades))
        restante = efetivo
        peso = sum(valores)
        fator = Fraction(0)
        for i in sorted(range(len(valores)), key=lambda i: Fraction(capacidades[i], valores[i])):
            fator = Fraction(restante, peso)
            if fator <= Fraction(capacidades[i], valores[i]):
                break
            restante -= capacidades[i]
            peso -= valores[i]
        cotas = [min(c, fator * v) for c, v in zip(capacidades, valores)]
        esperado = [int(c) for c in cotas]
        ordem = sorted(range(len(valores)), key=lambda i: (-(cotas[i] - esperado[i]), -prioridades[i], i))
        for i in ordem[:efetivo - sum(esperado)]:
            esperado[i] += 1
        anterior = (valores[:], limites[:], prioridades[:])
        assert ratear_desconto(valores, desconto, limites=limites, prioridades=prioridades) == esperado
        assert (valores, limites, prioridades) == anterior

def test_integracao_fixos_consumem_capacidade_antes_da_cota_e_desempate():
    assert ratear_desconto([100, 2, 2], 9, limites=[4, 2, 2], fixos=[3, 0, 1]) == [4, 2, 2]
    assert ratear_desconto([100, 2, 2], 5, limites=[4, 2, 2], fixos=[3, 0, 0],
                           prioridades=[0, 0, 1]) == [4, 0, 1]
    assert ratear_desconto([10, 10], 6, limites=[3, 9], fixos=[3, 1]) == [3, 3]


def pronto(valores, efetivo, capacidades=None, prioridades=None, fixos=None):
    n=len(valores)
    return dict(valores=valores, efetivo=efetivo,
                capacidades=valores[:] if capacidades is None else capacidades,
                prioridades=[0]*n if prioridades is None else prioridades,
                fixos=[0]*n if fixos is None else fixos)


def test_integracao_total_e_frete_excluido_do_rateio():
    r = fechar_pedido([{'id':'A','valor':12,'limite':5},{'id':'b','valor':8}],100,frete_centavos=100)
    assert r == dict(linhas=[dict(id='A',valor=12,desconto=5,liquido=7),
                             dict(id='b',valor=8,desconto=8,liquido=0)],
                     subtotal=20,desconto_efetivo=13,frete_centavos=100,total=107)


def test_integracao_id_literal_e_duplicata():
    dados=[{'id':'É','valor':3},{'id':'É','valor':3}]
    assert len(fechar_pedido(dados,4)['linhas'])==2
    with pytest.raises(ValueError):
        fechar_pedido(dados+[dados[0]],4)


def test_preparar_dimensoes_incluem_vazio():
    with pytest.raises(ValueError):
        preparar([],0,prioridades=[0])


def test_preparar_capacidade_e_efetivo():
    assert preparar([8,3],22,limites=[99,1]) == pronto([8,3],9,[8,1])


def test_preparar_rejeita_fixos_acima_do_efetivo():
    with pytest.raises(ValueError):
        preparar([10,20],2,fixos=[2,1])


def test_preparar_nao_compartilha_listas():
    v,p,f=[9,1],[3,-1],[4,0]
    r=preparar(v,6,prioridades=p,fixos=f)
    r['valores'][0]=0
    r['prioridades'][0]=0
    r['fixos'][0]=0
    assert (v,p,f)==([9,1],[3,-1],[4,0])


def test_distribuir_saturacao_em_rodadas():
    assert distribuir(pronto([80,10,8,2],13,[1,3,8,2]))==[1,3,7,2]


def test_distribuir_empate_usa_prioridade_depois_do_resto():
    assert distribuir(pronto([2,2,1],1,prioridades=[0,1,99]))==[0,1,0]


def test_distribuir_fixos_consumidos_antes_do_debito():
    assert distribuir(pronto([100,2,2],5,[4,2,2],[0,0,1],[3,0,0]))==[4,0,1]


def test_distribuir_pedido_zerado():
    assert distribuir(pronto([0,0],0))==[0,0]


def test_preparar_valida_numeros_antes_de_casos_triviais():
    for v,d,opcoes in (([-1],0,{}), ([],True,{}), ([1],0,{'prioridades':[True]})):
        with pytest.raises(ValueError):
            preparar(v,d,**opcoes)


def test_preparar_vetores_padrao_independentes():
    valores=[10,0,88]
    dados=preparar(valores,0)
    dados['capacidades'][0]=0
    assert dados['valores']==valores==[10,0,88]
    assert dados['prioridades']==dados['fixos']==[0,0,0]

def test_etapa_grupos_agrupa_intercalados_e_limita_efetivo():
    dados = {'valores':[9,7,11], 'capacidades':[7,7,10], 'prioridades':[-3,2,5], 'fixos':[1,0,2], 'efetivo':18}
    assert preparar_grupos(dados,['z','a','z'],{'z':5}) == {
        'indices':[[0,2],[1]],'dados':{'valores':[20,7],'capacidades':[5,7],
        'prioridades':[5,2],'fixos':[3,0],'efetivo':12}}


def test_etapa_rateia_dados_prontos_nos_dois_niveis():
    dados = {'valores':[2,2,2], 'capacidades':[2,2,2], 'prioridades':[0,0,2], 'fixos':[0,0,0], 'efetivo':2}
    grupos = {'indices':[[0,2],[1]], 'dados':{'valores':[4,2],'capacidades':[4,2],
              'prioridades':[2,0],'fixos':[0,0],'efetivo':2}}
    assert distribuir_grupos(dados,grupos) == [0,1,1]
    assert dados['fixos'] == [0,0,0]


def test_integracao_teto_transfere_cota_ao_grupo_e_preserva_frete():
    from pedidos import fechar_pedido
    enormidade = 2**53+1
    itens = [dict(id='a',grupo='x',valor=enormidade,fixo=3),
             dict(id='b',grupo='y',valor=10,limite=7),
             dict(id='c',grupo='x',valor=6,prioridade=10)]
    r = fechar_pedido(itens,12,frete_centavos=8,tetos_grupo={'x':4})
    assert [x['desconto'] for x in r['linhas']] == [4,7,0]
    assert (r['desconto_efetivo'],r['total']) == (11,enormidade+13)


def test_integracao_teto_de_grupo_valida_mesmo_quando_o_pedido_so_tem_fixos():
    from pedidos import fechar_pedido
    with pytest.raises(ValueError):
        fechar_pedido([dict(id='a',grupo='X',valor=10,fixo=4)],4,tetos_grupo={'X':3})
    with pytest.raises(ValueError):
        fechar_pedido([],0,tetos_grupo={'ausente':0})
