"""Modelo da agenda: evento, erros, janela de funcionamento e horários "HH:MM"."""

import re
from dataclasses import dataclass

_HORARIO = re.compile(r"\d\d:\d\d")  # como o original: dígitos decimais (str.isdigit)
ABERTURA = 8 * 60      # janela considerada por Agenda.livres/ocupacao
FECHAMENTO = 22 * 60


@dataclass(frozen=True)
class Evento:
    id: str
    titulo: str
    data: str
    inicio: int  # minutos desde 0h
    fim: int     # minutos desde 0h
    sala: str

    def sobrepoe(self, outro: "Evento") -> bool:
        """Mesma data e sala (sem diferenciar maiúsculas) com intervalos sobrepostos (encostar
        não conta)."""
        return (self.data == outro.data and self.sala.casefold() == outro.sala.casefold()
                and self.inicio < outro.fim and outro.inicio < self.fim)


class ErroAgenda(Exception):
    """Base dos erros da agenda."""


class IdDuplicado(ErroAgenda):
    pass


class HorarioInvalido(ErroAgenda):
    pass


class Conflito(ErroAgenda):
    def __init__(self, evento: Evento) -> None:
        super().__init__(f"conflito com {evento.id}")
        self.evento = evento


class EventoInexistente(ErroAgenda):
    pass



class ErroFormato(ErroAgenda):
    """Comando com campos faltando/sobrando ou vazios."""


def ler_horario(texto: str) -> int:
    """'HH:MM' (2 dígitos decimais cada, 00-23 / 00-59) -> minutos; HorarioInvalido caso contrário."""
    if not _HORARIO.fullmatch(texto):
        raise HorarioInvalido(texto)
    hora, minuto = int(texto[:2]), int(texto[3:])
    if hora > 23 or minuto > 59:
        raise HorarioInvalido(texto)
    return hora * 60 + minuto


def formatar(minutos: int) -> str:
    """Minutos -> 'HH:MM'."""
    return f"{minutos // 60:02d}:{minutos % 60:02d}"
