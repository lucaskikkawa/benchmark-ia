import dataclasses
import importlib.util
import random
import subprocess
import sys
from pathlib import Path

import pytest

import agenda
import cli
import comandos as comandos_mod
import modelo
from modelo import Conflito, ErroAgenda, Evento, EventoInexistente, HorarioInvalido, IdDuplicado

Agenda = agenda.Agenda
AQUI = Path(__file__).resolve().parent

_spec = importlib.util.spec_from_file_location("original_agenda", Path(__file__).with_name("original_agenda.py"))
original = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(original)


def comando_aleatorio(rng):
    ids = ["e1", "e2", "e3", "E1", "show", "x"]
    datas = ["2026-05-10", "2026-05-11", " 2026-05-10 "]
    salas = ["Sala A", "Sala B", "auditorio", "sala a", "SALA B"]
    horas = ["09:00", "10:00", "10:30", "12:00", "14:00", "23:59", "00:00", "9:00", "24:00", "10:60", "ab:cd", "10-00",
             " 11:00 ", "11:15", "07:09", "21:51", "13:03", "15:57"]
    r = rng.random()
    if r < 0.55:
        campos = [rng.choice(ids), rng.choice(["Coral", "Teatro Infantil", "Jazz  ", ""]), rng.choice(datas),
                  rng.choice(horas), rng.choice(horas), rng.choice(salas)]
        if rng.random() < 0.1:
            campos = campos[: rng.randint(0, 7)] if rng.random() < 0.5 else campos + ["extra"]
        return rng.choice(["ADD ", "add ", "Add  ", "ADD"]) + ";".join(campos)
    if r < 0.7:
        return rng.choice(["DEL ", "del ", "DEL", "DEL  "]) + rng.choice(ids + [""])
    if r < 0.75:
        return rng.choice(["LIST", "list ", "LIST ", "LIST   "]) + rng.choice(["", "2026-05-10", "2026-05-11", "2026-01-01"])
    if r < 0.87:
        campos = [rng.choice(ids + [""]), rng.choice(datas), rng.choice(horas), rng.choice(horas), rng.choice(salas)]
        if rng.random() < 0.1:
            campos = campos[: rng.randint(0, 5)]
        return rng.choice(["MOVE ", "move ", "Move  "]) + ";".join(campos)
    if r < 0.91:
        return rng.choice(["LIVRE ", "livre "]) + rng.choice(datas) + rng.choice([";", "; ", ";;"]) + rng.choice(salas + [""])
    if r < 0.96:
        return rng.choice(["OCUP ", "ocup ", "OCUP"]) + rng.choice(datas) + rng.choice([";", "; ", ";;"]) + rng.choice(salas + [""])
    return rng.choice(["", "   ", "MOVER e1", "LISTAR", "ADDX a;b;c;d;e;f", "LIVRE", "MOVE", "OCUP", "OCUPAR d;s"])


def test_equivalencia_aleatoria():
    rng = random.Random(11)
    for _ in range(500):
        comandos = [comando_aleatorio(rng) for _ in range(rng.randint(0, 30))]
        assert comandos_mod.processar(comandos) == original.processar(comandos), comandos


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
    assert comandos_mod.processar(comandos) == original.processar(comandos)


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
    assert comandos_mod.processar(["ADD e1;Coral;2026-05-10;09:00;10:00;Sala A"]) == ["OK e1"]
    assert usados == [Evento("e1", "Coral", "2026-05-10", 540, 600, "Sala A")]


def test_equivalencia_sequencias_longas():
    rng = random.Random(23)
    for _ in range(150):
        comandos = [comando_aleatorio(rng) for _ in range(rng.randint(40, 90))]
        assert comandos_mod.processar(comandos) == original.processar(comandos), comandos


