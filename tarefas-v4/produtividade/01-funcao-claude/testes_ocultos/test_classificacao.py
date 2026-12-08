import json
import os
import subprocess
import sys
from decimal import Decimal

import pytest

import placares
import relatorio
import tabela as tabela_mod

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

TRES_EMPATADOS = [
    ("C", 2, 3, "A"), ("D", 1, 0, "E"), ("B", 3, 2, "E"), ("A", 1, 2, "C"),
    ("A", 3, 1, "E"), ("C", 3, 1, "B"), ("E", 0, 3, "B"),
]


def rodar(tmp_path, partidas, *args, punicoes=None, bom=False):
    arq = tmp_path / "partidas.txt"
    arq.write_bytes((("﻿" if bom else "") + "\n".join(partidas) + "\n").encode("utf-8"))
    extra = list(args)
    if punicoes is not None:
        pun = tmp_path / "punicoes.json"
        pun.write_text(punicoes if isinstance(punicoes, str) else json.dumps(punicoes), encoding="utf-8")
        extra += ["--punicoes", str(pun)]
    return subprocess.run([sys.executable, os.path.join(RAIZ, "cli.py"), str(arq), *extra],
                          capture_output=True, text=True, encoding="utf-8", cwd=str(tmp_path), timeout=60)


def linha(r):
    return (r["time"], r["pontos"], r["jogos"], r["vitorias"], r["empates"], r["derrotas"],
            r["gols_pro"], r["gols_contra"], r["saldo"])


# ---------------------------------------------------------------- etapa 1: placares

def test_placares_formato_normalizacao_e_comentarios():
    linhas = [
        "# rodada 1",
        "  Vila   Nova  2 X 1 Rio Branco  # corrigido",
        "",
        "Caxias 0 x 10 Atlético 1909",
        "Xerém 3   x   3  Vila Nova",
    ]
    assert placares.ler_placares(linhas) == [
        ("Vila Nova", 2, 1, "Rio Branco"),
        ("Caxias", 0, 10, "Atlético 1909"),
        ("Xerém", 3, 3, "Vila Nova"),
    ]
    assert placares.normalizar_nome("  Rio   Branco ") == "Rio Branco"


def test_placares_repetido_vale_ultima_e_ordem_da_ultima_ocorrencia():
    linhas = ["A 1 x 0 B", "C 0 x 0 D", "B 2 x 2 A", "A  3 x 1 B", "C 1 x 0 D"]
    assert placares.ler_placares(linhas) == [("B", 2, 2, "A"), ("A", 3, 1, "B"), ("C", 1, 0, "D")]


def test_placares_adiado_remove_par_e_placar_posterior_volta():
    linhas = ["A 1 x 0 B", "A - x - B", "C - x - D", "E 1 x 1 F", "G 0 x 0 H", "G - x - H", "G 2 x 0 H"]
    assert placares.ler_placares(linhas) == [("E", 1, 1, "F"), ("G", 2, 0, "H")]


ERROS_DE_LINHA = [
    (["# cabeçalho", "", "A 1 x 0 B", "A 1 x - B"], 4),
    (["A 1 x 0 B", "C ٣ x 0 D"], 2),
    (["", "", "Vila  Nova 1 x 1 Vila Nova"], 3),
    (["A 1 x 0 B", "   # só comentário", "A 1 - 0 B"], 3),
    (["A -1 x 0 B"], 1),
]


def test_placares_erro_tem_numero_da_linha():
    for linhas, numero in ERROS_DE_LINHA:
        with pytest.raises(placares.ErroEntrada) as e:
            placares.ler_placares(linhas)
        assert e.value.linha == numero, linhas
        assert isinstance(e.value, ValueError)


def test_punicoes_normaliza_e_soma_chaves():
    assert placares.ler_punicoes({" Vila  Nova": 2, "Vila Nova": 1, "Caxias": 0}) == {"Vila Nova": 3, "Caxias": 0}


def test_punicoes_invalidas():
    for dados in [["A", 1], {"A": True}, {"A": -1}, {"A": 1.0}, {"   ": 1}, {"A": "2"}]:
        with pytest.raises(placares.ErroEntrada) as e:
            placares.ler_punicoes(dados)
        assert e.value.linha is None, dados


