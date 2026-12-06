import pytest

import frete


def test_tarifa_base():
    assert frete.calcular_frete(1) == frete.calcular_frete(1000) == 750


def test_inicio_de_bloco():
    assert frete.calcular_frete(1001) == 975


def test_limite_de_bloco():
    assert [frete.calcular_frete(peso) for peso in (1500, 1501)] == [975, 1200]


def test_cupom_abate_depois_do_expresso():
    assert frete.calcular_frete(1001, True, 1000) == 455


def test_piso_de_zero():
    assert frete.calcular_frete(500, cupom_centavos=900) == 0


def test_peso_invalido():
    with pytest.raises(ValueError):
        frete.calcular_frete(0)


def test_cupom_invalido():
    with pytest.raises(ValueError):
        frete.calcular_frete(100, cupom_centavos=-1)


def test_formatacao_de_centavos_e_milhares():
    assert frete.formatar_frete(5) == 'Frete: R$ 0,05'
    assert frete.formatar_frete(123405) == 'Frete: R$ 1234,05'


def test_recibo_legado():
    assert frete.recibo(1501, True, 10) == 'Frete: R$ 16,70'


def test_recibo_delega_em_ordem(monkeypatch):
    chamadas = []

    def calcular(peso_g, expresso, cupom_centavos):
        chamadas.append(('cálculo', peso_g, expresso, cupom_centavos))
        return 321

    def formatar(centavos):
        chamadas.append(('formatação', centavos))
        return 'recibo formatado'

    monkeypatch.setattr(frete, 'calcular_frete', calcular)
    monkeypatch.setattr(frete, 'formatar_frete', formatar)
    assert frete.recibo(111, True, 7) == 'recibo formatado'
    assert chamadas == [('cálculo', 111, True, 7), ('formatação', 321)]


def test_varios_blocos_incompletos():
    assert frete.calcular_frete(2001) == 1425
    assert frete.calcular_frete(3000, True) == 750 + 225 * 4 + 480


def test_formatacao_de_zero_e_reais_inteiros():
    assert frete.formatar_frete(0) == 'Frete: R$ 0,00'
    assert frete.formatar_frete(1200) == 'Frete: R$ 12,00'
