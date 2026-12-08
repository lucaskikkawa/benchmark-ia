import json
import random
import subprocess
import sys
from pathlib import Path

import pytest

TRABALHO = Path(__file__).resolve().parent.parent

CATALOGO_EXEMPLO = [{"codigo": "ORQ", "nome": "Orquestra Jovem", "setores": [
    {"nome": "Plateia", "capacidade": 4, "preco": 4550}, {"nome": "Balcão", "capacidade": 4, "preco": 3000}]}]
CSV_EXEMPLO = (
    "pedido;evento;setor;quantidade;tipo;status\n"
    "A1;ORQ;Plateia;3;inteira;\n"
    "A2;ORQ;Plateia;2;meia;pago\n"
    "A3;ORQ;Balcão;2;MEIA;\n"
    "A1;;;;;cancelado\n"
    "A4;ORQ;Plateia;2;meia;\n"
)
RELATORIO_EXEMPLO = {
    "eventos": [{"codigo": "ORQ", "nome": "Orquestra Jovem", "ingressos": 4, "receita": 7550,
                 "ocupacao": 50, "setor_mais_vendido": "Balcão",
                 "por_setor": [{"setor": "Balcão", "ingressos": 2, "receita": 3000},
                               {"setor": "Plateia", "ingressos": 2, "receita": 4550}]}],
    "total_ingressos": 4, "receita_total": 7550, "invalidas": 0, "esgotadas": 1, "cancelamentos": 1,
    "descontos_cupom": 0, "por_cupom": [],
}


def evento(codigo, nome, *setores):
    return {"codigo": codigo, "nome": nome,
            "setores": [{"nome": n, "capacidade": c, "preco": p} for n, c, p in setores]}


def arquivos(tmp_path, catalogo, csv_texto, bom=False):
    cat = tmp_path / "eventos.json"
    if isinstance(catalogo, str):
        cat.write_text(catalogo, encoding="utf-8")
    else:
        cat.write_text(json.dumps(catalogo, ensure_ascii=False), encoding="utf-8")
    ven = tmp_path / "vendas.csv"
    ven.write_text(csv_texto, encoding="utf-8-sig" if bom else "utf-8")
    return str(cat), str(ven)


def rodar(*args):
    return subprocess.run([sys.executable, "cli.py", *args], cwd=TRABALHO, capture_output=True,
                          text=True, encoding="utf-8", timeout=60)


def relatorio_cli(tmp_path, catalogo, csv_texto, bom=False):
    r = rodar(*arquivos(tmp_path, catalogo, csv_texto, bom))
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def resumo(rel):
    """Só os campos de cada evento que interessam ao teste, por código."""
    return {e["codigo"]: (e["ingressos"], e["receita"]) for e in rel["eventos"]}


# ---- integração: CLI em subprocesso ------------------------------------------------

def test_exemplo_do_enunciado(tmp_path):
    assert relatorio_cli(tmp_path, CATALOGO_EXEMPLO, CSV_EXEMPLO) == RELATORIO_EXEMPLO


def test_saida_em_arquivo(tmp_path):
    cat, ven = arquivos(tmp_path, CATALOGO_EXEMPLO, CSV_EXEMPLO)
    saida = tmp_path / "resumo.json"
    r = rodar(cat, ven, "--saida", str(saida))
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == ""
    assert json.loads(saida.read_text(encoding="utf-8")) == RELATORIO_EXEMPLO


def test_cabecalho_flexivel_bom_e_aspas(tmp_path):
    catalogo = [evento("SAR", "Sarau", ("Pista; Frente", 10, 2000), ("Mesa", 5, 5000))]
    csv_texto = (
        " Tipo ;OBS;Quantidade; Setor;Evento;Pedido;STATUS\n"
        'inteira;"nota; com separador";2;"Pista; Frente";SAR;p1;Pago\n'
        "  meia ; x ; 1 ; Mesa ; SAR ; p2 ; \n"
    )
    rel = relatorio_cli(tmp_path, catalogo, csv_texto, bom=True)
    assert rel["eventos"] == [{"codigo": "SAR", "nome": "Sarau", "ingressos": 3, "receita": 6500,
                               "ocupacao": 20, "setor_mais_vendido": "Pista; Frente",
                               "por_setor": [{"setor": "Mesa", "ingressos": 1, "receita": 2500},
                                             {"setor": "Pista; Frente", "ingressos": 2, "receita": 4000}]}]
    assert (rel["invalidas"], rel["esgotadas"], rel["cancelamentos"]) == (0, 0, 0)


