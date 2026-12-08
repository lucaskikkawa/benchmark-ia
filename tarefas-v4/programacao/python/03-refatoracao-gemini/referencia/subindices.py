from decimal import Decimal, ROUND_DOWN, ROUND_HALF_UP
from types import MappingProxyType
from typing import NamedTuple


class Faixa(NamedTuple):
    c_lo: Decimal
    c_hi: Decimal
    i_lo: int
    delta_i: Decimal
    delta_c: Decimal


class SpecPoluente(NamedTuple):
    quantizacao: Decimal
    teto_c: Decimal
    faixas: tuple[Faixa, ...]


_INDICES = ((0, 50), (51, 100), (101, 150), (151, 200), (201, 300), (301, 500))
CLASSIFICACOES: tuple[tuple[int, str, str], ...] = (
    (50, "boa", "baixo"), (100, "moderada", "moderado"), (150, "ruim_sensiveis", "alto_grupos_sensiveis"),
    (200, "ruim", "alto"), (300, "muito_ruim", "muito_alto"), (500, "pessima", "emergencia"),
)


def _spec(quant: str, pares: tuple[tuple[str, str], ...]) -> SpecPoluente:
    faixas = tuple(
        Faixa(Decimal(lo), Decimal(hi), i_lo, Decimal(i_hi - i_lo), Decimal(hi) - Decimal(lo))
        for (lo, hi), (i_lo, i_hi) in zip(pares, _INDICES)
    )
    return SpecPoluente(Decimal(quant), faixas[-1].c_hi, faixas)


POLUENTES = MappingProxyType({
    "PM25": _spec("0.1", (("0.0", "12.0"), ("12.1", "35.4"), ("35.5", "55.4"), ("55.5", "150.4"), ("150.5", "250.4"), ("250.5", "500.4"))),
    "PM10": _spec("1", (("0", "54"), ("55", "154"), ("155", "254"), ("255", "354"), ("355", "424"), ("425", "604"))),
    "O3": _spec("0.001", (("0.000", "0.054"), ("0.055", "0.070"), ("0.071", "0.085"), ("0.086", "0.105"), ("0.106", "0.200"), ("0.201", "0.404"))),
    "NO2": _spec("1", (("0", "53"), ("54", "100"), ("101", "360"), ("361", "649"), ("650", "1249"), ("1250", "2049"))),
    "CO": _spec("0.1", (("0.0", "4.4"), ("4.5", "9.4"), ("9.5", "12.4"), ("12.5", "15.4"), ("15.5", "30.4"), ("30.5", "50.4"))),
})


def calcular_subindice_normalizado(poluente: str, concentracao: Decimal) -> int:
    if not isinstance(poluente, str) or poluente not in POLUENTES:
        raise ValueError(f"Poluente deve estar na forma canônica: {poluente}")
    if not isinstance(concentracao, Decimal) or not concentracao.is_finite() or concentracao < 0:
        raise ValueError("Concentração normalizada deve ser Decimal finito e >= 0")
    spec = POLUENTES[poluente]
    if concentracao >= spec.teto_c:
        return 500
    c_trunc = concentracao.quantize(spec.quantizacao, rounding=ROUND_DOWN)
    for faixa in spec.faixas:
        if faixa.c_lo <= c_trunc <= faixa.c_hi:
            bruto = (faixa.delta_i * (c_trunc - faixa.c_lo)) / faixa.delta_c + faixa.i_lo
            return int(bruto.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    return 500


def calcular_subindices(medicoes_normalizadas: dict[str, Decimal]) -> dict[str, int]:
    if not isinstance(medicoes_normalizadas, dict):
        raise ValueError("medicoes_normalizadas deve ser um dicionário")
    return {pol: calcular_subindice_normalizado(pol, conc) for pol, conc in medicoes_normalizadas.items()}


def classificar_iqa(indice: int) -> dict[str, str]:
    if isinstance(indice, bool) or not isinstance(indice, int) or not (0 <= indice <= 500):
        raise ValueError("Índice IQA deve ser inteiro entre 0 e 500")
    for limite, categoria, risco in CLASSIFICACOES:
        if indice <= limite:
            return {"categoria": categoria, "risco": risco}
    raise ValueError("Índice IQA fora da faixa")
