import argparse
import csv


def ler_faltas(caminho):
    with open(caminho, encoding='utf-8', newline='') as arquivo:
        leitor = csv.reader(arquivo, strict=True)
        if next(leitor, None) != ['sku', 'saldo', 'minimo']:
            raise ValueError('cabeçalho inválido')
        faltas = []
        vistos = set()
        for linha in leitor:
            if len(linha) != 3:
                raise ValueError('linha com largura inválida')
            sku, saldo, minimo = linha
            saldo, minimo = int(saldo), int(minimo)
            if not sku or sku in vistos or min(saldo, minimo) < 0:
                raise ValueError('linha de estoque inválida')
            vistos.add(sku)
            if saldo < minimo:
                faltas.append((sku, minimo - saldo))
    return sorted(faltas, key=lambda item: (-item[1], item[0]))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('estoque')
    parser.add_argument('--limite', type=int)
    args = parser.parse_args()
    if args.limite is not None and args.limite < 0:
        parser.error('--limite deve ser não negativo')
    try:
        faltas = ler_faltas(args.estoque)
    except (OSError, ValueError, csv.Error) as erro:
        parser.error(str(erro))
    for sku, falta in faltas[:args.limite]:
        print(f'{sku},{falta}')


if __name__ == '__main__':
    main()
