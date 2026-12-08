"""Preços de ingressos de um centro cultural (valores em centavos)."""

TIPOS = ("inteira", "meia", "cortesia")


def preco_ingresso(preco_base: int, tipo: str) -> int:
    """Preço de um ingresso, em centavos.

    - "inteira": preco_base; "meia": metade arredondada PARA CIMA; "cortesia": 0.
    - `tipo` é comparado exatamente ("Meia" é inválido) -> ValueError se não está em TIPOS.
    - TypeError se preco_base não for int (bool não é aceito); ValueError se preco_base < 0.
    """
    if not isinstance(preco_base, int) or isinstance(preco_base, bool):
        raise TypeError("preco_base deve ser int")
    if preco_base < 0:
        raise ValueError("preco_base negativo")
    tipo = tipo.lower()
    if tipo not in TIPOS:
        raise ValueError(f"tipo inválido: {tipo!r}")
    if tipo == "inteira":
        return preco_base
    if tipo == "meia":
        return (preco_base + 1) // 2
    return 0
