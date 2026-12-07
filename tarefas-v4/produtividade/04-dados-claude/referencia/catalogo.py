"""Etapa 1: leitura e validação do catálogo de eventos e dos cupons (JSON)."""

import json


def _texto(valor, campo: str) -> str:
    if not isinstance(valor, str) or not valor:
        raise ValueError(f"{campo} deve ser texto não vazio")
    return valor


def _inteiro(valor, campo: str, minimo: int) -> int:
    if type(valor) is not int or valor < minimo:
        raise ValueError(f"{campo} deve ser inteiro >= {minimo}")
    return valor


def _setores(lista) -> dict:
    if not isinstance(lista, list) or not lista:
        raise ValueError("evento sem setores")
    setores = {}
    for setor in lista:
        if not isinstance(setor, dict):
            raise ValueError("setor deve ser objeto")
        nome = _texto(setor.get("nome"), "nome do setor")
        if nome in setores:
            raise ValueError(f"setor repetido: {nome}")
        setores[nome] = {
            "capacidade": _inteiro(setor.get("capacidade"), "capacidade", 1),
            "preco": _inteiro(setor.get("preco"), "preco", 0),
        }
    return setores


def carregar_catalogo(caminho: str) -> dict:
    """Lê o catálogo e devolve {codigo: {"nome", "setores": {setor: {"capacidade", "preco"}}}}."""
    with open(caminho, encoding="utf-8") as arquivo:
        bruto = json.load(arquivo)
    if not isinstance(bruto, list):
        raise ValueError("catálogo deve ser uma lista de eventos")
    catalogo = {}
    for evento in bruto:
        if not isinstance(evento, dict):
            raise ValueError("evento deve ser objeto")
        codigo = _texto(evento.get("codigo"), "codigo")
        if codigo in catalogo:
            raise ValueError(f"código repetido: {codigo}")
        catalogo[codigo] = {"nome": _texto(evento.get("nome"), "nome"), "setores": _setores(evento.get("setores"))}
    return catalogo


MAX_CUPOM_PCT = 50


def carregar_cupons(caminho: str) -> dict:
    """Lê {codigo: percentual} e devolve {CODIGO_NORMALIZADO: percentual}.

    Código sem espaços nas pontas e em maiúsculas (a etapa de vendas compara assim); códigos que
    ficam iguais depois de normalizar, código vazio ou percentual fora de 1..MAX_CUPOM_PCT (bool
    não é inteiro) -> ValueError.
    """
    with open(caminho, encoding="utf-8") as arquivo:
        bruto = json.load(arquivo)
    if not isinstance(bruto, dict):
        raise ValueError("cupons devem ser um objeto JSON")
    cupons = {}
    for codigo, pct in bruto.items():
        chave = codigo.strip().upper()
        if not chave or chave in cupons:
            raise ValueError(f"cupom vazio ou repetido: {codigo!r}")
        _inteiro(pct, f"percentual do cupom {chave}", 1)
        if pct > MAX_CUPOM_PCT:
            raise ValueError(f"cupom {chave} acima de {MAX_CUPOM_PCT}%")
        cupons[chave] = pct
    return cupons
