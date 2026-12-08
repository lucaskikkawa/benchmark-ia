"""Fachada do calendário e da agenda de coletas."""

from collections.abc import Iterable, Mapping
from datetime import date, timedelta

from buscas import Pedido, Plano, alocar, selecionar
from regras import DIAS_UTEIS, DiasColeta


class CalendarioColetas:
    def __init__(
        self,
        dias_semana: Iterable[int] = DIAS_UTEIS,
        feriados: Iterable[date] = (),
        *,
        aberturas: Iterable[date] = (),
        fechamentos: Iterable[date] = (),
    ) -> None:
        self._regras = DiasColeta(
            dias_semana,
            feriados,
            aberturas=aberturas,
            fechamentos=fechamentos,
        )

    def disponivel(self, dia: date) -> bool:
        return self._regras.disponivel(dia)

    def proxima(
        self,
        dia: date,
        *,
        ate: date | None = None,
        inclusiva: bool = True,
    ) -> date | None:
        if not inclusiva:
            if dia == date.max:
                return None
            dia += timedelta(days=1)

        fim = date.max if ate is None else ate
        primeiro = selecionar(dia, fim, self.disponivel, limite=1)

        return primeiro[0] if primeiro else None

    def entre(
        self,
        inicio: date,
        fim: date,
        *,
        limite: int | None = None,
        saltar: int = 0,
    ) -> list[date]:
        return selecionar(
            inicio,
            fim,
            self.disponivel,
            limite=limite,
            saltar=saltar,
        )


def proxima_coleta(dia: date, feriados: Iterable[date] = ()) -> date | None:
    """Delegação para o calendário configurado com a semana padrão."""
    return CalendarioColetas(feriados=feriados).proxima(dia)


def datas_de_coleta(
    inicio: date,
    fim: date,
    feriados: Iterable[date] = (),
) -> list[date]:
    return CalendarioColetas(feriados=feriados).entre(inicio, fim)


def planejar_coletas(
    calendario: CalendarioColetas,
    pedidos: Iterable[Pedido],
    capacidade: int,
    *,
    capacidades: Mapping[date, int] | None = None,
    confirmadas: Mapping[str, date] | None = None,
    remanejar: bool = False,
) -> Plano:
    """Aplique o calendário existente ao lote de pedidos de coleta."""
    return alocar(pedidos, capacidade, calendario.disponivel,
                  capacidades=capacidades, confirmadas=confirmadas, remanejar=remanejar)


def resumir_plano(
    plano: Plano, capacidade: int, *, capacidades: Mapping[date, int] | None = None
) -> dict:
    """Consuma a estrutura pronta da alocação e conserve a ordem dos pedidos."""
    preenchidos = []
    pendentes = []
    for pedido in plano["pedidos"]:
        destino = pendentes if pedido["data"] is None else preenchidos
        destino.append(pedido["id"])

    limites = {} if capacidades is None else capacidades
    dias = [
        {"data": data, "ocupacao": ocupado, "saldo": limites.get(data, capacidade) - ocupado}
        for data, ocupado in sorted(plano["ocupacao"].items())
    ]
    return {"preenchidos": preenchidos, "pendentes": pendentes, "dias": dias}


def planejar_relatorio(
    calendario: CalendarioColetas,
    pedidos: Iterable[Pedido],
    capacidade: int,
    *,
    capacidades: Mapping[date, int] | None = None,
    confirmadas: Mapping[str, date] | None = None,
    remanejar: bool = False,
) -> dict:
    plano = planejar_coletas(calendario, pedidos, capacidade,
                             capacidades=capacidades, confirmadas=confirmadas, remanejar=remanejar)
    return resumir_plano(plano, capacidade, capacidades=capacidades)
