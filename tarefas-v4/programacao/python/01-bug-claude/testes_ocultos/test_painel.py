import json
import os
import subprocess
import sys
from decimal import Decimal

import pytest

import consultas
import grade as grade_mod
import painel as painel_mod
import relogio

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def m(h):
    hh, mm = map(int, h.strip().split(":"))
    return hh * 60 + mm


def rodar(tmp_path, grade, *args, cancelamentos=None, bom=False):
    (tmp_path / "grade.txt").write_bytes((("﻿" if bom else "") + "\n".join(grade) + "\n").encode("utf-8"))
    extra = list(args)
    if cancelamentos is not None:
        (tmp_path / "canc.txt").write_text("\n".join(cancelamentos) + "\n", encoding="utf-8")
        extra += ["--cancelamentos", str(tmp_path / "canc.txt")]
    r = subprocess.run([sys.executable, os.path.join(RAIZ, "painel.py"), str(tmp_path / "grade.txt"), *extra],
                       capture_output=True, text=True, encoding="utf-8", timeout=60)
    return r.returncode, r.stdout, r.stderr


def ok_json(tmp_path, grade, *args, **kw):
    codigo, saida, erro = rodar(tmp_path, grade, *args, **kw)
    assert codigo == 0, erro
    return json.loads(saida)


# ------------------------------------------------------------ etapas isoladas

def test_relogio_para_minutos():
    assert [relogio.para_minutos(h) for h in ("0:00", " 7:05 ", "07:05", "23:59")] == [0, 425, 425, 1439]
    for ruim in ("24:00", "7:5", "7h05", "12:60", "٣:00", "-1:00", "", "123:00"):
        with pytest.raises(ValueError):
            relogio.para_minutos(ruim)


def test_relogio_formatar_e_adiante():
    assert relogio.formatar(425) == "07:05" and relogio.formatar(0) == "00:00" and relogio.formatar(1439) == "23:59"
    assert relogio.adiante(m("23:50"), m("00:10")) == 20
    assert relogio.adiante(m("10:00"), m("10:00")) == 0
    assert relogio.adiante(m("10:00"), m("09:59")) == 1439


def test_grade_comentarios_codigos_e_juncao():
    linhas = ["# grade de dezembro", "L10: 07:00 6:30  # extra", "", "  l10 : 07:00 08:15", "T2:23:30 00:15"]
    assert grade_mod.ler_grade(linhas) == {"L10": [m("06:30"), m("07:00"), m("08:15")], "T2": [m("00:15"), m("23:30")]}


def test_grade_series_semiabertas():
    assert grade_mod.expandir("06:00-07:00/20") == {m("06:00"), m("06:20"), m("06:40")}
    assert grade_mod.expandir("06:00-06:50/20") == {m("06:00"), m("06:20"), m("06:40")}
    assert grade_mod.expandir("23:30-00:30/30") == {m("23:30"), m("00:00")}
    assert grade_mod.expandir("08:00-08:00/5") == set()
    assert grade_mod.expandir("7:05") == {425}
    for ruim in ("06:00-07:00", "06:00-07:00/0", "06:00-07:00/x", "06:00-25:00/10", "06:00-07:00/-5"):
        with pytest.raises(ValueError):
            grade_mod.expandir(ruim)
    assert grade_mod.ler_grade(["A: 05:50 06:00-06:30/10"]) == {"A": [m("05:50"), m("06:00"), m("06:10"), m("06:20")]}


def test_grade_erros_com_numero_da_linha():
    casos = [(["A: 07:00", "B 07:00"], 2), (["# x", "", ": 07:00"], 3), (["A:"], 1),
             (["A: 07:00", "A: 24:00"], 2), (["A: 07:00 # ok", "B: 7:00 08:0"], 2)]
    for linhas, numero in casos:
        with pytest.raises(grade_mod.ErroGrade) as e:
            grade_mod.ler_grade(linhas)
        assert e.value.linha == numero and f"linha {numero}" in str(e.value), linhas
        assert isinstance(e.value, ValueError)


