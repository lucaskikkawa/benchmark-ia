import dataclasses
import json
import os
import subprocess
import sys

import pytest

from corrida import importacao
from corrida import modelo
from corrida import prova
from corrida import relatorio

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAB = "numero;nome;nascimento;sexo"


def rodar(tmp_path, inscricoes, eventos, *args, bom=False):
    (tmp_path / "i.csv").write_bytes((("﻿" if bom else "") + "\n".join(inscricoes) + "\n").encode("utf-8"))
    (tmp_path / "e.txt").write_text("\n".join(eventos) + "\n", encoding="utf-8")
    r = subprocess.run([sys.executable, "-m", "corrida", str(tmp_path / "i.csv"), str(tmp_path / "e.txt"), *args],
                       capture_output=True, text=True, encoding="utf-8", cwd=RAIZ, timeout=60)
    return r.returncode, r.stdout, r.stderr


def item(pos, numero, nome, cat, tempo):
    return {"posicao": pos, "numero": numero, "nome": nome, "categoria": cat, "tempo": tempo}


def nada():
    return {"sem_chegada": [], "desclassificados": [], "acima_do_limite": []}


INSCRITOS = [CAB, "1;Ana Souza;1990;F", "2;Bia Lima;1985;f", "3;Caio Reis;2008;M", "4;Davi Melo;1960;M",
             "5;Eva Rocha;1994;F"]


# ------------------------------------------------------------ etapas isoladas

def test_ler_tempo_validos_e_invalidos():
    assert modelo.ler_tempo("75:00") == 4500
    assert modelo.ler_tempo(" 1:05:09 ") == 3909
    assert modelo.ler_tempo("0:00:00") == 0
    assert modelo.ler_tempo("00:59") == 59
    for ruim in ("1:5:09", "12:60", "-1:00", "1:00:00:00", "", "abc", "1:60:00", "٣:00", "10:5"):
        with pytest.raises(ValueError):
            modelo.ler_tempo(ruim)


def test_formatar_tempo():
    assert modelo.formatar_tempo(3909) == "1:05:09"
    assert modelo.formatar_tempo(59) == "0:00:59"
    assert modelo.formatar_tempo(36000) == "10:00:00"
    with pytest.raises(ValueError):
        modelo.formatar_tempo(-1)


def test_atleta_normaliza_valida_e_e_imutavel():
    a = modelo.Atleta(7, "  Ana \t  Maria ", 1990, "F")
    assert a.nome == "Ana Maria"
    with pytest.raises(dataclasses.FrozenInstanceError):
        a.nome = "x"
    for args in ((1, "Ana", 1990, "f"), (1, "  ", 1990, "F"), (0, "Ana", 1990, "F"), (-3, "Ana", 1990, "M")):
        with pytest.raises(ValueError):
            modelo.Atleta(*args)


def test_categoria_bordas():
    f = lambda ano: modelo.Atleta(1, "X", ano, "F")
    assert [modelo.categoria(f(2024 - idade), 2024) for idade in (17, 18, 29, 30, 39, 40, 49, 50, 59, 60, 85)] == [
        "FSUB18", "F18-29", "F18-29", "F30-39", "F30-39", "F40-49", "F40-49", "F50-59", "F50-59", "F60+", "F60+"]
    assert modelo.categoria(modelo.Atleta(2, "Y", 2010, "M"), 2024) == "MSUB18"


def test_prova_erros_nao_mudam_estado():
    p = prova.Prova(2024)
    p.inscrever(modelo.Atleta(1, "Ana", 1990, "F"))
    p.inscrever(modelo.Atleta(2, "Bia", 1990, "F"))
    with pytest.raises(ValueError):
        p.inscrever(modelo.Atleta(1, "Outra", 1980, "F"))
    p.registrar_chegada(1, "40:00")
    for chamada in (lambda: p.registrar_chegada(1, "30:00"), lambda: p.registrar_chegada(9, "30:00"),
                    lambda: p.registrar_chegada(2, "3:0"), lambda: p.penalizar(1, 0),
                    lambda: p.penalizar(9, 5), lambda: p.desclassificar(9)):
        with pytest.raises(ValueError):
            chamada()
    p.desclassificar(2)
    with pytest.raises(ValueError):
        p.desclassificar(2)
    with pytest.raises(ValueError):
        p.registrar_chegada(2, "35:00")
    assert [(pos, a.numero, t) for pos, a, t in p.classificacao()] == [(1, 1, "0:40:00")]
    with pytest.raises(ValueError):
        prova.Prova(2024, "1:5:00")


