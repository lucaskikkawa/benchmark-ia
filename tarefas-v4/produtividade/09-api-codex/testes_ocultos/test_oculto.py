import json
from hashlib import sha256

import pytest
from wsgiref.util import setup_testing_defaults
from wsgiref.validate import validator

from catalogo import criar_app
from paginas import assinar_itens, paginar, paginar_reverso, selecionar
from parametros import Consulta, ParametroInvalido, ler_limite, ler_query, ler_retrato


def request(app, caminho='/estoque', query='', metodo='GET', etag=None):
    environ = {}
    setup_testing_defaults(environ)
    environ.update(PATH_INFO=caminho, QUERY_STRING=query, REQUEST_METHOD=metodo)
    if etag is not None:
        environ["HTTP_IF_NONE_MATCH"] = etag
    resposta = []

    def iniciar(status, cabecalhos, exc_info=None):
        resposta.extend([int(status.split()[0]), {k.lower(): v for k, v in cabecalhos}])

    corpo = validator(app)(environ, iniciar)
    try:
        bruto = b''.join(corpo)
        dados = json.loads(bruto) if bruto else None
    finally:
        corpo.close()
    status, headers = resposta
    if status != 304:
        assert headers['content-type'].split(';')[0].strip().lower() == 'application/json'
    return status, dados, headers


def test_integracao_colecao_ordenada():
    assert request(criar_app({'B': 3, 'A': 5, 'C': 0}))[:2] == (
        200, [{'sku': 'A', 'saldo': 5}, {'sku': 'B', 'saldo': 3}, {'sku': 'C', 'saldo': 0}]
    )


def test_integracao_minimo_inclusivo_e_query_decodificada():
    assert request(criar_app({'A': 4, 'B': 5, 'C': 0}), query='m%69nimo=%34&extra=x')[:2] == (
        200, [{'sku': 'A', 'saldo': 4}, {'sku': 'B', 'saldo': 5}]
    )


def test_integracao_item_zerado_ignora_query():
    assert request(criar_app({'SKU_0': 0}), '/estoque/SKU_0', 'minimo=')[:2] == (
        200, {'sku': 'SKU_0', 'saldo': 0}
    )


def test_integracao_metodo_precede_validacao_do_item_e_da_query():
    app = criar_app({})
    for caminho in ('/estoque', '/estoque/ausente'):
        status, dados, headers = request(app, caminho, query='minimo=', metodo='POST')
        assert (status, dados, headers['allow']) == (405, {'erro': 'metodo nao permitido'}, 'GET')


def skus(app, query):
    status, dados, _ = request(app, query=query)
    assert status == 200
    return [item['sku'] for item in dados]


def test_integracao_cursor_apos_desempate_e_antes_de_limite():
    app = criar_app({'Z': 3, 'C': 5, 'A': 5, 'B': 8, 'D': 1})
    assert skus(app, 'maximo=5&minimo=1&ordem=saldo&depois=%41&limite=2') == ['C', 'Z']
    assert skus(app, 'ordem=saldo&depois=D') == []


def test_integracao_ordem_de_erros_e_limite_zero():
    app = criar_app({'A': 2})
    for query, nome in [('minimo=&maximo=&ordem=&depois=&limite=', 'minimo'),
                        ('minimo=2&maximo=1&ordem=x', 'maximo'),
                        ('ordem=&depois=&limite=0', 'ordem'),
                        ('depois=B&limite=0', 'depois'),
                        ('depois=A&limite=1&limite=2', 'limite')]:
        assert request(app, query=query)[:2] == (400, {'erro': f'{nome} invalido'})
    assert skus(app, 'limite=0') == []


