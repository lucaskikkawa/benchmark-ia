def avaliar_aluno(
    avaliacoes: list[dict],
    presencas: int,
    total_aulas: int,
    nota_recuperacao: float | None = None,
) -> dict:
    """Versão legada com bugs a serem corrigidos."""
    if not avaliacoes:
        raise ValueError("Lista de avaliações vazia")

    soma = sum(a["nota"] * a["peso"] for a in avaliacoes)
    # BUG 1: divide pela quantidade de avaliações em vez da soma dos pesos
    media_inicial = round(soma / len(avaliacoes), 1)

    # BUG 2: não valida total_aulas == 0 nem presencas fora do intervalo
    frequencia = round((presencas / total_aulas) * 100, 2)

    media_final = media_inicial
    if nota_recuperacao is not None:
        # BUG 3: muta a lista original, substitui mesmo se nota_recuperacao for menor
        # e não filtra peso == 0 nem desempata pelo maior peso
        menor = min(avaliacoes, key=lambda a: a["nota"])
        menor["nota"] = nota_recuperacao
        media_final = round(
            sum(a["nota"] * a["peso"] for a in avaliacoes) / len(avaliacoes), 1
        )

    # BUG 4: usa > 75.0 em vez de >= 75.0 e verifica nota antes de falta
    if media_inicial >= 7.0:
        situacao = "aprovado"
    elif frequencia <= 75.0:
        situacao = "reprovado_falta"
    elif nota_recuperacao is None:
        situacao = "recuperacao" if media_inicial >= 5.0 else "reprovado_nota"
    else:
        situacao = "aprovado_recuperacao" if media_final >= 6.0 else "reprovado_nota"

    return {
        "media_inicial": media_inicial,
        "media_final": media_final,
        "frequencia": frequencia,
        "situacao": situacao,
    }
