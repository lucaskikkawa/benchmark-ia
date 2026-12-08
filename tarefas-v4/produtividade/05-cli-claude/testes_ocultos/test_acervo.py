import copy
import json
import os
import subprocess
import sys

import pytest

import operacoes
import repositorio
import modelo

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def cli(tmp_path, *args, arquivo="b.json"):
    cmd = [sys.executable, os.path.join(RAIZ, "acervo.py")]
    if arquivo is not None:
        cmd += ["--arquivo", str(tmp_path / arquivo)]
    r = subprocess.run(cmd + list(args), capture_output=True, text=True, encoding="utf-8",
                       cwd=str(tmp_path), timeout=60)
    return r.returncode, r.stdout, r.stderr


def ok(tmp_path, *args):
    codigo, saida, erro = cli(tmp_path, *args)
    assert codigo == 0, (args, erro)
    return saida


def livro(isbn, titulo="T", autor="A", usuario=None, fila=()):
    return {"isbn": isbn, "titulo": titulo, "autor": autor, "usuario": usuario, "fila": list(fila)}


def estado(*livros):
    return {"versao": 1, "livros": [copy.deepcopy(l) for l in livros]}


# ------------------------------------------------------------ etapas isoladas

def test_modelo_normalizacao_e_validacao():
    assert modelo.normalizar_isbn(" 978-85-01 ") == "9788501"
    assert modelo.normalizar_isbn("--1-") == "1"
    for ruim in ("", " - ", "97885x", "978 85", "１２３"):
        with pytest.raises(modelo.ErroRegra):
            modelo.normalizar_isbn(ruim)
    assert modelo.texto_obrigatorio("  Vidas Secas ", "título") == "Vidas Secas"
    with pytest.raises(modelo.ErroRegra):
        modelo.texto_obrigatorio("   ", "autor")
    assert modelo.chave_usuario("  ANA ") == modelo.chave_usuario("ana") == "ana"
    assert modelo.chave_usuario("Straße") == modelo.chave_usuario("STRASSE")
    assert modelo.novo_livro("1-2", " T ", " A ") == livro("12", "T", "A")
    assert issubclass(modelo.ErroArquivo, modelo.ErroRegra)


def test_repositorio_validar_formato():
    bom = estado(livro("1", usuario="Ana", fila=["bia"]), livro("2"))
    assert repositorio.validar(bom) == bom
    ruins = [
        [], {"livros": []}, {"versao": 2, "livros": []}, {"versao": 1, "livros": {}},
        {"versao": 1, "livros": [], "extra": 0},
        estado(livro("1"), livro("1")),
        estado(livro("1x")), estado(livro("1", titulo="")), estado(livro("1", usuario="")),
        estado(livro("1", fila=["bia"])), estado(livro("1", usuario="Ana", fila=[3])),
        {"versao": 1, "livros": [{"isbn": "1", "titulo": "T", "autor": "A", "usuario": None}]},
    ]
    for dados in ruins:
        with pytest.raises(modelo.ErroArquivo):
            repositorio.validar(dados)