def test_cancelamentos_curinga_e_sem_mutacao():
    canc = grade_mod.ler_cancelamentos(["# feriado", "l10 07:00", "* 8:15  # greve", ""])
    assert canc == [("L10", m("07:00")), ("*", m("08:15"))]
    grade = {"L10": [m("07:00"), m("08:15")], "T2": [m("08:15"), m("09:00")], "X": [m("07:00")]}
    copia = {k: list(v) for k, v in grade.items()}
    nova = grade_mod.aplicar_cancelamentos(grade, canc)
    assert nova == {"L10": [], "T2": [m("09:00")], "X": [m("07:00")]}
    assert grade == copia
    with pytest.raises(grade_mod.ErroGrade) as e:
        grade_mod.ler_cancelamentos(["A 07:00", "A"])
    assert e.value.linha == 2


def test_consultas_proximas_com_volta_e_validacao():
    minutos = [m("00:15"), m("06:00"), m("12:00"), m("23:50")]
    assert consultas.proximas(minutos, m("12:00"), 3) == [m("12:00"), m("23:50"), m("00:15")]
    assert consultas.proximas(minutos, m("23:55"), 2) == [m("00:15"), m("06:00")]
    assert consultas.proximas(minutos, m("01:00"), 10) == [m("06:00"), m("12:00"), m("23:50"), m("00:15")]
    assert consultas.proximas(minutos, 0, 0) == [] and consultas.proximas([], 0) == []
    for n, erro in ((True, TypeError), (2.0, TypeError), (-1, ValueError)):
        with pytest.raises(erro):
            consultas.proximas(minutos, 0, n)


def test_consultas_espera():
    minutos = [m("06:00"), m("23:50")]
    assert consultas.espera(minutos, m("06:00")) == 0
    assert consultas.espera(minutos, m("23:55")) == 365
    assert consultas.espera(minutos, m("07:00")) == 16 * 60 + 50
    assert consultas.espera([], 0) is None


def test_consultas_entre_e_intervalo_medio():
    minutos = [m("00:10"), m("06:00"), m("06:10"), m("06:30"), m("23:50")]
    assert consultas.entre(minutos, m("23:00"), m("06:10")) == [m("23:50"), m("00:10"), m("06:00")]
    assert consultas.entre(minutos, m("06:00"), m("06:30")) == [m("06:00"), m("06:10")]
    assert consultas.entre(minutos, m("06:00"), m("06:00")) == []
    assert consultas.intervalo_medio(minutos, m("23:00"), m("06:10")) == Decimal("185.0")
    quatro = [0, 10, 21, 31, 41]  # intervalos 10, 11, 10, 10 -> 10.25
    assert str(consultas.intervalo_medio(quatro, 0, 60)) == "10.3"
    assert str(consultas.intervalo_medio([0, 10, 20], 0, 60)) == "10.0"
    assert consultas.intervalo_medio([5], 0, 60) is None


def test_painel_ordem_e_linhas_sem_partidas():
    grade = {"Z": [m("07:00")], "B": [], "A": [m("07:10"), m("06:00")][::-1], "C": [m("07:00")]}
    painel = painel_mod.montar_painel(grade, m("07:00"), 2, (m("06:00"), m("08:00")))
    assert painel == [
        {"linha": "C", "proximas": ["07:00"], "espera": 0, "intervalo_medio": None},
        {"linha": "Z", "proximas": ["07:00"], "espera": 0, "intervalo_medio": None},
        {"linha": "A", "proximas": ["07:10", "06:00"], "espera": 10, "intervalo_medio": "70.0"},
        {"linha": "B", "proximas": [], "espera": None, "intervalo_medio": None},
    ]
    assert "intervalo_medio" not in painel_mod.montar_painel({"A": [0]}, 0)[0]


def test_painel_para_texto():
    painel = [{"linha": "A", "proximas": ["07:10", "08:00"], "espera": 5},
              {"linha": "B", "proximas": [], "espera": None}]
    assert painel_mod.para_texto(painel) == "A: 07:10 08:00 (em 5 min)\nB: sem partidas\n"
    assert painel_mod.para_texto([]) == ""