def test_prova_situacao_prioridade_e_limite_inclusivo():
    p = prova.Prova(2024, "1:00:00")
    for n in range(1, 6):
        p.inscrever(modelo.Atleta(n, f"A{n}", 1990, "M"))
    p.registrar_chegada(1, "60:00")
    p.registrar_chegada(2, "59:59")
    p.penalizar(2, 2)
    p.desclassificar(3)
    p.registrar_chegada(4, "50:00")
    p.desclassificar(4)
    assert [p.situacao(n) for n in range(1, 6)] == [
        "classificado", "acima_do_limite", "desclassificado", "desclassificado", "sem_chegada"]
    assert p.atletas()[0].numero == 1 and len(p.atletas()) == 5


def test_prova_classificacao_empates_penalidade_e_categoria():
    p = prova.Prova(2024)
    dados = [(5, "Eva", 1994, "F", "40:00"), (2, "Bia", 1985, "F", "0:39:30"), (3, "Cid", 1992, "M", "39:00"),
             (1, "Ana", 1990, "F", "39:30"), (4, "Dora", 1988, "F", "45:00")]
    for numero, nome, ano, sexo, tempo in dados:
        p.inscrever(modelo.Atleta(numero, nome, ano, sexo))
        p.registrar_chegada(numero, tempo)
    p.penalizar(3, 30)
    p.penalizar(4, 10)
    p.penalizar(4, 20)
    assert [(pos, a.numero, t) for pos, a, t in p.classificacao()] == [
        (1, 1, "0:39:30"), (1, 2, "0:39:30"), (1, 3, "0:39:30"), (4, 5, "0:40:00"), (5, 4, "0:45:30")]
    assert [(pos, a.numero) for pos, a, _ in p.classificacao(" f30-39 ")] == [(1, 1), (1, 2), (3, 5), (4, 4)]
    assert p.classificacao("M18-29") == []


def test_ler_inscricoes_colunas_e_normalizacao():
    linhas = ["Sexo; NOME ;extra;Numero;nascimento", "f;  Ana   Souza ;x;10;1990", "", "M;Caio;y;3;2008"]
    assert importacao.ler_inscricoes(linhas) == [modelo.Atleta(10, "Ana Souza", 1990, "F"), modelo.Atleta(3, "Caio", 2008, "M")]


def test_ler_inscricoes_erros_com_linha():
    casos = [
        (["numero;nome;sexo", "1;Ana;F"], 1),
        ([CAB, "1;Ana;1990;F", "2;Bia;1990;X"], 3),
        ([CAB, "1;Ana;1990;F", "", "1;Bia;1991;F"], 4),
        ([CAB, "-1;Ana;1990;F"], 2),
        ([CAB, "1;Ana;19 90;F"], 2),
        ([CAB, "1;   ;1990;F"], 2),
        ([CAB, "1;Ana;1990"], 2),
    ]
    for linhas, numero in casos:
        with pytest.raises(importacao.ErroImportacao) as e:
            importacao.ler_inscricoes(linhas)
        assert e.value.linha == numero, linhas
        assert f"linha {numero}" in str(e.value) and isinstance(e.value, ValueError)


def test_aplicar_eventos_pula_rejeitados_e_continua():
    p = prova.Prova(2024)
    for n in (1, 2, 3):
        p.inscrever(modelo.Atleta(n, f"A{n}", 1990, "F"))
    eventos = ["# largada 7h", "chegada 1 40:00", "CHEGADA 2\t41:00  # sprint", "CHEGADA 1 39:00", "", "dq 3",
               "CHEGADA 3 38:00", "PENALIDADE 2 -5", "Penalidade 2 90", "CHEGADA 9 30:00", "VOO 1", "DQ", "DQ 3"]
    assert importacao.aplicar_eventos(p, eventos) == [4, 7, 8, 10, 11, 12, 13]
    assert [(a.numero, t) for _, a, t in p.classificacao()] == [(1, "0:40:00"), (2, "0:42:30")]
    assert p.situacao(3) == "desclassificado"