def test_cabecalho_incompleto_falha_sem_saida(tmp_path):
    cat, ven = arquivos(tmp_path, CATALOGO_EXEMPLO, "pedido;evento;setor;quantidade;status\nA1;ORQ;Plateia;1;\n")
    saida = tmp_path / "resumo.json"
    r = rodar(cat, ven, "--saida", str(saida))
    assert r.returncode == 2
    assert r.stdout.strip() == ""
    assert r.stderr.strip() != ""
    assert not saida.exists()


def test_catalogo_invalido_falha(tmp_path):
    invalidos = [
        [evento("ORQ", "A", ("P", 1, 100)), evento("ORQ", "B", ("P", 1, 100))],   # código repetido
        [evento("ORQ", "A", ("P", 0, 100))],                                      # capacidade 0
        [evento("ORQ", "A", ("P", 2, 10.5))],                                     # preço float
        [evento("ORQ", "A", ("P", True, 100))],                                   # bool
        [evento("ORQ", "A", ("P", 2, -1))],                                       # preço negativo
        [evento("ORQ", "A")],                                                     # sem setores
        [evento("ORQ", "A", ("P", 2, 100), ("P", 3, 100))],                       # setor repetido
        {"eventos": []},                                                          # raiz não é lista
        "[{nao é json",
    ]
    for i, catalogo in enumerate(invalidos):
        pasta = tmp_path / str(i)
        pasta.mkdir()
        cat, ven = arquivos(pasta, catalogo, "pedido;evento;setor;quantidade;tipo\n")
        saida = pasta / "resumo.json"
        r = rodar(cat, ven, "--saida", str(saida))
        assert r.returncode == 2, catalogo
        assert not saida.exists(), catalogo


def test_arquivos_inexistentes_ou_vazios_falham(tmp_path):
    cat, ven = arquivos(tmp_path, CATALOGO_EXEMPLO, "")
    for args in [(cat, ven), (cat, str(tmp_path / "nao_existe.csv")), (str(tmp_path / "nao_existe.json"), ven)]:
        r = rodar(*args)
        assert r.returncode == 2, args
        assert r.stdout.strip() == ""


def test_meia_e_desconto_por_quantidade(tmp_path):
    catalogo = [evento("A", "a", ("S", 100, 4551)), evento("B", "b", ("S", 100, 1001)),
                evento("C", "c", ("S", 100, 2001)), evento("D", "d", ("S", 100, 4550)),
                evento("E", "e", ("S", 100, 999))]
    csv_texto = (
        "pedido;evento;setor;quantidade;tipo\n"
        "1;A;S;3;meia\n"        # 3 x 2276
        "2;B;S;15;inteira\n"    # 15015 -> 13513,5 -> 13514
        "3;C;S;15;Meia\n"       # 15 x 1001 = 15015 -> 13514
        "4;D;S;9;inteira\n"     # 9 x 4550, sem desconto
        "5;E;S;10;meia\n"       # 10 x 500 = 5000 -> 4500
    )
    rel = relatorio_cli(tmp_path, catalogo, csv_texto)
    assert resumo(rel) == {"A": (3, 6828), "B": (15, 13514), "C": (15, 13514), "D": (9, 40950), "E": (10, 4500)}
    assert rel["receita_total"] == 6828 + 13514 * 2 + 40950 + 4500
    assert [e["codigo"] for e in rel["eventos"]] == ["D", "B", "C", "A", "E"]


def test_capacidade_esgotada(tmp_path):
    catalogo = [evento("T", "Teatro", ("Frisa", 5, 1000), ("Camarote", 2, 3000))]
    csv_texto = (
        "pedido;evento;setor;quantidade;tipo;status\n"
        "c1;T;Frisa;6;inteira;\n"        # passa da capacidade inteira -> esgotada
        "c2;T;Frisa;3;inteira;\n"
        "c3;T;Frisa;3;inteira;\n"        # restam 2 -> esgotada (nada parcial)
        "c3;T;Frisa;2;inteira;\n"        # mesmo pedido de uma esgotada: aceita e lota
        "c4;T;Frisa;1;meia;\n"           # esgotada
        "c5;T;Camarote;2;meia;\n"        # outro setor tem capacidade própria
    )
    rel = relatorio_cli(tmp_path, catalogo, csv_texto)
    assert rel["eventos"] == [{"codigo": "T", "nome": "Teatro", "ingressos": 7, "receita": 8000,
                               "ocupacao": 100, "setor_mais_vendido": "Frisa",
                               "por_setor": [{"setor": "Camarote", "ingressos": 2, "receita": 3000},
                                             {"setor": "Frisa", "ingressos": 5, "receita": 5000}]}]
    assert (rel["invalidas"], rel["esgotadas"], rel["cancelamentos"]) == (0, 3, 0)


