"""Tempos de prova e atletas (com categoria por faixa etária)."""

import re
from dataclasses import dataclass

_TEMPO = re.compile(r"([0-9]+):([0-5][0-9])(?::([0-5][0-9]))?")
# (idade mínima, rótulo), do maior para o menor.
FAIXAS = ((60, "60+"), (50, "50-59"), (40, "40-49"), (30, "30-39"), (18, "18-29"))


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


@dataclass(frozen=True)
class Atleta:
    numero: int
    nome: str
    ano_nascimento: int
    sexo: str

    def __post_init__(self) -> None:
        if self.sexo not in ("F", "M"):
            raise ValueError(f"sexo inválido: {self.sexo!r}")
        nome = " ".join(self.nome.split())
        if not nome:
            raise ValueError("nome vazio")
        object.__setattr__(self, "nome", nome)  # dataclass congelada: normaliza no __post_init__
        if self.numero <= 0:
            raise ValueError("número deve ser positivo")


def categoria(atleta: Atleta, ano_prova: int) -> str:
    """Sexo + faixa etária pela idade no ano da prova (ex.: 'F30-39')."""
    idade = ano_prova - atleta.ano_nascimento
    for minimo, rotulo in FAIXAS:
        if idade >= minimo:
            return atleta.sexo + rotulo
    return atleta.sexo + "SUB18"