def test_gerar_relatorio_de_prova_montada():
    p = prova.Prova(2024, "50:00")
    for a in (modelo.Atleta(1, "Ana", 1990, "F"), modelo.Atleta(2, "Bia", 1980, "F"), modelo.Atleta(3, "Cid", 1990, "M"),
              modelo.Atleta(4, "Dan", 1990, "M"), modelo.Atleta(5, "Eva", 1991, "F"), modelo.Atleta(6, "Fred", 2000, "M")):
        p.inscrever(a)
    p.registrar_chegada(1, "45:00")
    p.registrar_chegada(2, "44:00")
    p.registrar_chegada(3, "45:00")
    p.registrar_chegada(5, "49:00")
    p.penalizar(5, 61)
    p.desclassificar(6)
    assert relatorio.gerar_relatorio(p, [3, 9]) == {
        "ano": 2024,
        "geral": [item(1, 2, "Bia", "F40-49", "0:44:00"), item(2, 1, "Ana", "F30-39", "0:45:00"),
                  item(2, 3, "Cid", "M30-39", "0:45:00")],
        "categorias": {"F30-39": [item(1, 1, "Ana", "F30-39", "0:45:00")],
                       "F40-49": [item(1, 2, "Bia", "F40-49", "0:44:00")],
                       "M30-39": [item(1, 3, "Cid", "M30-39", "0:45:00")]},
        "nao_classificados": {"sem_chegada": [4], "desclassificados": [6], "acima_do_limite": [5]},
        "eventos_rejeitados": [3, 9],
    }


def test_api_do_pacote():
    import corrida
    from corrida import Atleta as A, Prova as P, aplicar_eventos as ae, gerar_relatorio as gr
    assert A is modelo.Atleta and P is prova.Prova and ae is importacao.aplicar_eventos and gr is relatorio.gerar_relatorio
    assert set(corrida.__all__) >= {"ler_tempo", "formatar_tempo", "Atleta", "categoria", "Prova",
                                    "ErroImportacao", "ler_inscricoes", "aplicar_eventos", "gerar_relatorio"}


# ------------------------------------------------------------ integração (python -m corrida)

def test_cli_fluxo_completo(tmp_path):
    eventos = ["CHEGADA 2 38:10", "CHEGADA 1 0:38:10", "CHEGADA 5 41:00", "CHEGADA 3 35:00", "PENALIDADE 3 200"]
    codigo, saida, erro = rodar(tmp_path, INSCRITOS, eventos, "--ano", "2024")
    assert codigo == 0, erro
    assert json.loads(saida) == {
        "ano": 2024,
        "geral": [item(1, 1, "Ana Souza", "F30-39", "0:38:10"), item(1, 2, "Bia Lima", "F30-39", "0:38:10"),
                  item(3, 3, "Caio Reis", "MSUB18", "0:38:20"), item(4, 5, "Eva Rocha", "F30-39", "0:41:00")],
        "categorias": {
            "F30-39": [item(1, 1, "Ana Souza", "F30-39", "0:38:10"), item(1, 2, "Bia Lima", "F30-39", "0:38:10"),
                       item(3, 5, "Eva Rocha", "F30-39", "0:41:00")],
            "MSUB18": [item(1, 3, "Caio Reis", "MSUB18", "0:38:20")],
        },
        "nao_classificados": {"sem_chegada": [4], "desclassificados": [], "acima_do_limite": []},
        "eventos_rejeitados": [],
    }


def test_cli_eventos_rejeitados_codigo_1(tmp_path):
    eventos = ["CHEGADA 1 40:00", "CHEGADA 1 39:00", "CHEGADA 7 30:00", "chegada 2 4O:00", "CHEGADA 2 41:00"]
    codigo, saida, _ = rodar(tmp_path, INSCRITOS, eventos, "--ano", "2024")
    assert codigo == 1
    rel = json.loads(saida)
    assert rel["eventos_rejeitados"] == [2, 3, 4]
    assert [(i["numero"], i["tempo"]) for i in rel["geral"]] == [(1, "0:40:00"), (2, "0:41:00")]


def test_cli_limite_com_penalidade(tmp_path):
    eventos = ["CHEGADA 1 59:00", "PENALIDADE 1 60", "CHEGADA 2 59:00", "PENALIDADE 2 61", "CHEGADA 4 1:10:00"]
    codigo, saida, erro = rodar(tmp_path, INSCRITOS, eventos, "--ano", "2024", "--limite", "1:00:00")
    assert codigo == 0, erro
    rel = json.loads(saida)
    assert [i["numero"] for i in rel["geral"]] == [1]
    assert rel["nao_classificados"] == {"sem_chegada": [3, 5], "desclassificados": [], "acima_do_limite": [2, 4]}