def test_integracao_paginas_seed_reconstroem_filtragem_e_ordem():
    from random import Random
    rng = Random(909)
    estoque = {f'k_{i:03}': rng.randrange(15) for i in range(400)}
    app = criar_app(estoque)
    consulta = 'minimo=3&maximo=8&ordem=saldo&limite=17'
    saida = []
    esperado = sorted((sku for sku in estoque if 3 <= estoque[sku] <= 8), key=lambda k: (-estoque[k], k))
    for _ in range(len(esperado) // 17 + 2):
        pagina = skus(app, consulta + (f'&depois={saida[-1]}' if saida else ''))
        assert len(pagina) <= 17
        saida.extend(pagina)
        if not pagina:
            break
    assert saida == esperado


def test_integracao_metadados_da_pagina_referem_se_ao_filtro_e_posicao():
    app = criar_app({'AA': 1, 'AB': 3, 'AC': 2, 'B': 3})
    consultas = [('prefixo=A&ordem=saldo&limite=1', 'AB'),
                 ('prefixo=A&ordem=saldo&depois=AB&limite=1', 'AC'),
                 ('prefixo=A&ordem=saldo&depois=AC&limite=1', None),
                 ('prefixo=A&limite=0', None)]
    for query, cursor in consultas:
        status, _, headers = request(app, query=query)
        assert status == 200
        assert headers['x-total-filtrado'] == '3'
        assert headers.get('x-proximo-cursor') == cursor




def test_integracao_copia_estoque_e_aceita_ordem_ascendente():
    estoque = {'Z':2,'A':2,'M':1}
    app = criar_app(estoque)
    estoque.clear()
    assert skus(app,'ordem=menor_saldo&limite=2') == ['M','A']


def test_parametros_url_e_limite_adiado():
    assert ler_query('m%69nimo=003&prefixo=%41&limite=&limite=2') == Consulta(minimo=3,prefixo='A',limites=('', '2'))


def test_parametros_rejeitam_intervalo_antes_de_ordem():
    with pytest.raises(ParametroInvalido) as erro:
        ler_query('minimo=2&maximo=1&ordem=x')
    assert erro.value.nome == 'maximo'


def test_parametros_ignoram_chaves_alheias():
    assert ler_query('duplicado=1&duplicado=2') == Consulta()


def test_parametros_exigem_ascii_e_ocorrencia_unica():
    for query, campo in [('minimo=%EF%BC%91','minimo'), ('ordem=sku&ordem=saldo','ordem'), ('prefixo=','prefixo')]:
        with pytest.raises(ParametroInvalido) as erro:
            ler_query(query)
        assert erro.value.nome == campo


def test_limite_distingue_nulo_zero_e_repetido():
    assert ler_limite(()) is None and ler_limite(('00',)) == 0
    with pytest.raises(ParametroInvalido):
        ler_limite(('1','2'))


def test_selecao_limites_inclusivos_e_pesos_de_ordem():
    assert selecionar({'b':2,'z':4,'a':2,'A':2}, Consulta(minimo=2,maximo=2,ordem='saldo')) == [
        ('A',2),('a',2),('b',2)]


def test_selecao_prefixo_literal_e_crescente():
    assert selecionar({'Al':2,'Aa':1,'a':0}, Consulta(ordem='menor_saldo',prefixo='A')) == [('Aa',1),('Al',2)]


def test_pagina_respeita_ordem_recebida():
    assert paginar([('z',4),('a',9),('k',4)], Consulta(depois='z',limites=('1',))) == {
        'itens':[{'sku':'a','saldo':9}], 'total':3,'proximo':'a'}


def test_pagina_cursor_inexistente_prevalece():
    with pytest.raises(ParametroInvalido) as erro:
        paginar([('A',1)], Consulta(depois='a',limites=('',)))
    assert erro.value.nome == 'depois'


def test_pagina_vazia_ainda_tem_total():
    assert paginar([('A',1)], Consulta(limites=('0',))) == dict(itens=[],total=1,proximo=None)


def test_integracao_etag_condicional_preserva_paginas():
    app = criar_app({'B':3,'A':2})
    _, dados, cabecalhos = request(app, query='limite=1')
    assert dados == [{'sku':'A','saldo':2}]
    esperados = {k: cabecalhos[k] for k in ('etag','x-total-filtrado','x-proximo-cursor')}
    codigo, corpo, headers = request(app, query='limite=1', etag=cabecalhos['etag'])
    assert (codigo, corpo) == (304, None)
    assert {k: headers.get(k) for k in esperados} == esperados
    assert request(app, query='limite=0', etag=cabecalhos['etag'])[0] == 200


def test_integracao_etag_nao_mascara_erro():
    app = criar_app({'A':1})
    tag = request(app)[2]['etag']
    assert request(app, query='depois=x', etag=tag)[0] == 400
    assert request(app, '/estoque/x', etag=tag)[0] == 404

def test_etapa_retrato_depende_dos_pares_e_da_ordem_com_saldos_exatos():
    itens = [('B',2**53+1),('a',0)]
    esperado = sha256(b'[["B","9007199254740993"],["a","0"]]').hexdigest()
    assert assinar_itens(itens) == esperado
    assert assinar_itens(itens[::-1]) != esperado
    assert assinar_itens([]) == sha256(b'[]').hexdigest()


def test_etapa_retrato_valida_ocorrencias_brutas_apos_decodificar():
    assert ler_retrato('x=1') is None
    assert ler_retrato('retrato=%61' + 'f'*63) == 'a'+'f'*63
    for query in ('retrato=','retrato='+'F'*64,'retrato='+'f'*64+'&retrato='+'f'*64):
        with pytest.raises(ParametroInvalido) as erro:
            ler_retrato(query)
        assert erro.value.nome == 'retrato'


def test_integracao_retrato_vincula_todas_as_paginas_inclusive_304():
    app = criar_app({'A':9,'B':8,'C':7})
    status,dados,h = request(app,query='limite=1')
    assert status == 200 and dados == [{'sku':'A','saldo':9}]
    query = 'limite=1&depois=A&retrato=' + h['x-retrato']
    status,dados,h2 = request(app,query=query)
    assert status == 200 and dados == [{'sku':'B','saldo':8}]
    status,dados,h3 = request(app,query=query,etag=h2['etag'])
    assert status == 304 and dados is None
    assert h2['x-retrato'] == h3['x-retrato'] == h['x-retrato']


def test_integracao_retrato_divergente_precede_etag_e_preserva_prioridade_de_erros():
    app = criar_app({'A':9,'B':8})
    _,_,original = request(app,query='limite=1')
    _,_,outro = request(app,query='limite=1&ordem=menor_saldo')
    status,dados,h = request(app,query='limite=1&retrato='+outro['x-retrato'],etag=original['etag'])
    assert status == 409 and dados == {'erro':'retrato divergente'} and 'etag' not in h
    status,dados,_ = request(app,query='limite=x&depois=C&retrato=x')
    assert status == 400 and dados == {'erro':'depois invalido'}
    status,dados,_ = request(app,query='limite=x&retrato=x')
    assert status == 400 and dados == {'erro':'limite invalido'}


def test_etapa_reverso_usa_segmento_imediato_sem_reordenar_itens_prontos():
    pares = [('Z',2),('y',9),('x',1),('A',30),('B',12)]
    r = paginar_reverso(pares,Consulta(antes='B',limites=('2',)))
    assert r == {'itens':[{'sku':'x','saldo':1},{'sku':'A','saldo':30}],
                 'total':5,'anterior':'x','proximo':'A'}
    assert pares[0] == ('Z',2)


def test_etapa_reverso_vazio_ou_sem_limite_preserva_total():
    pares = [('a',8),('B',1),('C',6)]
    assert paginar_reverso(pares,Consulta(antes='a')) == {
        'itens':[],'total':3,'anterior':None,'proximo':None}
    assert paginar_reverso(pares,Consulta(antes='C',limites=('0',))) == {
        'itens':[],'total':3,'anterior':None,'proximo':None}
    r = paginar_reverso(pares,Consulta(antes='C'))
    assert [x['sku'] for x in r['itens']] == ['a','B'] and r['anterior'] is None and r['proximo'] == 'B'


def test_etapa_cursores_reversos_invalidos_precedem_limite():
    for consulta in (Consulta(antes='ausente',limites=('X',)),
                     Consulta(antes='b',depois='a',limites=('X',)),Consulta(limites=('X',))):
        with pytest.raises(ParametroInvalido) as erro:
            paginar_reverso([('a',5),('b',0)],consulta)
        assert erro.value.nome == 'antes'
    with pytest.raises(ParametroInvalido) as erro:
        ler_query('antes=b&depois=a&limite=X')
    assert erro.value.nome == 'antes'


def test_integracao_volta_de_pagina_sem_inverter_ordem_nem_mudar_retrato():
    app = criar_app({'A':5,'C':7,'D':5,'B':6,'F':1})
    status,dados,h = request(app,query='ordem=saldo&minimo=5&depois=B&limite=2')
    assert status == 200 and [x['sku'] for x in dados] == ['A','D']
    query = 'ordem=saldo&minimo=5&limite=2&antes='+h['x-anterior-cursor']+'&retrato='+h['x-retrato']
    status,dados,volta = request(app,query=query)
    assert status == 200 and [x['sku'] for x in dados] == ['C','B']
    assert volta['x-proximo-cursor'] == 'B' and volta['x-retrato'] == h['x-retrato']
    assert 'x-anterior-cursor' not in volta


def test_integracao_revalida_pagina_reversa_com_os_dois_cursores_e_retrato():
    app = criar_app({x:1 for x in 'abcde'})
    query = 'antes=e&limite=2'
    _,dados,h = request(app,query=query)
    assert [x['sku'] for x in dados] == ['c','d']
    status,dados,h2 = request(app,query=query+'&retrato='+h['x-retrato'],etag=h['etag'])
    assert (status,dados) == (304,None)
    assert (h2['x-anterior-cursor'],h2['x-proximo-cursor'],h2['x-retrato']) == ('c','d',h['x-retrato'])


def test_integracao_cursor_filtrado_desempata_antes_do_retrato_invalido():
    app = criar_app({'AA':6,'AB':1,'AC':7})
    status,dados,_ = request(app,query='prefixo=A&minimo=6&antes=AB&limite=u&retrato=ruim')
    assert status == 400 and dados == {'erro':'antes invalido'}
    status,dados,h = request(app,query='prefixo=A&minimo=6&antes=AC&limite=0')
    assert status == 200 and dados == [] and h['x-total-filtrado'] == '2'
    assert 'x-proximo-cursor' not in h and 'x-anterior-cursor' not in h