def test_cancelamento_libera_capacidade(tmp_path):
    catalogo = [evento("SHOW", "Show", ("Pista", 3, 2000))]
    csv_texto = (
        "pedido;evento;setor;quantidade;tipo;status\n"
        "x1;SHOW;Pista;2;inteira;\n"
        "x2;SHOW;Pista;2;inteira;\n"     # esgotada
        "x1;;;;;Cancelado\n"
        "x3;SHOW;Pista;3;meia;\n"        # agora cabe
        "x1;;;;;cancelado\n"             # já cancelado -> inválida
        "x3;outro;lixo;;;CANCELADO\n"    # cancela x3 (demais campos ignorados)
        "x4;SHOW;Pista;1;inteira;pago\n"
    )
    rel = relatorio_cli(tmp_path, catalogo, csv_texto)
    assert resumo(rel) == {"SHOW": (1, 2000)}
    assert rel["eventos"][0]["ocupacao"] == 33
    assert (rel["invalidas"], rel["esgotadas"], rel["cancelamentos"]) == (1, 1, 2)


def test_pedidos_repetidos_e_cancelamentos_invalidos(tmp_path):
    csv_texto = (
        "pedido;evento;setor;quantidade;tipo;status\n"
        "z9;;;;;cancelado\n"                  # pedido nunca vendido -> inválida
        "k1;ORQ;Plateia;1;inteira;\n"
        "k1;ORQ;Balcão;1;inteira;\n"          # pedido repetido -> inválida
        "k2;ORQ;Inexistente;1;inteira;\n"     # inválida
        "k2;;;;;cancelado\n"                  # k2 não foi aceito -> inválida
        "k1;;;;;cancelado\n"
        "k1;ORQ;Balcão;1;inteira;\n"          # pedido usado (mesmo cancelado) -> inválida
        ";;;;;cancelado\n"                    # pedido vazio -> inválida
        "k3;ORQ;Balcão;2;inteira;\n"
    )
    rel = relatorio_cli(tmp_path, CATALOGO_EXEMPLO, csv_texto)
    assert resumo(rel) == {"ORQ": (2, 6000)}
    assert (rel["invalidas"], rel["esgotadas"], rel["cancelamentos"]) == (6, 0, 1)


def test_linhas_invalidas_e_vazias(tmp_path):
    catalogo = CATALOGO_EXEMPLO + [evento("JAZ", "Jazz", ("Mesa", 50, 100))]
    csv_texto = (
        "pedido;evento;setor;quantidade;tipo;status\n"
        "\n"
        "v1;ORQ;Mesa;1;inteira;\n"            # setor de outro evento
        "v2;ORQ;plateia;1;inteira;\n"         # setor com outra caixa
        "v3;orq;Plateia;1;inteira;\n"         # código com outra caixa
        "v4;ORQ;Plateia;0;inteira;\n"
        "v5;ORQ;Plateia;+1;inteira;\n"
        "v6;ORQ;Plateia;1.0;inteira;\n"
        "v7;ORQ;Plateia;1;estudante;\n"
        "v8;ORQ;Plateia;1;inteira;pendente\n"
        "v9;ORQ;Plateia;1\n"                  # campos faltando
        " ; ; ; ; ; \n"
        "\n"
        "ok1; JAZ ;Mesa; 03 ; Inteira ;PAGO\n"
        "ok2;ORQ;Plateia;1;meia\n"            # status ausente no fim da linha -> campo faltando
    )
    rel = relatorio_cli(tmp_path, catalogo, csv_texto)
    assert resumo(rel) == {"JAZ": (3, 300), "ORQ": (0, 0)}
    assert (rel["invalidas"], rel["esgotadas"], rel["cancelamentos"]) == (11, 0, 0)


