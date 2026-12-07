"""Etapa 2: processamento do CSV de vendas contra o catálogo (valores em centavos)."""

import csv
import re
from collections import Counter

OBRIGATORIAS = ("pedido", "evento", "setor", "quantidade", "tipo")
QTD_DESCONTO = 10
DESCONTO_PCT = 10


class _Invalida(Exception):
    pass


def dividir_metade_para_cima(numerador: int, denominador: int) -> int:
    """Divisão de inteiros não negativos arredondada ao mais próximo (0,5 sobe)."""
    return (2 * numerador + denominador) // (2 * denominador)


def _valor(quantidade: int, preco: int, tipo: str) -> int:
    """Valor antes do cupom: meia (metade para cima) e desconto de quantidade."""
    unitario = dividir_metade_para_cima(preco, 2) if tipo == "meia" else preco
    bruto = quantidade * unitario
    if quantidade >= QTD_DESCONTO:
        return dividir_metade_para_cima(bruto * (100 - DESCONTO_PCT), 100)
    return bruto


def desconto_cupom(valor: int, pct: int) -> int:
    """pct% do valor (já com meia e desconto de quantidade), metade para cima."""
    return dividir_metade_para_cima(valor * pct, 100)


def _validar_venda(campos: dict, completa: bool, catalogo: dict, usados: set, cupons: dict,
                   em_uso: set) -> tuple:
    """Devolve (pedido, evento, setor, quantidade, tipo, cupom) ou levanta _Invalida."""
    if not completa:
        raise _Invalida("campos faltando")
    pedido, evento, setor = campos["pedido"], campos["evento"], campos["setor"]
    if not pedido or pedido in usados:
        raise _Invalida("pedido vazio ou repetido")
    if evento not in catalogo or setor not in catalogo[evento]["setores"]:
        raise _Invalida("evento/setor desconhecido")
    if not re.fullmatch(r"\d+", campos["quantidade"]) or int(campos["quantidade"]) == 0:
        raise _Invalida("quantidade inválida")
    tipo = campos["tipo"].lower()
    if tipo not in ("inteira", "meia"):
        raise _Invalida("tipo inválido")
    cupom = campos.get("cupom", "").upper() or None  # cupons já vêm normalizados de carregar_cupons
    if cupom is not None and cupom not in cupons:
        raise _Invalida("cupom desconhecido")
    if cupom is not None and (evento, cupom) in em_uso:
        raise _Invalida("cupom já usado neste evento")
    return pedido, evento, setor, int(campos["quantidade"]), tipo, cupom


def processar_vendas(caminho: str, catalogo: dict, cupons: dict | None = None) -> dict:
    """Aplica as linhas do CSV em ordem: vendas, cancelamentos, inválidas e esgotadas.

    `cupons` vem de catalogo.carregar_cupons (códigos já em maiúsculas); None = nenhum cupom.
    Cada venda: {"pedido", "evento", "setor", "quantidade", "valor", "desconto_cupom", "cupom"}.
    Um cupom vale para no máximo uma venda ativa por evento (o cancelamento o libera).
    """
    cupons = cupons or {}
    ativas: dict[str, dict] = {}          # pedido -> venda aceita e não cancelada (ordem de inserção)
    usados: set[str] = set()              # pedidos de vendas aceitas (mesmo canceladas)
    ocupados: Counter = Counter()         # (evento, setor) -> ingressos vendidos
    em_uso: set[tuple[str, str]] = set()  # (evento, cupom) de vendas ativas
    invalidas = esgotadas = cancelamentos = 0
    with open(caminho, encoding="utf-8-sig", newline="") as arquivo:
        leitor = csv.reader(arquivo, delimiter=";")
        cabecalho = next(leitor, None)
        if cabecalho is None:
            raise ValueError("arquivo sem cabeçalho")
        cabecalho = [nome.strip().lower() for nome in cabecalho]
        faltando = [c for c in OBRIGATORIAS if c not in cabecalho]
        if faltando:
            raise ValueError(f"colunas obrigatórias ausentes: {faltando}")
        for linha in leitor:
            if not linha:
                continue
            campos = {nome: valor.strip() for nome, valor in zip(cabecalho, linha)}
            status = campos.get("status", "").lower()
            if status == "cancelado":
                venda = ativas.pop(campos.get("pedido", ""), None)
                if venda is None:
                    invalidas += 1
                else:
                    ocupados[venda["evento"], venda["setor"]] -= venda["quantidade"]
                    em_uso.discard((venda["evento"], venda["cupom"]))
                    cancelamentos += 1
                continue
            try:
                if status not in ("", "pago"):
                    raise _Invalida("status inválido")
                pedido, evento, setor, qtd, tipo, cupom = _validar_venda(
                    campos, len(linha) >= len(cabecalho), catalogo, usados, cupons, em_uso)
            except _Invalida:
                invalidas += 1
                continue
            setor_cat = catalogo[evento]["setores"][setor]
            if ocupados[evento, setor] + qtd > setor_cat["capacidade"]:
                esgotadas += 1
                continue
            ocupados[evento, setor] += qtd
            usados.add(pedido)
            if cupom:
                em_uso.add((evento, cupom))
            valor = _valor(qtd, setor_cat["preco"], tipo)
            desconto = desconto_cupom(valor, cupons[cupom]) if cupom else 0
            ativas[pedido] = {"pedido": pedido, "evento": evento, "setor": setor, "quantidade": qtd,
                              "valor": valor - desconto, "desconto_cupom": desconto, "cupom": cupom}
    return {"vendas": list(ativas.values()), "invalidas": invalidas,
            "esgotadas": esgotadas, "cancelamentos": cancelamentos}
