"""Interpretador de comandos de texto (ADD/DEL/LIST/MOVE/LIVRE/OCUP) sobre a Agenda."""

import agenda as agenda_mod
from modelo import (Conflito, ErroFormato, Evento, EventoInexistente, HorarioInvalido, IdDuplicado, formatar,
                    ler_horario)


def _comando_add(agenda, argumento: str | None) -> str:
    campos = argumento.split(";") if argumento is not None else []
    if len(campos) != 6:
        raise ErroFormato
    id_, titulo, data, inicio, fim, sala = (c.strip() for c in campos)
    titulo = " ".join(titulo.split())
    if not (id_ and titulo and data and sala):
        raise ErroFormato
    # O original checa id duplicado antes de validar os horários.
    if agenda.existe(id_):
        raise IdDuplicado(id_)
    evento = Evento(id_, titulo, data, ler_horario(inicio), ler_horario(fim), sala)
    agenda.adicionar(evento)
    return f"OK {id_}"


def _comando_move(agenda, argumento: str | None) -> str:
    campos = argumento.split(";") if argumento is not None else []
    if len(campos) != 5:
        raise ErroFormato
    id_, data, inicio, fim, sala = (c.strip() for c in campos)
    if not (id_ and data and sala):
        raise ErroFormato
    # O original checa a existência antes de validar os horários.
    if not agenda.existe(id_):
        raise EventoInexistente(id_)
    agenda.mover(id_, data, ler_horario(inicio), ler_horario(fim), sala)
    return f"OK {id_}"


def _comando_livre(agenda, argumento: str | None) -> list[str]:
    campos = argumento.split(";") if argumento is not None else []
    if len(campos) != 2:
        raise ErroFormato
    data, sala = (c.strip() for c in campos)
    if not (data and sala):
        raise ErroFormato
    janelas = agenda.livres(data, sala)
    if not janelas:
        return ["(lotado)"]
    return [f"{formatar(a)}-{formatar(b)}" for a, b in janelas]


def _comando_ocup(agenda, argumento: str | None) -> str:
    campos = argumento.split(";") if argumento is not None else []
    if len(campos) != 2:
        raise ErroFormato
    data, sala = (c.strip() for c in campos)
    if not (data and sala):
        raise ErroFormato
    # décimos de hora arredondados meio-para-cima (o original faz (m*10 + 30) // 60)
    decimos = (agenda.ocupacao(data, sala) * 10 + 30) // 60
    return f"OCUP {decimos // 10}.{decimos % 10}h"


def _comando_del(agenda, argumento: str | None) -> str:
    if argumento is None:
        raise EventoInexistente("")
    agenda.remover(argumento.strip())
    return "OK"


def _comando_list(agenda, argumento: str | None) -> list[str]:
    data = argumento.strip() if argumento is not None and argumento.strip() else None
    eventos = agenda.listar(data)
    if not eventos:
        return ["(vazio)"]
    return [f"{e.data} {formatar(e.inicio)}-{formatar(e.fim)} {e.sala} {e.titulo}"
            for e in eventos]


def processar(comandos: list[str]) -> list[str]:
    """Executa os comandos ADD/DEL/LIST/MOVE/LIVRE/OCUP e devolve as linhas de resposta."""
    agenda = agenda_mod.Agenda()  # buscada no módulo na hora da chamada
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
            elif operacao == "MOVE":
                saida.append(_comando_move(agenda, argumento))
            elif operacao == "LIVRE":
                saida.extend(_comando_livre(agenda, argumento))
            elif operacao == "OCUP":
                saida.append(_comando_ocup(agenda, argumento))
            else:
                saida.append("ERRO comando")
        except ErroFormato:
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
