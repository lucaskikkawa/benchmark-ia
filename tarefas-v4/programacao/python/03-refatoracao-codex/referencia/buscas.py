"""Buscas por intervalos e alocação com uma função de disponibilidade pronta."""

from collections.abc import Callable, Iterable, Iterator, Mapping
from datetime import date, timedelta
from typing import TypedDict


Disponibilidade = Callable[[date], bool]


class Pedido(TypedDict):
    id: str
    inicio: date
    fim: date
    quantidade: int


class Alocacao(TypedDict):
    id: str
    data: date | None


class Plano(TypedDict):
    pedidos: list[Alocacao]
    ocupacao: dict[date, int]


def _intervalo(inicio: date, fim: date) -> Iterator[date]:
    """Itere usando deslocamentos e evite incrementar a data máxima."""
    for deslocamento in range((fim - inicio).days + 1):
        yield inicio + timedelta(days=deslocamento)


def selecionar(
    inicio: date,
    fim: date,
    disponivel: Disponibilidade,
    *,
    limite: int | None = None,
    saltar: int = 0,
) -> list[date]:
    if saltar < 0 or limite is not None and limite < 0:
        raise ValueError('paginação negativa')
    if limite == 0:
        return []

    datas = []
    for dia in _intervalo(inicio, fim):
        if not disponivel(dia):
            continue
        if saltar:
            saltar -= 1
            continue

        datas.append(dia)
        if len(datas) == limite:
            break

    return datas


def _primeira_vaga(
    pedido: Pedido,
    capacidade: int,
    ocupacao: dict[date, int],
    disponivel: Disponibilidade,
    limites: Mapping[date, int],
    maior_capacidade: int,
) -> date | None:
    quantidade = pedido['quantidade']
    if quantidade > maior_capacidade:
        return None

    for dia in _intervalo(pedido['inicio'], pedido['fim']):
        usado = ocupacao.get(dia, 0)
        if usado + quantidade <= limites.get(dia, capacidade) and disponivel(dia):
            return dia

    return None


def encontrar_troca(
    pedido: Pedido,
    flexiveis: list[tuple[Pedido, date]],
    ocupacao: Mapping[date, int],
    disponivel: Disponibilidade,
    capacidade: int,
    *,
    capacidades: Mapping[date, int] | None = None,
) -> tuple[date, str, date] | None:
    limites = {} if capacidades is None else capacidades
    for dia in _intervalo(pedido['inicio'], pedido['fim']):
        total = limites.get(dia, capacidade)
        if dia == date.max or pedido['quantidade'] > total or not disponivel(dia):
            continue
        falta = ocupacao.get(dia, 0) + pedido['quantidade'] - total
        for anterior, dia_atual in reversed(flexiveis):
            if dia_atual != dia or anterior['quantidade'] < falta:
                continue
            for destino in _intervalo(dia + timedelta(days=1), anterior['fim']):
                if (ocupacao.get(destino, 0) + anterior['quantidade'] <= limites.get(destino, capacidade)
                    and disponivel(destino)):
                    return dia, anterior['id'], destino
    return None


def alocar(
    pedidos: Iterable[Pedido],
    capacidade: int,
    disponivel: Disponibilidade,
    *,
    capacidades: Mapping[date, int] | None = None,
    confirmadas: Mapping[str, date] | None = None,
    remanejar: bool = False,
) -> Plano:
    limites = {} if capacidades is None else capacidades
    bloqueadas = {} if confirmadas is None else confirmadas
    if type(capacidade) is not int or capacidade < 0 or any(
        type(vagas) is not int or vagas < 0 for vagas in limites.values()
    ):
        raise ValueError('capacidade inválida')

    filas = list(pedidos)
    por_id = {pedido['id']: pedido for pedido in filas}
    ocupacao: dict[date, int] = {}
    for id_, dia in bloqueadas.items():
        pedido = por_id.get(id_)
        if pedido is None or not pedido['inicio'] <= dia <= pedido['fim'] or not disponivel(dia):
            raise ValueError('confirmação inválida')
        ocupacao[dia] = ocupacao.get(dia, 0) + pedido['quantidade']
        if ocupacao[dia] > limites.get(dia, capacidade):
            raise ValueError('confirmações excedem a capacidade')

    maior_capacidade = max(capacidade, max(limites.values(), default=0))
    resposta: list[Alocacao] = []
    atribuicoes: dict[str, Alocacao] = {}
    for pedido in filas:
        id_ = pedido['id']
        if id_ in bloqueadas:
            dia = bloqueadas[id_]
        else:
            dia = _primeira_vaga(pedido, capacidade, ocupacao, disponivel, limites, maior_capacidade)
            if dia is None and remanejar:
                flexiveis = [
                    (por_id[alocacao['id']], alocacao['data']) for alocacao in resposta
                    if alocacao['id'] not in bloqueadas and alocacao['data'] is not None
                ]
                troca = encontrar_troca(pedido, flexiveis, ocupacao, disponivel, capacidade, capacidades=limites)
                if troca is not None:
                    dia, movido, destino = troca
                    unidades = por_id[movido]['quantidade']
                    ocupacao[dia] -= unidades
                    ocupacao[destino] = ocupacao.get(destino, 0) + unidades
                    atribuicoes[movido]['data'] = destino

            if dia is not None:
                ocupacao[dia] = ocupacao.get(dia, 0) + pedido['quantidade']

        alocacao = {'id': id_, 'data': dia}
        atribuicoes[id_] = alocacao
        resposta.append(alocacao)

    return {
        'pedidos': resposta,
        'ocupacao': ocupacao,
    }
