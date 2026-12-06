import copy
import pytest
from boletim import avaliar_aluno


def test_media_ponderada_basica_aprovado():
    avs = [{"nota": 8.0, "peso": 2}, {"nota": 6.5, "peso": 3}]
    # (16 + 19.5) / 5 = 35.5 / 5 = 7.1
    res = avaliar_aluno(avs, presencas=18, total_aulas=20)
    assert res == {
        "media_inicial": 7.1,
        "media_final": 7.1,
        "frequencia": 90.0,
        "situacao": "aprovado",
    }


def test_frequencia_exata_75_aprova():
    avs = [{"nota": 7.0, "peso": 1}]
    res = avaliar_aluno(avs, presencas=15, total_aulas=20)
    assert res["frequencia"] == 75.0
    assert res["situacao"] == "aprovado"


def test_frequencia_arredondada_para_75_permite_recuperacao():
    res = avaliar_aluno([{"nota": 4, "peso": 1}], 14999, 20000, nota_recuperacao=6)
    assert res["frequencia"] == 75.0
    assert res["media_inicial"] == 4.0
    assert res["media_final"] == 6.0
    assert res["situacao"] == "aprovado_recuperacao"


def test_reprovado_falta_prevalece_sobre_nota_alta_e_recuperacao():
    avs = [{"nota": 9.5, "peso": 1}, {"nota": 10.0, "peso": 1}]
    res = avaliar_aluno(avs, presencas=74, total_aulas=100, nota_recuperacao=10.0)
    assert res["frequencia"] == 74.0
    assert res["media_inicial"] == 9.8
    assert res["media_final"] == 9.8
    assert res["situacao"] == "reprovado_falta"


def test_arredondamento_half_up_nao_bancario():
    # 6.95 -> 7.0 (em float/round padrão pode falhar ou arredondar para par)
    avs = [{"nota": 6.9, "peso": 1}, {"nota": 7.0, "peso": 1}]
    res = avaliar_aluno(avs, presencas=10, total_aulas=10)
    assert res["media_inicial"] == 7.0
    assert res["situacao"] == "aprovado"

    # 5.95 -> 6.0 com recuperacao
    avs2 = [{"nota": 5.9, "peso": 1}, {"nota": 6.0, "peso": 1}]
    res2 = avaliar_aluno(avs2, presencas=10, total_aulas=10, nota_recuperacao=5.0)
    assert res2["media_inicial"] == 6.0
    assert res2["media_final"] == 6.0
    assert res2["situacao"] == "aprovado_recuperacao"


def test_recuperacao_substitui_menor_nota_e_desempata_por_maior_peso():
    # Duas avaliações com nota 4.0: peso 1 e peso 3. Deve substituir a de peso 3!
    avs = [
        {"nota": 4.0, "peso": 1},
        {"nota": 4.0, "peso": 3},
        {"nota": 7.0, "peso": 2},
    ]
    # Inicial: (4 + 12 + 14) / 6 = 30 / 6 = 5.0
    # Se substituir peso 3 por 8.0: (4 + 24 + 14) / 6 = 42 / 6 = 7.0 -> aprovado_recuperacao
    # Se substituísse peso 1 por 8.0: (8 + 12 + 14) / 6 = 34 / 6 = 5.7 -> reprovado_nota
    res = avaliar_aluno(avs, presencas=16, total_aulas=20, nota_recuperacao=8.0)
    assert res["media_inicial"] == 5.0
    assert res["media_final"] == 7.0
    assert res["situacao"] == "aprovado_recuperacao"


def test_recuperacao_ignora_avaliacao_peso_zero():
    avs = [
        {"nota": 0.0, "peso": 0},
        {"nota": 4.0, "peso": 2},
        {"nota": 7.0, "peso": 2},
    ]
    # Inicial: 22 / 4 = 5.5
    # Deve substituir a de nota 4.0 (peso 2), não a de nota 0.0 (peso 0)
    # Final: (8.0*2 + 7.0*2) / 4 = 7.5
    res = avaliar_aluno(avs, presencas=20, total_aulas=20, nota_recuperacao=8.0)
    assert res["media_inicial"] == 5.5
    assert res["media_final"] == 7.5
    assert res["situacao"] == "aprovado_recuperacao"


def test_recuperacao_nao_piora_nota():
    avs = [{"nota": 5.5, "peso": 1}, {"nota": 6.5, "peso": 1}]
    # Inicial = 6.0; nota_recuperacao 3.0 < 5.5 -> não substitui -> final continua 6.0
    res = avaliar_aluno(avs, presencas=10, total_aulas=10, nota_recuperacao=3.0)
    assert res["media_inicial"] == 6.0
    assert res["media_final"] == 6.0
    assert res["situacao"] == "aprovado_recuperacao"


def test_aprovado_direto_nao_aplica_recuperacao():
    avs = [{"nota": 6.0, "peso": 1}, {"nota": 8.0, "peso": 1}]
    res = avaliar_aluno(avs, presencas=10, total_aulas=10, nota_recuperacao=10.0)
    assert res["media_inicial"] == 7.0
    assert res["media_final"] == 7.0
    assert res["situacao"] == "aprovado"


def test_faixas_sem_recuperacao_recuperacao_e_reprovado_nota():
    res_rec = avaliar_aluno([{"nota": 5.0, "peso": 1}], presencas=8, total_aulas=10)
    assert res_rec["situacao"] == "recuperacao"

    res_rep = avaliar_aluno([{"nota": 4.9, "peso": 1}], presencas=8, total_aulas=10)
    assert res_rep["situacao"] == "reprovado_nota"


def test_recuperacao_insuficiente_reprova():
    avs = [{"nota": 3.0, "peso": 2}, {"nota": 6.0, "peso": 2}]
    # Substitui 3.0 por 5.5 -> (11 + 12) / 4 = 5.75 -> 5.8 < 6.0
    res = avaliar_aluno(avs, presencas=15, total_aulas=20, nota_recuperacao=5.5)
    assert res["media_final"] == 5.8
    assert res["situacao"] == "reprovado_nota"


def test_imutabilidade_avaliacoes():
    avs = [{"nota": 4.0, "peso": 2}, {"nota": 7.0, "peso": 2}]
    copia = copy.deepcopy(avs)
    avaliar_aluno(avs, presencas=18, total_aulas=20, nota_recuperacao=9.0)
    assert avs == copia


def test_validacoes_entradas_invalidas():
    valido = [{"nota": 7.0, "peso": 1}]
    with pytest.raises(ValueError):
        avaliar_aluno([], 10, 10)
    with pytest.raises(ValueError):
        avaliar_aluno([{"nota": 7.0, "peso": 0}], 10, 10)
    with pytest.raises(ValueError):
        avaliar_aluno([{"nota": -0.1, "peso": 1}], 10, 10)
    with pytest.raises(ValueError):
        avaliar_aluno([{"nota": 10.1, "peso": 1}], 10, 10)
    with pytest.raises(ValueError):
        avaliar_aluno([{"nota": 7.0, "peso": -1}], 10, 10)
    with pytest.raises(ValueError):
        avaliar_aluno(valido, 10, 0)
    with pytest.raises(ValueError):
        avaliar_aluno(valido, 11, 10)
    with pytest.raises(ValueError):
        avaliar_aluno(valido, -1, 10)
    with pytest.raises(ValueError):
        avaliar_aluno(valido, True, 10)
    with pytest.raises(ValueError):
        avaliar_aluno(valido, 10, 10, nota_recuperacao=10.5)
    with pytest.raises(ValueError):
        avaliar_aluno(valido, 10, 10, nota_recuperacao=False)
