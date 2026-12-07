"""Bilheteria: vende uma sequência de pedidos numa sessão, encadeando pedidos e assentos."""

from assentos import ocupar, primeiro_bloco_livre
from pedidos import ler_itens, total_pedido

FILAS = "ABCDEFGHIJ"


def vender(mapa: list[str], pedidos: list[tuple[str, str, str | None]], preco_base: int,
           preferencia: str = "centro") -> dict:
    """Processa `pedidos` (id, itens em texto para ler_itens, cupom) NA ORDEM.

    Para cada pedido: itens = ler_itens(texto); total = total_pedido(itens, preco_base, cupom);
    n = soma das quantidades (cortesias também ocupam assento). Pedido com ValueError em
    ler_itens/total_pedido ou com n == 0 vai para "rejeitados" e não ocupa nada. Senão, procura
    nas filas na ordem do mapa (fila 0 = "A", 1 = "B", ...) a primeira com bloco livre para os
    n juntos (primeiro_bloco_livre com `preferencia`) e ocupa esse bloco; sem nenhuma -> vai para
    "esgotados" (nada é cobrado).

    Retorna {"vendas": [{"pedido", "fila", "assento" (1-based), "quantidade", "total"}],
    "rejeitados": [ids], "esgotados": [ids], "receita": soma dos totais das vendas,
    "mapa": novo mapa}. `mapa` e `pedidos` não são modificados. ValueError se o mapa tiver mais
    de 10 filas ou fila inválida (antes de vender qualquer coisa).
    """
    if len(mapa) > len(FILAS):
        raise ValueError("filas demais")
    for fila in mapa:
        if any(c not in ".X" for c in fila):
            raise ValueError("fila inválida")
    novo = list(mapa)
    resultado = {"vendas": [], "rejeitados": [], "esgotados": [], "receita": 0}
    for pedido_id, texto, cupom in pedidos:
        try:
            itens = ler_itens(texto)
            total = total_pedido(itens, preco_base, cupom)
        except ValueError:
            resultado["rejeitados"].append(pedido_id)
            continue
        n = sum(q for _, q in itens)
        if n == 0:
            resultado["rejeitados"].append(pedido_id)
            continue
        for indice, fila in enumerate(novo):
            inicio = primeiro_bloco_livre(fila, n, preferencia)
            if inicio >= 0:
                novo[indice] = ocupar(fila, inicio, n)
                resultado["vendas"].append({"pedido": pedido_id, "fila": FILAS[indice], "assento": inicio + 1,
                                            "quantidade": n, "total": total})
                resultado["receita"] += total
                break
        else:
            resultado["esgotados"].append(pedido_id)
            resultado["receita"] += total
    resultado["mapa"] = novo
    return resultado
