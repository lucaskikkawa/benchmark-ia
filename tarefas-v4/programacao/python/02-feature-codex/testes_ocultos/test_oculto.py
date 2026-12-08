from fractions import Fraction
from random import Random

import pytest

from carrinho import Carrinho, calcular_devolucoes
from checkout import finalizar, finalizar_com_devolucao, finalizar_pagamentos
from pagamentos import aplicar_creditos, estornar_parcelas, parcelar


def carrinho(*itens):
    c = Carrinho()
    for item in itens:
        c.adicionar(*item)
    return c


def descontos(resultado):
    return {linha['sku']: linha['desconto_centavos'] for linha in resultado['itens']}


def test_integracao_checkout_basico_une_detalhamento_frete_e_parcelas():
    c = carrinho(('B', 51, 2), ('A', 50))
    c.aplicar_cupom(25)
    assert finalizar(c, frete_centavos=10, parcelas=3) == {
        'itens': [
            dict(sku='A', preco_centavos=50, quantidade=1, subtotal_centavos=50,
                 desconto_centavos=13, total_centavos=37),
            dict(sku='B', preco_centavos=51, quantidade=2, subtotal_centavos=102,
                 desconto_centavos=25, total_centavos=77),
        ],
        'subtotal_centavos': 152, 'desconto_centavos': 38, 'frete_centavos': 10,
        'total_centavos': 124, 'parcelas': [42, 41, 41],
    }


def test_integracao_checkout_frete_usa_liquido_e_igualdade_inclusiva():
    c = carrinho(('A', 500))
    c.aplicar_cupom(30)
    assert finalizar(c, frete_centavos=45, frete_gratis_a_partir=351)['total_centavos'] == 395
    assert finalizar(c, frete_centavos=45, frete_gratis_a_partir=350)['total_centavos'] == 350



def test_integracao_checkout_minimo_inclui_so_unidades_elegiveis():
    c = carrinho(('AZ', 40, 5), ('AX', 40, 8), ('az', 1000))
    c.aplicar_cupom(50, 81, prefixo='A', excluidos=['AX'], max_unidades=2)
    assert finalizar(c)['desconto_centavos'] == 0
    c.aplicar_cupom(50, 80, prefixo='A', excluidos=['AX'], max_unidades=2)
    assert descontos(finalizar(c)) == {'AX': 0, 'AZ': 40, 'az': 0}



def test_integracao_checkout_teto_usa_pesos_do_modo_por_unidade():
    c = carrinho(('A', 9, 20), ('B', 19), ('C', 31))
    c.aplicar_cupom(10, por_unidade=True, teto_centavos=2)
    assert descontos(finalizar(c)) == {'A': 0, 'B': 1, 'C': 1}


def test_integracao_checkout_sobras_empatadas_por_sku_literal():
    c = carrinho(('é', 10), ('E\u0301', 10), ('Z', 10), ('É', 10))
    c.aplicar_cupom(100, teto_centavos=3)
    assert descontos(finalizar(c)) == {'E\u0301': 1, 'Z': 1, 'É': 1, 'é': 0}


def test_integracao_checkout_entrada_atual_refaz_minimo_apos_substituir_e_remover():
    c = carrinho(('A', 99))
    c.aplicar_cupom(50, 100)
    assert finalizar(c)['total_centavos'] == 99
    c.adicionar('A', 50, 2)
    assert finalizar(c)['total_centavos'] == 50
    c.remover('A')
    assert finalizar(c)['itens'] == []



def test_integracao_checkout_cupom_invalido_preserva_rateio_e_frete():
    c = carrinho(('A', 99), ('B', 21))
    c.aplicar_cupom(50, prefixo='A', teto_centavos=10)
    anterior = finalizar(c, frete_centavos=5, frete_gratis_a_partir=111)
    for args, kw in [((101,), {}), ((1,), {'prefixo': ''}), ((10,), {'teto_centavos': -1}),
                     ((10,), {'max_unidades': -1}), ((10,), {'por_unidade': 'sim'}), ((True,), {})]:
        with pytest.raises(ValueError):
            c.aplicar_cupom(*args, **kw)
        assert finalizar(c, frete_centavos=5, frete_gratis_a_partir=111) == anterior


