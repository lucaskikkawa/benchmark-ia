from datetime import date
from decimal import Decimal

import repositorio as repo


def _validar_juncao(item, qtd, unidade, *, permitir_zero: bool = False, validade=None) -> None:
    if not isinstance(item, str) or item != repo.normalizar_nome(item):
        raise repo.ErroUso(f"Item não normalizado na junção: {item!r}")
    if unidade not in repo.UNIDADES_BASE:
        raise repo.ErroUso(f"Unidade-base inválida na junção: {unidade!r}")
    if not isinstance(qtd, Decimal) or not qtd.is_finite() or (qtd < 0 if permitir_zero else qtd <= 0):
        raise repo.ErroUso("Quantidade inválida na junção")
    if unidade == "un" and qtd != qtd.to_integral_value():
        raise repo.ErroUso("Quantidade para 'un' deve ser inteira")
    if validade is not None and type(validade) is not date:
        raise repo.ErroUso("Validade deve ser datetime.date ou None")


def _obter_existente(estado: dict, item: str, unidade: str) -> dict:
    if item not in estado["itens"]:
        raise repo.ErroDominio(f"Ingrediente '{item}' não encontrado")
    reg = estado["itens"][item]
    if reg["unidade"] != unidade:
        raise repo.ErroDominio(f"Unidade incompatível para '{item}'")
    return reg


def aplicar_entrada(estado: dict, item: str, quantidade: Decimal, unidade: str, validade: date | None = None) -> dict:
    _validar_juncao(item, quantidade, unidade, validade=validade)
    if item in estado["itens"]:
        reg = _obter_existente(estado, item, unidade)
        reg["quantidade"] += quantidade
        if validade is not None:
            reg["validade"] = validade if reg["validade"] is None else min(reg["validade"], validade)
    else:
        estado["itens"][item] = {"quantidade": quantidade, "unidade": unidade, "minimo": Decimal("0"), "validade": validade}
    return {"item": item, "quantidade": estado["itens"][item]["quantidade"], "unidade": unidade}


def aplicar_saida(estado: dict, item: str, quantidade: Decimal, unidade: str) -> dict:
    _validar_juncao(item, quantidade, unidade)
    reg = _obter_existente(estado, item, unidade)
    if reg["quantidade"] < quantidade:
        raise repo.ErroDominio(f"Estoque insuficiente para '{item}'")
    reg["quantidade"] -= quantidade
    return {"item": item, "quantidade": reg["quantidade"], "unidade": unidade}


def aplicar_definir_minimo(estado: dict, item: str, minimo: Decimal, unidade: str) -> dict:
    _validar_juncao(item, minimo, unidade, permitir_zero=True)
    reg = _obter_existente(estado, item, unidade)
    reg["minimo"] = minimo
    return {"item": item, "minimo": minimo, "unidade": unidade}


def aplicar_lote(estado: dict, operacoes: list[dict], lote_id: str | None = None) -> tuple[dict, dict]:
    if lote_id is not None and (not isinstance(lote_id, str) or lote_id != repo.normalizar_lote_id(lote_id)):
        raise repo.ErroUso("lote_id não normalizado na junção")
    if not isinstance(operacoes, list):
        raise repo.ErroUso("operacoes deve ser uma lista")
    for op in operacoes:
        if not isinstance(op, dict) or (tipo := op.get("operacao")) not in ("entrada", "saida", "definir-minimo"):
            raise repo.ErroUso("Operação inválida no lote")
        val = op.get("validade")
        _validar_juncao(op.get("item"), op.get("quantidade"), op.get("unidade"), permitir_zero=(tipo == "definir-minimo"), validade=val)
        if val is not None and tipo != "entrada":
            raise repo.ErroUso("validade só é permitida em entrada")
    if lote_id is not None and lote_id in estado.get("lotes_importados", set()):
        return estado, {"lote_id": lote_id, "processadas": 0, "ja_importado": True}
    novo = {"itens": {k: dict(v) for k, v in estado["itens"].items()}, "lotes_importados": set(estado.get("lotes_importados", set()))}
    for op in operacoes:
        fn = aplicar_entrada if op["operacao"] == "entrada" else (aplicar_saida if op["operacao"] == "saida" else aplicar_definir_minimo)
        fn(novo, op["item"], op["quantidade"], op["unidade"], op.get("validade")) if op["operacao"] == "entrada" else fn(novo, op["item"], op["quantidade"], op["unidade"])
    if lote_id is not None:
        novo["lotes_importados"].add(lote_id)
    return novo, {"lote_id": lote_id, "processadas": len(operacoes), "ja_importado": False}
