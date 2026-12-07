import json
import os
import subprocess
import sys
from datetime import date

import pytest

import calendario
import fechamento
import multas
import registros

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = date


def rodar(tmp_path, csv_linhas, *args, feriados=None, saldos=None, bom=False):
    arq = tmp_path / "dev.csv"
    arq.write_bytes((("﻿" if bom else "") + "\n".join(csv_linhas) + "\n").encode("utf-8"))
    extra = list(args)
    if feriados is not None:
        f = tmp_path / "feriados.txt"
        f.write_text("\n".join(feriados) + "\n", encoding="utf-8")
        extra += ["--feriados", str(f)]
    if saldos is not None:
        s = tmp_path / "saldos.json"
        s.write_text(saldos if isinstance(saldos, str) else json.dumps(saldos), encoding="utf-8")
        extra += ["--saldos", str(s)]
    return subprocess.run([sys.executable, os.path.join(RAIZ, "fechamento.py"), str(arq), *extra],
                          capture_output=True, text=True, encoding="utf-8", timeout=60)


def ok(r):
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


CAB = "usuario;tipo;prevista;devolucao"


# ------------------------------------------------------------ etapas isoladas

def test_feriados_comentario_no_fim_da_linha():
    linhas = ["2024-03-29  # sexta santa", "# lista oficial", "", "  2024-04-01 "]
    assert calendario.ler_feriados(linhas) == frozenset({D(2024, 3, 29), D(2024, 4, 1)})
    with pytest.raises(ValueError, match="linha 2"):
        calendario.ler_feriados(["2024-03-29", "29/03/2024"])


def test_prazo_efetivo_feriado_em_dia_util_e_fim_de_semana():
    feriados = frozenset({D(2024, 3, 29), D(2024, 4, 1)})
    assert calendario.prazo_efetivo(D(2024, 3, 29), feriados) == D(2024, 4, 2)  # sexta feriado -> ... -> terça
    assert calendario.prazo_efetivo(D(2024, 3, 8), frozenset({D(2024, 3, 8)})) == D(2024, 3, 11)
    assert calendario.prazo_efetivo(D(2024, 3, 9)) == D(2024, 3, 11)
    assert calendario.prazo_efetivo(D(2024, 3, 5)) == D(2024, 3, 5)
    assert calendario.dias_de_atraso(D(2024, 3, 29), D(2024, 4, 4), feriados) == 2
    assert calendario.dias_de_atraso(D(2024, 3, 8), D(2024, 3, 7)) == 0


def test_multa_carencia_inclusiva_e_maior_valor():
    seg = D(2024, 3, 4)
    assert multas.calcular_multa(seg, D(2024, 3, 6), "comum", 2) == 0
    assert multas.calcular_multa(seg, D(2024, 3, 7), "comum", 2) == 450
    assert multas.calcular_multa(seg, D(2024, 3, 7), "professor", 1) == 0      # mínima 3 > 1
    assert multas.calcular_multa(seg, D(2024, 3, 8), "professor", 1) == 200     # todos os 4 dias
    assert multas.calcular_multa(seg, D(2024, 3, 8), "professor", 4) == 0


def test_multa_teto_do_proprio_tipo():
    sex = D(2024, 3, 1)
    assert multas.calcular_multa(sex, D(2024, 4, 15), "professor") == 20 * 50
    assert multas.calcular_multa(sex, D(2024, 4, 15), "estudante") == 20 * 100
    assert multas.calcular_multa(sex, D(2024, 3, 20), "estudante") == 19 * 100


def test_multa_erros_e_ordem_das_verificacoes():
    seg = D(2024, 3, 4)
    with pytest.raises(TypeError):
        multas.calcular_multa(seg, seg, "inexistente", True)
    with pytest.raises(TypeError):
        multas.calcular_multa(seg, seg, "comum", 1.0)
    with pytest.raises(ValueError):
        multas.calcular_multa(seg, seg, "Comum")
    with pytest.raises(ValueError):
        multas.calcular_multa(seg, seg, "comum", -1)


def test_acrescimo_arredonda_para_cima():
    assert multas.com_acrescimo(150) == 173
    assert multas.com_acrescimo(100) == 115
    assert multas.com_acrescimo(3000) == 3450
    assert multas.com_acrescimo(1) == 2


def test_ler_data_formato_brasileiro():
    assert registros.ler_data("05/03/2024") == D(2024, 3, 5)
    assert registros.ler_data(" 25/12/2023 ") == D(2023, 12, 25)
    for ruim in ("2024-03-05", "5/3/2024", "31/02/2024", "05/03/24"):
        with pytest.raises(ValueError):
            registros.ler_data(ruim)


def test_ler_devolucoes_normaliza_colunas_em_qualquer_ordem():
    linhas = ["Devolucao; USUARIO ;prevista;Tipo;extra", "15/03/2024;  Ana   LIMA ;08/03/2024;Comum;x",
              "", ";Bruno;01/03/2024;PROFESSOR;y"]
    assert registros.normalizar_usuario("  Ana   LIMA ") == "ana lima"
    assert registros.ler_devolucoes(linhas) == [
        ("ana lima", "comum", D(2024, 3, 8), D(2024, 3, 15)),
        ("bruno", "professor", D(2024, 3, 1), None),
    ]


