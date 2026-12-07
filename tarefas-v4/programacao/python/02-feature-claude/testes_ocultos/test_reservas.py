import json
import os
import subprocess
import sys

import pytest

import armazenamento
import biblioteca
import cli as cli_mod

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def cli(tmp_path, *args):
    r = subprocess.run([sys.executable, os.path.join(RAIZ, "cli.py"), "--arquivo", str(tmp_path / "b.json"), *args],
                       capture_output=True, text=True, encoding="utf-8", timeout=60)
    return r.returncode, r.stdout, r.stderr


def ok(tmp_path, *args):
    codigo, saida, erro = cli(tmp_path, *args)
    assert codigo == 0, (args, erro)
    return saida


def bib(exemplares=1, emprestados=("ana",)):
    b = biblioteca.Biblioteca()
    b.adicionar_exemplares("L", exemplares)
    for u in emprestados:
        b.emprestar("L", u)
    return b


# ------------------------------------------------------------ camada biblioteca

def test_reservar_posicoes_prioridade_e_normalizacao():
    b = bib()
    assert b.reservar("L", " Bia") == 1
    assert b.reservar("L", "caio") == 2
    assert b.reservar("L", "DANI", prioritario=True) == 1
    assert b.reservar("L", "eva", prioritario=True) == 2
    assert b.reservar("L", "fred") == 5
    assert b.fila("L") == ["dani", "eva", "bia", "caio", "fred"]
    assert b.posicao("L", "BIA ") == 3 and b.posicao("L", "zé") is None
    f = b.fila("L")
    f.clear()
    assert len(b.fila("L")) == 5


def test_reservar_erros_na_ordem_e_sem_efeito():
    b = bib(exemplares=2, emprestados=("ana",))
    with pytest.raises(biblioteca.LivroDesconhecido):
        b.reservar("X", "bia")
    with pytest.raises(ValueError):
        b.reservar("L", "ana")  # há disponível: esse erro vem antes de "já tem exemplar"
    b.emprestar("L", "bia")
    for usuario in ("ana", "BIA"):
        with pytest.raises(ValueError):
            b.reservar("L", usuario)
    for isbn in ("M", "N", "O"):
        b.adicionar_exemplares(isbn, 1)
        b.emprestar(isbn, "ana")
    for isbn in ("L", "M", "N"):
        b.reservar(isbn, "zé")
    with pytest.raises(ValueError) as exc:
        b.reservar("L", "Zé")
    assert not isinstance(exc.value, biblioteca.LimiteReservas)
    antes = b.exportar()
    with pytest.raises(biblioteca.LimiteReservas):
        b.reservar("O", "zé")
    assert b.exportar() == antes


def test_devolucao_separa_para_a_fila():
    b = bib()
    b.reservar("L", "bia")
    b.reservar("L", "caio")
    b.devolver("L", "ana")
    assert b.disponiveis("L") == 0
    with pytest.raises(biblioteca.LivroIndisponivel):
        b.emprestar("L", "caio")
    with pytest.raises(biblioteca.LivroIndisponivel):
        b.emprestar("L", "zé")
    b.emprestar("L", " BIA")
    assert b.fila("L") == ["caio"] and b.emprestimos_de("bia") == ["L"]


def test_cancelar_repassa_ou_libera():
    b = bib()
    b.reservar("L", "bia")
    b.reservar("L", "caio")
    b.devolver("L", "ana")
    b.cancelar_reserva("L", "bia")
    assert b.exportar()["livros"]["L"]["separados"] == {"caio": 0}
    b.cancelar_reserva("L", "caio")
    assert b.disponiveis("L") == 1 and b.fila("L") == []
    with pytest.raises(ValueError):
        b.cancelar_reserva("L", "caio")


def test_passar_dia_prazo_e_repasse_com_prazo_novo():
    b = bib()
    for u in ("bia", "caio", "dani"):
        b.reservar("L", u)
    b.devolver("L", "ana")          # dia 0: separado para bia
    b.passar_dia()                  # dia 1
    assert b.fila("L") == ["bia", "caio", "dani"]
    b.passar_dia(3)                 # dia 2: bia perde, caio recebe; dia 4: caio perde, dani recebe
    assert b.fila("L") == ["dani"]
    assert b.exportar()["livros"]["L"]["separados"] == {"dani": 4} and b.exportar()["dia"] == 4
    b.passar_dia(2)
    assert b.fila("L") == [] and b.disponiveis("L") == 1


