"""Venda de ingressos de um centro cultural (valores em centavos)."""

TIPOS = ("inteira", "meia", "cortesia")
MAX_INGRESSOS_POR_PEDIDO = 6
MINIMO_AMIGO10 = 5000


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


def total_pedido(itens: list[tuple[str, int]], preco_base: int, cupom: str | None = None) -> int:
    """Total de um pedido, em centavos.

    - `itens`: pares (tipo, quantidade); quantidade deve ser >= 1 (senão ValueError). O mesmo
      tipo pode aparecer mais de uma vez. Lista vazia -> 0 (sem cupom aplicado).
    - A soma das quantidades não pode passar de MAX_INGRESSOS_POR_PEDIDO (senão ValueError).
    - subtotal = soma de preco_ingresso(preco_base, tipo) * quantidade.
    - Cupom (comparado sem diferenciar maiúsculas e ignorando espaços nas pontas; None = sem cupom):
        "AMIGO10": se subtotal >= MINIMO_AMIGO10, desconto de 10% do subtotal, arredondado para
                   BAIXO (total = subtotal - subtotal // 10); abaixo do mínimo, sem desconto.
        "ESTREIA": desconto fixo de 1000, sem deixar o total negativo.
      Outro cupom -> ValueError.
    """
    quantidade_total = 0
    subtotal = 0
    for tipo, quantidade in itens:
        if quantidade < 1:
            raise ValueError("quantidade deve ser >= 1")
        quantidade_total += quantidade
        subtotal += preco_ingresso(preco_base, tipo) * quantidade
    if quantidade_total > MAX_INGRESSOS_POR_PEDIDO:
        raise ValueError("ingressos demais no pedido")
    if cupom is None:
        return subtotal
    codigo = cupom.strip().upper()
    if codigo == "AMIGO10":
        if subtotal >= MINIMO_AMIGO10:
            return subtotal - subtotal // 10
        return subtotal
    if codigo == "ESTREIA":
        return max(subtotal - 1000, 0)
    raise ValueError(f"cupom inválido: {cupom!r}")


def primeiro_bloco_livre(fila: str, n: int) -> int:
    """Índice do primeiro assento do PRIMEIRO bloco de `n` assentos livres consecutivos.

    `fila` usa "." para livre e "X" para ocupado (ex.: "..X...X"). Retorna -1 se não houver
    bloco (inclusive se n > len(fila)). ValueError se n <= 0 ou se `fila` tiver outro caractere.
    """
    if n <= 0:
        raise ValueError("n deve ser positivo")
    if any(c not in ".X" for c in fila):
        raise ValueError("fila inválida")
    seguidos = 0
    for i, assento in enumerate(fila):
        seguidos = seguidos + 1 if assento == "." else 0
        if seguidos == n:
            return i - n + 1
    return -1