def test_equivalencia_move_e_livre_fixos():
    comandos = [
        "ADD a;Coral   Infantil;d;09:00;10:00;S",
        "ADD b;Jazz;d;10:00;11:00;S",
        "ADD c;Teatro;d;13:00;14:00;S",
        "MOVE z;d;09:00;10:00;S",
        "MOVE z;d;99:00;10:00;S",
        "MOVE a;d;10:30;10:00;S",
        "MOVE a;d;09:30;13:30;S",
        "MOVE a;d;09:30;10:00;S",
        "MOVE a;e;10:00;11:00;S",
        "MOVE a;d;;10:00;S",
        "LIVRE d;S",
        "ADD n;Noite;d;21:00;23:30;S",
        "ADD m;Madrugada;d;06:00;08:30;S",
        "LIVRE d;S",
        "LIVRE e;S",
        "LIVRE d;",
        "LIVRE d;S;x",
        "LIST",
    ]
    assert comandos_mod.processar(comandos) == original.processar(comandos)


def test_titulo_com_espacos_internos_colapsados():
    assert comandos_mod.processar(["ADD a;  Coral   da  Vila ;d;09:00;10:00;S", "LIST"]) == [
        "OK a", "d 09:00-10:00 S Coral da Vila"]


def test_mover_regras_e_ordem_dos_erros():
    a = Agenda()
    a.adicionar(ev("x", 100, 200))
    a.adicionar(ev("y", 300, 400))
    with pytest.raises(EventoInexistente):
        a.mover("z", "d1", 500, 400, "A")
    with pytest.raises(HorarioInvalido):
        a.mover("x", "d1", 500, 500, "A")
    with pytest.raises(Conflito) as info:
        a.mover("x", "d1", 350, 450, "A")
    assert info.value.evento == ev("y", 300, 400)
    a.mover("x", "d1", 150, 300, "A")   # sobrepõe só a si mesmo e encosta em y
    assert a.listar() == [Evento("x", "Tx", "d1", 150, 300, "A"), ev("y", 300, 400)]


def test_mover_mantem_posicao_na_ordem_de_insercao():
    a = Agenda()
    a.adicionar(ev("p", 100, 200))
    a.adicionar(ev("q", 300, 400))
    a.mover("p", "d1", 500, 600, "A")
    with pytest.raises(Conflito) as info:
        a.adicionar(ev("r", 350, 550))
    assert info.value.evento.id == "p"


def test_livres_janelas_e_cortes():
    a = Agenda()
    assert modelo.ABERTURA == 480 and modelo.FECHAMENTO == 1320
    assert a.livres("d1", "A") == [(480, 1320)]
    a.adicionar(ev("cedo", 300, 540))
    a.adicionar(ev("meio", 600, 700))
    a.adicionar(ev("encosta", 700, 760))
    a.adicionar(ev("tarde", 1300, 1400))
    a.adicionar(ev("outra", 0, 1440, sala="B"))
    assert a.livres("d1", "A") == [(540, 600), (760, 1300)]
    assert a.livres("d1", "B") == []
    assert a.livres("d2", "A") == [(480, 1320)]


def test_livres_com_sobreposicao_parcial_de_janelas():
    a = Agenda()
    a.adicionar(ev("fora1", 0, 480))
    a.adicionar(ev("fora2", 1320, 1439))
    a.adicionar(ev("longo", 500, 900))
    a.adicionar(ev("curto", 900, 901, sala="A"))
    assert a.livres("d1", "A") == [(480, 500), (901, 1320)]


def test_processar_usa_mover_e_livres_da_agenda(monkeypatch):
    chamadas = []

    class Espia(agenda.Agenda):
        def mover(self, id, data, inicio, fim, sala):
            chamadas.append(("mover", (id, data, inicio, fim, sala)))
            return super().mover(id, data, inicio, fim, sala)

        def livres(self, data, sala):
            chamadas.append(("livres", data, sala))
            return [(0, 1)]

    monkeypatch.setattr(agenda, "Agenda", Espia)
    saida = comandos_mod.processar(["ADD e1;Coral;d;09:00;10:00;S", "MOVE e1;d;11:00;12:00;T", "LIVRE d ; T "])
    assert saida == ["OK e1", "OK e1", "00:00-00:01"]
    assert chamadas == [("mover", ("e1", "d", 660, 720, "T")), ("livres", "d", "T")]


