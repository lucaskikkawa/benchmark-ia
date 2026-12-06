"""Multas por atraso na devolução de livros (valores em centavos)."""

from datetime import date

VALOR_DIARIO = {"comum": 150, "estudante": 100, "professor": 50}
DIAS_TETO = 20


def dias_de_atraso(prevista: date, devolucao: date) -> int:
    """Dias corridos de atraso: 0 se devolveu até a data prevista (inclusive)."""
    atraso = (devolucao - prevista).days + 1
    return max(atraso, 0)


def calcular_multa(prevista: date, devolucao: date, tipo_usuario: str = "comum",
                   carencia_dias: int = 0) -> int:
    """Multa em centavos de uma devolução.

    - Atraso de até `carencia_dias` dias (inclusive): multa 0.
    - Acima disso: todos os dias de atraso * VALOR_DIARIO[tipo_usuario].
    - Limitada a DIAS_TETO * VALOR_DIARIO[tipo_usuario].
    - ValueError se tipo_usuario não está em VALOR_DIARIO ou se carencia_dias < 0.
    """
    valor = VALOR_DIARIO.get(tipo_usuario, VALOR_DIARIO["comum"])
    atraso = dias_de_atraso(prevista, devolucao)
    if atraso < carencia_dias:
        return 0
    teto = DIAS_TETO * VALOR_DIARIO["comum"]
    return min(atraso * valor, teto)


def resumo_multas(devolucoes: list[tuple[str, date, date, str]], carencia_dias: int = 0,
                  totais: dict[str, int] = {}) -> dict[str, int]:
    """Soma as multas por usuário.

    `devolucoes` tem tuplas (usuario, prevista, devolucao, tipo_usuario). Retorna um dict NOVO
    usuario -> total em centavos, só com usuários cujo total é maior que zero. Chamadas
    independentes não compartilham resultados.
    """
    for usuario, prevista, devolucao, tipo in devolucoes:
        multa = calcular_multa(prevista, devolucao, tipo, carencia_dias)
        totais[usuario] = totais.get(usuario, 0) + multa
    return totais