# ---------------------------------------------------------------- etapa 2: tabela

def test_tabela_campos_punicao_e_time_sem_jogo():
    jogos = [("Vila Nova", 2, 1, "Rio Branco"), ("Rio Branco", 0, 0, "Caxias")]
    tabela = tabela_mod.montar_tabela(jogos, {"Vila Nova": 5, "Ausente": 3})
    assert [linha(r) for r in tabela] == [
        ("Caxias", 1, 1, 0, 1, 0, 0, 0, 0),
        ("Rio Branco", 1, 2, 0, 1, 1, 1, 2, -1),
        ("Vila Nova", -2, 1, 1, 0, 0, 2, 1, 1),
    ]
    assert set(tabela[0]) == {"time", "pontos", "jogos", "vitorias", "empates", "derrotas",
                              "gols_pro", "gols_contra", "saldo"}


def test_tabela_confronto_direto_entre_tres_empatados():
    tabela = tabela_mod.montar_tabela(TRES_EMPATADOS, {})
    assert [r["time"] for r in tabela] == ["C", "A", "B", "D", "E"]


def test_tabela_confronto_direto_ignora_punicoes_e_desempate_por_nome():
    # A e B empatam nos critérios 1-4 (A com 1 ponto de punição); entre si, 1 x 1.
    jogos = [("A", 1, 1, "B"), ("C", 0, 0, "A"), ("A", 1, 0, "D"), ("B", 1, 0, "E")]
    tabela = tabela_mod.montar_tabela(jogos, {"A": 1})
    assert [r["time"] for r in tabela] == ["A", "B", "C", "D", "E"]
    assert tabela[0]["pontos"] == tabela[1]["pontos"] == 4
    # empate total sem jogo entre eles -> nome (str): "Bahia" < "bahia"
    t2 = tabela_mod.montar_tabela([("bahia", 1, 0, "X"), ("Bahia", 1, 0, "Y")], {})
    assert [r["time"] for r in t2] == ["Bahia", "bahia", "X", "Y"]


# ---------------------------------------------------------------- etapa 3: relatório

def test_aproveitamento_meia_para_longe_do_zero():
    assert relatorio.aproveitamento(2, 1) == Decimal("66.7")
    assert relatorio.aproveitamento(3, 16) == Decimal("6.3")
    assert relatorio.aproveitamento(-3, 16) == Decimal("-6.3")
    assert str(relatorio.aproveitamento(0, 4)) == "0.0"
    assert str(relatorio.aproveitamento(6, 2)) == "100.0"


def test_formas_ordem_da_lista_e_limite():
    jogos = [("A", 1, 0, "B"), ("B", 1, 1, "A"), ("A", 0, 2, "C"), ("C", 1, 0, "B"),
             ("A", 3, 0, "D"), ("D", 1, 1, "A"), ("A", 2, 1, "E")]
    f = relatorio.formas(jogos)
    assert f["A"] == "EDVEV"
    assert f["B"] == "DED"
    assert relatorio.formas(jogos, limite=2)["A"] == "EV"


def test_relatorio_nao_reordena_e_zona_de_rebaixamento():
    nomes = ["Z", "Y", "X", "W", "V"]
    tabela = [{"time": t, "pontos": 1, "jogos": 1, "vitorias": 0, "empates": 1, "derrotas": 0,
               "gols_pro": 0, "gols_contra": 0, "saldo": 0} for t in nomes]
    jogos = [("Z", 0, 0, "Y"), ("X", 0, 0, "W"), ("V", 0, 0, "Q")]
    rel = relatorio.gerar_relatorio(tabela, jogos)
    assert [i["time"] for i in rel["classificacao"]] == nomes
    assert [i["posicao"] for i in rel["classificacao"]] == [1, 2, 3, 4, 5]
    assert rel["lider"] == "Z" and rel["rebaixados"] == ["W", "V"] and rel["total_jogos"] == 3
    assert rel["classificacao"][0]["aproveitamento"] == "33.3" and rel["classificacao"][0]["forma"] == "E"
    assert relatorio.gerar_relatorio(tabela[:4], jogos)["rebaixados"] == []
    assert relatorio.gerar_relatorio(tabela, jogos, rebaixados=0)["rebaixados"] == []
    assert relatorio.gerar_relatorio(tabela, jogos, rebaixados=1)["rebaixados"] == ["V"]
    vazio = relatorio.gerar_relatorio([], [])
    assert vazio == {"classificacao": [], "lider": None, "rebaixados": [], "total_jogos": 0}


