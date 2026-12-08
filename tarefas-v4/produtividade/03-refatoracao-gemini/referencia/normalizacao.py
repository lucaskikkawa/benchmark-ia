from decimal import Decimal, ROUND_HALF_EVEN, ROUND_HALF_UP
import unicodedata

_ZERO, _CEM = Decimal("0"), Decimal("100")
_MODOS = {"half_up": ROUND_HALF_UP, "half_even": ROUND_HALF_EVEN}


def obter_modo(arredondamento: str) -> str:
    if not isinstance(arredondamento, str) or arredondamento not in _MODOS:
        raise ValueError("arredondamento deve ser 'half_up' ou 'half_even'")
    return _MODOS[arredondamento]


def validar_bool(valor, campo: str) -> bool:
    if not isinstance(valor, bool):
        raise ValueError(f"{campo} deve ser bool")
    return valor


def validar_inteiro(valor, campo: str, minimo: int | None = 0, maximo: int | None = None) -> int:
    if isinstance(valor, bool) or not isinstance(valor, int):
        raise ValueError(f"{campo} inválido")
    if (minimo is not None and valor < minimo) or (maximo is not None and valor > maximo):
        raise ValueError(f"{campo} fora da faixa")
    return valor


def validar_decimal(valor, campo: str, minimo: Decimal | None = _ZERO, maximo: Decimal | None = None) -> Decimal:
    if isinstance(valor, bool) or not isinstance(valor, (int, float, Decimal)):
        raise ValueError(f"{campo} deve ser numérico")
    dec = valor if isinstance(valor, Decimal) else Decimal(str(valor))
    if not dec.is_finite() or (minimo is not None and dec < minimo) or (maximo is not None and dec > maximo):
        raise ValueError(f"{campo} inválido")
    return dec


def normalizar_texto(valor: str, campo: str = "texto") -> str:
    if not isinstance(valor, str):
        raise ValueError(f"{campo} deve ser string")
    norm = " ".join(unicodedata.normalize("NFC", valor).split())
    if not norm:
        raise ValueError(f"{campo} não pode ser vazio")
    return norm


def arredondar_inteiro(valor: Decimal, arredondamento: str = "half_up") -> int:
    return int(valor.quantize(Decimal("1"), rounding=obter_modo(arredondamento)))


def arredondar_centavos(valor: float | int | Decimal, arredondamento: str = "half_up") -> int:
    return arredondar_inteiro(validar_decimal(valor, "valor", minimo=None) * _CEM, arredondamento)


def centavos_para_reais(centavos: int) -> float:
    validar_inteiro(centavos, "centavos", minimo=None)
    return float((Decimal(centavos) / _CEM).quantize(Decimal("0.01")))


def preparar_itens(itens: list[dict], arredondamento: str = "half_up") -> dict:
    """Valida, normaliza e converte itens para centavos sem mutar a entrada."""
    obter_modo(arredondamento)
    if not isinstance(itens, list):
        raise ValueError("itens deve ser uma lista")
    ativos, cancelados = [], 0
    for idx, item in enumerate(itens):
        if not isinstance(item, dict) or not {"nome", "categoria", "preco_unitario", "quantidade"} <= item.keys():
            raise ValueError("Item inválido ou incompleto")
        nome = normalizar_texto(item["nome"], "nome")
        cat = normalizar_texto(item["categoria"], "categoria").casefold()
        preco = validar_decimal(item["preco_unitario"], "preco_unitario")
        qtd = validar_inteiro(item["quantidade"], "quantidade", 1)
        desc_pct = validar_decimal(item.get("desconto_pct", 0.0), "desconto_pct", _ZERO, _CEM)
        cancelado = validar_bool(item.get("cancelado", False), "cancelado")
        isento = validar_bool(item.get("isento_taxa", False), "isento_taxa")
        if cancelado:
            cancelados += 1
            continue
        bruto = arredondar_centavos(preco * Decimal(qtd), arredondamento)
        liquido = arredondar_inteiro(Decimal(bruto) * (_CEM - desc_pct) / _CEM, arredondamento)
        ativos.append({
            "idx": idx, "nome": nome, "categoria": cat, "quantidade": qtd,
            "bruto_centavos": bruto, "liquido_centavos": liquido,
            "desconto_pct": desc_pct, "isento_taxa": isento,
        })
    bruto_total = sum(it["bruto_centavos"] for it in ativos)
    apos_itens = sum(it["liquido_centavos"] for it in ativos)
    return {
        "ativos": ativos, "itens_cancelados": cancelados, "subtotal_bruto_centavos": bruto_total,
        "subtotal_apos_itens_centavos": apos_itens, "desconto_itens_centavos": bruto_total - apos_itens,
    }


def normalizar_cupom(cupom: dict | None, arredondamento: str = "half_up") -> dict | None:
    """Valida e normaliza cupom para a camada de precificação."""
    obter_modo(arredondamento)
    if cupom is None:
        return None
    if not isinstance(cupom, dict) or cupom.get("tipo") not in ("percentual", "valor_fixo") or "valor" not in cupom:
        raise ValueError("cupom inválido")
    cat_raw, cats_raw = cupom.get("categoria"), cupom.get("categorias")
    if cat_raw is not None and cats_raw is not None:
        raise ValueError("cupom não pode informar 'categoria' e 'categorias' simultaneamente")
    categorias: frozenset[str] | None = None
    if cat_raw is not None:
        categorias = frozenset({normalizar_texto(cat_raw, "categoria").casefold()})
    elif cats_raw is not None:
        if not isinstance(cats_raw, list) or not cats_raw:
            raise ValueError("categorias deve ser lista não vazia")
        categorias = frozenset(normalizar_texto(c, "categorias").casefold() for c in cats_raw)
    tipo, teto_raw = cupom["tipo"], cupom.get("teto_desconto")
    return {
        "tipo": tipo, "categorias": categorias,
        "valor": validar_decimal(cupom["valor"], "valor", _ZERO, _CEM if tipo == "percentual" else None),
        "valor_minimo_centavos": arredondar_centavos(validar_decimal(cupom.get("valor_minimo", 0.0), "valor_minimo"), arredondamento),
        "min_quantidade_elegivel": validar_inteiro(cupom.get("min_quantidade_elegivel", 0), "min_quantidade_elegivel"),
        "teto_centavos": None if teto_raw is None else arredondar_centavos(validar_decimal(teto_raw, "teto_desconto"), arredondamento),
        "nao_cumulativo": validar_bool(cupom.get("nao_cumulativo", False), "nao_cumulativo"),
    }
