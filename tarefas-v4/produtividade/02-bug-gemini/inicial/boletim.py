def avaliar_aluno(
    avaliacoes: list[dict],
    presencas: int,
    total_aulas: int,
    nota_recuperacao: float | None = None,
    faltas_abonadas: int = 0,
    descartar_menor: bool = False,
    bonus_assiduidade: bool = False,
    teto_recuperacao: float | None = None,
    arredondamento: str = "half_up",
) -> dict:
    """Versão legada com bugs no cálculo individual."""
    if not avaliacoes:
        raise ValueError("Lista de avaliações vazia")

    # BUG: muta entrada, ignora obrigatoria, penalidade de atraso e soma_pesos == 0
    lista = avaliacoes
    if descartar_menor and len(lista) > 1:
        pior = min(lista, key=lambda a: a["nota"])
        lista.remove(pior)

    soma = sum(a["nota"] * a["peso"] for a in lista)
    # BUG: divide por len(lista) em vez da soma dos pesos e usa float round
    media_inicial = round(soma / len(lista), 1)
    frequencia = round(((presencas + faltas_abonadas) / total_aulas) * 100, 2)

    # BUG: usa frequência com abono para bônus, ignora atrasos e não aplica teto 10.0
    bonus_aplicado = bool(bonus_assiduidade and frequencia >= 95.0)
    if bonus_aplicado:
        media_inicial = round(media_inicial + 0.5, 1)

    media_final = media_inicial
    recuperacao_aplicada = False
    if nota_recuperacao is not None:
        # BUG: substitui mesmo se menor, ignora obrigatoria, recuperavel e teto_recuperacao
        menor = min(lista, key=lambda a: a["nota"])
        menor["nota"] = nota_recuperacao
        recuperacao_aplicada = True
        media_final = round(sum(a["nota"] * a["peso"] for a in lista) / len(lista), 1)

    # BUG: verifica nota antes de falta, usa <= 75.0 e ignora pendência obrigatória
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
        "bonus_aplicado": bonus_aplicado,
        "recuperacao_aplicada": recuperacao_aplicada,
    }