def test_cli_desclassificacao_antes_e_depois_da_chegada(tmp_path):
    eventos = ["DQ 1", "CHEGADA 1 30:00", "CHEGADA 2 31:00", "DQ 2", "CHEGADA 3 32:00", "PENALIDADE 1 10"]
    codigo, saida, _ = rodar(tmp_path, INSCRITOS, eventos, "--ano", "2024")
    rel = json.loads(saida)
    assert codigo == 1 and rel["eventos_rejeitados"] == [2]
    assert rel["nao_classificados"] == {"sem_chegada": [4, 5], "desclassificados": [1, 2], "acima_do_limite": []}
    assert rel["geral"] == [item(1, 3, "Caio Reis", "MSUB18", "0:32:00")]


def test_cli_categorias_e_posicoes_por_categoria(tmp_path):
    inscritos = [CAB, "1;A;1960;M", "2;B;1964;M", "3;C;1990;M", "4;D;1950;m", "5;E;2000;F"]
    eventos = ["CHEGADA 3 30:00", "CHEGADA 1 35:00", "CHEGADA 4 33:00", "CHEGADA 2 35:00", "CHEGADA 5 36:00"]
    codigo, saida, _ = rodar(tmp_path, inscritos, eventos, "--ano", "2024")
    rel = json.loads(saida)
    assert codigo == 0
    assert set(rel["categorias"]) == {"F18-29", "M30-39", "M60+"}
    assert [(i["posicao"], i["numero"]) for i in rel["categorias"]["M60+"]] == [(1, 4), (2, 1), (2, 2)]
    assert [(i["posicao"], i["numero"]) for i in rel["geral"]] == [(1, 3), (2, 4), (3, 1), (3, 2), (5, 5)]


def test_cli_bom_colunas_fora_de_ordem_e_comentarios(tmp_path):
    inscritos = ["Nome;SEXO;Numero;Nascimento;Equipe", "  Lia   Paz ;f;8;1999;X", "Rui;M;9;1999;Y"]
    eventos = ["# largada", "", "chegada\t9\t 25:00", "Chegada 8 0:25:00 # foto", "dq 9 # corte de percurso"]
    codigo, saida, erro = rodar(tmp_path, inscritos, eventos, "--ano", "2024", bom=True)
    assert codigo == 0, erro
    rel = json.loads(saida)
    assert rel["geral"] == [item(1, 8, "Lia Paz", "F18-29", "0:25:00")]
    assert rel["nao_classificados"]["desclassificados"] == [9]


def test_cli_inscricao_invalida_codigo_2_com_linha(tmp_path):
    codigo, saida, erro = rodar(tmp_path, [CAB, "1;Ana;1990;F", "2;Bia;1990;F", "2;Cris;1991;F"], ["CHEGADA 1 30:00"],
                                "--ano", "2024")
    assert codigo == 2 and saida == ""
    assert "linha 4" in erro


def test_cli_arquivo_inexistente_e_limite_invalido(tmp_path):
    codigo, saida, _ = rodar(tmp_path, INSCRITOS, [], "--ano", "2024", "--limite", "1:5:00")
    assert codigo == 2 and saida == ""
    r = subprocess.run([sys.executable, "-m", "corrida", str(tmp_path / "nao.csv"), str(tmp_path / "e.txt"),
                        "--ano", "2024"], capture_output=True, text=True, cwd=RAIZ, timeout=60)
    assert r.returncode == 2 and r.stdout == ""


def test_cli_sem_eventos(tmp_path):
    codigo, saida, erro = rodar(tmp_path, INSCRITOS, ["# nada"], "--ano", "2024")
    assert codigo == 0, erro
    assert json.loads(saida) == {"ano": 2024, "geral": [], "categorias": {},
                                 "nao_classificados": {"sem_chegada": [1, 2, 3, 4, 5], "desclassificados": [],
                                                       "acima_do_limite": []},
                                 "eventos_rejeitados": []}


def test_cli_ano_muda_categorias(tmp_path):
    eventos = ["CHEGADA 3 30:00", "CHEGADA 4 31:00"]
    _, saida, _ = rodar(tmp_path, INSCRITOS, eventos, "--ano", "2026")
    assert [i["categoria"] for i in json.loads(saida)["geral"]] == ["M18-29", "M60+"]
