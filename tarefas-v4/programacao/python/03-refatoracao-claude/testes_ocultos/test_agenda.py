import dataclasses
import importlib.util
import random
from pathlib import Path

import pytest

import agenda
from agenda import Agenda, Conflito, ErroAgenda, Evento, EventoInexistente, HorarioInvalido, IdDuplicado

_spec = importlib.util.spec_from_file_location("original_agenda", Path(__file__).with_name("original_agenda.py"))
original = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(original)


def comando_aleatorio(rng):
    ids = ["e1", "e2", "e3", "E1", "show", "x"]
    datas = ["2026-05-10", "2026-05-11", " 2026-05-10 "]
    salas = ["Sala A", "Sala B", "auditorio"]
    horas = ["09:00", "10:00", "10:30", "12:00", "14:00", "23:59", "00:00", "9:00", "24:00", "10:60", "ab:cd", "10-00", " 11:00 "]
    r = rng.random()
    if r < 0.55:
        campos = [rng.choice(ids), rng.choice(["Coral", "Teatro Infantil", "Jazz  ", ""]), rng.choice(datas),
                  rng.choice(horas), rng.choice(horas), rng.choice(salas)]
        if rng.random() < 0.1:
            campos = campos[: rng.randint(0, 7)] if rng.random() < 0.5 else campos + ["extra"]
        return rng.choice(["ADD ", "add ", "Add  ", "ADD"]) + ";".join(campos)
    if r < 0.7:
        return rng.choice(["DEL ", "del ", "DEL", "DEL  "]) + rng.choice(ids + [""])
    if r < 0.92:
        return rng.choice(["LIST", "list ", "LIST ", "LIST   "]) + rng.choice(["", "2026-05-10", "2026-05-11", "2026-01-01"])
    return rng.choice(["", "   ", "MOVE e1", "LISTAR", "ADDX a;b;c;d;e;f"])


def test_equivalencia_aleatoria():
    rng = random.Random(11)
    for _ in range(500):
        comandos = [comando_aleatorio(rng) for _ in range(rng.randint(0, 30))]
        assert agenda.processar(comandos) == original.processar(comandos), comandos


def test_equivalencia_casos_fixos():
    comandos = [
        "ADD e1;Coral;2026-05-10;09:00;10:00;Sala A",
        "ADD e2;Jazz;2026-05-10;10:00;11:30;Sala A",
        "ADD e3;Teatro;2026-05-10;09:30;10:30;Sala A",
        "ADD e3;Teatro;2026-05-10;09:30;10:30;Sala B",
        "ADD e3;Outro;2026-05-10;25:00;10:30;Sala B",
        "ADD e4;Outro;2026-05-10;11:00;11:00;Sala B",
        "ADD e5;Outro;2026-05-10;11:00",
        "ADD",
        "LIST",
        "LIST 2026-05-11",
        "DEL e1",
        "DEL e1",
        "DEL",
        "  list  2026-05-10  ",
        "",
        "PING",
    ]
    assert agenda.processar(comandos) == original.processar(comandos)


def test_evento_dataclass_imutavel():
    campos = [f.name for f in dataclasses.fields(Evento)]
    assert campos == ["id", "titulo", "data", "inicio", "fim", "sala"]
    e = Evento("e1", "Coral", "2026-05-10", 540, 600, "Sala A")
    with pytest.raises(dataclasses.FrozenInstanceError):
        e.sala = "Sala B"


def test_hierarquia_de_erros():
    for classe in (IdDuplicado, HorarioInvalido, Conflito, EventoInexistente):
        assert issubclass(classe, ErroAgenda)


def ev(id_, inicio, fim, sala="A", data="d1"):
    return Evento(id_, f"T{id_}", data, inicio, fim, sala)


def test_adicionar_e_listar_ordenado():
    a = Agenda()
    a.adicionar(ev("b", 600, 660))
    a.adicionar(ev("a", 600, 660, sala="B"))
    a.adicionar(ev("c", 540, 560, data="d0"))
    a.adicionar(ev("d", 300, 400))
    assert [e.id for e in a.listar()] == ["c", "d", "a", "b"]
    assert [e.id for e in a.listar("d1")] == ["d", "a", "b"]
    assert a.listar("d9") == []
    a.listar().clear()
    assert len(a.listar()) == 4


def test_id_duplicado_vem_antes_de_horario():
    a = Agenda()
    a.adicionar(ev("x", 100, 200))
    with pytest.raises(IdDuplicado):
        a.adicionar(ev("x", 300, 300))
    with pytest.raises(HorarioInvalido):
        a.adicionar(ev("y", 300, 300))
    with pytest.raises(HorarioInvalido):
        a.adicionar(ev("y", 300, 200))
    assert [e.id for e in a.listar()] == ["x"]


def test_conflito_primeiro_na_ordem_de_insercao():
    a = Agenda()
    a.adicionar(ev("tarde", 800, 900))
    a.adicionar(ev("manha", 500, 600))
    a.adicionar(ev("encosta", 600, 700))
    a.adicionar(ev("outra_sala", 0, 1000, sala="B"))
    a.adicionar(ev("outro_dia", 0, 1000, data="d2"))
    with pytest.raises(Conflito) as info:
        a.adicionar(ev("novo", 550, 850))
    assert info.value.evento == ev("tarde", 800, 900)
    assert len(a.listar()) == 5


def test_remover():
    a = Agenda()
    a.adicionar(ev("x", 100, 200))
    a.remover("x")
    assert a.listar() == []
    with pytest.raises(EventoInexistente):
        a.remover("x")
    a.adicionar(ev("y", 150, 250))


def test_processar_usa_agenda_do_modulo(monkeypatch):
    usados = []

    class Espia(agenda.Agenda):
        def adicionar(self, evento):
            usados.append(evento)
            return super().adicionar(evento)

    monkeypatch.setattr(agenda, "Agenda", Espia)
    assert agenda.processar(["ADD e1;Coral;2026-05-10;09:00;10:00;Sala A"]) == ["OK e1"]
    assert usados == [Evento("e1", "Coral", "2026-05-10", 540, 600, "Sala A")]
