"""Coordene o ciclo de reserva e cancelamento de um lote de operações."""

from collections.abc import Iterable
from typing import Literal, NotRequired, TypedDict

from .lotes import Indice, Lote, indexar, saldos
from .reserva import Parte, devolver, recompor, redimensionar, reservar


class Pedido(TypedDict):
    id: str
    sku: str
    quantidade: int
    a_partir: NotRequired[str | None]
    lote_unico: NotRequired[bool]


class Reserva(Pedido):
    tipo: Literal['reservar']


class Cancelamento(TypedDict):
    id: str
    tipo: Literal['cancelar']



class Alteracao(TypedDict):
    tipo: Literal['alterar']
    id: str
    quantidade: int
    a_partir: NotRequired[str | None]
    lote_unico: NotRequired[bool]


class Confirmacao(TypedDict):
    tipo: Literal['confirmar']
    id: str


class Recomposicao(TypedDict):
    tipo: Literal['recompor']
    id: str
    outro_id: str
    quantidade: int
    quantidade_outro: int
    a_partir: NotRequired[str | None]
    lote_unico: NotRequired[bool]


class Ativa(TypedDict):
    sku: str
    lotes: list[Parte]


class Resposta(TypedDict):
    id: str
    lotes: list[Parte] | None


class Evento(Resposta):
    estado: str
    outro_id: NotRequired[str]
    outros_lotes: NotRequired[list[Parte] | None]


class Resultado(TypedDict):
    eventos: list[Evento]
    saldos: dict[str, int]
    ativas: dict[str, Ativa]


def _evento(id_: str, estado: str, partes: list[Parte] | None = None) -> Evento:
    return {
        'id': id_,
        'estado': estado,
        'lotes': None if partes is None else [parte.copy() for parte in partes],
    }


def _reservar_operacao(
    indice: Indice,
    ativas: dict[str, Ativa],
    pedido: Reserva,
) -> Evento:
    id_ = pedido['id']
    if id_ in ativas:
        return _evento(id_, 'duplicado')

    sku = pedido['sku']
    partes = reservar(
        indice,
        sku,
        pedido['quantidade'],
        a_partir=pedido.get('a_partir'),
        lote_unico=pedido.get('lote_unico', False),
    )
    if partes is None:
        return _evento(id_, 'insuficiente')

    ativas[id_] = {'sku': sku, 'lotes': partes}
    return _evento(id_, 'reservado', partes)


def _cancelar_operacao(
    indice: Indice,
    ativas: dict[str, Ativa],
    cancelamento: Cancelamento,
) -> Evento:
    id_ = cancelamento['id']
    reserva = ativas.pop(id_, None)
    if reserva is None:
        return _evento(id_, 'inexistente')

    devolver(indice, reserva['sku'], reserva['lotes'])
    return _evento(id_, 'cancelado', reserva['lotes'])



def _alterar_operacao(indice: Indice, ativas: dict[str, Ativa], alteracao: Alteracao) -> Evento:
    id_ = alteracao['id']
    antiga = ativas.get(id_)
    if antiga is None:
        return _evento(id_, 'inexistente')

    sku = antiga['sku']
    partes = redimensionar(
        indice, sku, antiga['lotes'], alteracao['quantidade'],
        a_partir=alteracao.get('a_partir'), lote_unico=alteracao.get('lote_unico', False),
    )
    if partes is None:
        return _evento(id_, 'insuficiente')
    ativas[id_] = {'sku': sku, 'lotes': partes}
    return _evento(id_, 'alterado', partes)


def _confirmar(ativas: dict[str, Ativa], id_: str) -> Evento:
    antiga = ativas.pop(id_, None)
    if antiga is None:
        return _evento(id_, 'inexistente')
    return _evento(id_, 'confirmado', antiga['lotes'])


def _recompor(indice: Indice, ativas: dict[str, Ativa], operacao: Recomposicao) -> Evento:
    id_, outro = operacao['id'], operacao['outro_id']
    campos = {'outro_id': outro, 'outros_lotes': None}
    if id_ == outro:
        return {**_evento(id_, 'duplicado'), **campos}
    a, b = ativas.get(id_), ativas.get(outro)
    if a is None or b is None:
        return {**_evento(id_, 'inexistente'), **campos}
    padroes = {'a_partir': operacao.get('a_partir'), 'lote_unico': operacao.get('lote_unico', False)}
    partes = recompor(indice, [(a['sku'], a['lotes']), (b['sku'], b['lotes'])], [
        {**padroes, 'sku': a['sku'], 'quantidade': operacao['quantidade']},
        {**padroes, 'sku': b['sku'], 'quantidade': operacao['quantidade_outro']},
    ])
    if partes is None:
        return {**_evento(id_, 'insuficiente'), **campos}
    a['lotes'], b['lotes'] = partes
    return {**_evento(id_, 'recomposto', partes[0]), 'outro_id': outro,
            'outros_lotes': [parte.copy() for parte in partes[1]]}


def executar(
    lotes: Iterable[Lote],
    operacoes: Iterable[Reserva | Cancelamento | Alteracao | Confirmacao | Recomposicao],
) -> Resultado:
    """Produza eventos e o retrato de saldo após a última operação."""
    indice = indexar(lotes)
    ativas: dict[str, Ativa] = {}
    eventos = []
    for operacao in operacoes:
        if operacao['tipo'] == 'reservar':
            eventos.append(_reservar_operacao(indice, ativas, operacao))
        elif operacao['tipo'] == 'alterar':
            eventos.append(_alterar_operacao(indice, ativas, operacao))
        elif operacao['tipo'] == 'recompor':
            eventos.append(_recompor(indice, ativas, operacao))
        elif operacao['tipo'] == 'confirmar':
            eventos.append(_confirmar(ativas, operacao['id']))
        else:
            eventos.append(_cancelar_operacao(indice, ativas, operacao))

    return {
        'eventos': eventos,
        'saldos': saldos(indice),
        'ativas': ativas,
    }


def planejar(lotes: Iterable[Lote], pedidos: Iterable[Pedido]) -> list[Resposta]:
    """Adapte a entrada legada ao executor de operações."""
    operacoes = ({**pedido, 'tipo': 'reservar'} for pedido in pedidos)
    resultado = executar(lotes, operacoes)

    return [{'id': evento['id'], 'lotes': evento['lotes']} for evento in resultado['eventos']]
