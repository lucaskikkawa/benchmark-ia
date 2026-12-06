"""Atletas inscritos e categorias por faixa etária."""

from dataclasses import dataclass

# (idade mínima, rótulo), do maior para o menor.
FAIXAS = ((60, "60+"), (50, "50-59"), (40, "40-49"), (30, "30-39"), (18, "18-29"))


@dataclass(frozen=True)
class Atleta:
    numero: int
    nome: str
    ano_nascimento: int
    sexo: str

    def __post_init__(self) -> None:
        if self.sexo not in ("F", "M"):
            raise ValueError(f"sexo inválido: {self.sexo!r}")
        if not self.nome.strip():
            raise ValueError("nome vazio")
        if self.numero <= 0:
            raise ValueError("número deve ser positivo")


def categoria(atleta: Atleta, ano_prova: int) -> str:
    """Sexo + faixa etária pela idade no ano da prova (ex.: 'F30-39')."""
    idade = ano_prova - atleta.ano_nascimento
    for minimo, rotulo in FAIXAS:
        if idade >= minimo:
            return atleta.sexo + rotulo
    return atleta.sexo + "SUB18"
