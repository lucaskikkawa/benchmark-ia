from decimal import Decimal, ROUND_HALF_UP


def _para_decimal(valor, nome: str) -> Decimal:
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        raise ValueError(f"{nome} deve ser numérico")
    if isinstance(valor, float) and (valor != valor or valor in (float("inf"), float("-inf"))):
        raise ValueError(f"{nome} inválido")
    return Decimal(str(valor))


def _para_centavos(valor: Decimal) -> int:
    return int((valor * Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _de_centavos(centavos: int) -> float:
    return float((Decimal(centavos) / Decimal("100")).quantize(Decimal("0.01")))


def _validar_inteiro_positivo(valor, nome: str) -> int:
    if isinstance(valor, bool) or not isinstance(valor, int) or valor < 1:
        raise ValueError(f"{nome} deve ser inteiro >= 1")
    return valor


def _validar_percentual(valor, nome: str) -> Decimal:
    dec = _para_decimal(valor, nome)
    if dec < Decimal("0") or dec > Decimal("100"):
        raise ValueError(f"{nome} deve estar entre 0 e 100")
    return dec


def _processar_itens(itens: list[dict]) -> tuple[list[tuple[str, int, int]], int]:
    if not isinstance(itens, list):
        raise ValueError("itens deve ser uma lista")
    ativos: list[tuple[str, int, int]] = []
    cancelados = 0
    for item in itens:
        if not isinstance(item, dict):
            raise ValueError("Cada item deve ser um dicionário")
        for chave in ("nome", "categoria", "preco_unitario", "quantidade"):
            if chave not in item:
                raise ValueError(f"Chave obrigatória ausente: {chave}")
        if not isinstance(item["nome"], str) or not isinstance(item["categoria"], str):
            raise ValueError("nome e categoria devem ser strings")
        preco = _para_decimal(item["preco_unitario"], "preco_unitario")
        if preco < Decimal("0"):
            raise ValueError("preco_unitario deve ser >= 0")
        qtd = _validar_inteiro_positivo(item["quantidade"], "quantidade")
        desc_pct = _validar_percentual(item.get("desconto_pct", 0.0), "desconto_pct")
        cancelado = item.get("cancelado", False)
        if not isinstance(cancelado, bool):
            raise ValueError("cancelado deve ser bool")

        if cancelado:
            cancelados += 1
            continue

        bruto_centavos = _para_centavos(preco * Decimal(qtd))
        fator = (Decimal("100") - desc_pct) / Decimal("100")
        liquido_centavos = int(
            (Decimal(bruto_centavos) * fator).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        )
        ativos.append((item["categoria"], bruto_centavos, liquido_centavos))
    return ativos, cancelados


def _calcular_desconto_cupom(
    ativos: list[tuple[str, int, int]],
    cupom: dict | None,
) -> int:
    if cupom is None:
        return 0
    if not isinstance(cupom, dict) or "tipo" not in cupom or "valor" not in cupom:
        raise ValueError("cupom inválido")
    tipo = cupom["tipo"]
    if tipo not in ("percentual", "valor_fixo"):
        raise ValueError(f"Tipo de cupom inválido: {tipo}")
    categoria = cupom.get("categoria")
    if categoria is not None and not isinstance(categoria, str):
        raise ValueError("categoria do cupom deve ser string ou None")

    if tipo == "percentual":
        valor = _validar_percentual(cupom["valor"], "valor")
    else:
        valor = _para_decimal(cupom["valor"], "valor")
        if valor < Decimal("0"):
            raise ValueError("valor do cupom deve ser >= 0")

    base_elegivel = sum(
        liq for cat, _, liq in ativos if categoria is None or cat == categoria
    )
    if tipo == "percentual":
        return int(
            (Decimal(base_elegivel) * valor / Decimal("100")).quantize(
                Decimal("1"), rounding=ROUND_HALF_UP
            )
        )
    return min(base_elegivel, _para_centavos(valor))


def dividir_conta(
    total: float,
    pessoas: int,
    pesos: list[float] | None = None,
) -> list[float]:
    total_dec = _para_decimal(total, "total")
    if total_dec < Decimal("0"):
        raise ValueError("total deve ser >= 0")
    n_pessoas = _validar_inteiro_positivo(pessoas, "pessoas")
    total_centavos = _para_centavos(total_dec)

    if pesos is None:
        base, resto = divmod(total_centavos, n_pessoas)
        cotas = [base + (1 if i < resto else 0) for i in range(n_pessoas)]
        return [_de_centavos(c) for c in cotas]

    if not isinstance(pesos, list) or len(pesos) != n_pessoas:
        raise ValueError("pesos deve ter tamanho igual a pessoas")
    pesos_dec = []
    for p in pesos:
        p_dec = _para_decimal(p, "peso")
        if p_dec < Decimal("0"):
            raise ValueError("peso deve ser >= 0")
        pesos_dec.append(p_dec)
    soma_pesos = sum(pesos_dec, Decimal("0"))
    if soma_pesos <= Decimal("0"):
        raise ValueError("Soma dos pesos deve ser > 0")

    cotas_base: list[int] = []
    restos: list[tuple[Decimal, int]] = []
    for i, p_dec in enumerate(pesos_dec):
        exato = (Decimal(total_centavos) * p_dec) / soma_pesos
        piso = int(exato)
        cotas_base.append(piso)
        restos.append((exato - Decimal(piso), i))

    faltam = total_centavos - sum(cotas_base)
    restos.sort(key=lambda par: (-par[0], par[1]))
    for k in range(faltam):
        cotas_base[restos[k][1]] += 1

    return [_de_centavos(c) for c in cotas_base]


def fechar_comanda(
    itens: list[dict],
    taxa_servico_pct: float = 10.0,
    cupom: dict | None = None,
    pessoas: int = 1,
) -> dict:
    taxa_pct = _validar_percentual(taxa_servico_pct, "taxa_servico_pct")
    n_pessoas = _validar_inteiro_positivo(pessoas, "pessoas")
    ativos, cancelados = _processar_itens(itens)

    subtotal_bruto = sum(bruto for _, bruto, _ in ativos)
    subtotal_apos_itens = sum(liq for _, _, liq in ativos)
    desconto_itens = subtotal_bruto - subtotal_apos_itens
    desconto_cupom = _calcular_desconto_cupom(ativos, cupom)
    subtotal_liquido = subtotal_apos_itens - desconto_cupom
    taxa_servico = int(
        (Decimal(subtotal_liquido) * taxa_pct / Decimal("100")).quantize(
            Decimal("1"), rounding=ROUND_HALF_UP
        )
    )
    total = subtotal_liquido + taxa_servico

    return {
        "subtotal_bruto": _de_centavos(subtotal_bruto),
        "desconto_itens": _de_centavos(desconto_itens),
        "desconto_cupom": _de_centavos(desconto_cupom),
        "taxa_servico": _de_centavos(taxa_servico),
        "total": _de_centavos(total),
        "itens_cancelados": cancelados,
        "divisao": dividir_conta(_de_centavos(total), n_pessoas),
    }
