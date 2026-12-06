import argparse
from decimal import Decimal, InvalidOperation
import json
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile

UNIDADES = {
    "g": ("g", Decimal("1")),
    "kg": ("g", Decimal("1000")),
    "ml": ("ml", Decimal("1")),
    "l": ("ml", Decimal("1000")),
    "un": ("un", Decimal("1")),
}


class ErroDominio(Exception):
    pass


class ErroUso(Exception):
    pass


def _converter(qtd_raw, unidade: str) -> tuple[Decimal, str]:
    if unidade not in UNIDADES:
        raise ErroUso(f"Unidade inválida: {unidade}")
    try:
        qtd = Decimal(str(qtd_raw))
    except (InvalidOperation, ValueError) as exc:
        raise ErroUso(f"Quantidade inválida: {qtd_raw}") from exc
    if not qtd.is_finite() or qtd <= 0:
        raise ErroUso("Quantidade deve ser maior que zero")
    base, fator = UNIDADES[unidade]
    return qtd * fator, base


def _validar_nome(nome: str) -> str:
    if not isinstance(nome, str) or not nome.strip():
        raise ErroUso("Nome do ingrediente não pode ser vazio")
    return nome


def _arredondar_float(valor: Decimal) -> float:
    return float(round(valor, 4))


def _carregar_db(caminho: Path) -> dict[str, dict]:
    if not caminho.exists():
        return {}
    try:
        dados = json.loads(caminho.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ErroUso(f"Arquivo de estoque inválido: {exc}") from exc
    if not isinstance(dados, dict):
        raise ErroUso("Estrutura do arquivo de estoque inválida")
    db: dict[str, dict] = {}
    for nome, reg in dados.items():
        db[nome] = {"quantidade": Decimal(str(reg["quantidade"])), "unidade": reg["unidade"]}
    return db


def _salvar_db(caminho: Path, db: dict[str, dict]) -> None:
    serial = {
        nome: {"quantidade": str(reg["quantidade"]), "unidade": reg["unidade"]}
        for nome, reg in sorted(db.items())
    }
    caminho.parent.mkdir(parents=True, exist_ok=True)
    temporario = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=caminho.parent, delete=False) as arquivo:
            temporario = Path(arquivo.name)
            json.dump(serial, arquivo, ensure_ascii=False, indent=2)
        temporario.replace(caminho)
    finally:
        if temporario is not None:
            temporario.unlink(missing_ok=True)


def _cmd_entrada(db_path: Path, args, formato: str) -> int:
    nome = _validar_nome(args.item)
    qtd_base, unidade_base = _converter(args.quantidade, args.unidade)
    db = _carregar_db(db_path)
    if nome in db:
        if db[nome]["unidade"] != unidade_base:
            raise ErroDominio(
                f"Unidade incompatível para '{nome}': esperado família '{db[nome]['unidade']}', recebido '{unidade_base}'"
            )
        db[nome]["quantidade"] += qtd_base
    else:
        db[nome] = {"quantidade": qtd_base, "unidade": unidade_base}
    _salvar_db(db_path, db)
    saida = {"item": nome, "quantidade": _arredondar_float(db[nome]["quantidade"]), "unidade": unidade_base}
    if formato == "json":
        print(json.dumps(saida, ensure_ascii=False))
    else:
        print(f"{saida['item']}: {saida['quantidade']} {saida['unidade']}")
    return 0


def _cmd_saida(db_path: Path, args, formato: str) -> int:
    nome = _validar_nome(args.item)
    qtd_base, unidade_base = _converter(args.quantidade, args.unidade)
    db = _carregar_db(db_path)
    if nome not in db:
        raise ErroDominio(f"Ingrediente '{nome}' não encontrado no estoque")
    if db[nome]["unidade"] != unidade_base:
        raise ErroDominio(f"Unidade incompatível para '{nome}'")
    if db[nome]["quantidade"] < qtd_base:
        raise ErroDominio(f"Estoque insuficiente para '{nome}'")
    db[nome]["quantidade"] -= qtd_base
    _salvar_db(db_path, db)
    saida = {"item": nome, "quantidade": _arredondar_float(db[nome]["quantidade"]), "unidade": unidade_base}
    if formato == "json":
        print(json.dumps(saida, ensure_ascii=False))
    else:
        print(f"{saida['item']}: {saida['quantidade']} {saida['unidade']}")
    return 0


def _cmd_relatorio(db_path: Path, formato: str) -> int:
    db = _carregar_db(db_path)
    itens = [
        {"item": nome, "quantidade": _arredondar_float(reg["quantidade"]), "unidade": reg["unidade"]}
        for nome, reg in sorted(db.items())
    ]
    if formato == "json":
        print(json.dumps({"itens": itens}, ensure_ascii=False))
    else:
        if not itens:
            print("Estoque vazio.")
        else:
            for it in itens:
                print(f"{it['item']}: {it['quantidade']} {it['unidade']}")
    return 0