# ---- v4d: ids e salas sem diferenciar maiúsculas, OCUP/ocupacao com décimos meio-para-cima ----

def test_ids_sem_diferenciar_maiusculas_na_agenda():
    a = Agenda()
    a.adicionar(ev("e1", 100, 200))
    with pytest.raises(IdDuplicado):
        a.adicionar(ev("E1", 300, 400))
    a.mover("E1", "d1", 500, 600, "A")
    assert a.listar() == [Evento("e1", "Te1", "d1", 500, 600, "A")]
    a.remover("E1")
    assert a.listar() == []
    with pytest.raises(EventoInexistente):
        a.remover("e1")


def test_mover_ignora_a_si_mesmo_com_id_em_outra_caixa():
    a = Agenda()
    a.adicionar(ev("Show", 600, 700))
    a.adicionar(ev("x", 700, 800))
    a.mover("SHOW", "d1", 650, 700, "a")
    assert a.listar()[0] == Evento("Show", "TShow", "d1", 650, 700, "a")
    with pytest.raises(Conflito) as info:
        a.mover("show", "d1", 650, 750, "A")
    assert info.value.evento.id == "x"


def test_salas_sem_diferenciar_maiusculas():
    a = Agenda()
    a.adicionar(ev("p", 600, 700, sala="Sala A"))
    with pytest.raises(Conflito) as info:
        a.adicionar(ev("q", 650, 750, sala="SALA a"))
    assert info.value.evento.id == "p"
    a.adicionar(ev("r", 700, 760, sala="sala a"))
    assert a.livres("d1", "sala A") == [(480, 600), (760, 1320)]
    assert [e.sala for e in a.listar()] == ["Sala A", "sala a"]


def test_listar_desempata_pelo_id_guardado():
    a = Agenda()
    a.adicionar(ev("b", 600, 660, sala="X"))
    a.adicionar(ev("A", 600, 660, sala="Y"))
    a.adicionar(ev("a2", 600, 660, sala="Z"))
    assert [e.id for e in a.listar()] == ["A", "a2", "b"]


def test_ocupacao_corta_na_janela():
    a = Agenda()
    assert a.ocupacao("d1", "A") == 0
    a.adicionar(ev("cedo", 300, 540))
    a.adicionar(ev("meio", 600, 735, sala="a"))
    a.adicionar(ev("tarde", 1300, 1400))
    a.adicionar(ev("outra", 0, 1440, sala="B"))
    assert a.ocupacao("d1", "A") == 60 + 135 + 20
    assert a.ocupacao("d1", "b") == 840
    assert a.ocupacao("d2", "A") == 0


@pytest.mark.parametrize("fim, esperado", [("11:15", "OCUP 2.3h"), ("09:03", "OCUP 0.1h"), ("09:02", "OCUP 0.0h"),
                                           ("10:21", "OCUP 1.4h"), ("12:45", "OCUP 3.8h"), ("22:00", "OCUP 13.0h")])
def test_ocup_decimos_meio_para_cima(fim, esperado):
    comandos = [f"ADD e1;Coral;d;09:00;{fim};Sala A", "OCUP d;sala a"]
    assert comandos_mod.processar(comandos)[-1] == esperado
    assert original.processar(comandos)[-1] == esperado