def test_repositorio_serializar_canonico_e_idempotente(tmp_path):
    e = estado(livro("20", "Ç", "Á"), livro("100", usuario="Zé", fila=["Ana"]))
    texto = repositorio.serializar(e)
    assert texto.endswith("\n") and "Zé" in texto
    assert [l["isbn"] for l in json.loads(texto)["livros"]] == ["100", "20"]
    assert texto == json.dumps(json.loads(texto), ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    caminho = str(tmp_path / "x.json")
    repositorio.salvar(caminho, e)
    assert repositorio.serializar(repositorio.carregar(caminho)) == texto
    assert open(caminho, encoding="utf-8").read() == texto


def test_repositorio_carregar_inexistente_e_ilegivel(tmp_path):
    assert repositorio.carregar(str(tmp_path / "nao.json")) == {"versao": 1, "livros": []}
    for conteudo in (b"{", b"\xff\xfe\x00", b'{"livros": {}}'):
        (tmp_path / "r.json").write_bytes(conteudo)
        with pytest.raises(modelo.ErroArquivo):
            repositorio.carregar(str(tmp_path / "r.json"))


def test_operacoes_adicionar_e_erros_nao_alteram_estado():
    e = estado()
    assert operacoes.adicionar(e, "978-1", " Vidas Secas ", "Graciliano") == livro("9781", "Vidas Secas", "Graciliano")
    antes = copy.deepcopy(e)
    for args in (("97-81", "X", "Y"), ("12a", "X", "Y"), ("2", " ", "Y"), ("3", "X", "")):
        with pytest.raises(modelo.ErroRegra):
            operacoes.adicionar(e, *args)
        assert e == antes


def test_operacoes_emprestar_limite_por_chave_de_usuario():
    e = estado(livro("1"), livro("2"), livro("3"), livro("4"), livro("5", usuario="Bia"))
    operacoes.emprestar(e, "1", " Ana ")
    operacoes.emprestar(e, "2", "ANA")
    operacoes.emprestar(e, "3", "ana")
    assert [l["usuario"] for l in e["livros"]] == ["Ana", "ANA", "ana", None, "Bia"]
    antes = copy.deepcopy(e)
    for isbn, usuario in (("4", "aNa"), ("5", "Caio"), ("9", "Caio"), ("4", "  ")):
        with pytest.raises(modelo.ErroRegra):
            operacoes.emprestar(e, isbn, usuario)
        assert e == antes


def test_operacoes_reservar_regras():
    e = estado(livro("1", usuario="Ana"), livro("2"))
    assert operacoes.reservar(e, "1", " Bia ") == 1
    assert operacoes.reservar(e, "1", "Caio") == 2
    assert e["livros"][0]["fila"] == ["Bia", "Caio"]
    antes = copy.deepcopy(e)
    for isbn, usuario in (("1", "ANA"), ("1", "bia"), ("2", "Bia"), ("7", "Bia")):
        with pytest.raises(modelo.ErroRegra):
            operacoes.reservar(e, isbn, usuario)
        assert e == antes


def test_operacoes_devolver_passa_para_fila_pulando_quem_esta_no_limite():
    e = estado(livro("1", usuario="Ana", fila=["BIA", "Caio", "Dani"]),
               livro("2", usuario="bia"), livro("3", usuario="Bia"), livro("4", usuario="bIa"), livro("5"))
    assert operacoes.devolver(e, "1") == "Caio"
    assert e["livros"][0]["usuario"] == "Caio" and e["livros"][0]["fila"] == ["Dani"]
    assert operacoes.devolver(e, "1") == "Dani"
    assert operacoes.devolver(e, "1") is None
    assert e["livros"][0] == livro("1")
    with pytest.raises(modelo.ErroRegra):
        operacoes.devolver(e, "5")


def test_operacoes_remover():
    e = estado(livro("1", usuario="Ana"), livro("2"))
    with pytest.raises(modelo.ErroRegra):
        operacoes.remover(e, "1")
    with pytest.raises(modelo.ErroRegra):
        operacoes.remover(e, "3")
    operacoes.remover(e, "-2-")
    assert [l["isbn"] for l in e["livros"]] == ["1"]


def test_operacoes_listar_ordem_e_filtros():
    e = estado(livro("30", "vidas secas", "Graciliano Ramos", usuario="Ana", fila=["x", "y"]),
               livro("4", "Vidas Secas", "graciliano"), livro("100", "Água Viva", "Clarice", usuario="ANA"),
               livro("200", "angústia", "Graciliano Ramos"))
    assert operacoes.listar(e) == [
        "200;angústia;Graciliano Ramos;disponivel;0",
        "30;vidas secas;Graciliano Ramos;emprestado:Ana;2",
        "4;Vidas Secas;graciliano;disponivel;0",
        "100;Água Viva;Clarice;emprestado:ANA;0",
    ]
    assert operacoes.listar(e, autor=" RAMOS ") == [
        "200;angústia;Graciliano Ramos;disponivel;0", "30;vidas secas;Graciliano Ramos;emprestado:Ana;2"]
    assert operacoes.listar(e, autor="gracil", disponiveis=True) == [
        "200;angústia;Graciliano Ramos;disponivel;0", "4;Vidas Secas;graciliano;disponivel;0"]
    assert operacoes.listar(e, usuario=" ana") == [
        "30;vidas secas;Graciliano Ramos;emprestado:Ana;2", "100;Água Viva;Clarice;emprestado:ANA;0"]
    assert operacoes.listar(e, usuario="ana", disponiveis=True) == []


def test_operacoes_estatisticas():
    e = estado(livro("1", usuario="Ana", fila=["b", "c"]), livro("2", usuario="ANA", fila=["d"]),
               livro("3", usuario="Bia"), livro("4"))
    assert operacoes.estatisticas(e) == {"total": 4, "emprestados": 3, "usuarios": 2, "reservas": 3}
    assert operacoes.estatisticas(estado()) == {"total": 0, "emprestados": 0, "usuarios": 0, "reservas": 0}


# ------------------------------------------------------------ integração (CLI)

def test_cli_fluxo_basico_e_listar(tmp_path):
    ok(tmp_path, "adicionar", "--isbn", "111", "--titulo", "Vidas Secas", "--autor", "Graciliano Ramos")
    ok(tmp_path, "adicionar", "--isbn", "978-85-01", "--titulo", " angústia ", "--autor", "Graciliano Ramos")
    ok(tmp_path, "emprestar", "--isbn", "111", "--usuario", " Ana ")
    assert ok(tmp_path, "listar") == "9788501;angústia;Graciliano Ramos;disponivel;0\n111;Vidas Secas;Graciliano Ramos;emprestado:Ana;0\n"
    assert ok(tmp_path, "listar", "--usuario", "ANA") == "111;Vidas Secas;Graciliano Ramos;emprestado:Ana;0\n"
    assert ok(tmp_path, "listar", "--disponiveis", "--autor", "ramos") == "9788501;angústia;Graciliano Ramos;disponivel;0\n"


def test_cli_arquivo_no_formato_exato(tmp_path):
    ok(tmp_path, "adicionar", "--isbn", "20", "--titulo", "B", "--autor", "X")
    ok(tmp_path, "adicionar", "--isbn", "1-0-0", "--titulo", "A", "--autor", "Y")
    ok(tmp_path, "emprestar", "--isbn", "20", "--usuario", "Zé")
    ok(tmp_path, "reservar", "--isbn", "20", "--usuario", "Ana")
    texto = (tmp_path / "b.json").read_text(encoding="utf-8")
    assert json.loads(texto) == {"versao": 1, "livros": [
        {"isbn": "100", "titulo": "A", "autor": "Y", "usuario": None, "fila": []},
        {"isbn": "20", "titulo": "B", "autor": "X", "usuario": "Zé", "fila": ["Ana"]},
    ]}
    assert texto == json.dumps(json.loads(texto), ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def test_cli_reserva_e_devolucao_automatica(tmp_path):
    for isbn in ("1", "2", "3", "4"):
        ok(tmp_path, "adicionar", "--isbn", isbn, "--titulo", f"L{isbn}", "--autor", "A")
    ok(tmp_path, "emprestar", "--isbn", "1", "--usuario", "Ana")
    ok(tmp_path, "reservar", "--isbn", "1", "--usuario", "Bia")
    ok(tmp_path, "reservar", "--isbn", "1", "--usuario", "Caio")
    for isbn in ("2", "3", "4"):
        ok(tmp_path, "emprestar", "--isbn", isbn, "--usuario", "BIA")
    assert cli(tmp_path, "emprestar", "--isbn", "1", "--usuario", "Caio")[0] == 1
    ok(tmp_path, "devolver", "--isbn", "1")
    assert ok(tmp_path, "listar", "--usuario", "caio") == "1;L1;A;emprestado:Caio;0\n"
    assert ok(tmp_path, "estatisticas") == "total=4 emprestados=4 usuarios=2 reservas=0\n"


def test_cli_erros_de_regra_codigo_1_arquivo_intacto(tmp_path):
    ok(tmp_path, "adicionar", "--isbn", "1", "--titulo", "T", "--autor", "A")
    ok(tmp_path, "emprestar", "--isbn", "1", "--usuario", "Ana")
    antes = (tmp_path / "b.json").read_bytes()
    erros = [
        ("adicionar", "--isbn", "1-", "--titulo", "X", "--autor", "Y"),
        ("adicionar", "--isbn", "2", "--titulo", "  ", "--autor", "Y"),
        ("emprestar", "--isbn", "1", "--usuario", "Bia"),
        ("reservar", "--isbn", "1", "--usuario", "ANA"),
        ("remover", "--isbn", "1"),
        ("devolver", "--isbn", "9"),
        ("emprestar", "--isbn", "1a", "--usuario", "Bia"),
    ]
    for args in erros:
        codigo, saida, erro = cli(tmp_path, *args)
        assert codigo == 1 and erro.strip(), args
        assert (tmp_path / "b.json").read_bytes() == antes, args


def test_cli_arquivo_invalido_codigo_1_sem_alterar(tmp_path):
    for conteudo in ('{"livros": {}}', "nao e json", '{"versao": 1, "livros": [{"isbn": "1"}]}',
                     '{"versao": 1, "livros": [], "x": 1}'):
        (tmp_path / "b.json").write_text(conteudo, encoding="utf-8")
        for args in (("adicionar", "--isbn", "1", "--titulo", "T", "--autor", "A"), ("listar",)):
            codigo, saida, erro = cli(tmp_path, *args)
            assert codigo == 1 and saida == "" and erro.strip(), conteudo
        assert (tmp_path / "b.json").read_text(encoding="utf-8") == conteudo
    (tmp_path / "b.json").write_text('{"versao": 1, "livros": []}', encoding="utf-8")
    assert ok(tmp_path, "listar") == ""


def test_cli_leitura_nao_cria_arquivo(tmp_path):
    assert ok(tmp_path, "listar") == ""
    assert ok(tmp_path, "estatisticas") == "total=0 emprestados=0 usuarios=0 reservas=0\n"
    assert not (tmp_path / "b.json").exists()


def test_cli_arquivo_padrao_no_diretorio_atual(tmp_path):
    codigo, _, erro = cli(tmp_path, "adicionar", "--isbn", "5", "--titulo", "T", "--autor", "A", arquivo=None)
    assert codigo == 0, erro
    assert json.loads((tmp_path / "acervo.json").read_text(encoding="utf-8"))["livros"][0]["isbn"] == "5"


def test_cli_le_arquivo_escrito_a_mao_com_fila(tmp_path):
    dados = estado(livro("7", "Sagarana", "Rosa", usuario="Ana", fila=["Bia", "Caio"]), livro("8", "Grande Sertão", "Rosa"))
    (tmp_path / "b.json").write_text(json.dumps(dados), encoding="utf-8")
    assert ok(tmp_path, "estatisticas") == "total=2 emprestados=1 usuarios=1 reservas=2\n"
    ok(tmp_path, "devolver", "--isbn", "7")
    assert ok(tmp_path, "listar") == "8;Grande Sertão;Rosa;disponivel;0\n7;Sagarana;Rosa;emprestado:Bia;1\n"


def test_cli_remover(tmp_path):
    ok(tmp_path, "adicionar", "--isbn", "1", "--titulo", "T", "--autor", "A")
    ok(tmp_path, "remover", "--isbn", "-1")
    assert ok(tmp_path, "listar") == ""
    assert json.loads((tmp_path / "b.json").read_text(encoding="utf-8")) == {"versao": 1, "livros": []}


@pytest.mark.parametrize("args", [("voar",), ("emprestar", "--isbn", "1"), ("listar", "--arquivo", "x.json"), ()])
def test_cli_erro_de_uso_codigo_2(tmp_path, args):
    codigo, saida, _ = cli(tmp_path, *args)
    assert codigo == 2
    assert not (tmp_path / "b.json").exists()


# ------------------------------------------------------------ v4h: cancelar reserva e lote tudo-ou-nada

def test_operacoes_cancelar_reserva():
    e = estado(livro("1", usuario="Ana", fila=["Bia", "caio", "Davi"]), livro("2"))
    assert operacoes.cancelar_reserva(e, "1", " CAIO ") == 2
    assert e["livros"][0]["fila"] == ["Bia", "Davi"]
    antes = copy.deepcopy(e)
    for isbn, usuario in (("1", "Ana"), ("1", "Caio"), ("2", "Bia"), ("9", "Bia"), ("1", "  ")):
        with pytest.raises(modelo.ErroRegra):
            operacoes.cancelar_reserva(e, isbn, usuario)
        assert e == antes
    assert operacoes.devolver(e, "1") == "Bia"


def test_operacoes_aplicar_lote_em_sequencia():
    e = estado(livro("5", "Zeta", usuario="Ana"))
    linhas = ["# carga do dia", "adicionar; 1-1 ;Alfa;Autora", "", "   ", "emprestar;11;Bia",
              "  # comentário", "reservar;11; ana ", "reservar;11;Caio", "reservar;5;Bia", "cancelar;11;ANA",
              "devolver;11", "emprestar; 5 ;x"]
    with pytest.raises(modelo.ErroRegra):
        operacoes.aplicar_lote(copy.deepcopy(e), linhas)
    assert operacoes.aplicar_lote(e, linhas[:-1]) == 7
    assert operacoes.listar(e) == ["11;Alfa;Autora;emprestado:Caio;0", "5;Zeta;A;emprestado:Ana;1"]
    assert operacoes.aplicar_lote(e, []) == 0 and operacoes.aplicar_lote(e, ["# nada", ""]) == 0


def test_operacoes_aplicar_lote_tudo_ou_nada():
    for ruim in ("devolver;11;", "EMPRESTAR;12;Bia", "emprestar;12", "sacar;12", "adicionar;13;T",
                 "remover;11", "cancelar;12;Zé", "reservar;12;Bia"):
        e = estado(livro("11", usuario="Ana", fila=["Bia"]), livro("12"))
        antes = copy.deepcopy(e)
        lote = ["devolver;11", "emprestar;12;Bia", "adicionar;13;Novo;N", "reservar;11;Caio", ruim]
        with pytest.raises(modelo.ErroRegra):
            operacoes.aplicar_lote(e, lote)
        assert e == antes, ruim


def test_cli_lote_aplica_grava_e_cancelar(tmp_path):
    ok(tmp_path, "adicionar", "--isbn", "2", "--titulo", "Beta", "--autor", "B")
    lote = tmp_path / "lote.txt"
    lote.write_text("adicionar;1;Alfa;A\nemprestar;1;Ana\nreservar;1;Bia\nreservar;1;Caio\n\n# fim\nemprestar;2;bia\n",
                    encoding="utf-8")
    ok(tmp_path, "lote", str(lote))
    ok(tmp_path, "cancelar", "--isbn", "1", "--usuario", "BIA")
    assert cli(tmp_path, "cancelar", "--isbn", "1", "--usuario", "Bia")[0] == 1
    ok(tmp_path, "devolver", "--isbn", "1")
    assert ok(tmp_path, "listar") == "1;Alfa;A;emprestado:Caio;0\n2;Beta;B;emprestado:bia;0\n"
    texto = (tmp_path / "b.json").read_text(encoding="utf-8")
    assert repositorio.serializar(repositorio.carregar(str(tmp_path / "b.json"))) == texto
    assert ok(tmp_path, "estatisticas") == "total=2 emprestados=2 usuarios=2 reservas=0\n"


def test_cli_lote_com_falha_codigo_1_arquivo_intacto(tmp_path):
    lote = tmp_path / "lote.txt"
    lote.write_text("adicionar;1;Alfa;A\nemprestar;1;Ana\n", encoding="utf-8")
    ruim = tmp_path / "ruim.txt"
    ruim.write_text("adicionar;7;Gama;G\nemprestar;7;Ana\nremover;7\n", encoding="utf-8")
    codigo, saida, erro = cli(tmp_path, "lote", str(ruim))
    assert (codigo, saida) == (1, "") and erro.strip()
    assert not (tmp_path / "b.json").exists()
    ok(tmp_path, "lote", str(lote))
    antes = (tmp_path / "b.json").read_bytes()
    for arquivo_lote in (ruim, tmp_path / "nao_existe.txt"):
        codigo, saida, erro = cli(tmp_path, "lote", str(arquivo_lote))
        assert (codigo, saida) == (1, "") and erro.strip()
        assert (tmp_path / "b.json").read_bytes() == antes


def test_cli_lote_repasse_com_limite_dentro_do_lote(tmp_path):
    lote = tmp_path / "lote.txt"
    lote.write_text("\n".join(["adicionar;1;L1;A", "adicionar;2;L2;A", "adicionar;3;L3;A", "adicionar;4;L4;A",
                               "emprestar;1;Ana", "reservar;1;Bia", "reservar;1;Caio",
                               "emprestar;2;bia", "emprestar;3;BIA", "emprestar;4;Bia",
                               "devolver;1", "  # Bia no limite sai da fila; Caio recebe",
                               "reservar;1;Ana"]) + "\n", encoding="utf-8")
    ok(tmp_path, "lote", str(lote))
    assert ok(tmp_path, "listar", "--usuario", " caio ") == "1;L1;A;emprestado:Caio;1\n"
    assert ok(tmp_path, "estatisticas") == "total=4 emprestados=4 usuarios=2 reservas=1\n"
    lote.write_text("devolver;2\nreservar;2;Caio\n", encoding="utf-8")
    assert cli(tmp_path, "lote", str(lote))[0] == 1
    assert ok(tmp_path, "listar", "--disponiveis") == ""