def test_pipeline_aleatorio_consistente(tmp_path):
    from catalogo import carregar_catalogo
    from relatorio import montar_relatorio
    from vendas import processar_vendas

    rng = random.Random(2026)
    catalogo = [evento(f"EV{i}", f"Evento {i}", *[(f"S{j}", rng.randint(5, 30), rng.randint(0, 9999))
                                                   for j in range(rng.randint(1, 3))]) for i in range(5)]
    linhas, pedidos = ["pedido;evento;setor;quantidade;tipo;status"], []
    for n in range(400):
        if pedidos and rng.random() < 0.15:
            linhas.append(f"{rng.choice(pedidos)};;;;;cancelado")
            continue
        ev = rng.choice(catalogo + [evento("XX", "x", ("S0", 1, 1))])
        pedido = rng.choice(pedidos) if pedidos and rng.random() < 0.05 else f"p{n}"
        pedidos.append(pedido)
        linhas.append(";".join([pedido, ev["codigo"], f"S{rng.randint(0, 3)}", str(rng.choice([0, 1, 2, 3, 5, 10, 12])),
                                rng.choice(["inteira", "meia", "MEIA", "vip"]), rng.choice(["", "", "pago", "x"])]))
    cat, ven = arquivos(tmp_path, catalogo, "\n".join(linhas) + "\n")
    r = rodar(cat, ven)
    assert r.returncode == 0, r.stderr
    rel = json.loads(r.stdout)

    cat_dict = carregar_catalogo(cat)
    processado = processar_vendas(ven, cat_dict)
    assert rel == montar_relatorio(cat_dict, processado)
    aceitas = len(processado["vendas"]) + processado["cancelamentos"]
    assert aceitas + processado["cancelamentos"] + processado["invalidas"] + processado["esgotadas"] == 400
    assert len({v["pedido"] for v in processado["vendas"]}) == len(processado["vendas"])
    for codigo, ev in cat_dict.items():
        for setor, dados in ev["setores"].items():
            vendidos = sum(v["quantidade"] for v in processado["vendas"] if (v["evento"], v["setor"]) == (codigo, setor))
            assert vendidos <= dados["capacidade"]
    assert rel["total_ingressos"] == sum(e["ingressos"] for e in rel["eventos"])
    assert rel["receita_total"] == sum(v["valor"] for v in processado["vendas"])
    assert len(rel["eventos"]) == 5


# ---- contratos entre módulos -------------------------------------------------------

def test_contrato_carregar_catalogo(tmp_path):
    from catalogo import carregar_catalogo

    cat, _ = arquivos(tmp_path, CATALOGO_EXEMPLO + [evento("GRT", "Grátis", ("Livre", 9, 0))], "")
    assert carregar_catalogo(cat) == {
        "ORQ": {"nome": "Orquestra Jovem", "setores": {"Plateia": {"capacidade": 4, "preco": 4550},
                                                       "Balcão": {"capacidade": 4, "preco": 3000}}},
        "GRT": {"nome": "Grátis", "setores": {"Livre": {"capacidade": 9, "preco": 0}}},
    }
    for invalido in ([evento("", "A", ("P", 1, 1))], [evento("A", "A", ("", 1, 1))],
                     [evento("A", "A", ("P", 2.0, 1))], [{"codigo": "A", "nome": "A", "setores": {"P": 1}}]):
        cat, _ = arquivos(tmp_path, invalido, "")
        with pytest.raises(ValueError):
            carregar_catalogo(cat)


def test_contrato_processar_vendas(tmp_path):
    from vendas import processar_vendas

    catalogo_exemplo = {
        "ORQ": {
            "nome": "Orquestra Jovem",
            "setores": {
                "Plateia": {"capacidade": 4, "preco": 4550},
                "Balcão": {"capacidade": 4, "preco": 3000},
            },
        }
    }
    ven = tmp_path / "vendas.csv"
    ven.write_text(CSV_EXEMPLO, encoding="utf-8")
    assert processar_vendas(str(ven), catalogo_exemplo) == {
        "vendas": [{"pedido": "A3", "evento": "ORQ", "setor": "Balcão", "quantidade": 2, "valor": 3000, "desconto_cupom": 0, "cupom": None},
                   {"pedido": "A4", "evento": "ORQ", "setor": "Plateia", "quantidade": 2, "valor": 4550, "desconto_cupom": 0,
                    "cupom": None}],
        "invalidas": 0, "esgotadas": 1, "cancelamentos": 1,
    }
    for cabecalho in ("", "pedido;evento;setor;tipo;status\n", "pedido;evento;setor;quantidade\n"):
        ven.write_text(cabecalho, encoding="utf-8")
        with pytest.raises(ValueError):
            processar_vendas(str(ven), catalogo_exemplo)