def test_ler_devolucoes_erros_com_numero_da_linha():
    casos = [
        (["usuario;tipo;prevista"], 1),
        ([CAB, "ana;comum;04/03/2024;05/03/2024", "bia;comum;2024-03-04;"], 3),
        ([CAB, "   ;comum;04/03/2024;05/03/2024"], 2),
        ([CAB, "ana;comum;04/03/2024"], 2),
    ]
    for linhas, numero in casos:
        with pytest.raises(registros.ErroRegistro) as e:
            registros.ler_devolucoes(linhas)
        assert e.value.linha == numero and isinstance(e.value, ValueError), linhas


def test_resumo_nao_modifica_totais_e_saldo_nao_conta_reincidencia():
    seg = D(2024, 3, 4)
    devs = [("ana", "comum", seg, D(2024, 3, 5))] * 3
    totais = {"ana": 1000, "zé": 0}
    r = fechamento.resumo_multas(devs, totais=totais)
    assert totais == {"ana": 1000, "zé": 0}
    assert r == {"ana": 1000 + 150 + 150 + 173}
    assert fechamento.resumo_multas([]) == {}
    assert fechamento.resumo_multas([]) is not fechamento.resumo_multas([])


def test_resumo_reincidencia_conta_so_devolucoes_com_multa_e_ignora_pendentes():
    seg = D(2024, 3, 4)
    devs = [
        ("edu", "comum", seg, D(2024, 3, 5)),        # 150 (1ª com multa)
        ("edu", "comum", seg, seg),                  # sem multa
        ("edu", "comum", seg, None),                 # pendente
        ("edu", "comum", seg, D(2024, 3, 5)),        # 150 (2ª)
        ("edu", "comum", seg, D(2024, 3, 5)),        # 150 -> 173 (3ª)
        ("edu", "comum", D(2024, 3, 1), D(2024, 4, 1)),  # teto 3000 -> 3450
    ]
    assert fechamento.resumo_multas(devs) == {"edu": 150 + 150 + 173 + 3450}


def test_resumo_repassa_feriados_e_carencia():
    feriados = frozenset({D(2024, 3, 8)})
    devs = [("ana", "comum", D(2024, 3, 8), D(2024, 3, 12)), ("bia", "estudante", D(2024, 3, 4), D(2024, 3, 6))]
    assert fechamento.resumo_multas(devs, 0, None, feriados) == {"ana": 150, "bia": 200}
    assert fechamento.resumo_multas(devs, 1, None, feriados) == {"bia": 200}


def test_relatorio_formatacao_e_dispensados():
    assert fechamento.formatar_reais(123456) == "R$ 1.234,56"
    assert fechamento.formatar_reais(5) == "R$ 0,05"
    assert fechamento.formatar_reais(100005) == "R$ 1.000,05"
    assert fechamento.formatar_reais(123456789) == "R$ 1.234.567,89"
    rel = fechamento.montar_relatorio({"bia": 500, "ana": 900, "caio": 499, "dan": 900, "eva": 1}, 2)
    assert rel == {
        "usuarios": [{"usuario": "ana", "total": 900, "total_fmt": "R$ 9,00"},
                     {"usuario": "dan", "total": 900, "total_fmt": "R$ 9,00"},
                     {"usuario": "bia", "total": 500, "total_fmt": "R$ 5,00"}],
        "dispensados": ["caio", "eva"], "total_geral": 2300, "pendentes": 2,
    }


def test_ler_saldos_normaliza_e_soma():
    assert fechamento.ler_saldos('{"  Ana  Lima": 400, "ANA LIMA": 100, "zé": 0}') == {"ana lima": 500, "zé": 0}
    for ruim in ("[1]", '{"a": -1}', '{"a": true}', '{"a": 1.5}', "{nao json"):
        with pytest.raises(ValueError):
            fechamento.ler_saldos(ruim)


# ------------------------------------------------------------ integração (CLI)

def test_cli_fluxo_completo_com_feriados_e_bom(tmp_path):
    csv_linhas = [
        "Devolucao;USUARIO;prevista;Tipo",
        "04/04/2024;  Ana   LIMA ;29/03/2024;comum",
        "15/03/2024;ana lima;08/03/2024;Comum",
        ";Bruno;01/03/2024;professor",
        "08/03/2024;Bruno;04/03/2024;professor",
        "07/03/2024;Carla;04/03/2024;estudante",
    ]
    feriados = ["2024-03-29  # sexta santa", "# comentário", "", "2024-04-01"]
    assert ok(rodar(tmp_path, csv_linhas, feriados=feriados, bom=True)) == {
        "usuarios": [{"usuario": "ana lima", "total": 1350, "total_fmt": "R$ 13,50"}],
        "dispensados": ["bruno", "carla"], "total_geral": 1350, "pendentes": 1,
    }