def _cmd_verificar_prato(db_path: Path, args, formato: str) -> int:
    if args.porcoes < 1:
        raise ErroUso("porcoes deve ser >= 1")
    receita_path = Path(args.receita)
    if not receita_path.is_file():
        raise ErroUso(f"Arquivo de receita não encontrado: {receita_path}")
    try:
        receita = json.loads(receita_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ErroUso(f"JSON de receita inválido: {exc}") from exc
    if not isinstance(receita, dict) or "prato" not in receita or not isinstance(receita.get("ingredientes"), list):
        raise ErroUso("Formato de receita inválido")

    db = _carregar_db(db_path)
    necessarios: dict[str, tuple[Decimal, str]] = {}
    for ing in receita["ingredientes"]:
        if not isinstance(ing, dict) or not {"item", "quantidade", "unidade"}.issubset(ing):
            raise ErroUso("Ingrediente malformado na receita")
        nome = _validar_nome(ing["item"])
        qtd_base, unidade_base = _converter(ing["quantidade"], ing["unidade"])
        qtd_total = qtd_base * Decimal(args.porcoes)
        if nome in necessarios:
            if necessarios[nome][1] != unidade_base:
                raise ErroDominio(f"Unidades incompatíveis na receita para '{nome}'")
            necessarios[nome] = (necessarios[nome][0] + qtd_total, unidade_base)
        else:
            necessarios[nome] = (qtd_total, unidade_base)

    faltantes = []
    for nome, (qtd_nec, unidade_base) in sorted(necessarios.items()):
        if nome in db:
            if db[nome]["unidade"] != unidade_base:
                raise ErroDominio(f"Unidade incompatível para '{nome}' entre receita e estoque")
            disp = db[nome]["quantidade"]
        else:
            disp = Decimal("0")
        if disp < qtd_nec:
            faltantes.append({
                "item": nome,
                "faltando": _arredondar_float(qtd_nec - disp),
                "unidade": unidade_base,
            })

    disponivel = len(faltantes) == 0
    baixado = False
    if args.baixar and disponivel:
        for nome, (qtd_nec, _) in necessarios.items():
            db[nome]["quantidade"] -= qtd_nec
        _salvar_db(db_path, db)
        baixado = True

    res = {
        "prato": str(receita["prato"]),
        "porcoes": args.porcoes,
        "disponivel": disponivel,
        "baixado": baixado,
        "faltantes": faltantes,
    }
    if formato == "json":
        print(json.dumps(res, ensure_ascii=False))
    else:
        status = "DISPONIVEL" if disponivel else "INDISPONIVEL"
        print(f"{res['prato']} ({args.porcoes} porcoes): {status}")
        for f in faltantes:
            print(f"  falta {f['item']}: {f['faltando']} {f['unidade']}")
    if not disponivel:
        print(f"Estoque insuficiente para {res['prato']}", file=sys.stderr)
        return 1
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="estoque_cli.py")
    parser.add_argument("--db", default=None)
    parser.add_argument("--formato", choices=["texto", "json"], default="texto")
    sub = parser.add_subparsers(dest="comando", required=True)

    p_ent = sub.add_parser("entrada")
    p_ent.add_argument("--item", required=True)
    p_ent.add_argument("--quantidade", required=True)
    p_ent.add_argument("--unidade", required=True)

    p_sai = sub.add_parser("saida")
    p_sai.add_argument("--item", required=True)
    p_sai.add_argument("--quantidade", required=True)
    p_sai.add_argument("--unidade", required=True)

    sub.add_parser("relatorio")

    p_ver = sub.add_parser("verificar-prato")
    p_ver.add_argument("--receita", required=True)
    p_ver.add_argument("--porcoes", type=int, default=1)
    p_ver.add_argument("--baixar", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    db_str = args.db if args.db is not None else os.environ.get("ESTOQUE_DB", "estoque.json")
    db_path = Path(db_str)
    try:
        if args.comando == "entrada":
            return _cmd_entrada(db_path, args, args.formato)
        if args.comando == "saida":
            return _cmd_saida(db_path, args, args.formato)
        if args.comando == "relatorio":
            return _cmd_relatorio(db_path, args.formato)
        if args.comando == "verificar-prato":
            return _cmd_verificar_prato(db_path, args, args.formato)
    except ErroDominio as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except ErroUso as exc:
        print(str(exc), file=sys.stderr)
        return 2
    return 2


if __name__ == "__main__":
    sys.exit(main())