def test_integracao_checkout_seed_concilia_pesos_tetos_e_itens_grandes():
    rng = Random(29)
    for por_unidade in (False, True):
        itens = {f'{rng.choice("AÉ")}{i:03}': (rng.randrange(2**55), rng.randrange(12))
                 for i in range(200)}
        c = carrinho(*((sku, *valores) for sku, valores in itens.items()))
        excluidos = sorted(itens)[::5]
        elegiveis = {sku: (p, min(q, 5)) for sku, (p, q) in itens.items()
                     if sku.startswith('A') and sku not in excluidos}
        pesos = {s: (p * 27 // 100 if por_unidade else p) * q
                 for s, (p, q) in elegiveis.items()}
        teto = 2**57 + 3
        c.aplicar_cupom(27, prefixo='A', por_unidade=por_unidade, excluidos=excluidos,
                        teto_centavos=teto, max_unidades=5)
        soma = sum(pesos.values())
        desconto = min(teto, soma if por_unidade else soma * 27 // 100)
        cotas = {s: Fraction(desconto * p, soma) for s, p in pesos.items()}
        unidades = {s: int(cotas.get(s, 0)) for s in itens}
        ordem = sorted(cotas, key=lambda s: (-(cotas[s] % 1), s))
        for sku in ordem[:desconto - sum(unidades.values())]:
            unidades[sku] += 1
        subtotal = sum(p * q for p, q in itens.values())
        r = finalizar(c, parcelas=9, frete_centavos=123, frete_gratis_a_partir=subtotal - desconto + 1)
        assert descontos(r) == unidades
        assert r['subtotal_centavos'] == subtotal and r['desconto_centavos'] == desconto
        assert r['total_centavos'] == sum(x['total_centavos'] for x in r['itens']) + 123
        assert sum(r['parcelas']) == r['total_centavos']
        assert max(r['parcelas']) - min(r['parcelas']) <= 1
        assert r['parcelas'] == sorted(r['parcelas'], reverse=True)



def test_contrato_cupom_puro_inclui_todos_skus_e_nao_muda_entrada():
    from cupons import Cupom

    itens = {'A': (10, 3), 'B': (22, 0), 'x': (20, 2)}
    snapshot = itens.copy()
    assert Cupom(50, prefixo='A').descontos(itens) == {'A': 15, 'B': 0, 'x': 0}
    assert itens == snapshot


def test_contrato_cupom_base_zero_e_teto_zero():
    from cupons import Cupom

    assert Cupom(100).descontos({'A': (0, 99)}) == {'A': 0}
    assert Cupom(100, teto_centavos=0).descontos({'A': (91, 2)}) == {'A': 0}



def test_contrato_carrinho_detalha_preco_e_quantidade_cadastrados():
    c = carrinho(('A', 200, 2))
    c.adicionar('A', 300, 1)
    assert c.detalhar() == [
        dict(sku='A', preco_centavos=300, quantidade=1, subtotal_centavos=300,
             desconto_centavos=0, total_centavos=300),
    ]




def test_integracao_creditos_nao_recalculam_frete_gratis():
    car = Carrinho()
    car.adicionar('a',110)
    car.aplicar_cupom(10)
    saida = finalizar_pagamentos(car,[{'codigo':'x','valor_centavos':100}],
        frete_centavos=10,frete_gratis_a_partir=100,parcelas=4)
    assert saida['frete_centavos'] == 10
    assert saida['parcelas'] == [28,27,27,27]
    p = saida['pagamento']
    assert p['aplicacoes'] == [dict(codigo='x',mercadoria_centavos=99,frete_centavos=1,saldo_centavos=0)]
    assert p['parcelas'] == [3,2,2,2]


def test_integracao_credito_exclusivo_de_frete_sobra_no_limiar():
    car = Carrinho()
    car.adicionar('z',101)
    creditos = [{'codigo':'f','valor_centavos':20,'destino':'frete'}]
    antes = [dict(x) for x in creditos]
    saida = finalizar_pagamentos(car,creditos,frete_centavos=25,frete_gratis_a_partir=101,parcelas=2)
    assert saida['frete_centavos'] == 0
    assert saida['pagamento']['aplicacoes'][0]['saldo_centavos'] == 20
    assert saida['pagamento']['parcelas'] == [51,50]
    assert saida == finalizar_pagamentos(car,creditos,frete_centavos=25,frete_gratis_a_partir=101,parcelas=2)
    assert creditos == antes and car.subtotal() == 101


def test_etapa_pagamento_decompoe_consumo_e_ignora_extras():
    r = aplicar_creditos(20,10,[{'codigo':'F','valor_centavos':5,'destino':'frete','extra':'x'},
                               {'codigo':'f','valor_centavos':23}],parcelas=4)
    assert r['aplicacoes'] == [dict(codigo='F',mercadoria_centavos=0,frete_centavos=5,saldo_centavos=0),
                              dict(codigo='f',mercadoria_centavos=20,frete_centavos=3,saldo_centavos=0)]
    assert (r['saldo_mercadoria_centavos'],r['saldo_frete_centavos'],r['total_a_cobrar_centavos'],r['parcelas']) == (0,2,2,[1,1,0,0])


def test_etapa_pagamento_restrito_nao_transfere_sobra():
    r = aplicar_creditos(10,20,[{'codigo':'a','valor_centavos':50,'destino':'mercadoria'}])
    assert r['aplicacoes'] == [dict(codigo='a',mercadoria_centavos=10,frete_centavos=0,saldo_centavos=40)]
    assert r['parcelas'] == [20]


def test_etapa_pagamento_valida_saldo_e_parcelas_com_lote_vazio():
    for mercado,frete,parcelas in ((-1,0,1),(0,False,1),(0,0,0),(0,0,True)):
        with pytest.raises(ValueError):
            aplicar_creditos(mercado,frete,[],parcelas=parcelas)


def test_etapa_pagamento_valida_credito_depois_da_quitacao():
    for ultimo in (None,{'codigo':'a','valor_centavos':0},{'codigo':'b','valor_centavos':True},
                   {'codigo':'b','valor_centavos':0,'destino':'FRETE'}):
        with pytest.raises(ValueError):
            aplicar_creditos(1,1,[{'codigo':'a','valor_centavos':99},ultimo])


def test_etapa_parcelamento_inteiro_e_zeros():
    valor = 10**50+2
    base,resto = divmod(valor,3)
    assert parcelar(valor,3) == [base+int(i<resto) for i in range(3)]
    assert parcelar(0,4) == [0,0,0,0]


def test_etapa_checkout_recebe_detalhamento_pronto():
    class CarrinhoPronto:
        def detalhar(self):
            return [{'sku':'fixo','preco_centavos':11,'quantidade':3,'subtotal_centavos':33,
                     'desconto_centavos':3,'total_centavos':30}]
    r = finalizar(CarrinhoPronto(),frete_centavos=6,frete_gratis_a_partir=31,parcelas=4)
    assert (r['subtotal_centavos'],r['desconto_centavos'],r['frete_centavos'],r['parcelas']) == (33,3,6,[9,9,9,9])

def test_etapa_devolucao_usa_descontos_originais_em_ordem_das_unidades():
    itens = [dict(sku='z',preco_centavos=8,quantidade=3,desconto_centavos=5),
             dict(sku='A',preco_centavos=10,quantidade=2,desconto_centavos=3)]
    assert calcular_devolucoes(itens,{'A':1,'z':2}) == [
        dict(sku='z',quantidade=2,subtotal_centavos=16,desconto_centavos=4,total_centavos=12),
        dict(sku='A',quantidade=1,subtotal_centavos=10,desconto_centavos=2,total_centavos=8)]
    with pytest.raises(ValueError):
        calcular_devolucoes(itens,{'ausente':0})


def test_etapa_estorno_de_parcelas_preserva_zeros_e_nao_excede_original():
    originais = [3,2,0,1]
    assert estornar_parcelas(originais,4) == [1,2,0,1]
    assert originais == [3,2,0,1]
    with pytest.raises(ValueError):
        estornar_parcelas(originais,7)
    with pytest.raises(ValueError):
        estornar_parcelas([True],0)


def test_integracao_devolve_parte_com_cupom_e_preserva_decisao_original_do_frete():
    car = Carrinho()
    car.adicionar('a',5,3)
    car.adicionar('b',11)
    car.aplicar_cupom(30,teto_centavos=7)
    r = finalizar_com_devolucao(car,{'a':1},frete_centavos=4,frete_gratis_a_partir=19,parcelas=5)
    assert r['compra']['frete_centavos'] == 0
    assert r['estorno']['itens'] == [dict(sku='a',quantidade=1,subtotal_centavos=5,desconto_centavos=2,total_centavos=3)]
    assert r['estorno']['parcelas'] == [0,0,0,0,3]
    assert car.subtotal() == 26


def test_integracao_devolucao_total_reembolsando_frete_e_zeros():
    car = Carrinho()
    car.adicionar('z',2,2)
    car.adicionar('sem unidades',20,0)
    r = finalizar_com_devolucao(car,{'z':2},frete_centavos=3,parcelas=8)
    assert r['estorno']['total_centavos'] == 7 and r['estorno']['frete_centavos'] == 3
    assert r['estorno']['parcelas'] == r['compra']['parcelas']
    vazio = finalizar_com_devolucao(Carrinho(),{},frete_centavos=5)
    assert vazio['estorno']['total_centavos'] == 0
