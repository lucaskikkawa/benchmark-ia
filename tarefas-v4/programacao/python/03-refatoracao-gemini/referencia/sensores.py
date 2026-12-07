from datetime import date
from decimal import Decimal
import re
from types import MappingProxyType
import unicodedata

POLUENTES_CANONICOS: tuple[str, ...] = ("PM25", "PM10", "O3", "NO2", "CO")
_ALIAS_RE = re.compile(r"[\s._-]+")
_DATA_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$", re.ASCII)
_UG = MappingProxyType({"ug/m3": Decimal("1"), "mg/m3": Decimal("1000")})
_PPM = MappingProxyType({"ppm": Decimal("1"), "ppb": Decimal("0.001")})
_PPB = MappingProxyType({"ppb": Decimal("1"), "ppm": Decimal("1000")})
UNIDADES_POR_POLUENTE = MappingProxyType({"PM25": _UG, "PM10": _UG, "O3": _PPM, "NO2": _PPB, "CO": _PPM})


def normalizar_poluente(poluente: str) -> str:
    if not isinstance(poluente, str):
        raise ValueError("Poluente deve ser string")
    chave = _ALIAS_RE.sub("", unicodedata.normalize("NFC", poluente).strip()).upper()
    if chave not in UNIDADES_POR_POLUENTE:
        raise ValueError(f"Poluente desconhecido: {poluente}")
    return chave


def normalizar_estacao(estacao: str) -> str:
    if not isinstance(estacao, str) or not estacao.strip():
        raise ValueError("estacao deve ser string não vazia")
    return unicodedata.normalize("NFC", " ".join(estacao.split()))


def validar_data(valor: str) -> str:
    if not isinstance(valor, str) or not (m := _DATA_RE.match(valor)):
        raise ValueError(f"data inválida: {valor}")
    date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    return valor


def validar_janela_datas(data_inicio: str | None, data_fim: str | None) -> tuple[str | None, str | None]:
    di = None if data_inicio is None else validar_data(data_inicio)
    df = None if data_fim is None else validar_data(data_fim)
    if di is not None and df is not None and di > df:
        raise ValueError("data_inicio não pode ser posterior a data_fim")
    return di, df


def normalizar_concentracao(poluente_canonico: str, concentracao) -> Decimal:
    if not isinstance(poluente_canonico, str) or poluente_canonico not in UNIDADES_POR_POLUENTE:
        raise ValueError(f"Poluente deve estar na forma canônica: {poluente_canonico}")
    fator, valor = Decimal("1"), concentracao
    if isinstance(concentracao, tuple):
        if len(concentracao) != 2:
            raise ValueError("Tupla de concentração deve ter (valor, unidade)")
        valor, unidade_raw = concentracao
        if not isinstance(unidade_raw, str) or not unidade_raw.strip():
            raise ValueError("Unidade deve ser string não vazia")
        unidade = unicodedata.normalize("NFC", unidade_raw).strip().lower().replace("µ", "u").replace("μ", "u")
        if unidade not in UNIDADES_POR_POLUENTE[poluente_canonico]:
            raise ValueError(f"Unidade incompatível: {unidade_raw}")
        fator = UNIDADES_POR_POLUENTE[poluente_canonico][unidade]
    if isinstance(valor, bool) or not isinstance(valor, (int, float, Decimal)):
        raise ValueError("Concentração deve ser numérica")
    dec = valor if isinstance(valor, Decimal) else (Decimal(valor) if isinstance(valor, int) else Decimal(str(valor)))
    if not dec.is_finite() or dec < 0:
        raise ValueError("Concentração deve ser finita e >= 0")
    return dec * fator


def normalizar_medicoes(medicoes: dict) -> dict[str, Decimal]:
    if not isinstance(medicoes, dict):
        raise ValueError("medicoes deve ser um dicionário")
    saida: dict[str, Decimal] = {}
    vistas: set[str] = set()
    for pol_raw, conc in medicoes.items():
        chave = normalizar_poluente(pol_raw)
        if chave in vistas:
            raise ValueError(f"Poluente duplicado nas medições: {chave}")
        vistas.add(chave)
        if conc is not None:
            saida[chave] = normalizar_concentracao(chave, conc)
    return saida


def normalizar_registro(registro: dict) -> dict:
    if not isinstance(registro, dict) or "estacao" not in registro or "medicoes" not in registro:
        raise ValueError("Registro deve ser dict com 'estacao' e 'medicoes'")
    item: dict = {"estacao": normalizar_estacao(registro["estacao"]), "medicoes": normalizar_medicoes(registro["medicoes"])}
    if "data" in registro:
        item["data"] = validar_data(registro["data"])
    return item
