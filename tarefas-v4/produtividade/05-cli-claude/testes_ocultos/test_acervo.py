import os
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "acervo.py"


def rodar(cwd, *args):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    p = subprocess.run([sys.executable, str(SCRIPT), *args], cwd=cwd, capture_output=True,
                       text=True, encoding="utf-8", timeout=30, env=env)
    return p.returncode, p.stdout, p.stderr


def cli(tmp_path, *args):
    return rodar(tmp_path, "--arquivo", str(tmp_path / "b.json"), *args)


def adicionar(tmp_path, isbn, titulo, autor):
    rc, _, err = cli(tmp_path, "adicionar", "--isbn", isbn, "--titulo", titulo, "--autor", autor)
    assert rc == 0, err


def linhas(saida):
    return [l for l in saida.splitlines() if l.strip()]


def test_exemplo_do_enunciado(tmp_path):
    adicionar(tmp_path, "111", "Vidas Secas", "Graciliano Ramos")
    assert cli(tmp_path, "emprestar", "--isbn", "111", "--usuario", "ana")[0] == 0
    rc, out, _ = cli(tmp_path, "listar")
    assert rc == 0
    assert linhas(out) == ["111;Vidas Secas;Graciliano Ramos;emprestado:ana"]


def test_arquivo_inexistente_lista_vazio(tmp_path):
    rc, out, _ = cli(tmp_path, "listar")
    assert rc == 0 and out.strip() == ""
    rc, out, _ = cli(tmp_path, "estatisticas")
    assert rc == 0 and out.strip() == "total=0 emprestados=0"
    assert not (tmp_path / "b.json").exists()


def test_listar_ordenado_por_titulo_e_isbn_com_acentos(tmp_path):
    adicionar(tmp_path, "3", "Memórias Póstumas", "Machado de Assis")
    adicionar(tmp_path, "2", "Dom Casmurro", "Machado de Assis")
    adicionar(tmp_path, "1", "Dom Casmurro", "Machado de Assis")
    adicionar(tmp_path, "9", "  A Hora da Estrela ", " Clarice Lispector ")
    rc, out, _ = cli(tmp_path, "listar")
    assert linhas(out) == [
        "9;A Hora da Estrela;Clarice Lispector;disponivel",
        "1;Dom Casmurro;Machado de Assis;disponivel",
        "2;Dom Casmurro;Machado de Assis;disponivel",
        "3;Memórias Póstumas;Machado de Assis;disponivel",
    ]


def test_isbn_duplicado_nao_altera_arquivo(tmp_path):
    adicionar(tmp_path, "111", "Vidas Secas", "Graciliano Ramos")
    antes = (tmp_path / "b.json").read_bytes()
    rc, _, err = cli(tmp_path, "adicionar", "--isbn", " 111 ", "--titulo", "Outro", "--autor", "X")
    assert rc == 1 and err.strip()
    assert (tmp_path / "b.json").read_bytes() == antes


def test_ciclo_emprestar_devolver(tmp_path):
    adicionar(tmp_path, "111", "Vidas Secas", "Graciliano Ramos")
    assert cli(tmp_path, "emprestar", "--isbn", "111", "--usuario", "ana")[0] == 0
    rc, _, err = cli(tmp_path, "emprestar", "--isbn", "111", "--usuario", "bia")
    assert rc == 1 and err.strip()
    assert cli(tmp_path, "estatisticas")[1].strip() == "total=1 emprestados=1"
    assert cli(tmp_path, "devolver", "--isbn", "111")[0] == 0
    rc, _, err = cli(tmp_path, "devolver", "--isbn", "111")
    assert rc == 1 and err.strip()
    assert cli(tmp_path, "emprestar", "--isbn", "111", "--usuario", "bia")[0] == 0
    assert linhas(cli(tmp_path, "listar")[1]) == ["111;Vidas Secas;Graciliano Ramos;emprestado:bia"]


def test_isbn_inexistente(tmp_path):
    adicionar(tmp_path, "111", "Vidas Secas", "Graciliano Ramos")
    for args in (("emprestar", "--isbn", "999", "--usuario", "ana"), ("devolver", "--isbn", "999")):
        rc, _, err = cli(tmp_path, *args)
        assert rc == 1 and err.strip()