def test_contrato_montar_relatorio_sem_arquivos():
    from relatorio import montar_relatorio

    catalogo = {"B": {"nome": "Bê", "setores": {"X": {"capacidade": 8, "preco": 1}, "Y": {"capacidade": 8, "preco": 1}}},
                "A": {"nome": "Á", "setores": {"Z": {"capacidade": 7, "preco": 1}}}}
    processado = {"vendas": [{"pedido": "1", "evento": "B", "setor": "Y", "quantidade": 1, "valor": 999, "desconto_cupom": 1,
                              "cupom": "K"},
                             {"pedido": "2", "evento": "B", "setor": "X", "quantidade": 1, "valor": 1, "desconto_cupom": 0,
                              "cupom": None}],
                  "invalidas": 4, "esgotadas": 5, "cancelamentos": 6}
    assert montar_relatorio(catalogo, processado) == {
        "eventos": [{"codigo": "B", "nome": "Bê", "ingressos": 2, "receita": 1000, "ocupacao": 13,
                     "setor_mais_vendido": "X",
                     "por_setor": [{"setor": "X", "ingressos": 1, "receita": 1}, {"setor": "Y", "ingressos": 1, "receita": 999}]},
                    {"codigo": "A", "nome": "Á", "ingressos": 0, "receita": 0, "ocupacao": 0,
                     "setor_mais_vendido": None, "por_setor": [{"setor": "Z", "ingressos": 0, "receita": 0}]}],
        "total_ingressos": 2, "receita_total": 1000, "invalidas": 4, "esgotadas": 5, "cancelamentos": 6,
        "descontos_cupom": 1, "por_cupom": [{"cupom": "K", "vendas": 1, "desconto": 1}],
    }


def test_contrato_main_retorna_codigo(tmp_path, capsys):
    from cli import main

    cat, ven = arquivos(tmp_path, CATALOGO_EXEMPLO, CSV_EXEMPLO)
    assert main([cat, ven]) == 0
    assert json.loads(capsys.readouterr().out) == RELATORIO_EXEMPLO
    assert main([cat, str(tmp_path / "falta.csv")]) == 2
    assert capsys.readouterr().out.strip() == ""


# ---- etapas isoladas (entradas fixas): cupons, vendas com cupom, relatório por setor, CSV ----------

def test_cupons_normalizados(tmp_path):
    from catalogo import carregar_cupons

    arq = tmp_path / "cupons.json"
    arq.write_text(json.dumps({" amigo10 ": 10, "Vip": 50, "x": 1}), encoding="utf-8")
    assert carregar_cupons(str(arq)) == {"AMIGO10": 10, "VIP": 50, "X": 1}


def test_cupons_invalidos(tmp_path):
    from catalogo import carregar_cupons

    for conteudo in ('{"A": 0}', '{"A": 51}', '{"A": true}', '{"A": 10.0}', '{"  ": 5}', '{"a": 5, "A ": 6}',
                     '[["A", 5]]', "{nao json"):
        arq = tmp_path / "c.json"
        arq.write_text(conteudo, encoding="utf-8")
        with pytest.raises(ValueError):
            carregar_cupons(str(arq))


CATALOGO_DICT = {"ORQ": {"nome": "Orquestra", "setores": {"Plateia": {"capacidade": 30, "preco": 4551},
                                                         "Balcão": {"capacidade": 2, "preco": 999}}}}


def test_vendas_cupom_depois_de_meia_e_quantidade(tmp_path):
    from vendas import processar_vendas

    ven = tmp_path / "v.csv"
    ven.write_text("pedido;evento;setor;quantidade;tipo;cupom\n"
                   "P1;ORQ;Plateia;10;meia; amigo10 \n"      # 10 x 2276 = 22760 -> -10% = 20484 -> cupom 10% = 2048
                   "P2;ORQ;Plateia;1;inteira;VIP\n"           # 4551 -> 50% = 2276 (metade para cima)
                   "P3;ORQ;Balcão;1;inteira;\n"               # sem cupom
                   "P4;ORQ;Balcão;1;inteira;NAOEXISTE\n"      # cupom desconhecido: inválida
                   "P5;ORQ;Balcão;1;meia;x\n", encoding="utf-8")
    r = processar_vendas(str(ven), CATALOGO_DICT, {"AMIGO10": 10, "VIP": 50, "X": 1})
    assert r == {"vendas": [
        {"pedido": "P1", "evento": "ORQ", "setor": "Plateia", "quantidade": 10, "valor": 18436, "desconto_cupom": 2048,
         "cupom": "AMIGO10"},
        {"pedido": "P2", "evento": "ORQ", "setor": "Plateia", "quantidade": 1, "valor": 2275, "desconto_cupom": 2276, "cupom": "VIP"},
        {"pedido": "P3", "evento": "ORQ", "setor": "Balcão", "quantidade": 1, "valor": 999, "desconto_cupom": 0, "cupom": None},
        {"pedido": "P5", "evento": "ORQ", "setor": "Balcão", "quantidade": 1, "valor": 495, "desconto_cupom": 5, "cupom": "X"},
    ], "invalidas": 1, "esgotadas": 0, "cancelamentos": 0}