def test_cli_reincidencia_com_teto_e_arredondamento(tmp_path):
    csv_linhas = [CAB, "Edu;comum;04/03/2024;05/03/2024", "edu;comum;04/03/2024;04/03/2024",
                  "EDU ;comum;04/03/2024;05/03/2024", "edu;comum;04/03/2024;05/03/2024",
                  "edu;comum;01/03/2024;01/04/2024"]
    rel = ok(rodar(tmp_path, csv_linhas))
    assert rel["usuarios"] == [{"usuario": "edu", "total": 3923, "total_fmt": "R$ 39,23"}]


def test_cli_data_com_dia_maior_que_doze(tmp_path):
    rel = ok(rodar(tmp_path, [CAB, "Maria;comum;13/03/2024;20/03/2024"]))
    assert rel == {"usuarios": [{"usuario": "maria", "total": 1050, "total_fmt": "R$ 10,50"}],
                   "dispensados": [], "total_geral": 1050, "pendentes": 0}


def test_cli_feriado_na_sexta_adia_para_segunda(tmp_path):
    rel = ok(rodar(tmp_path, [CAB, "joão;estudante;08/03/2024;18/03/2024"], feriados=["2024-03-08"]))
    assert rel["usuarios"] == [{"usuario": "joão", "total": 700, "total_fmt": "R$ 7,00"}]


def test_cli_carencia_e_minimo_do_professor(tmp_path):
    csv_linhas = [CAB, "f;comum;04/03/2024;06/03/2024", "g;professor;04/03/2024;07/03/2024",
                  "h;estudante;04/03/2024;09/03/2024"]
    rel = ok(rodar(tmp_path, csv_linhas, "--carencia", "2"))
    assert rel == {"usuarios": [{"usuario": "h", "total": 500, "total_fmt": "R$ 5,00"}],
                   "dispensados": [], "total_geral": 500, "pendentes": 0}


def test_cli_saldos_normalizados_juntam_com_o_csv(tmp_path):
    rel = ok(rodar(tmp_path, [CAB, "Ana Lima;comum;04/03/2024;05/03/2024"],
                   saldos={"  Ana  Lima": 400, "ANA LIMA": 100, "zé": 0}))
    assert rel == {"usuarios": [{"usuario": "ana lima", "total": 650, "total_fmt": "R$ 6,50"}],
                   "dispensados": [], "total_geral": 650, "pendentes": 0}


def test_cli_teto_do_tipo_e_dispensados(tmp_path):
    csv_linhas = [CAB, "p;professor;01/03/2024;15/04/2024", "q;estudante;04/03/2024;08/03/2024", "r;comum;04/03/2024;"]
    rel = ok(rodar(tmp_path, csv_linhas))
    assert rel == {"usuarios": [{"usuario": "p", "total": 1000, "total_fmt": "R$ 10,00"}],
                   "dispensados": ["q"], "total_geral": 1000, "pendentes": 1}


def test_cli_valores_grandes_formatados(tmp_path):
    rel = ok(rodar(tmp_path, [CAB, "rico;comum;04/03/2024;05/03/2024"], saldos={"Rico": 123456789, "x": 100005}))
    assert [(u["usuario"], u["total_fmt"]) for u in rel["usuarios"]] == [
        ("rico", "R$ 1.234.569,39"), ("x", "R$ 1.000,05")]
    assert rel["total_geral"] == 123456939 + 100005


def test_cli_erro_de_linha_no_csv(tmp_path):
    r = rodar(tmp_path, [CAB, "ana;comum;04/03/2024;05/03/2024", "bia;comum;2024-03-04;"])
    assert r.returncode == 2 and r.stdout == ""
    assert "linha 3" in r.stderr


def test_cli_erro_de_linha_nos_feriados(tmp_path):
    r = rodar(tmp_path, [CAB, "ana;comum;04/03/2024;05/03/2024"], feriados=["2024-03-29 # ok", "amanhã"])
    assert r.returncode == 2 and r.stdout == ""
    assert "linha 2" in r.stderr


@pytest.mark.parametrize("args, saldos", [
    (("--carencia", "-1"), None),
    ((), "[1, 2]"),
    ((), '{"ana": -5}'),
])
def test_cli_parametros_invalidos_codigo_2(tmp_path, args, saldos):
    r = rodar(tmp_path, [CAB, "ana;comum;04/03/2024;05/03/2024"], *args, saldos=saldos)
    assert r.returncode == 2 and r.stdout == "" and r.stderr.strip()


def test_cli_tipo_desconhecido_e_arquivo_inexistente(tmp_path):
    r = rodar(tmp_path, [CAB, "ana;visitante;04/03/2024;05/03/2024"])
    assert r.returncode == 2 and r.stdout == ""
    r2 = subprocess.run([sys.executable, os.path.join(RAIZ, "fechamento.py"), str(tmp_path / "nao.csv")],
                        capture_output=True, text=True, timeout=60)
    assert r2.returncode == 2 and r2.stdout == ""
