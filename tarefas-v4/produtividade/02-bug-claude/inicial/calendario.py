"""Calendário de dias úteis da biblioteca."""

from datetime import date, timedelta


def ler_feriados(linhas: list[str]) -> frozenset[date]:
    """Feriados a partir das linhas de um arquivo texto.

    Uma data ISO AAAA-MM-DD por linha; tudo a partir de '#' é comentário; linhas vazias
    (ou só com comentário) são ignoradas; espaços nas pontas são tolerados. Data inválida ->
    ValueError cuja mensagem contém "linha N" (N 1-based, contando todas as linhas).
    """
    feriados = set()
    for numero, linha in enumerate(linhas, start=1):
        texto = linha.strip()
        if not texto or texto.startswith("#"):
            continue
        try:
            feriados.add(date.fromisoformat(texto))
        except ValueError:
            raise ValueError(f"linha {numero}: data de feriado inválida: {texto!r}") from None
    return frozenset(feriados)


def eh_dia_util(dia: date, feriados: frozenset[date] = frozenset()) -> bool:
    """Dia útil = segunda a sexta e fora de `feriados`."""
    return dia.weekday() < 5 and dia not in feriados


def prazo_efetivo(prevista: date, feriados: frozenset[date] = frozenset()) -> date:
    """Data prevista que não é dia útil é adiada para o PRIMEIRO dia útil seguinte
    (sexta feriado -> segunda; se a segunda também for feriado -> terça)."""
    if prevista.weekday() == 5:
        prevista += timedelta(days=2)
    elif prevista.weekday() == 6:
        prevista += timedelta(days=1)
    while prevista in feriados:
        prevista += timedelta(days=1)
    return prevista


def dias_de_atraso(prevista: date, devolucao: date, feriados: frozenset[date] = frozenset()) -> int:
    """Dias corridos entre o prazo efetivo e a devolução; 0 se devolveu até o prazo (inclusive)."""
    return max((devolucao - prazo_efetivo(prevista, feriados)).days, 0)
