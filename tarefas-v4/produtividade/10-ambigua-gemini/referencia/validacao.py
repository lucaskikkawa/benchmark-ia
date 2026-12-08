from decimal import Decimal, localcontext, ROUND_HALF_UP
import math
import unicodedata

ZERO = Decimal("0")
DEZ = Decimal("10")
_NUM_OBRIG = ("peso", "nota_atual", "meta")


def normalizar_nome(nome: str) -> str:
    return " ".join(unicodedata.normalize("NFC", nome).split())


def exigir_decimal(valor, campo: str, nao_neg: bool = False) -> Decimal:
    if not isinstance(valor, Decimal):
        raise TypeError(f"{campo} deve ser Decimal")
    if not valor.is_finite() or (nao_neg and valor < ZERO):
        raise ValueError(f"{campo} inválido")
    return valor


def _checar_num(valor, campo: str) -> None:
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        raise TypeError(f"{campo} deve ser int ou float")


def _validar_num(valor, campo: str, minimo: Decimal = ZERO, maximo: Decimal | None = None, estrito: bool = False) -> Decimal:
    if isinstance(valor, float) and not math.isfinite(valor):
        raise ValueError(f"{campo} deve ser finito")
    v = Decimal(str(valor))
    if not v.is_finite() or ((v <= minimo) if estrito else (v < minimo)) or (maximo is not None and v > maximo):
        raise ValueError(f"{campo} fora da faixa permitida")
    return v


def _exigir_multiplo(valor: Decimal, unidade: Decimal, campo: str) -> Decimal:
    if valor % unidade != 0:
        raise ValueError(f"{campo} deve ser múltiplo exato de {unidade}")
    return valor.quantize(unidade)


def _validar_tipos(disciplinas: list[dict], horas_disponiveis: float, casas_decimais: int) -> None:
    if not isinstance(disciplinas, list):
        raise TypeError("disciplinas deve ser list")
    _checar_num(horas_disponiveis, "horas_disponiveis")
    if isinstance(casas_decimais, bool) or not isinstance(casas_decimais, int):
        raise TypeError("casas_decimais deve ser int")
    for idx, item in enumerate(disciplinas):
        if not isinstance(item, dict):
            raise TypeError(f"disciplinas[{idx}] deve ser dict")
        if "nome" in item and not isinstance(item["nome"], str):
            raise TypeError("nome deve ser str")
        for campo in (*_NUM_OBRIG, "horas_min"):
            if campo in item:
                _checar_num(item[campo], campo)
        if "horas_max" in item and item["horas_max"] is not None:
            _checar_num(item["horas_max"], "horas_max")
        if "congelada" in item and not isinstance(item["congelada"], bool):
            raise TypeError("congelada deve ser bool")


def validar_entrada(disciplinas: list[dict], horas_disponiveis: float, *, casas_decimais: int = 2) -> dict:
    _validar_tipos(disciplinas, horas_disponiveis, casas_decimais)
    if not (0 <= casas_decimais <= 4):
        raise ValueError("casas_decimais deve estar em [0, 4]")

    with localcontext() as ctx:
        ctx.prec = 50
        unidade = Decimal("10") ** (-casas_decimais)
        zero_q = ZERO.quantize(unidade)
        orcamento = _validar_num(horas_disponiveis, "horas_disponiveis").quantize(unidade, rounding=ROUND_HALF_UP)

        normalizadas: list[dict] = []
        vistos: set[str] = set()
        soma_min = zero_q
        for item in disciplinas:
            if any(c not in item for c in ("nome", *_NUM_OBRIG)):
                raise ValueError("campo obrigatório ausente")
            nome = normalizar_nome(item["nome"])
            if not nome or nome.casefold() in vistos:
                raise ValueError(f"nome inválido ou duplicado: {nome!r}")
            vistos.add(nome.casefold())

            peso = _validar_num(item["peso"], "peso", estrito=True)
            nota_atual = _validar_num(item["nota_atual"], "nota_atual", maximo=DEZ)
            meta = _validar_num(item["meta"], "meta", maximo=DEZ)
            congelada = item.get("congelada", False)
            h_min = _exigir_multiplo(_validar_num(item.get("horas_min", 0), "horas_min"), unidade, "horas_min")
            h_max_raw = item.get("horas_max", None)
            h_max = None if h_max_raw is None else _exigir_multiplo(_validar_num(h_max_raw, "horas_max"), unidade, "horas_max")
            if (h_max is not None and h_min > h_max) or (congelada and h_min > ZERO):
                raise ValueError(f"conflito de restrições em {nome}")

            min_ef = zero_q if congelada else h_min
            soma_min += min_ef
            normalizadas.append({
                "nome": nome, "peso": peso, "nota_atual": nota_atual, "meta": meta,
                "defasagem": max(ZERO, meta - nota_atual), "congelada": congelada,
                "horas_min": min_ef, "horas_max": zero_q if congelada else h_max,
            })

        if soma_min > orcamento:
            raise ValueError("soma de horas_min excede orçamento")

    return {"orcamento": orcamento, "unidade": unidade, "casas_decimais": casas_decimais, "disciplinas": normalizadas}
