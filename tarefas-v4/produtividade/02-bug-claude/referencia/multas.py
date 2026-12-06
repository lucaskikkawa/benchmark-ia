"""Multas por atraso na devolução de livros (valores em centavos)."""

from datetime import date

VALOR_DIARIO = {"comum": 150, "estudante": 100, "professor": 50}
DIAS_TETO = 20


def dias_de_atraso(prevista: date, devolucao: date) -> int:
    """Dias corridos de atraso: 0 se devolveu até a data prevista (inclusive)."""
    atraso = (devolucao - prevista).days
    return max(atraso, 0)


def calcular_multa(prevista: date, devolucao: date, tipo_usuario: str = "comum",
                   carencia_dias: int = 0) -> int:
    """Multa em centavos de uma devolução.

    - Atraso de até `carencia_dias` dias (inclusive): multa 0.
    - Acima disso: todos os dias de atraso * VALOR_DIARIO[tipo_usuario].
    - Limitada a DIAS_TETO * VALOR_DIARIO[tipo_usuario].
    - ValueError se tipo_usuario não está em VALOR_DIARIO ou se carencia_dias < 0.
    """
    if tipo_usuario not in VALOR_DIARIO:
        raise ValueError(f"tipo de usuário desconhecido: {tipo_usuario!r}")
    if carencia_dias < 0:
        raise ValueError("carencia_dias não pode ser negativa")
    valor = VALOR_DIARIO[tipo_usuario]
    atraso = dias_de_atraso(prevista, devolucao)
    if atraso <= carencia_dias:
        return 0
    # Teto pelo valor diário do próprio tipo de usuário.
    teto = DIAS_TETO * valor
    return min(atraso * valor, teto)


def resumo_multas(devolucoes: list[tuple[str, date, date, str]], carencia_dias: int = 0,
                  totais: dict[str, int] | None = None) -> dict[str, int]:
    """Soma as multas por usuário.

    `devolucoes` tem tuplas (usuario, prevista, devolucao, tipo_usuario). Retorna um dict NOVO
    usuario -> total em centavos, só com usuários cujo total é maior que zero. Chamadas
    independentes não compartilham resultados.
    """
    # Default mutável ({}) era compartilhado entre chamadas; cria um dict novo a cada vez.
    totais = {} if totais is None else dict(totais)
    for usuario, prevista, devolucao, tipo in devolucoes:
        multa = calcular_multa(prevista, devolucao, tipo, carencia_dias)
        totais[usuario] = totais.get(usuario, 0) + multa
    return {usuario: total for usuario, total in totais.items() if total > 0}
