import ast
from pathlib import Path

import pytest

PACOTE = Path(__file__).resolve().parent.parent / "corrida"


def test_estrutura_e_imports_relativos():
    assert sorted(p.name for p in PACOTE.glob("*.py")) == ["__init__.py", "atletas.py", "resultados.py", "tempos.py"]
    resultados = ast.parse((PACOTE / "resultados.py").read_text(encoding="utf-8"))
    relativos = [n for n in ast.walk(resultados) if isinstance(n, ast.ImportFrom) and n.level >= 1]
    assert relativos, "resultados.py deve usar imports relativos"
    import corrida
    assert sorted(corrida.__all__) == sorted(["ler_tempo", "formatar_tempo", "Atleta", "categoria", "Prova"])
    from corrida import Atleta, Prova, categoria, formatar_tempo, ler_tempo  # noqa: F401
    from corrida.tempos import ler_tempo as lt
    from corrida.atletas import Atleta as At
    from corrida.resultados import Prova as Pr
    assert lt is ler_tempo and At is Atleta and Pr is Prova


def test_ler_tempo_validos():
    from corrida import ler_tempo
    assert ler_tempo("45:10") == 2710
    assert ler_tempo("75:00") == 4500
    assert ler_tempo("1:05:09") == 3909
    assert ler_tempo("0:00:00") == 0
    assert ler_tempo(" 12:00:01 ") == 43201
    assert ler_tempo("05:07") == 307


@pytest.mark.parametrize("texto", ["1:5:09", "12:60", "-1:00", "1:00:00:00", "", "abc", "1:60:00", "12:3", "12:03 0", "1:00:"])
def test_ler_tempo_invalidos(texto):
    from corrida import ler_tempo
    with pytest.raises(ValueError):
        ler_tempo(texto)


def test_formatar_tempo():
    from corrida import formatar_tempo
    assert formatar_tempo(3909) == "1:05:09"
    assert formatar_tempo(59) == "0:00:59"
    assert formatar_tempo(0) == "0:00:00"
    assert formatar_tempo(36000) == "10:00:00"
    with pytest.raises(ValueError):
        formatar_tempo(-1)


def test_atleta_validacao_e_imutavel():
    from corrida import Atleta
    a = Atleta(10, "Ana", 1990, "F")
    with pytest.raises(Exception):
        a.nome = "Bia"
    for args in ((1, "Ana", 1990, "f"), (1, "Ana", 1990, "X"), (1, "  ", 1990, "F"), (0, "Ana", 1990, "F"), (-3, "Ana", 1990, "M")):
        with pytest.raises(ValueError):
            Atleta(*args)


def test_categoria_limites():
    from corrida import Atleta, categoria
    casos = {2009: "FSUB18", 2008: "F18-29", 1997: "F18-29", 1996: "F30-39", 1987: "F30-39",
             1986: "F40-49", 1976: "F50-59", 1967: "F50-59", 1966: "F60+", 1930: "F60+"}
    for ano, esperado in casos.items():
        assert categoria(Atleta(1, "Ana", ano, "F"), 2026) == esperado
    assert categoria(Atleta(2, "Rui", 2015, "M"), 2026) == "MSUB18"


def test_inscricao_duplicada():
    from corrida import Atleta, Prova
    p = Prova(2026)
    p.inscrever(Atleta(7, "Ana", 1990, "F"))
    with pytest.raises(ValueError):
        p.inscrever(Atleta(7, "Outra", 1980, "F"))


def test_registrar_chegada_erros_nao_alteram():
    from corrida import Atleta, Prova
    p = Prova(2026)
    p.inscrever(Atleta(7, "Ana", 1990, "F"))
    with pytest.raises(ValueError):
        p.registrar_chegada(8, "40:00")
    with pytest.raises(ValueError):
        p.registrar_chegada(7, "40:61")
    assert p.classificacao() == []
    p.registrar_chegada(7, "40:00")
    with pytest.raises(ValueError):
        p.registrar_chegada(7, "39:00")
    assert [(pos, a.numero, t) for pos, a, t in p.classificacao()] == [(1, 7, "0:40:00")]


def montar_prova():
    from corrida import Atleta, Prova
    p = Prova(2026)
    dados = [
        (1, "Ana", 1990, "F", "45:10"),
        (2, "Bia", 1992, "F", "44:59"),
        (3, "Caio", 1980, "M", "45:10"),
        (4, "Duda", 1985, "F", "45:10"),
        (5, "Eli", 2010, "M", "1:01:00"),
        (6, "Fê", 1960, "F", None),
        (7, "Gui", 1979, "M", "0:44:00"),
    ]
    for numero, nome, ano, sexo, tempo in dados:
        p.inscrever(Atleta(numero, nome, ano, sexo))
    for numero, _, _, _, tempo in dados:
        if tempo:
            p.registrar_chegada(numero, tempo)
    return p


def test_classificacao_geral_com_empates():
    p = montar_prova()
    assert [(pos, a.numero, t) for pos, a, t in p.classificacao()] == [
        (1, 7, "0:44:00"), (2, 2, "0:44:59"), (3, 1, "0:45:10"), (3, 3, "0:45:10"), (3, 4, "0:45:10"), (6, 5, "1:01:00"),
    ]


def test_classificacao_por_categoria():
    p = montar_prova()
    assert [(pos, a.numero) for pos, a, _ in p.classificacao(categoria="F30-39")] == [(1, 2), (2, 1)]
    assert [(pos, a.numero) for pos, a, _ in p.classificacao("M40-49")] == [(1, 7), (2, 3)]
    assert [(pos, a.numero) for pos, a, _ in p.classificacao("F40-49")] == [(1, 4)]
    assert p.classificacao("F60+") == []
    assert p.classificacao("X") == []


def test_empate_na_categoria_e_formatos_equivalentes():
    from corrida import Atleta, Prova
    p = Prova(2026)
    for num, nome, tempo in ((20, "Zoe", "75:00"), (10, "Ana", "1:15:00"), (15, "Bia", "1:16:00")):
        p.inscrever(Atleta(num, nome, 1990, "F"))
        p.registrar_chegada(num, tempo)
    p.inscrever(Atleta(1, "Leo", 1990, "M"))
    p.registrar_chegada(1, "30:00")
    assert [(pos, a.numero, t) for pos, a, t in p.classificacao("F30-39")] == [
        (1, 10, "1:15:00"), (1, 20, "1:15:00"), (3, 15, "1:16:00"),
    ]
