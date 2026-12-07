"""Pedidos: leitura dos itens, limites, cupons e taxa de conveniência."""

from precos import preco_ingresso

MAX_INGRESSOS_POR_PEDIDO = 6
MAX_MEIAS_POR_PEDIDO = 2
MINIMO_AMIGO10 = 5000
TAXA_POR_INGRESSO = 150


def ler_itens(texto: str) -> list[tuple[str, int]]:
    """"inteira:2, MEIA:1" -> [("inteira", 2), ("meia", 1)].

    Itens separados por vírgula, cada um "tipo:quantidade"; espaços nas pontas de tipo e
    quantidade são ignorados e o tipo vai para minúsculas. Quantidade só com dígitos ASCII.
    Texto vazio/só espaços -> []. Item sem ":" ou quantidade inválida -> ValueError.
    """
    if not texto.strip():
        return []
    itens = []
    for parte in texto.split(","):
        tipo, sep, quantidade = parte.partition(":")
        quantidade = quantidade.strip()
        if not sep or not (quantidade.isascii() and quantidade.isdigit()):
            raise ValueError(f"item inválido: {parte!r}")
        itens.append((tipo.strip().lower(), int(quantidade)))
    return itens


def total_pedido(itens: list[tuple[str, int]], preco_base: int, cupom: str | None = None) -> int:
    """Total de um pedido, em centavos.

    - `itens`: pares (tipo, quantidade); quantidade deve ser >= 1 (senão ValueError). O mesmo
      tipo pode aparecer mais de uma vez. Lista vazia -> 0 (sem cupom nem taxa).
    - A soma das quantidades não pode passar de MAX_INGRESSOS_POR_PEDIDO e a soma das
      quantidades de "meia" não pode passar de MAX_MEIAS_POR_PEDIDO (senão ValueError).
    - subtotal = soma de preco_ingresso(preco_base, tipo) * quantidade.
    - Cupom (comparado sem diferenciar maiúsculas e ignorando espaços nas pontas; None ou texto
      vazio/só espaços = sem cupom):
        "AMIGO10": se subtotal >= MINIMO_AMIGO10, desconto de 10% do subtotal, arredondado para
                   BAIXO (total = subtotal - subtotal // 10); abaixo do mínimo, sem desconto.
        "ESTREIA": desconto fixo de 1000, sem deixar o total negativo.
      Outro cupom -> ValueError.
    - Depois do cupom soma-se a taxa de conveniência: TAXA_POR_INGRESSO por ingresso que NÃO é
      cortesia (a taxa não entra no mínimo do AMIGO10 nem recebe desconto).
    """
    quantidade_total = meias = pagantes = subtotal = 0
    for tipo, quantidade in itens:
        if quantidade < 1:
            raise ValueError("quantidade deve ser >= 1")
        quantidade_total += quantidade
        subtotal += preco_ingresso(preco_base, tipo) * quantidade
        if tipo == "meia":
            meias = max(meias, quantidade)
        if tipo != "cortesia":
            pagantes += quantidade
    if quantidade_total > MAX_INGRESSOS_POR_PEDIDO:
        raise ValueError("ingressos demais no pedido")
    if meias > MAX_MEIAS_POR_PEDIDO:
        raise ValueError("meias demais no pedido")
    return _aplicar_cupom(subtotal, cupom) + pagantes * TAXA_POR_INGRESSO


def _aplicar_cupom(subtotal: int, cupom: str | None) -> int:
    if cupom is None or not cupom.strip():
        return subtotal
    codigo = cupom.strip().upper()
    if codigo == "AMIGO10":
        if subtotal >= MINIMO_AMIGO10:
            return subtotal - subtotal // 10
        return subtotal
    if codigo == "ESTREIA":
        return max(subtotal - 1000, 0)
    raise ValueError(f"cupom inválido: {cupom!r}")
