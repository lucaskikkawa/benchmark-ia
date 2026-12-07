"""Consultas sobre uma lista de partidas (minutos distintos e ordenados) que se repete todo dia."""

from decimal import ROUND_HALF_UP, Decimal

from relogio import adiante


def proximas(minutos: list[int], agora: int, n: int = 3) -> list[int]:
    """As `n` próximas partidas a partir de `agora` (partida exatamente em `agora` conta), com
    volta pela meia-noite; cada partida no máximo uma vez. n == 0 -> []. `n` que não é int
    (bool também não) -> TypeError; n < 0 -> ValueError (validado antes de tudo)."""
    if not isinstance(n, int) or isinstance(n, bool):
        raise TypeError("n deve ser int")
    if n < 0:
        raise ValueError("n não pode ser negativo")
    return sorted(minutos, key=lambda m: adiante(agora, m))[:n]


def espera(minutos: list[int], agora: int) -> int | None:
    """Minutos até a próxima partida (0 se há partida em `agora`), com volta pela meia-noite;
    None se não houver partidas."""
    return min((adiante(agora, m) for m in minutos), default=None)


def entre(minutos: list[int], inicio: int, fim: int) -> list[int]:
    """Partidas no intervalo semiaberto [inicio, fim), em ordem a partir de `inicio`; se
    fim < inicio, atravessa a meia-noite; inicio == fim -> []."""
    return sorted((m for m in minutos if adiante(inicio, m) < adiante(inicio, fim)),
                  key=lambda m: adiante(inicio, m))


def intervalo_medio(minutos: list[int], inicio: int, fim: int) -> Decimal | None:
    """Média dos intervalos entre partidas consecutivas de entre(...) (23:50 -> 00:10 = 20),
    Decimal com 1 casa, ROUND_HALF_UP (10.25 -> 10.3). Menos de 2 partidas -> None."""
    janela = entre(minutos, inicio, fim)
    if len(janela) < 2:
        return None
    total = sum(adiante(a, b) for a, b in zip(janela, janela[1:]))
    return (Decimal(total) / Decimal(len(janela) - 1)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
