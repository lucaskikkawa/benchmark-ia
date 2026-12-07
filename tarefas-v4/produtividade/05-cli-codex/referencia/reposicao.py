"""Interface de linha de comando do planejador de reposição."""

import argparse
import csv
from decimal import Decimal
from io import StringIO
import json
import sys

from compras import Plano, planejar
from estoque_csv import inteiro, ler_estoque


class _OpcaoUnica(argparse.Action):
    def __call__(self, parser, namespace, values, option_string=None):
        if getattr(namespace, self.dest) is not None:
            parser.error(f'opção repetida: {option_string}')
        setattr(namespace, self.dest, values)


def _argumentos() -> tuple[argparse.ArgumentParser, argparse.Namespace]:
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument('estoque', help='arquivo de inventário em CSV')
    parser.add_argument('--limite', action=_OpcaoUnica, type=inteiro)
    parser.add_argument('--multiplo', action=_OpcaoUnica, type=inteiro)
    parser.add_argument('--orcamento', action=_OpcaoUnica, type=inteiro)
    parser.add_argument('--prefixo', action=_OpcaoUnica)
    parser.add_argument('--formato', action=_OpcaoUnica, choices=('csv', 'json'))
    args = parser.parse_args()

    if args.multiplo == 0:
        parser.error('--multiplo deve ser positivo')
    if args.prefixo == '':
        parser.error('--prefixo deve ser não vazio')

    return parser, args


def _saida_csv(plano: Plano) -> str:
    buffer = StringIO(newline='')
    escritor = csv.writer(buffer, lineterminator='\n')
    for item in plano['itens']:
        quantidade = Decimal(item['quantidade'])
        escritor.writerow((item['sku'], quantidade))

    return buffer.getvalue()


def _json_compra(item):
    sku = json.dumps(item['sku'], ensure_ascii=False)
    falta = format(Decimal(item['falta']), 'f')
    quantidade = format(Decimal(item['quantidade']), 'f')
    return f'{{"sku":{sku},"falta":{falta},"quantidade":{quantidade}}}'


def _saida_json(plano: Plano) -> str:
    # Produza numerais inteiros sem depender do limite de conversão de int em str.
    itens = ','.join(_json_compra(item) for item in plano['itens'])
    comprado = format(Decimal(plano['comprado']), 'f')
    saldo = plano['saldo_orcamento']
    saldo_json = 'null' if saldo is None else format(Decimal(saldo), 'f')
    return f'{{"itens":[{itens}],"comprado":{comprado},"saldo_orcamento":{saldo_json}}}\n'


def _formato(plano: Plano, formato: str | None) -> str:
    if formato == 'json':
        return _saida_json(plano)

    return _saida_csv(plano)


def main() -> None:
    parser, args = _argumentos()
    try:
        estoque = ler_estoque(args.estoque)
        plano = planejar(
            estoque,
            limite=args.limite,
            multiplo=args.multiplo if args.multiplo is not None else 1,
            orcamento=args.orcamento,
            prefixo=args.prefixo,
        )
        saida = _formato(plano, args.formato)
    except (OSError, ValueError) as erro:
        parser.error(str(erro))

    sys.stdout.write(saida)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