def test_relatorio_rebaixados_invalido():
    for valor in (-1, True, 1.0):
        with pytest.raises(ValueError):
            relatorio.gerar_relatorio([], [], rebaixados=valor)


def test_csv_virgula_decimal_e_cabecalho():
    rel = {"classificacao": [
        {"posicao": 1, "time": "Vila Nova", "pontos": 3, "jogos": 1, "vitorias": 1, "saldo": 1,
         "aproveitamento": "100.0", "forma": "V"},
        {"posicao": 2, "time": "Rio Branco", "pontos": -1, "jogos": 3, "vitorias": 0, "saldo": -4,
         "aproveitamento": "-11.1", "forma": "DED"},
    ], "lider": "Vila Nova", "rebaixados": [], "total_jogos": 2}
    assert relatorio.para_csv(rel) == (
        "posicao;time;pontos;jogos;vitorias;saldo;aproveitamento;forma\n"
        "1;Vila Nova;3;1;1;1;100,0;V\n"
        "2;Rio Branco;-1;3;0;-4;-11,1;DED\n"
    )


# ---------------------------------------------------------------- integração (CLI)

def test_cli_json_completo_com_bom_comentarios_repetido_e_adiado(tmp_path):
    partidas = [
        "# rodada 1",
        "Vila Nova 2 x 1 Rio Branco",
        "Rio Branco 0 x 0 Caxias",
        "Caxias - x - Vila Nova   # chuva",
        "Vila  Nova 0 x 3 Rio Branco",
        "Rio Branco 1 X 0 Caxias  # placar corrigido",
    ]
    r = rodar(tmp_path, partidas, bom=True)
    assert r.returncode == 0, r.stderr
    rel = json.loads(r.stdout)
    assert rel == {
        "classificacao": [
            {"posicao": 1, "time": "Rio Branco", "pontos": 6, "jogos": 2, "vitorias": 2, "saldo": 4,
             "aproveitamento": "100.0", "forma": "VV"},
            {"posicao": 2, "time": "Caxias", "pontos": 0, "jogos": 1, "vitorias": 0, "saldo": -1,
             "aproveitamento": "0.0", "forma": "D"},
            {"posicao": 3, "time": "Vila Nova", "pontos": 0, "jogos": 1, "vitorias": 0, "saldo": -3,
             "aproveitamento": "0.0", "forma": "D"},
        ],
        "lider": "Rio Branco", "rebaixados": [], "total_jogos": 2,
    }


def test_cli_ordem_dos_jogos_define_forma(tmp_path):
    # o par A->B reaparece por último: a forma usa a ordem da última ocorrência.
    partidas = ["A 0 x 1 B", "A 2 x 0 C", "A 1 x 1 B"]
    rel = json.loads(rodar(tmp_path, partidas).stdout)
    formas_cli = {i["time"]: i["forma"] for i in rel["classificacao"]}
    assert formas_cli == {"A": "VE", "B": "E", "C": "D"}
    assert rel["total_jogos"] == 2


def test_cli_punicoes_normalizadas_somadas_mudam_lider(tmp_path):
    partidas = ["Vila Nova 2 x 0 Caxias", "Caxias 1 x 0 Rio Branco", "Rio Branco 0 x 1 Vila Nova"]
    r = rodar(tmp_path, partidas, punicoes={"Vila  Nova ": 2, "Vila Nova": 2, "Inexistente": 9})
    assert r.returncode == 0, r.stderr
    rel = json.loads(r.stdout)
    assert rel["lider"] == "Caxias"
    assert [(i["time"], i["pontos"], i["aproveitamento"]) for i in rel["classificacao"]] == [
        ("Caxias", 3, "50.0"), ("Vila Nova", 2, "33.3"), ("Rio Branco", 0, "0.0")]