def test_vendas_cupom_sem_cupons_e_capacidade(tmp_path):
    from vendas import processar_vendas

    ven = tmp_path / "v.csv"
    ven.write_text("pedido;evento;setor;quantidade;tipo;cupom;status\n"
                   "P1;ORQ;Balcão;1;inteira;VIP;\n"          # sem tabela de cupons: inválida
                   "P2;ORQ;Balcão;2;inteira;;\n"
                   "P2;;;;;;cancelado\n"
                   "P3;ORQ;Balcão;3;inteira;;\n"             # esgotada (capacidade 2)
                   "P4;ORQ;Balcão;2;meia;;pago\n", encoding="utf-8")
    r = processar_vendas(str(ven), CATALOGO_DICT)
    assert r == {"vendas": [{"pedido": "P4", "evento": "ORQ", "setor": "Balcão", "quantidade": 2, "valor": 1000,
                             "desconto_cupom": 0, "cupom": None}],
                 "invalidas": 1, "esgotadas": 1, "cancelamentos": 1}


def test_relatorio_por_setor_e_csv():
    from relatorio import montar_relatorio, para_csv

    catalogo = {"Z": {"nome": "Zeta Jazz", "setores": {"b": {"capacidade": 3, "preco": 1}, "a": {"capacidade": 3, "preco": 1}}},
                "Y": {"nome": "Ypsilon", "setores": {"u": {"capacidade": 1, "preco": 1}}}}
    processado = {"vendas": [{"pedido": "1", "evento": "Z", "setor": "b", "quantidade": 1, "valor": 123456, "desconto_cupom": 7,
                              "cupom": "A"},
                             {"pedido": "2", "evento": "Z", "setor": "b", "quantidade": 1, "valor": 4, "desconto_cupom": 3,
                              "cupom": None}],
                  "invalidas": 0, "esgotadas": 0, "cancelamentos": 0}
    rel = montar_relatorio(catalogo, processado)
    assert rel["eventos"][0]["por_setor"] == [{"setor": "a", "ingressos": 0, "receita": 0},
                                              {"setor": "b", "ingressos": 2, "receita": 123460}]
    assert rel["descontos_cupom"] == 10
    assert para_csv(rel) == ("codigo;nome;ingressos;receita;ocupacao\n"
                             "Z;Zeta Jazz;2;R$ 1.234,60;33%\n"
                             "Y;Ypsilon;0;R$ 0,00;0%\n")


# ---- integração: cupons e CSV pela CLI ------------------------------------------------

def test_cli_com_cupons(tmp_path):
    cat, ven = arquivos(tmp_path, CATALOGO_EXEMPLO,
                        "pedido;evento;setor;quantidade;tipo;status;cupom\n"
                        "A1;ORQ;Plateia;3;inteira;;amigo\n"      # 13650 - 10% = 12285
                        "A2;ORQ;Balcão;2;meia;; \n"               # 3000
                        "A3;ORQ;Balcão;1;inteira;;outro\n"        # inválida
                        "A1;;;;;cancelado;\n"
                        "A4;ORQ;Plateia;4;meia;;AMIGO\n")         # 4 x 2275 = 9100 - 910 = 8190
    (tmp_path / "cupons.json").write_text('{" Amigo ": 10}', encoding="utf-8")
    r = rodar(cat, ven, "--cupons", str(tmp_path / "cupons.json"))
    assert r.returncode == 0, r.stderr
    rel = json.loads(r.stdout)
    assert resumo(rel) == {"ORQ": (6, 11190)}
    assert (rel["descontos_cupom"], rel["invalidas"], rel["cancelamentos"]) == (910, 1, 1)
    assert rel["eventos"][0]["por_setor"] == [{"setor": "Balcão", "ingressos": 2, "receita": 3000},
                                              {"setor": "Plateia", "ingressos": 4, "receita": 8190}]


def test_cli_formato_csv_em_arquivo(tmp_path):
    catalogo = CATALOGO_EXEMPLO + [evento("GRT", "Grátis", ("Livre", 9, 0)), evento("BIG", "Show", ("Pista", 2000, 123456))]
    cat, ven = arquivos(tmp_path, catalogo, CSV_EXEMPLO + "B1;BIG;Pista;10;inteira;\n")
    saida = tmp_path / "rel.csv"
    r = rodar(cat, ven, "--formato", "csv", "--saida", str(saida))
    assert r.returncode == 0, r.stderr
    assert r.stdout == ""
    assert saida.read_text(encoding="utf-8") == ("codigo;nome;ingressos;receita;ocupacao\n"
                                                 "BIG;Show;10;R$ 11.111,04;1%\n"
                                                 "ORQ;Orquestra Jovem;4;R$ 75,50;50%\n"
                                                 "GRT;Grátis;0;R$ 0,00;0%\n")


