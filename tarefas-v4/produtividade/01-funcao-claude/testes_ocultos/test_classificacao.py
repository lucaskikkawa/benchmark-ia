import pytest

from classificacao import classificar


def test_exemplo_do_enunciado():
    assert classificar(["Vila Nova 2 x 1 Rio Branco", "Rio Branco 0 x 0 Caxias"]) == [
        ("Vila Nova", 3, 1, 1, 1, 2),
        ("Caxias", 1, 1, 0, 0, 0),
        ("Rio Branco", 1, 2, 0, -1, 1),
    ]


def test_vazio_e_linhas_em_branco():
    assert classificar([]) == []
    assert classificar(["", "   ", "\t"]) == []


def test_desempate_por_vitorias():
    # A: 3 empates (3 pts, 0 vitórias); B: 1 vitória e 2 derrotas (3 pts, 1 vitória)
    partidas = ["A 1 x 1 C", "A 0 x 0 D", "A 2 x 2 E", "B 1 x 0 C", "B 0 x 1 D", "B 0 x 1 E"]
    tabela = classificar(partidas)
    nomes = [t[0] for t in tabela]
    assert nomes.index("B") < nomes.index("A")
    assert ("A", 3, 3, 0, 0, 3) in tabela
    assert ("B", 3, 3, 1, -1, 1) in tabela


def test_desempate_por_saldo_e_gols_pro():
    partidas = ["A 3 x 0 X1", "B 5 x 2 X2", "C 4 x 1 X3", "D 1 x 0 X4"]
    tabela = classificar(partidas)
    assert [t[0] for t in tabela[:4]] == ["B", "C", "A", "D"]
    assert tabela[0] == ("B", 3, 1, 1, 3, 5)


def test_desempate_final_por_nome():
    tabela = classificar(["Zeta 1 x 1 Alfa", "beta 1 x 1 Gama"])
    assert [t[0] for t in tabela] == ["Alfa", "Gama", "Zeta", "beta"]


def test_nomes_com_espacos_digitos_e_letra_x():
    tabela = classificar(["Xerém 10 x 0 Caxias do Sul", "Atlético 1909 2 X 3 Xavantes"])
    assert tabela == [
        ("Xerém", 3, 1, 1, 10, 10),
        ("Xavantes", 3, 1, 1, 1, 3),
        ("Atlético 1909", 0, 1, 0, -1, 2),
        ("Caxias do Sul", 0, 1, 0, -10, 0),
    ]


def test_espacos_extras_tolerados():
    tabela = classificar(["   Vila Nova    2   x   1    Rio Branco   "])
    assert tabela == [("Vila Nova", 3, 1, 1, 1, 2), ("Rio Branco", 0, 1, 0, -1, 1)]


def test_nomes_diferenciam_maiusculas():
    tabela = classificar(["Bahia 1 x 0 bahia"])
    assert [t[0] for t in tabela] == ["Bahia", "bahia"]


@pytest.mark.parametrize("linha", [
    "Vila Nova 2 - 1 Rio Branco",
    "Vila Nova 2 x Rio Branco",
    "Vila Nova -1 x 1 Rio Branco",
    "Vila Nova dois x 1 Rio Branco",
    "2 x 1 Rio Branco",
    "Vila Nova 2x1 Rio Branco",
])
def test_linha_invalida(linha):
    with pytest.raises(ValueError):
        classificar(["A 1 x 0 B", linha])


def test_time_contra_ele_mesmo():
    with pytest.raises(ValueError):
        classificar(["Vila Nova 1 x 1 Vila Nova"])


def test_nome_com_x_isolado_e_digitos_no_final():
    tabela = classificar(["Time X 2 x 1 Time 10", "Time 10 0 x 0 Clube x"])
    assert tabela == [
        ("Time X", 3, 1, 1, 1, 2),
        ("Clube x", 1, 1, 0, 0, 0),
        ("Time 10", 1, 2, 0, -1, 1),
    ]


def test_visitante_vazio_e_gol_com_sinal_mais():
    for linha in ("Vila Nova 2 x 1", "Vila Nova 2 x 1   ", "Vila Nova +2 x 1 Rio Branco", "Vila Nova 2 x -1 Rio Branco"):
        with pytest.raises(ValueError):
            classificar([linha])


def test_campeonato_maior_e_nao_modifica_entrada():
    times = [f"Time {i}" for i in range(6)]
    partidas = []
    for i, a in enumerate(times):
        for j, b in enumerate(times):
            if a != b:
                partidas.append(f"{a} {(i * 7 + j) % 4} x {(i + j * 3) % 3} {b}")
    copia = list(partidas)
    tabela = classificar(partidas)
    assert partidas == copia
    assert len(tabela) == 6
    assert all(t[2] == 10 for t in tabela)
    assert sum(t[4] for t in tabela) == 0
    chaves = [(-p, -v, -s, -g, n) for n, p, _, v, s, g in tabela]
    assert chaves == sorted(chaves)
    total_pontos = sum(t[1] for t in tabela)
    empates = sum(1 for p in partidas if p.split()[2] == p.split()[4])
    assert total_pontos == 3 * len(partidas) - empates
