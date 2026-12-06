from datetime import date

import pytest

import coletas


def maio(dia):
    return date(2024, 5, dia)


def test_dias_padrao_e_feriado():
    cal = coletas.CalendarioColetas(feriados=[maio(6)])
    assert cal.disponivel(maio(3)) is True
    assert cal.disponivel(maio(4)) is False
    assert cal.disponivel(maio(6)) is False


def test_calendario_de_fim_de_semana():
    cal = coletas.CalendarioColetas([6, 5], [maio(4)])
    assert cal.proxima(maio(3)) == maio(5)
    assert cal.entre(maio(3), maio(13)) == [maio(5), maio(11), maio(12)]


def test_proxima_inclui_o_dia():
    cal = coletas.CalendarioColetas()
    assert cal.proxima(maio(3)) == maio(3)


def test_ambos_os_extremos_inclusivos():
    assert coletas.CalendarioColetas().entre(maio(2), maio(3)) == [maio(2), maio(3)]


def test_intervalo_invertido_e_data_maxima():
    cal = coletas.CalendarioColetas([date.max.weekday()])
    assert cal.entre(maio(3), maio(2)) == []
    assert cal.entre(date.max, date.max) == [date.max]


def test_rejeita_sem_dias_ou_fora_da_faixa():
    for dias in ([], [-1], [1, 7]):
        with pytest.raises(ValueError):
            coletas.CalendarioColetas(dias)


def test_copia_colecoes_da_configuracao():
    dias, feriados = [4, 4], [maio(3)]
    cal = coletas.CalendarioColetas(dias, feriados)
    dias.append(5)
    feriados.clear()
    assert cal.entre(maio(3), maio(10)) == [maio(10)]


def test_iteraveis_de_passagem_unica():
    cal = coletas.CalendarioColetas(iter([0, 1]), iter([maio(6)]))
    assert cal.proxima(maio(6)) == maio(7)
    assert not cal.disponivel(maio(6))


def test_funcoes_legadas():
    assert coletas.proxima_coleta(maio(4), [maio(6)]) == maio(7)
    assert coletas.datas_de_coleta(maio(3), maio(7), [maio(6)]) == [maio(3), maio(7)]


def test_funcoes_legadas_delegam(monkeypatch):
    assert hasattr(coletas, 'CalendarioColetas')
    chamadas = []

    def proxima(self, dia):
        chamadas.append(('proxima', dia))
        return maio(8)

    def entre(self, inicio, fim):
        chamadas.append(('entre', inicio, fim))
        return [maio(9)]

    monkeypatch.setattr(coletas.CalendarioColetas, 'proxima', proxima)
    monkeypatch.setattr(coletas.CalendarioColetas, 'entre', entre)
    assert coletas.proxima_coleta(maio(4)) == maio(8)
    assert coletas.datas_de_coleta(maio(3), maio(7)) == [maio(9)]
    assert chamadas == [('proxima', maio(4)), ('entre', maio(3), maio(7))]