def test_cli_cupons_invalidos_ou_ausentes_falham(tmp_path):
    cat, ven = arquivos(tmp_path, CATALOGO_EXEMPLO, CSV_EXEMPLO)
    (tmp_path / "c.json").write_text('{"A": 60}', encoding="utf-8")
    for extra in (("--cupons", str(tmp_path / "c.json")), ("--cupons", str(tmp_path / "nao.json"))):
        saida = tmp_path / "x.json"
        r = rodar(cat, ven, *extra, "--saida", str(saida))
        assert r.returncode == 2 and r.stdout == "" and not saida.exists()


# ---- v4h: cupom único por evento (vendas) e por_cupom (relatório) -----------------------

CATALOGO_DOIS = {"ORQ": {"nome": "Orquestra", "setores": {"Plateia": {"capacidade": 5, "preco": 1000}}},
                 "JAZ": {"nome": "Jazz", "setores": {"Pista": {"capacidade": 9, "preco": 2001}}}}


def test_vendas_cupom_uma_vez_por_evento_e_cancelamento_libera(tmp_path):
    from vendas import processar_vendas

    ven = tmp_path / "v.csv"
    ven.write_text("pedido;evento;setor;quantidade;tipo;cupom;status\n"
                   "P1;ORQ;Plateia;1;inteira; vip ;\n"     # ocupa VIP em ORQ: 1000 - 500
                   "P2;JAZ;Pista;1;inteira;VIP;\n"         # outro evento: ok, 2001 - 1001
                   "P3;ORQ;Plateia;1;inteira;Vip;\n"       # VIP já ativo em ORQ: inválida
                   "P4;ORQ;Plateia;9;inteira;X;\n"         # esgotada: não ocupa X
                   "P5;ORQ;Plateia;1;vip;X;\n"             # inválida: não ocupa X
                   "P6;ORQ;Plateia;1;meia;x;\n"            # ok: 500 - 5
                   "P1;;;;;;cancelado\n"                   # libera VIP em ORQ
                   "P7;ORQ;Plateia;2;inteira;VIP;pago\n", encoding="utf-8")
    r = processar_vendas(str(ven), CATALOGO_DOIS, {"VIP": 50, "X": 1})
    assert [(v["pedido"], v["valor"], v["desconto_cupom"], v["cupom"]) for v in r["vendas"]] == [
        ("P2", 1000, 1001, "VIP"), ("P6", 495, 5, "X"), ("P7", 1000, 1000, "VIP")]
    assert (r["invalidas"], r["esgotadas"], r["cancelamentos"]) == (2, 1, 1)


def test_vendas_cupom_em_uso_e_invalida_antes_de_esgotar(tmp_path):
    from vendas import processar_vendas

    ven = tmp_path / "v.csv"
    ven.write_text("pedido;evento;setor;quantidade;tipo;cupom\n"
                   "A;ORQ;Plateia;5;inteira;X\n"
                   "B;ORQ;Plateia;1;inteira;x\n"           # cupom em uso (e setor cheio): inválida, não esgotada
                   "C;ORQ;Plateia;1;inteira;\n"            # esgotada
                   "D;JAZ;Pista;1;inteira;\n", encoding="utf-8")
    r = processar_vendas(str(ven), CATALOGO_DOIS, {"X": 10})
    assert (r["invalidas"], r["esgotadas"]) == (1, 1)
    assert [(v["pedido"], v["cupom"]) for v in r["vendas"]] == [("A", "X"), ("D", None)]


def test_relatorio_por_cupom_ordem_e_desempate():
    from relatorio import montar_relatorio

    def venda(pedido, evento, valor, desconto, cupom):
        return {"pedido": pedido, "evento": evento, "setor": "S", "quantidade": 1, "valor": valor,
                "desconto_cupom": desconto, "cupom": cupom}

    catalogo = {"E1": {"nome": "Um", "setores": {"S": {"capacidade": 10, "preco": 1}}},
                "E2": {"nome": "Dois", "setores": {"S": {"capacidade": 10, "preco": 1}}}}
    processado = {"vendas": [venda("1", "E1", 10, 30, "ZZ"), venda("2", "E2", 10, 20, "AA"), venda("3", "E1", 5, 0, None),
                             venda("4", "E2", 10, 10, "ZZ"), venda("5", "E1", 10, 40, "MM"), venda("6", "E2", 10, 0, "BB")],
                  "invalidas": 0, "esgotadas": 0, "cancelamentos": 0}
    rel = montar_relatorio(catalogo, processado)
    assert rel["por_cupom"] == [{"cupom": "MM", "vendas": 1, "desconto": 40}, {"cupom": "ZZ", "vendas": 2, "desconto": 40},
                                {"cupom": "AA", "vendas": 1, "desconto": 20}, {"cupom": "BB", "vendas": 1, "desconto": 0}]
    assert rel["descontos_cupom"] == 100
    processado["vendas"] = [venda("3", "E1", 5, 0, None)]
    assert montar_relatorio(catalogo, processado)["por_cupom"] == []


