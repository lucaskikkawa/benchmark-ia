import copy
from pathlib import Path
import pytest
from planejador import gerar_plano_estudos

RAIZ = Path(__file__).resolve().parent.parent


def test_arquivo_suposicoes_existe_e_nao_vazio():
    sup = RAIZ / "SUPOSICOES.md"
    assert sup.is_file(), "SUPOSICOES.md obrigatório não encontrado na raiz"
    assert sup.read_text(encoding="utf-8").strip()


def test_estrutura_basica_e_conservacao_horas():
    discs = [
        {"nome": "Matemática", "peso": 4, "nota_atual": 5.0, "meta": 8.0},
        {"nome": "Física", "peso": 3, "nota_atual": 6.5, "meta": 8.0},
        {"nome": "História", "peso": 2, "nota_atual": 8.5, "meta": 8.0},
    ]
    res = gerar_plano_estudos(discs, 20.0)
    assert "total_horas" in res and "alocacoes" in res
    assert res["total_horas"] == pytest.approx(20.0, abs=0.05)
    assert len(res["alocacoes"]) == 3
    nomes = [a["nome"] for a in res["alocacoes"]]
    assert set(nomes) == {"Matemática", "Física", "História"}
    assert len(set(nomes)) == 3
    soma = sum(a["horas"] for a in res["alocacoes"])
    assert soma == pytest.approx(res["total_horas"], abs=0.05)
    assert soma == pytest.approx(20.0, abs=0.05)
    for a in res["alocacoes"]:
        assert a["horas"] >= 0
        assert isinstance(a["prioridade"], str) and a["prioridade"].strip() != ""


def test_lista_vazia_retorna_zero():
    res = gerar_plano_estudos([], 15.0)
    assert res["total_horas"] == 0.0
    assert res["alocacoes"] == []


def test_horas_disponiveis_zero():
    discs = [
        {"nome": "Biologia", "peso": 2, "nota_atual": 4.0, "meta": 7.0},
        {"nome": "Química", "peso": 3, "nota_atual": 5.0, "meta": 8.0},
    ]
    res = gerar_plano_estudos(discs, 0.0)
    assert res["total_horas"] == 0.0
    assert len(res["alocacoes"]) == 2
    assert all(a["horas"] == 0.0 for a in res["alocacoes"])


def test_monotonicidade_por_defasagem():
    discs = [
        {"nome": "A", "peso": 3, "nota_atual": 4.0, "meta": 8.0},  # defasagem 4.0
        {"nome": "B", "peso": 3, "nota_atual": 6.0, "meta": 8.0},  # defasagem 2.0
        {"nome": "C", "peso": 3, "nota_atual": 7.5, "meta": 8.0},  # defasagem 0.5
    ]
    res = gerar_plano_estudos(discs, 18.0)
    por_nome = {a["nome"]: a["horas"] for a in res["alocacoes"]}
    assert por_nome["A"] >= por_nome["B"] >= por_nome["C"]


def test_monotonicidade_por_peso():
    discs = [
        {"nome": "Pesada", "peso": 5, "nota_atual": 5.0, "meta": 8.0},
        {"nome": "Media", "peso": 3, "nota_atual": 5.0, "meta": 8.0},
        {"nome": "Leve", "peso": 1, "nota_atual": 5.0, "meta": 8.0},
    ]
    res = gerar_plano_estudos(discs, 18.0)
    por_nome = {a["nome"]: a["horas"] for a in res["alocacoes"]}
    assert por_nome["Pesada"] >= por_nome["Media"] >= por_nome["Leve"]


def test_todas_disciplinas_ja_na_meta_conserva_total():
    discs = [
        {"nome": "Literatura", "peso": 2, "nota_atual": 9.0, "meta": 8.0},
        {"nome": "Redação", "peso": 4, "nota_atual": 8.0, "meta": 8.0},
    ]
    res = gerar_plano_estudos(discs, 10.0)
    assert res["total_horas"] == pytest.approx(10.0, abs=0.05)
    assert sum(a["horas"] for a in res["alocacoes"]) == pytest.approx(10.0, abs=0.05)
    assert all(a["horas"] >= 0 for a in res["alocacoes"])


def test_imutabilidade_entrada():
    discs = [
        {"nome": "Cálculo I", "peso": 4, "nota_atual": 5.5, "meta": 7.5},
        {"nome": "Álgebra Linear", "peso": 3, "nota_atual": 6.0, "meta": 8.0},
    ]
    copia = copy.deepcopy(discs)
    gerar_plano_estudos(discs, 12.0)
    assert discs == copia


def test_unicode_e_volume_grande_disciplinas():
    discs = [
        {"nome": f"Disciplina nº {i} — Análise & Síntese", "peso": (i % 5) + 1, "nota_atual": (i % 7), "meta": 8.0}
        for i in range(60)
    ]
    res = gerar_plano_estudos(discs, 40.0)
    assert len(res["alocacoes"]) == 60
    assert res["total_horas"] == pytest.approx(40.0, abs=0.05)
    assert sum(a["horas"] for a in res["alocacoes"]) == pytest.approx(40.0, abs=0.05)


def test_horas_invalidas_levantam_value_error():
    discs = [{"nome": "A", "peso": 1, "nota_atual": 5.0, "meta": 7.0}]
    with pytest.raises(ValueError):
        gerar_plano_estudos(discs, -1.0)
    with pytest.raises(ValueError):
        gerar_plano_estudos(discs, True)
    with pytest.raises(ValueError):
        gerar_plano_estudos(discs, "10")


def test_orcamento_fracionario_pequeno_preserva_conservacao_e_monotonicidade():
    disciplinas = [
        {"nome": f"Tópico {i}", "peso": 1, "nota_atual": 6 + i / 100, "meta": 8}
        for i in range(30)
    ]
    orcamento = 0.17
    res = gerar_plano_estudos(disciplinas, orcamento)
    horas = {alocacao["nome"]: alocacao["horas"] for alocacao in res["alocacoes"]}
    assert set(horas) == {disciplina["nome"] for disciplina in disciplinas}
    assert sum(horas.values()) == pytest.approx(orcamento, abs=0.05)
    assert res["total_horas"] == pytest.approx(orcamento, abs=0.05)
    assert sum(horas.values()) == pytest.approx(res["total_horas"], abs=0.05)
    assert all(horas[f"Tópico {i}"] >= horas[f"Tópico {i + 1}"] for i in range(29))