def test_passar_dia_erros():
    b = bib()
    for dias, erro in ((True, TypeError), (1.0, TypeError), (0, ValueError), (-2, ValueError)):
        with pytest.raises(erro):
            b.passar_dia(dias)


def test_adicionar_exemplares_separa_e_prioritario_nao_desfaz():
    b = bib()
    b.reservar("L", "bia")
    b.reservar("L", "caio")
    b.adicionar_exemplares("L", 1)
    assert b.exportar()["livros"]["L"]["separados"] == {"bia": 0}
    b.reservar("L", "vip", prioritario=True)
    b.adicionar_exemplares("L", 1)
    assert b.exportar()["livros"]["L"]["separados"] == {"bia": 0, "vip": 0}
    assert b.disponiveis("L") == 0


def test_exportar_importar_e_formato_antigo():
    b = bib()
    b.reservar("L", "bia")
    b.reservar("L", "vip", prioritario=True)
    b.passar_dia()
    b.devolver("L", "ana")
    estado = b.exportar()
    assert estado == {"dia": 1, "livros": {"L": {"exemplares": 1, "emprestimos": [], "fila": ["vip", "bia"],
                                                 "prioritarios": ["vip"], "separados": {"vip": 1}}}}
    assert biblioteca.Biblioteca.importar(estado).exportar() == estado
    antigo = biblioteca.Biblioteca.importar({"livros": {"L": {"exemplares": 2, "emprestimos": ["ana"]}}})
    assert antigo.exportar() == {"dia": 0, "livros": {"L": {"exemplares": 2, "emprestimos": ["ana"], "fila": [],
                                                            "prioritarios": [], "separados": {}}}}


# ------------------------------------------------------------ camada armazenamento

def test_armazenamento_le_v1_e_grava_v2(tmp_path):
    caminho = tmp_path / "b.json"
    caminho.write_text(json.dumps({"versao": 1, "livros": {"L": {"exemplares": 1, "emprestimos": ["ana"]}}}),
                       encoding="utf-8")
    b = armazenamento.carregar(str(caminho))
    b.reservar("L", "bia")
    armazenamento.salvar(str(caminho), b)
    assert json.loads(caminho.read_text(encoding="utf-8")) == {
        "versao": 2, "dia": 0,
        "livros": {"L": {"exemplares": 1, "emprestimos": ["ana"], "fila": ["bia"], "prioritarios": [], "separados": {}}}}


def test_armazenamento_ida_e_volta_preserva_prioridade_e_prazo(tmp_path):
    caminho = str(tmp_path / "b.json")
    b = bib()
    b.reservar("L", "bia")
    b.reservar("L", "vip", prioritario=True)
    armazenamento.salvar(caminho, b)
    b2 = armazenamento.carregar(caminho)
    assert b2.reservar("L", "vip2", prioritario=True) == 2
    b2.passar_dia()
    b2.devolver("L", "ana")
    armazenamento.salvar(caminho, b2)
    b3 = armazenamento.carregar(caminho)
    b3.passar_dia()
    assert b3.fila("L") == ["vip", "vip2", "bia"]
    b3.passar_dia(2)  # separado no dia 1 para vip; vence no dia 3
    assert b3.fila("L") == ["vip2", "bia"] and b3.exportar()["livros"]["L"]["separados"] == {"vip2": 3}


def test_armazenamento_v2_invalido(tmp_path):
    livro = {"exemplares": 1, "emprestimos": [], "fila": [], "prioritarios": [], "separados": {}}
    ruins = [
        {"versao": 3, "livros": {}},
        {"versao": 2, "livros": {"L": livro}},
        {"versao": 2, "dia": -1, "livros": {}},
        {"versao": 2, "dia": True, "livros": {}},
        {"versao": 2, "dia": 0, "livros": {"L": {"exemplares": 1, "emprestimos": []}}},
        {"versao": 2, "dia": 0, "livros": {"L": {**livro, "fila": "bia"}}},
        {"versao": 2, "dia": 0, "livros": {"L": {**livro, "separados": {"bia": "1"}}}},
    ]
    caminho = tmp_path / "b.json"
    for dados in ruins:
        caminho.write_text(json.dumps(dados), encoding="utf-8")
        with pytest.raises(armazenamento.ArquivoInvalido):
            armazenamento.carregar(str(caminho))


