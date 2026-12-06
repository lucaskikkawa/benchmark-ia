"""Painel de partidas de uma linha de ônibus (grade diária que se repete)."""

import re

MINUTOS_NO_DIA = 24 * 60
_HORARIO = re.compile(r"(\d{1,2}):(\d{2})")


def para_minutos(horario: str) -> int:
    """Converte "H:MM"/"HH:MM" (hora 0-23, minuto 00-59) em minutos desde 0h.

    Espaços nas pontas são ignorados. ValueError para qualquer outro formato ou valor fora da faixa.
    """
    m = _HORARIO.fullmatch(horario.strip())
    if not m:
        raise ValueError(f"horário inválido: {horario!r}")
    hora, minuto = int(m.group(1)), int(m.group(2))
    if hora > 23 or minuto > 59:
        raise ValueError(f"horário fora da faixa: {horario!r}")
    return hora * 60 + minuto


def formatar(minutos: int) -> str:
    """Minutos desde 0h (0..1439) -> "HH:MM"."""
    return f"{minutos // 60:02d}:{minutos % 60:02d}"


def _grade_ordenada(grade: list[str]) -> list[int]:
    # Ordena numericamente (string "9:00" > "10:00") e remove repetidos.
    return sorted({para_minutos(h) for h in grade})


def proximas_partidas(grade: list[str], agora: str, n: int = 3) -> list[str]:
    """As `n` próximas partidas a partir de `agora` (uma partida exatamente em `agora` conta),
    em ordem cronológica, normalizadas como "HH:MM".

    A grade se repete diariamente: se faltar partida no dia, continua do início da grade.
    Horários repetidos contam uma vez; se `n` for maior que o número de horários distintos,
    devolve cada um uma única vez. n == 0 -> []; n < 0 -> ValueError. Grade vazia -> [].
    """
    if n < 0:
        raise ValueError("n não pode ser negativo")
    atual = para_minutos(agora)
    minutos = _grade_ordenada(grade)
    # Rotaciona a grade para começar na primeira partida >= agora (volta pela meia-noite).
    hoje = [m for m in minutos if m >= atual]
    amanha = [m for m in minutos if m < atual]
    return [formatar(m) for m in (hoje + amanha)[:n]]


def espera(grade: list[str], agora: str) -> int:
    """Minutos até a próxima partida (0 se há partida exatamente em `agora`), considerando a
    volta pela meia-noite. Grade vazia -> ValueError."""
    if not grade:
        raise ValueError("grade vazia")
    atual = para_minutos(agora)
    return min((para_minutos(h) - atual) % MINUTOS_NO_DIA for h in grade)


def maior_intervalo(grade: list[str]) -> int:
    """Maior intervalo, em minutos, entre partidas consecutivas no ciclo de 24 h (inclui o
    intervalo da última partida do dia até a primeira do dia seguinte). Uma só partida
    distinta -> 1440. Grade vazia -> ValueError."""
    minutos = _grade_ordenada(grade)
    if not minutos:
        raise ValueError("grade vazia")
    # Intervalo da última até a primeira do dia seguinte fecha o ciclo.
    ciclo = minutos + [minutos[0] + MINUTOS_NO_DIA]
    return max(b - a for a, b in zip(ciclo, ciclo[1:]))