def test_equivalencia_ids_salas_e_ocup_fixos():
    comandos = [
        "ADD e1;Coral;2026-05-10;09:00;11:15;Sala A",
        "ADD E1;Outro;2026-05-10;12:00;13:00;Sala B",
        "add Jazz;Jazz;2026-05-10;11:00;12:00;sala a",
        "ADD jazz;Jazz;2026-05-10;11:15;12:00;SALA A",
        "MOVE JAZZ;2026-05-10;11:15;12:30;Sala A",
        "MOVE E1;2026-05-10;12:00;12:45;sala a",
        "OCUP 2026-05-10;SALA A",
        "OCUP 2026-05-10;Sala B",
        "OCUP 2026-05-10;",
        "OCUP 2026-05-10",
        "LIVRE 2026-05-10;SALA a",
        "DEL JAZZ",
        "DEL jazz",
        "LIST",
        "ocup 2026-05-10 ; sala a ",
    ]
    assert comandos_mod.processar(comandos) == original.processar(comandos)


def test_processar_usa_ocupacao_da_agenda(monkeypatch):
    chamadas = []

    class Espia(agenda.Agenda):
        def ocupacao(self, data, sala):
            chamadas.append((data, sala))
            return 135

    monkeypatch.setattr(agenda, "Agenda", Espia)
    assert comandos_mod.processar(["OCUP d ; Sala X "]) == ["OCUP 2.3h"]
    assert chamadas == [("d", "Sala X")]


# ---- mini-projeto: modelo, CLI e junções entre módulos ----

def test_modelo_horarios_e_erro_de_formato():
    assert modelo.ler_horario("09:05") == 545 and modelo.ler_horario("23:59") == 1439
    for ruim in ("9:05", "24:00", "10:60", "ab:cd", "10-00", " 10:00", "10:000"):
        with pytest.raises(HorarioInvalido):
            modelo.ler_horario(ruim)
    assert modelo.formatar(545) == "09:05" and modelo.formatar(0) == "00:00"
    assert issubclass(modelo.ErroFormato, ErroAgenda)
    assert (modelo.ABERTURA, modelo.FECHAMENTO) == (480, 1320)


def _executar(script, arquivo, cwd):
    r = subprocess.run([sys.executable, str(script), str(arquivo)], capture_output=True, text=True,
                       encoding="utf-8", cwd=str(cwd), timeout=60)
    return r.returncode, r.stdout


def test_cli_equivalente_ao_original(tmp_path):
    rng = random.Random(23)
    for i in range(40):
        linhas = [comando_aleatorio(rng) for _ in range(rng.randint(0, 25))]
        arq = tmp_path / f"c{i}.txt"
        arq.write_text(("﻿" if i % 5 == 0 else "") + "\n".join(linhas) + "\n", encoding="utf-8")
        esperado = _executar(AQUI / "original_agenda.py", arq, tmp_path)
        assert _executar(Path(cli.__file__), arq, tmp_path) == esperado, linhas


def test_cli_codigos_de_saida(tmp_path):
    ok = tmp_path / "ok.txt"
    ok.write_text("ADD e1;Coral;d;09:00;10:00;S\nOCUP d;s\n", encoding="utf-8")
    assert _executar(Path(cli.__file__), ok, tmp_path) == (0, "OK e1\nOCUP 1.0h\n")
    ruim = tmp_path / "ruim.txt"
    ruim.write_text("ADD e1;Coral;d;09:00;10:00;S\nDEL x\n", encoding="utf-8")
    assert _executar(Path(cli.__file__), ruim, tmp_path) == (1, "OK e1\nERRO inexistente\n")
    assert _executar(Path(cli.__file__), tmp_path / "nao.txt", tmp_path) == (2, "")


def test_cli_usa_processar_do_modulo_comandos(tmp_path, monkeypatch, capsys):
    arq = tmp_path / "c.txt"
    arq.write_text("PING\nLIST\n", encoding="utf-8")
    recebidos = []
    monkeypatch.setattr(comandos_mod, "processar", lambda linhas: recebidos.append(linhas) or ["ERRO x", "y"])
    assert cli.main([str(arq)]) == 1
    assert [[l.rstrip("\r\n") for l in bloco] for bloco in recebidos] == [["PING", "LIST"]] and capsys.readouterr().out == "ERRO x\ny\n"