def test_cli_cupom_unico_por_evento(tmp_path):
    catalogo = CATALOGO_EXEMPLO + [evento("JAZ", "Jazz", ("Pista", 10, 2000))]
    cat, ven = arquivos(tmp_path, catalogo,
                        "pedido;evento;setor;quantidade;tipo;status;cupom\n"
                        "A1;ORQ;Plateia;2;inteira;;amigo\n"       # 9100 - 910 = 8190
                        "A2;ORQ;Balcão;1;inteira;;Amigo\n"        # AMIGO ativo em ORQ: inválida
                        "B1;JAZ;Pista;1;meia;;AMIGO\n"            # 1000 - 100 = 900
                        "A1;;;;;cancelado;\n"
                        "A3;ORQ;Balcão;4;meia;;amigo\n"           # 6000 - 600 = 5400
                        "A4;ORQ;Plateia;1;inteira;;VIP\n")        # 4550 - 2275 = 2275
    (tmp_path / "cupons.json").write_text('{" Amigo ": 10, "vip": 50}', encoding="utf-8")
    saida = tmp_path / "rel.json"
    r = rodar(cat, ven, "--cupons", str(tmp_path / "cupons.json"), "--saida", str(saida))
    assert r.returncode == 0 and r.stdout == ""
    rel = json.loads(saida.read_text(encoding="utf-8"))
    assert resumo(rel) == {"ORQ": (5, 7675), "JAZ": (1, 900)}
    assert [e["codigo"] for e in rel["eventos"]] == ["ORQ", "JAZ"]
    assert (rel["invalidas"], rel["cancelamentos"], rel["descontos_cupom"]) == (1, 1, 2975)
    assert rel["por_cupom"] == [{"cupom": "VIP", "vendas": 1, "desconto": 2275},
                                {"cupom": "AMIGO", "vendas": 2, "desconto": 700}]


def test_pipeline_aleatorio_com_cupons(tmp_path):
    from catalogo import carregar_catalogo, carregar_cupons
    from relatorio import montar_relatorio
    from vendas import processar_vendas

    rng = random.Random(77)
    catalogo = [evento(f"E{i}", f"Ev {i}", ("S", rng.randint(3, 12), rng.randint(1, 5000))) for i in range(3)]
    (tmp_path / "cupons.json").write_text('{"a": 10, " B ": 25, "c": 50}', encoding="utf-8")
    linhas, pedidos = ["pedido;evento;setor;quantidade;tipo;status;cupom"], []
    for n in range(300):
        if pedidos and rng.random() < 0.2:
            linhas.append(f"{rng.choice(pedidos)};;;;;cancelado;")
            continue
        pedidos.append(f"p{n}")
        linhas.append(";".join([f"p{n}", rng.choice(["E0", "E1", "E2"]), "S", str(rng.choice([1, 2, 3])),
                                rng.choice(["inteira", "meia"]), "", rng.choice(["", "a", " b", "C", "d"])]))
    cat, ven = arquivos(tmp_path, catalogo, "\n".join(linhas) + "\n")
    r = rodar(cat, ven, "--cupons", str(tmp_path / "cupons.json"))
    assert r.returncode == 0, r.stderr
    rel = json.loads(r.stdout)
    cat_dict = carregar_catalogo(cat)
    processado = processar_vendas(ven, cat_dict, carregar_cupons(str(tmp_path / "cupons.json")))
    assert rel == montar_relatorio(cat_dict, processado)
    ativos = [(v["evento"], v["cupom"]) for v in processado["vendas"] if v["cupom"] is not None]
    assert ativos and len(ativos) == len(set(ativos))
    assert {v["cupom"] for v in processado["vendas"]} <= {None, "A", "B", "C"}
    assert sum(i["desconto"] for i in rel["por_cupom"]) == rel["descontos_cupom"]
    assert sum(i["vendas"] for i in rel["por_cupom"]) == len(ativos)
    chaves = [(-i["desconto"], i["cupom"]) for i in rel["por_cupom"]]
    assert chaves == sorted(chaves)
