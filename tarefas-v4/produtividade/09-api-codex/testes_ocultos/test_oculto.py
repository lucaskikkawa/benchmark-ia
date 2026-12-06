import json
from wsgiref.util import setup_testing_defaults
from wsgiref.validate import validator

from catalogo import criar_app


def request(app, caminho='/estoque', query='', metodo='GET'):
    environ = {}
    setup_testing_defaults(environ)
    environ.update(PATH_INFO=caminho, QUERY_STRING=query, REQUEST_METHOD=metodo)
    resposta = []

    def iniciar(status, cabecalhos, exc_info=None):
        resposta.extend([int(status.split()[0]), {k.lower(): v for k, v in cabecalhos}])

    corpo = validator(app)(environ, iniciar)
    try:
        dados = json.loads(b''.join(corpo))
    finally:
        corpo.close()
    status, headers = resposta
    assert headers['content-type'].split(';')[0].strip().lower() == 'application/json'
    return status, dados, headers


def test_colecao_ordenada():
    assert request(criar_app({'B': 3, 'A': 5, 'C': 0}))[:2] == (
        200, [{'sku': 'A', 'saldo': 5}, {'sku': 'B', 'saldo': 3}, {'sku': 'C', 'saldo': 0}]
    )


def test_minimo_inclusivo_e_query_decodificada():
    assert request(criar_app({'A': 4, 'B': 5, 'C': 0}), query='m%69nimo=%34&extra=x')[:2] == (
        200, [{'sku': 'A', 'saldo': 4}, {'sku': 'B', 'saldo': 5}]
    )


def test_minimo_zero_e_resultado_vazio():
    app = criar_app({'A': 0})
    assert request(app, query='minimo=0')[:2] == (200, [{'sku': 'A', 'saldo': 0}])
    assert request(app, query='minimo=1')[:2] == (200, [])


def test_minimo_malformado():
    for query in ('minimo', 'minimo=', 'minimo=-1', 'minimo=+1', 'minimo=2.0', 'minimo=%D9%A1'):
        assert request(criar_app({}), query=query)[:2] == (400, {'erro': 'minimo invalido'})


def test_minimo_repetido():
    assert request(criar_app({}), query='minimo=1&minimo=1')[:2] == (400, {'erro': 'minimo invalido'})


def test_item_zerado_ignora_query():
    assert request(criar_app({'SKU_0': 0}), '/estoque/SKU_0', 'minimo=')[:2] == (
        200, {'sku': 'SKU_0', 'saldo': 0}
    )


def test_item_desconhecido():
    assert request(criar_app({'A': 3}), '/estoque/a')[:2] == (404, {'erro': 'nao encontrado'})


def test_caminho_desconhecido():
    for caminho in ('/loja', '/estoque/', '/estoque/A/B'):
        assert request(criar_app({'A': 1}), caminho, metodo='POST')[:2] == (404, {'erro': 'nao encontrado'})


def test_metodo_precede_validacao_do_item_e_da_query():
    app = criar_app({})
    for caminho in ('/estoque', '/estoque/ausente'):
        status, dados, headers = request(app, caminho, query='minimo=', metodo='POST')
        assert (status, dados, headers['allow']) == (405, {'erro': 'metodo nao permitido'}, 'GET')


def test_filtro_nao_altera_origem():
    dados = {'X': 1, 'Y': 8}
    app = criar_app(dados)
    request(app, query='minimo=7')
    assert dados == {'X': 1, 'Y': 8}
    assert request(app, '/estoque/X')[:2] == (200, {'sku': 'X', 'saldo': 1})
