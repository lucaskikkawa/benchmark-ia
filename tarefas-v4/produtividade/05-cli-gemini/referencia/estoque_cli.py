import argparse
import os
from pathlib import Path
import sys

import estoque
import relatorio
import repositorio as repo


def resolver_caminho_db(db_arg: str | None) -> Path:
    return Path(db_arg if db_arg is not None else (os.environ.get("ESTOQUE_DB") or "estoque.json"))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="estoque_cli.py")
    parser.add_argument("--db", default=None)
    parser.add_argument("--formato", choices=["texto", "json"], default="texto")
    sub = parser.add_subparsers(dest="comando", required=True)
    for cmd in ("entrada", "saida", "definir-minimo"):
        p = sub.add_parser(cmd)
        for flag in ("--item", "--quantidade", "--unidade"):
            p.add_argument(flag, required=True)
        if cmd == "entrada":
            p.add_argument("--validade", default=None)
    p_rel = sub.add_parser("relatorio")
    p_rel.add_argument("--apenas-abaixo-minimo", action="store_true")
    p_rel.add_argument("--data-ref", default=None)
    p_rel.add_argument("--apenas-vencendo-em", type=int, default=None)
    p_csv = sub.add_parser("importar-csv")
    p_csv.add_argument("--arquivo", required=True)
    p_csv.add_argument("--lote-id", default=None)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    db_path = resolver_caminho_db(args.db)
    try:
        cmd = args.comando
        if cmd in ("entrada", "saida", "definir-minimo"):
            nome = repo.normalizar_nome(args.item)
            qtd, base = repo.converter_quantidade(args.quantidade, args.unidade, permitir_zero=(cmd == "definir-minimo"))
            val = repo.validar_data(args.validade) if (cmd == "entrada" and args.validade is not None) else None
            estado = repo.carregar_estado(db_path)
            if cmd == "entrada":
                res = estoque.aplicar_entrada(estado, nome, qtd, base, val)
            elif cmd == "saida":
                res = estoque.aplicar_saida(estado, nome, qtd, base)
            else:
                res = estoque.aplicar_definir_minimo(estado, nome, qtd, base)
            repo.salvar_estado(db_path, estado)
        elif cmd == "relatorio":
            data_ref = repo.validar_data(args.data_ref) if args.data_ref is not None else None
            res = relatorio.gerar_relatorio(repo.carregar_estado(db_path), apenas_abaixo_minimo=args.apenas_abaixo_minimo, data_ref=data_ref, apenas_vencendo_em=args.apenas_vencendo_em)
        else:
            lote_id, ops = repo.normalizar_lote_id(args.lote_id), repo.carregar_csv(Path(args.arquivo))
            novo, res = estoque.aplicar_lote(repo.carregar_estado(db_path), ops, lote_id=lote_id)
            if not res["ja_importado"]:
                repo.salvar_estado(db_path, novo)
        print(relatorio.formatar_resultado(cmd, res, args.formato))
        return 0
    except repo.ErroDominio as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except repo.ErroUso as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