def test_situacao_com_reservas():
    b = biblioteca.Biblioteca.importar({
        "dia": 0,
        "livros": {
            "L": {"exemplares": 2, "emprestimos": ["bia"], "fila": ["zé", "caio"],
                  "prioritarios": [], "separados": {"zé": 0}},
            "M": {"exemplares": 1, "emprestimos": [], "fila": [], "prioritarios": [], "separados": {}},
        },
    })
    assert cli_mod.situacao(b, None) == {
        "L": {"disponiveis": 0, "emprestados": 1, "fila": ["zé", "caio"], "separados": ["zé"]},
        "M": {"disponiveis": 1, "emprestados": 0, "fila": [], "separados": []},
    }
    assert list(cli_mod.situacao(b, "M")) == ["M"]


# ------------------------------------------------------------ integração (CLI entre execuções)

def test_cli_exemplo_do_enunciado(tmp_path):
    ok(tmp_path, "adicionar", "--isbn", "978-85")
    ok(tmp_path, "emprestar", "--isbn", "978-85", "--usuario", "ana")
    assert ok(tmp_path, "reservar", "--isbn", "978-85", "--usuario", "bia") == "1\n"
    assert ok(tmp_path, "reservar", "--isbn", "978-85", "--usuario", "Caio") == "2\n"
    ok(tmp_path, "devolver", "--isbn", "978-85", "--usuario", "ANA")
    assert cli(tmp_path, "emprestar", "--isbn", "978-85", "--usuario", "caio")[0] == 1
    ok(tmp_path, "emprestar", "--isbn", "978-85", "--usuario", "bia")
    assert ok(tmp_path, "fila", "--isbn", "978-85") == "caio\n"


def test_cli_fila_mostra_separados(tmp_path):
    ok(tmp_path, "adicionar", "--isbn", "L", "--quantidade", "2")
    ok(tmp_path, "emprestar", "--isbn", "L", "--usuario", "ana")
    ok(tmp_path, "emprestar", "--isbn", "L", "--usuario", "bia")
    for u in ("caio", "dani", "eva"):
        ok(tmp_path, "reservar", "--isbn", "L", "--usuario", u)
    ok(tmp_path, "devolver", "--isbn", "L", "--usuario", "bia")
    ok(tmp_path, "devolver", "--isbn", "L", "--usuario", "ana")
    assert ok(tmp_path, "fila", "--isbn", "L") == "caio (separado)\ndani (separado)\neva\n"


def test_cli_prioritario_persistido(tmp_path):
    ok(tmp_path, "adicionar", "--isbn", "L")
    ok(tmp_path, "emprestar", "--isbn", "L", "--usuario", "ana")
    ok(tmp_path, "reservar", "--isbn", "L", "--usuario", "bia")
    assert ok(tmp_path, "reservar", "--isbn", "L", "--usuario", "vip", "--prioritario") == "1\n"
    assert ok(tmp_path, "reservar", "--isbn", "L", "--usuario", "vip2", "--prioritario") == "2\n"
    assert ok(tmp_path, "reservar", "--isbn", "L", "--usuario", "caio") == "4\n"
    assert ok(tmp_path, "fila", "--isbn", "L") == "vip\nvip2\nbia\ncaio\n"


def test_cli_prazo_de_retirada_entre_execucoes(tmp_path):
    ok(tmp_path, "adicionar", "--isbn", "L")
    ok(tmp_path, "emprestar", "--isbn", "L", "--usuario", "ana")
    ok(tmp_path, "reservar", "--isbn", "L", "--usuario", "bia")
    ok(tmp_path, "reservar", "--isbn", "L", "--usuario", "caio")
    ok(tmp_path, "passar-dia", "--dias", "5")
    ok(tmp_path, "devolver", "--isbn", "L", "--usuario", "ana")
    ok(tmp_path, "passar-dia")
    assert ok(tmp_path, "fila", "--isbn", "L") == "bia (separado)\ncaio\n"
    ok(tmp_path, "passar-dia")
    assert json.loads(ok(tmp_path, "situacao", "--isbn", "L")) == {
        "L": {"disponiveis": 0, "emprestados": 0, "fila": ["caio"], "separados": ["caio"]}}
    assert json.loads((tmp_path / "b.json").read_text(encoding="utf-8"))["dia"] == 7