def test_valores_vazios(tmp_path):
    rc, _, _ = cli(tmp_path, "adicionar", "--isbn", "1", "--titulo", "   ", "--autor", "X")
    assert rc == 1
    adicionar(tmp_path, "1", "T", "A")
    rc, _, _ = cli(tmp_path, "emprestar", "--isbn", "1", "--usuario", " ")
    assert rc == 1
    assert linhas(cli(tmp_path, "listar")[1]) == ["1;T;A;disponivel"]


def test_filtros_do_listar(tmp_path):
    adicionar(tmp_path, "1", "Grande Sertão", "João Guimarães Rosa")
    adicionar(tmp_path, "2", "Sagarana", "JOÃO GUIMARÃES ROSA")
    adicionar(tmp_path, "3", "Vidas Secas", "Graciliano Ramos")
    cli(tmp_path, "emprestar", "--isbn", "2", "--usuario", "caio")
    assert [l.split(";")[0] for l in linhas(cli(tmp_path, "listar", "--autor", "guimarães")[1])] == ["1", "2"]
    assert [l.split(";")[0] for l in linhas(cli(tmp_path, "listar", "--disponiveis")[1])] == ["1", "3"]
    assert [l.split(";")[0] for l in linhas(cli(tmp_path, "listar", "--disponiveis", "--autor", "ROSA")[1])] == ["1"]
    assert linhas(cli(tmp_path, "listar", "--autor", "Saramago")[1]) == []


def test_erros_de_uso_saem_com_2(tmp_path):
    assert cli(tmp_path)[0] == 2
    assert cli(tmp_path, "remover", "--isbn", "1")[0] == 2
    assert cli(tmp_path, "adicionar", "--isbn", "1", "--titulo", "T")[0] == 2
    assert not (tmp_path / "b.json").exists()


def test_arquivo_padrao_no_diretorio_atual(tmp_path):
    rc, _, err = rodar(tmp_path, "adicionar", "--isbn", "5", "--titulo", "Capitães da Areia", "--autor", "Jorge Amado")
    assert rc == 0, err
    assert (tmp_path / "acervo.json").exists()
    assert linhas(rodar(tmp_path, "listar")[1]) == ["5;Capitães da Areia;Jorge Amado;disponivel"]


def test_arquivo_invalido(tmp_path):
    (tmp_path / "b.json").write_text("{isto não é json", encoding="utf-8")
    rc, _, err = cli(tmp_path, "adicionar", "--isbn", "1", "--titulo", "T", "--autor", "A")
    assert rc == 1 and err.strip()
    rc, _, _ = cli(tmp_path, "listar")
    assert rc == 1
    assert (tmp_path / "b.json").read_text(encoding="utf-8") == "{isto não é json"


def test_espacos_nas_pontas_em_emprestar_e_devolver(tmp_path):
    adicionar(tmp_path, " 222 ", "O Cortiço", "Aluísio Azevedo")
    rc, _, err = cli(tmp_path, "emprestar", "--isbn", "  222 ", "--usuario", "  bia  ")
    assert rc == 0, err
    assert linhas(cli(tmp_path, "listar")[1]) == ["222;O Cortiço;Aluísio Azevedo;emprestado:bia"]
    rc, _, err = cli(tmp_path, "devolver", "--isbn", " 222  ")
    assert rc == 0, err
    assert linhas(cli(tmp_path, "listar")[1]) == ["222;O Cortiço;Aluísio Azevedo;disponivel"]


def test_json_estrutura_invalida_nao_altera_arquivo(tmp_path):
    (tmp_path / "b.json").write_text("42", encoding="utf-8")
    rc, _, err = cli(tmp_path, "listar")
    assert rc == 1 and err.strip()
    rc, _, err = cli(tmp_path, "adicionar", "--isbn", "1", "--titulo", "T", "--autor", "A")
    assert rc == 1 and err.strip()
    assert (tmp_path / "b.json").read_text(encoding="utf-8") == "42"
