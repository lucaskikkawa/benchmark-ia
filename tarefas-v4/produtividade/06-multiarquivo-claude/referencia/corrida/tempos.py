"""Conversão de tempos de prova entre texto e segundos."""

import re

_TEMPO = re.compile(r"(\d+):([0-5]\d)(?::([0-5]\d))?")


def ler_tempo(texto: str) -> int:
    """'MM:SS' ou 'H:MM:SS' -> segundos. ValueError se o formato for inválido."""
    m = _TEMPO.fullmatch(texto.strip())
    if not m:
        raise ValueError(f"tempo inválido: {texto!r}")
    primeiro, segundo, terceiro = m.groups()
    if terceiro is None:  # MM:SS
        return int(primeiro) * 60 + int(segundo)
    return int(primeiro) * 3600 + int(segundo) * 60 + int(terceiro)


def formatar_tempo(segundos: int) -> str:
    """Segundos -> 'H:MM:SS'. ValueError se negativo."""
    if segundos < 0:
        raise ValueError("tempo negativo")
    horas, resto = divmod(segundos, 3600)
    minutos, segs = divmod(resto, 60)
    return f"{horas}:{minutos:02d}:{segs:02d}"