def test_cli_limite_e_erros_codigo_1_arquivo_intacto(tmp_path):
    for isbn in ("A", "B", "C", "D"):
        ok(tmp_path, "adicionar", "--isbn", isbn)
        ok(tmp_path, "emprestar", "--isbn", isbn, "--usuario", "ana")
    for isbn in ("A", "B", "C"):
        ok(tmp_path, "reservar", "--isbn", isbn, "--usuario", "bia")
    antes = (tmp_path / "b.json").read_bytes()
    erros = [("reservar", "--isbn", "D", "--usuario", "BIA"), ("reservar", "--isbn", "A", "--usuario", "bia"),
             ("reservar", "--isbn", "A", "--usuario", "ana"), ("reservar", "--isbn", "Z", "--usuario", "x"),
             ("cancelar", "--isbn", "D", "--usuario", "bia"), ("passar-dia", "--dias", "0"),
             ("fila", "--isbn", "Z")]
    for args in erros:
        codigo, saida, erro = cli(tmp_path, *args)
        assert codigo == 1 and erro.strip(), args
        assert (tmp_path / "b.json").read_bytes() == antes, args


def test_cli_atualiza_arquivo_v1(tmp_path):
    (tmp_path / "b.json").write_text(json.dumps({"versao": 1, "livros": {
        "L": {"exemplares": 1, "emprestimos": ["ana"]}, "M": {"exemplares": 3, "emprestimos": []}}}), encoding="utf-8")
    assert json.loads(ok(tmp_path, "situacao")) == {
        "L": {"disponiveis": 0, "emprestados": 1, "fila": [], "separados": []},
        "M": {"disponiveis": 3, "emprestados": 0, "fila": [], "separados": []}}
    assert json.loads((tmp_path / "b.json").read_text(encoding="utf-8"))["versao"] == 1
    ok(tmp_path, "reservar", "--isbn", "L", "--usuario", "bia")
    dados = json.loads((tmp_path / "b.json").read_text(encoding="utf-8"))
    assert dados["versao"] == 2 and dados["dia"] == 0
    assert dados["livros"]["M"] == {"exemplares": 3, "emprestimos": [], "fila": [], "prioritarios": [], "separados": {}}


def test_cli_cancelar_repassa_separado(tmp_path):
    ok(tmp_path, "adicionar", "--isbn", "L")
    ok(tmp_path, "emprestar", "--isbn", "L", "--usuario", "ana")
    ok(tmp_path, "reservar", "--isbn", "L", "--usuario", "bia")
    ok(tmp_path, "reservar", "--isbn", "L", "--usuario", "caio")
    ok(tmp_path, "devolver", "--isbn", "L", "--usuario", "ana")
    ok(tmp_path, "cancelar", "--isbn", "L", "--usuario", " BIA ")
    assert ok(tmp_path, "fila", "--isbn", "L") == "caio (separado)\n"
    ok(tmp_path, "cancelar", "--isbn", "L", "--usuario", "caio")
    assert json.loads(ok(tmp_path, "situacao")) == {"L": {"disponiveis": 1, "emprestados": 0, "fila": [], "separados": []}}


def test_cli_sem_reservas_continua_igual(tmp_path):
    ok(tmp_path, "adicionar", "--isbn", "L", "--quantidade", "2")
    ok(tmp_path, "emprestar", "--isbn", "L", "--usuario", "Ana")
    assert cli(tmp_path, "emprestar", "--isbn", "L", "--usuario", "ANA")[0] == 1
    ok(tmp_path, "emprestar", "--isbn", "L", "--usuario", "bia")
    assert cli(tmp_path, "emprestar", "--isbn", "L", "--usuario", "caio")[0] == 1
    assert cli(tmp_path, "devolver", "--isbn", "L", "--usuario", "caio")[0] == 1
    ok(tmp_path, "devolver", "--isbn", "L", "--usuario", "ana")
    assert json.loads(ok(tmp_path, "situacao")) == {"L": {"disponiveis": 1, "emprestados": 1, "fila": [], "separados": []}}


def test_cli_arquivo_v2_invalido_e_uso(tmp_path):
    (tmp_path / "b.json").write_text('{"versao": 2, "livros": {}}', encoding="utf-8")
    codigo, saida, _ = cli(tmp_path, "situacao")
    assert codigo == 1 and saida == ""
    assert cli(tmp_path, "reservar", "--isbn", "L")[0] == 2
    assert cli(tmp_path, "passar-dia", "--dias", "x")[0] == 2
