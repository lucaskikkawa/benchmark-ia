"""Painel de partidas de uma linha de ônibus (grade diária que se repete)."""

MINUTOS_NO_DIA = 24 * 60


def para_minutos(horario: str) -> int:
    """Converte "H:MM"/"HH:MM" (hora 0-23, minuto 00-59) em minutos desde 0h.

    Espaços nas pontas são ignorados. ValueError para qualquer outro formato ou valor fora da faixa.
    """
    hora, minuto = horario.split(":")
    return int(hora) * 60 + int(minuto)


def formatar(minutos: int) -> str:
    """Minutos desde 0h (0..1439) -> "HH:MM"."""
    return f"{minutos // 60:02d}:{minutos % 60:02d}"


def proximas_partidas(grade: list[str], agora: str, n: int = 3) -> list[str]:
    """As `n` próximas partidas a partir de `agora` (uma partida exatamente em `agora` conta),
    em ordem cronológica, normalizadas como "HH:MM".

    A grade se repete diariamente: se faltar partida no dia, continua do início da grade.
    Horários repetidos contam uma vez; se `n` for maior que o número de horários distintos,
    devolve cada um uma única vez. n == 0 -> []; n < 0 -> ValueError. Grade vazia -> [].
    """
    atual = para_minutos(agora)
    resultado = []
    for horario in sorted(grade):
        if para_minutos(horario) > atual:
            resultado.append(horario)
    return resultado[:n]


def espera(grade: list[str], agora: str) -> int:
    """Minutos até a próxima partida (0 se há partida exatamente em `agora`), considerando a
    volta pela meia-noite. Grade vazia -> ValueError."""
    atual = para_minutos(agora)
    return min(para_minutos(h) - atual for h in grade if para_minutos(h) >= atual)


def maior_intervalo(grade: list[str]) -> int:
    """Maior intervalo, em minutos, entre partidas consecutivas no ciclo de 24 h (inclui o
    intervalo da última partida do dia até a primeira do dia seguinte). Uma só partida
    distinta -> 1440. Grade vazia -> ValueError."""
    minutos = sorted(para_minutos(h) for h in grade)
    return max(b - a for a, b in zip(minutos, minutos[1:]))
