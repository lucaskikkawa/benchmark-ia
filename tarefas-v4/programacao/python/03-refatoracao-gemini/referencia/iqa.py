from dataclasses import dataclass
from decimal import Decimal, ROUND_DOWN, ROUND_HALF_UP
from types import MappingProxyType


@dataclass(frozen=True)
class Faixa:
    c_lo: Decimal
    c_hi: Decimal
    i_lo: int
    i_hi: int


@dataclass(frozen=True)
class EspecificacaoPoluente:
    quantizacao: Decimal
    faixas: tuple[Faixa, ...]


_INDICES = ((0, 50), (51, 100), (101, 150), (151, 200), (201, 300), (301, 500))


def _montar_faixas(pares_c: tuple[tuple[str, str], ...]) -> tuple[Faixa, ...]:
    return tuple(
        Faixa(Decimal(c_lo), Decimal(c_hi), i_lo, i_hi)
        for (c_lo, c_hi), (i_lo, i_hi) in zip(pares_c, _INDICES)
    )


POLUENTES = MappingProxyType({
    "PM25": EspecificacaoPoluente(
        Decimal("0.1"),
        _montar_faixas((
            ("0.0", "12.0"),
            ("12.1", "35.4"),
            ("35.5", "55.4"),
            ("55.5", "150.4"),
            ("150.5", "250.4"),
            ("250.5", "500.4"),
        )),
    ),
    "PM10": EspecificacaoPoluente(
        Decimal("1"),
        _montar_faixas((
            ("0", "54"),
            ("55", "154"),
            ("155", "254"),
            ("255", "354"),
            ("355", "424"),
            ("425", "604"),
        )),
    ),
    "O3": EspecificacaoPoluente(
        Decimal("0.001"),
        _montar_faixas((
            ("0.000", "0.054"),
            ("0.055", "0.070"),
            ("0.071", "0.085"),
            ("0.086", "0.105"),
            ("0.106", "0.200"),
            ("0.201", "0.404"),
        )),
    ),
    "NO2": EspecificacaoPoluente(
        Decimal("1"),
        _montar_faixas((
            ("0", "53"),
            ("54", "100"),
            ("101", "360"),
            ("361", "649"),
            ("650", "1249"),
            ("1250", "2049"),
        )),
    ),
})

CLASSIFICACOES: tuple[tuple[int, str, str], ...] = (
    (50, "boa", "baixo"),
    (100, "moderada", "moderado"),
    (150, "ruim_sensiveis", "alto_grupos_sensiveis"),
    (200, "ruim", "alto"),
    (300, "muito_ruim", "muito_alto"),
    (500, "pessima", "emergencia"),
)


def _normalizar_poluente(poluente: str) -> str:
    if not isinstance(poluente, str):
        raise ValueError("Poluente deve ser string")
    chave = poluente.strip().upper()
    if chave not in POLUENTES:
        raise ValueError(f"Poluente desconhecido: {poluente}")
    return chave


def calcular_subindice(poluente: str, concentracao: float) -> int:
    chave = _normalizar_poluente(poluente)
    if isinstance(concentracao, bool) or not isinstance(concentracao, (int, float)):
        raise ValueError("Concentração deve ser numérica")
    concentracao_decimal = Decimal(concentracao) if isinstance(concentracao, int) else Decimal(str(concentracao))
    if not concentracao_decimal.is_finite() or concentracao_decimal < 0:
        raise ValueError("Concentração deve ser finita e >= 0")

    spec = POLUENTES[chave]
    if concentracao_decimal >= spec.faixas[-1].c_hi:
        return 500
    c_trunc = concentracao_decimal.quantize(spec.quantizacao, rounding=ROUND_DOWN)

    for faixa in spec.faixas:
        if faixa.c_lo <= c_trunc <= faixa.c_hi:
            numerador = (faixa.i_hi - faixa.i_lo) * (c_trunc - faixa.c_lo)
            bruto = numerador / (faixa.c_hi - faixa.c_lo) + faixa.i_lo
            return int(bruto.quantize(Decimal("1"), rounding=ROUND_HALF_UP))

    return 500


def classificar_iqa(indice: int) -> dict:
    if isinstance(indice, bool) or not isinstance(indice, int) or not (0 <= indice <= 500):
        raise ValueError("Índice IQA deve ser inteiro entre 0 e 500")
    for limite, categoria, risco in CLASSIFICACOES:
        if indice <= limite:
            return {"categoria": categoria, "risco": risco}
    raise ValueError("Índice IQA fora da faixa")


def avaliar_qualidade_ar(medicoes: dict[str, float | None]) -> dict:
    if not isinstance(medicoes, dict):
        raise ValueError("medicoes deve ser um dicionário")

    subindices: dict[str, int] = {}
    chaves_vistas: set[str] = set()
    for pol_raw, conc in medicoes.items():
        chave = _normalizar_poluente(pol_raw)
        if chave in chaves_vistas:
            raise ValueError(f"Poluente duplicado nas medições: {chave}")
        chaves_vistas.add(chave)
        if conc is None:
            continue
        subindices[chave] = calcular_subindice(chave, conc)

    if not subindices:
        raise ValueError("Nenhuma medição válida fornecida")

    poluente_dom, iqa = min(subindices.items(), key=lambda par: (-par[1], par[0]))
    classif = classificar_iqa(iqa)
    return {
        "iqa": iqa,
        "categoria": classif["categoria"],
        "risco": classif["risco"],
        "poluente_dominante": poluente_dom,
        "subindices": subindices,
    }


def avaliar_lote(registros: list[dict]) -> list[dict]:
    if not isinstance(registros, list):
        raise ValueError("registros deve ser uma lista")
    resultados: list[dict] = []
    for reg in registros:
        if not isinstance(reg, dict) or "estacao" not in reg or "medicoes" not in reg:
            raise ValueError("Registro inválido")
        estacao = reg["estacao"]
        if not isinstance(estacao, str) or not estacao.strip():
            raise ValueError("estacao deve ser string não vazia")
        avaliacao = avaliar_qualidade_ar(reg["medicoes"])
        resultados.append({"estacao": estacao, **avaliacao})
    return resultados
