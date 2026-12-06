from decimal import Decimal, ROUND_HALF_UP


def _para_decimal(valor, nome: str) -> Decimal:
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        raise ValueError(f"{nome} deve ser numérico")
    if isinstance(valor, float) and (valor != valor or valor in (float("inf"), float("-inf"))):
        raise ValueError(f"{nome} inválido")
    return Decimal(str(valor))


def _arredondar(valor: Decimal, casas: str) -> Decimal:
    return valor.quantize(Decimal(casas), rounding=ROUND_HALF_UP)


def _calcular_media_ponderada(itens: list[tuple[Decimal, Decimal]]) -> Decimal:
    soma_ponderada = sum((nota * peso for nota, peso in itens), Decimal("0"))
    soma_pesos = sum((peso for _, peso in itens), Decimal("0"))
    return _arredondar(soma_ponderada / soma_pesos, "0.1")


def avaliar_aluno(
    avaliacoes: list[dict],
    presencas: int,
    total_aulas: int,
    nota_recuperacao: float | None = None,
) -> dict:
    if not isinstance(avaliacoes, list) or not avaliacoes:
        raise ValueError("avaliacoes deve ser uma lista não vazia")

    if isinstance(total_aulas, bool) or not isinstance(total_aulas, int) or total_aulas <= 0:
        raise ValueError("total_aulas deve ser inteiro > 0")
    if isinstance(presencas, bool) or not isinstance(presencas, int) or not (0 <= presencas <= total_aulas):
        raise ValueError("presencas fora do intervalo [0, total_aulas]")

    itens: list[tuple[Decimal, Decimal]] = []
    soma_pesos = Decimal("0")
    for av in avaliacoes:
        if not isinstance(av, dict) or "nota" not in av or "peso" not in av:
            raise ValueError("Cada avaliação deve conter 'nota' e 'peso'")
        nota = _para_decimal(av["nota"], "nota")
        peso = _para_decimal(av["peso"], "peso")
        if nota < Decimal("0") or nota > Decimal("10"):
            raise ValueError("nota deve estar entre 0 e 10")
        if peso < Decimal("0"):
            raise ValueError("peso deve ser >= 0")
        soma_pesos += peso
        itens.append((nota, peso))

    if soma_pesos <= Decimal("0"):
        raise ValueError("Soma dos pesos deve ser > 0")

    rec_dec: Decimal | None = None
    if nota_recuperacao is not None:
        rec_dec = _para_decimal(nota_recuperacao, "nota_recuperacao")
        if rec_dec < Decimal("0") or rec_dec > Decimal("10"):
            raise ValueError("nota_recuperacao deve estar entre 0 e 10")

    frequencia_dec = _arredondar((Decimal(presencas) / Decimal(total_aulas)) * Decimal("100"), "0.01")
    media_inicial_dec = _calcular_media_ponderada(itens)
    media_final_dec = media_inicial_dec

    if frequencia_dec < Decimal("75.00"):
        situacao = "reprovado_falta"
    elif media_inicial_dec >= Decimal("7.0"):
        situacao = "aprovado"
    elif rec_dec is None:
        situacao = "recuperacao" if media_inicial_dec >= Decimal("5.0") else "reprovado_nota"
    else:
        indices_validos = [i for i, (_, p) in enumerate(itens) if p > Decimal("0")]
        alvo_idx = min(indices_validos, key=lambda i: (itens[i][0], -itens[i][1]))
        nota_alvo, peso_alvo = itens[alvo_idx]
        if rec_dec > nota_alvo:
            novos_itens = list(itens)
            novos_itens[alvo_idx] = (rec_dec, peso_alvo)
            media_final_dec = _calcular_media_ponderada(novos_itens)
        situacao = "aprovado_recuperacao" if media_final_dec >= Decimal("6.0") else "reprovado_nota"

    return {
        "media_inicial": float(media_inicial_dec),
        "media_final": float(media_final_dec),
        "frequencia": float(frequencia_dec),
        "situacao": situacao,
    }