def test_cli_tres_empatados_csv_e_rebaixamento(tmp_path):
    partidas = [f"{m} {gm} x {gv} {v}" for m, gm, gv, v in TRES_EMPATADOS]
    r = rodar(tmp_path, partidas, "--formato", "csv", "--rebaixados", "1")
    assert r.returncode == 0, r.stderr
    linhas = r.stdout.splitlines()
    assert linhas[0] == "posicao;time;pontos;jogos;vitorias;saldo;aproveitamento;forma"
    assert [l.split(";")[1] for l in linhas[1:]] == ["C", "A", "B", "D", "E"]
    assert linhas[1] == "1;C;6;3;2;2;66,7;DVV"
    assert linhas[5] == "5;E;0;4;0;-7;0,0;DDDD"


def test_cli_saida_em_arquivo_stdout_vazio(tmp_path):
    destino = tmp_path / "rel.csv"
    r = rodar(tmp_path, ["A 1 x 0 B"], "--formato", "csv", "--saida", str(destino))
    assert r.returncode == 0, r.stderr
    assert r.stdout == ""
    assert destino.read_text(encoding="utf-8") == (
        "posicao;time;pontos;jogos;vitorias;saldo;aproveitamento;forma\n"
        "1;A;3;1;1;1;100,0;V\n2;B;0;1;0;-1;0,0;D\n")


def test_cli_erro_de_linha_codigo_2_com_numero_e_sem_saida(tmp_path):
    destino = tmp_path / "rel.json"
    partidas = ["# cab", "A 1 x 0 B", "", "C 2 x 2 D", "C 2 x 2 C"]
    r = rodar(tmp_path, partidas, "--saida", str(destino))
    assert r.returncode == 2
    assert r.stdout == ""
    assert "linha 5" in r.stderr
    assert not destino.exists()


@pytest.mark.parametrize("punicoes", ["{nao e json", "[1, 2]", '{"A": -2}', '{"A": true}'])
def test_cli_punicoes_invalidas_codigo_2(tmp_path, punicoes):
    destino = tmp_path / "rel.json"
    r = rodar(tmp_path, ["A 1 x 0 B"], "--saida", str(destino), punicoes=punicoes)
    assert r.returncode == 2
    assert r.stdout == "" and r.stderr.strip()
    assert not destino.exists()


def test_cli_arquivo_inexistente_e_rebaixados_negativo(tmp_path):
    r = subprocess.run([sys.executable, os.path.join(RAIZ, "cli.py"), str(tmp_path / "nao.txt")],
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 2 and r.stdout == ""
    r2 = rodar(tmp_path, ["A 1 x 0 B"], "--rebaixados", "-1")
    assert r2.returncode == 2 and r2.stdout == ""


def test_cli_so_comentarios_relatorio_vazio(tmp_path):
    r = rodar(tmp_path, ["# nada", "   ", "A - x - B"])
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == {"classificacao": [], "lider": None, "rebaixados": [], "total_jogos": 0}


def test_executar_campeonato_de_seis_times(tmp_path):
    import cli
    linhas = ["A 2 x 0 B", "C 1 x 1 D", "E 0 x 3 F", "B 1 x 0 C", "D 2 x 2 E", "F 0 x 1 A",
              "A 1 x 1 C", "B 0 x 0 D", "E 2 x 1 A  # zebra", "F 4 x 0 B"]
    arq = tmp_path / "p.txt"
    arq.write_text("\n".join(linhas), encoding="utf-8")
    pun = tmp_path / "pun.json"
    pun.write_text('{"F": 4}', encoding="utf-8")
    rel = cli.executar(str(arq), str(pun), 2)
    ordem = [i["time"] for i in rel["classificacao"]]
    assert ordem == ["A", "E", "B", "D", "F", "C"]
    assert rel["rebaixados"] == ["F", "C"]
    assert rel["lider"] == "A" and rel["total_jogos"] == 10
    assert {i["time"]: i["forma"] for i in rel["classificacao"]}["A"] == "VVED"
