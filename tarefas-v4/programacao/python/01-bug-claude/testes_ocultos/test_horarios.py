import pytest

from horarios import espera, formatar, maior_intervalo, para_minutos, proximas_partidas

GRADE = ["22:30", "6:00", "06:00", "9:15", "10:05", "23:50", "13:40"]


def test_para_minutos_validos():
    assert para_minutos("0:00") == 0
    assert para_minutos("7:05") == 425
    assert para_minutos("07:05") == 425
    assert para_minutos(" 23:59 ") == 1439
    assert formatar(425) == "07:05"


@pytest.mark.parametrize("texto", ["24:00", "12:60", "7:5", "123:00", "-1:00", "12h30", "", "12:30:00", "ab:cd"])
def test_para_minutos_invalidos(texto):
    with pytest.raises(ValueError):
        para_minutos(texto)


def test_proximas_ordem_numerica_e_normalizada():
    assert proximas_partidas(GRADE, "5:00") == ["06:00", "09:15", "10:05"]
    assert proximas_partidas(GRADE, "09:16", 2) == ["10:05", "13:40"]


def test_proximas_inclui_horario_exato():
    assert proximas_partidas(GRADE, "9:15", 1) == ["09:15"]


def test_proximas_volta_pela_meia_noite():
    assert proximas_partidas(GRADE, "23:00", 4) == ["23:50", "06:00", "09:15", "10:05"]
    assert proximas_partidas(GRADE, "23:55", 1) == ["06:00"]


def test_proximas_sem_repetidos_e_n_grande():
    resultado = proximas_partidas(GRADE, "12:00", 50)
    assert resultado == ["13:40", "22:30", "23:50", "06:00", "09:15", "10:05"]


def test_proximas_n_zero_negativo_e_grade_vazia():
    assert proximas_partidas(GRADE, "12:00", 0) == []
    assert proximas_partidas([], "12:00") == []
    with pytest.raises(ValueError):
        proximas_partidas(GRADE, "12:00", -1)


def test_espera():
    assert espera(GRADE, "9:15") == 0
    assert espera(GRADE, "9:00") == 15
    assert espera(GRADE, "23:51") == 6 * 60 + 9
    with pytest.raises(ValueError):
        espera([], "10:00")


def test_maior_intervalo():
    assert maior_intervalo(GRADE) == 530  # 13:40 -> 22:30
    assert maior_intervalo(["6:00", "12:00", "20:00"]) == 600  # 20:00 -> 06:00 do dia seguinte
    assert maior_intervalo(["0:00", "12:00", "18:00"]) == 720
    assert maior_intervalo(["8:00", "08:00"]) == 1440
    with pytest.raises(ValueError):
        maior_intervalo([])


def test_nao_modifica_grade():
    grade = list(GRADE)
    proximas_partidas(grade, "23:00", 10)
    espera(grade, "1:00")
    maior_intervalo(grade)
    assert grade == GRADE


def test_meia_noite_exata_e_horario_com_sinal_ou_espaco_interno():
    for invalido in ("+1:00", "1:+5", "12: 30", " 1 :00"):
        with pytest.raises(ValueError):
            para_minutos(invalido)
    assert espera(["0:00"], "23:59") == 1
    assert proximas_partidas(["0:00", "00:00"], "0:00", 5) == ["00:00"]
