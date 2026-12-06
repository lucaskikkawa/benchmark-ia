import json
import re
from decimal import Decimal
from http import HTTPStatus
from urllib.parse import parse_qs


def criar_app(estoque):
    def app(environ, start_response):
        caminho = environ['PATH_INFO']
        item = re.fullmatch(r'/estoque/([^/]+)', caminho)
        extras = []
        if caminho != '/estoque' and item is None:
            status, corpo = HTTPStatus.NOT_FOUND, {'erro': 'nao encontrado'}
        elif environ['REQUEST_METHOD'] != 'GET':
            status, corpo = HTTPStatus.METHOD_NOT_ALLOWED, {'erro': 'metodo nao permitido'}
            extras.append(('Allow', 'GET'))
        elif item:
            sku = item[1]
            if sku in estoque:
                status, corpo = HTTPStatus.OK, {'sku': sku, 'saldo': estoque[sku]}
            else:
                status, corpo = HTTPStatus.NOT_FOUND, {'erro': 'nao encontrado'}
        else:
            valores = parse_qs(environ.get('QUERY_STRING', ''), keep_blank_values=True).get('minimo', ['0'])
            if len(valores) != 1 or not re.fullmatch(r'[0-9]+', valores[0]):
                status, corpo = HTTPStatus.BAD_REQUEST, {'erro': 'minimo invalido'}
            else:
                minimo = Decimal(valores[0])
                status = HTTPStatus.OK
                corpo = [{'sku': sku, 'saldo': saldo} for sku, saldo in sorted(estoque.items()) if saldo >= minimo]

        start_response(f'{status.value} {status.phrase}', [('Content-Type', 'application/json'), *extras])
        return [json.dumps(corpo).encode('utf-8')]

    return app
