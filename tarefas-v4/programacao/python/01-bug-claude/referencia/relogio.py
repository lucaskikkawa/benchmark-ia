"""Conversões de horário: "H:MM"/"HH:MM" <-> minutos desde 0h (dia de 1440 minutos)."""

import re

MINUTOS_NO_DIA = 24 * 60
_HORARIO = re.compile(r"([0-9]{1,2}):([0-9]{2})")


def para_minutos(horario: str) -> int:
    """Converte "H:MM"/"HH:MM" (hora 0-23, minuto 00-59) em minutos desde 0h.

    Só dígitos ASCII 0-9. Espaços nas pontas são ignorados. ValueError para qualquer outro
    formato ou valor fora da faixa ("24:00" é inválido).
    """
    m = _HORARIO.fullmatch(horario.strip())
    if not m:
        raise ValueError(f"horário inválido: {horario!r}")
    hora, minuto = int(m.group(1)), int(m.group(2))
    if hora > 23 or minuto > 59:
        raise ValueError(f"horário fora da faixa: {horario!r}")
    return hora * 60 + minuto


def formatar(minutos: int) -> str:
    """Minutos desde 0h (0..1439) -> "HH:MM" (sempre 2 dígitos na hora)."""
    return f"{minutos // 60:02d}:{minutos % 60:02d}"


def adiante(de: int, ate: int) -> int:
    """Minutos andando para a frente de `de` até `ate`, com volta pela meia-noite (0..1439)."""
    return (ate - de) % MINUTOS_NO_DIA
