"""Agenda de salas de um centro cultural e interpretador de comandos de texto."""

import re
from dataclasses import dataclass

_HORARIO = re.compile(r"\d\d:\d\d")


@dataclass(frozen=True)
class Evento:
    id: str
    titulo: str
    data: str
    inicio: int  # minutos desde 0h
    fim: int     # minutos desde 0h
    sala: str

    def sobrepoe(self, outro: "Evento") -> bool:
        """Mesma data e sala com intervalos sobrepostos (encostar não conta)."""
        return (self.data == outro.data and self.sala == outro.sala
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


class Agenda:
    def __init__(self) -> None:
        self._eventos: dict[str, Evento] = {}  # ordem de inserção define o "primeiro" conflito

    def adicionar(self, evento: Evento) -> None:
        if evento.id in self._eventos:
            raise IdDuplicado(evento.id)
        if evento.fim <= evento.inicio:
            raise HorarioInvalido(evento.id)
        for existente in self._eventos.values():
            if evento.sobrepoe(existente):
                raise Conflito(existente)
        self._eventos[evento.id] = evento

    def remover(self, id: str) -> None:
        if id not in self._eventos:
            raise EventoInexistente(id)
        del self._eventos[id]

    def listar(self, data: str | None = None) -> list[Evento]:
        selecionados = [e for e in self._eventos.values() if data is None or e.data == data]
        return sorted(selecionados, key=lambda e: (e.data, e.inicio, e.id))


# --- interpretador de comandos -------------------------------------------------

class _ErroFormato(Exception):
    pass


def _ler_horario(texto: str) -> int:
    """'HH:MM' (2 dígitos cada, 00-23 / 00-59) -> minutos; HorarioInvalido caso contrário."""
    if not _HORARIO.fullmatch(texto) or not texto[:2].isdigit() or not texto[3:].isdigit():
        raise HorarioInvalido(texto)
    hora, minuto = int(texto[:2]), int(texto[3:])
    if hora > 23 or minuto > 59:
        raise HorarioInvalido(texto)
    return hora * 60 + minuto


def _formatar_horario(minutos: int) -> str:
    return f"{minutos // 60:02d}:{minutos % 60:02d}"


def _comando_add(agenda: Agenda, argumento: str | None) -> str:
    campos = argumento.split(";") if argumento is not None else []
    if len(campos) != 6:
        raise _ErroFormato
    id_, titulo, data, inicio, fim, sala = (c.strip() for c in campos)
    if not (id_ and titulo and data and sala):
        raise _ErroFormato
    # O original checa id duplicado antes de validar os horários.
    if any(e.id == id_ for e in agenda.listar()):
        raise IdDuplicado(id_)
    evento = Evento(id_, titulo, data, _ler_horario(inicio), _ler_horario(fim), sala)
    agenda.adicionar(evento)
    return f"OK {id_}"


def _comando_del(agenda: Agenda, argumento: str | None) -> str:
    if argumento is None:
        raise EventoInexistente("")
    agenda.remover(argumento.strip())
    return "OK"


def _comando_list(agenda: Agenda, argumento: str | None) -> list[str]:
    data = argumento.strip() if argumento is not None and argumento.strip() else None
    eventos = agenda.listar(data)
    if not eventos:
        return ["(vazio)"]
    return [f"{e.data} {_formatar_horario(e.inicio)}-{_formatar_horario(e.fim)} {e.sala} {e.titulo}"
            for e in eventos]


def processar(comandos: list[str]) -> list[str]:
    """Executa os comandos ADD/DEL/LIST e devolve as linhas de resposta."""
    agenda = Agenda()
    saida: list[str] = []
    for comando in comandos:
        partes = comando.strip().split(" ", 1)
        operacao = partes[0].upper()
        argumento = partes[1] if len(partes) > 1 else None
        try:
            if operacao == "":
                continue
            if operacao == "ADD":
                saida.append(_comando_add(agenda, argumento))
            elif operacao == "DEL":
                saida.append(_comando_del(agenda, argumento))
            elif operacao == "LIST":
                saida.extend(_comando_list(agenda, argumento))
            else:
                saida.append("ERRO comando")
        except _ErroFormato:
            saida.append("ERRO formato")
        except IdDuplicado as e:
            saida.append(f"ERRO id duplicado {e}")
        except HorarioInvalido:
            saida.append("ERRO horario")
        except Conflito as e:
            saida.append(f"ERRO conflito com {e.evento.id}")
        except EventoInexistente:
            saida.append("ERRO inexistente")
    return saida