# ------------------------------------------------------------ integração (CLI)

GRADE = ["# linhas do bairro", "L10: 06:00-08:00/30 12:00  # pico", "t2: 23:50 00:20", "l10: 07:00 13:00"]


def test_cli_json_completo(tmp_path):
    assert ok_json(tmp_path, GRADE, "--agora", "07:00") == [
        {"linha": "L10", "proximas": ["07:00", "07:30", "12:00"], "espera": 0},
        {"linha": "T2", "proximas": ["23:50", "00:20"], "espera": 16 * 60 + 50},
    ]


def test_cli_volta_pela_meia_noite_em_texto(tmp_path):
    codigo, saida, erro = rodar(tmp_path, GRADE, "--agora", "23:55", "--n", "4", "--formato", "texto")
    assert codigo == 0, erro
    assert saida == "T2: 00:20 23:50 (em 25 min)\nL10: 06:00 06:30 07:00 07:30 (em 365 min)\n"


def test_cli_cancelamentos_aplicados(tmp_path):
    rel = ok_json(tmp_path, GRADE, "--agora", "06:00", cancelamentos=["L10 06:00", "* 06:30", "T2 23:50"])
    assert rel == [
        {"linha": "L10", "proximas": ["07:00", "07:30", "12:00"], "espera": 60},
        {"linha": "T2", "proximas": ["00:20"], "espera": 18 * 60 + 20},
    ]


def test_cli_linha_toda_cancelada_vai_para_o_fim(tmp_path):
    rel = ok_json(tmp_path, ["A: 08:00", "B: 23:00", "C: 09:00"], "--agora", "07:00",
                  cancelamentos=["a 08:00"])
    assert [(i["linha"], i["espera"]) for i in rel] == [("C", 120), ("B", 960), ("A", None)]


def test_cli_janela_intervalo_medio(tmp_path):
    grade = ["X: 06:00 06:10 06:21 06:31 06:41", "Y: 23:50 00:10 00:40"]
    rel = ok_json(tmp_path, grade, "--agora", "06:00", "--janela", "23:00-07:00", "--n", "1")
    assert {i["linha"]: i["intervalo_medio"] for i in rel} == {"X": "10.3", "Y": "25.0"}


def test_cli_bom_e_codigos_em_minusculas(tmp_path):
    rel = ok_json(tmp_path, ["l1: 10:00", "L1: 09:00 10:00", " l1 : 11:00-12:00/45"], "--agora", "09:30", bom=True)
    assert rel == [{"linha": "L1", "proximas": ["10:00", "11:00", "11:45"], "espera": 30}]


def test_cli_n_zero(tmp_path):
    rel = ok_json(tmp_path, ["A: 10:00"], "--agora", "09:00", "--n", "0")
    assert rel == [{"linha": "A", "proximas": [], "espera": 60}]


def test_cli_erro_na_grade_codigo_2_com_linha(tmp_path):
    codigo, saida, erro = rodar(tmp_path, ["A: 07:00", "# ok", "B: 07:00 24:00"], "--agora", "07:00")
    assert codigo == 2 and saida == ""
    assert "linha 3" in erro


@pytest.mark.parametrize("args, canc", [
    (("--agora", "7h00"), None),
    (("--agora", "07:00", "--n", "-1"), None),
    (("--agora", "07:00", "--janela", "06:00/07:00"), None),
    (("--agora", "07:00"), ["A 07:00", "B"]),
])
def test_cli_parametros_invalidos_codigo_2(tmp_path, args, canc):
    codigo, saida, erro = rodar(tmp_path, ["A: 07:00"], *args, cancelamentos=canc)
    assert codigo == 2 and saida == "" and erro.strip()


def test_cli_arquivo_inexistente(tmp_path):
    r = subprocess.run([sys.executable, os.path.join(RAIZ, "painel.py"), str(tmp_path / "nao.txt"), "--agora", "07:00"],
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 2 and r.stdout == ""
