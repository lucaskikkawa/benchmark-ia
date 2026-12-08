"""Roteamento e serialização em WSGI para o catálogo somente leitura."""

from collections.abc import Mapping
from http import HTTPStatus
import re

from respostas import Resposta as _Resposta

from paginas import assinar_itens, paginar, paginar_reverso, selecionar
from parametros import ParametroInvalido, ler_query, ler_retrato


def _nao_encontrado() -> _Resposta:
    return _Resposta(
        HTTPStatus.NOT_FOUND,
        {'erro': 'nao encontrado'},
    )


def _metodo_invalido() -> _Resposta:
    return _Resposta(
        HTTPStatus.METHOD_NOT_ALLOWED,
        {'erro': 'metodo nao permitido'},
        [('Allow', 'GET')],
    )


def _detalhe(estoque: Mapping[str, int], sku: str) -> _Resposta:
    if sku not in estoque:
        return _nao_encontrado()

    return _Resposta(
        HTTPStatus.OK,
        {'sku': sku, 'saldo': estoque[sku]},
    )


def _colecao(estoque: Mapping[str, int], query: str) -> _Resposta:
    try:
        consulta = ler_query(query)
        itens = selecionar(estoque, consulta)
        if consulta.antes is not None:
            pagina = paginar_reverso(itens, consulta)
            anterior = pagina['anterior']
        else:
            pagina = paginar(itens, consulta)
            anterior = pagina['itens'][0]['sku'] if consulta.depois and pagina['itens'] else None
        fornecido = ler_retrato(query)
    except ParametroInvalido as erro:
        return _Resposta(HTTPStatus.BAD_REQUEST, {'erro': f'{erro.nome} invalido'})

    retrato = assinar_itens(itens)
    if fornecido is not None and fornecido != retrato:
        return _Resposta(HTTPStatus.CONFLICT, {'erro': 'retrato divergente'})

    metadados = [('X-Total-Filtrado', str(pagina['total'])), ('X-Retrato', retrato)]
    if anterior is not None:
        metadados.append(('X-Anterior-Cursor', anterior))
    if pagina['proximo'] is not None:
        metadados.append(('X-Proximo-Cursor', pagina['proximo']))

    return _Resposta(HTTPStatus.OK, pagina['itens'], metadados)


def criar_app(estoque: Mapping[str, int]):
    """Crie uma aplicação que guarda seu próprio retrato do estoque."""
    saldos = dict(estoque)

    def app(environ, start_response):
        caminho = environ['PATH_INFO']
        detalhe = re.fullmatch(r'/estoque/([^/]+)', caminho)
        if caminho != '/estoque' and detalhe is None:
            resposta = _nao_encontrado()
        elif environ['REQUEST_METHOD'] != 'GET':
            resposta = _metodo_invalido()
        elif detalhe is not None:
            resposta = _detalhe(saldos, detalhe[1])
        else:
            resposta = _colecao(saldos, environ.get('QUERY_STRING', ''))

        return resposta.emitir(start_response, environ.get("HTTP_IF_NONE_MATCH"))

    return app
