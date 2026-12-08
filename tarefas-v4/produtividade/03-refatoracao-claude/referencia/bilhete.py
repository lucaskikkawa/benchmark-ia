"""Linha de comando:
python bilhete.py VIAGENS.csv [--cartao CARTAO] [--formato texto|csv] [--bloqueados ARQ]
                  [--acumulado ARQ] [--saida-acumulado ARQ]

Código de saída: 0; 1 se houve linhas rejeitadas (o relatório sai mesmo assim);
2 se um arquivo não abre ou o cabeçalho é inválido (nada no stdout).

Só orquestra: viagens.ler_viagens -> tarifacao.tarifar -> relatorio. O filtro --cartao é
aplicado DEPOIS da tarifação (o teto e a integração consideram o dia inteiro do cartão).
"""

import argparse
import sys

import relatorio
import tarifacao
import viagens


def _linhas(caminho: str) -> list[str]:
    with open(caminho, encoding="utf-8-sig", newline="") as f:
        return f.read().splitlines()


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Tarifas do bilhete único.")
    parser.add_argument("arquivo")
    parser.add_argument("--cartao")
    parser.add_argument("--formato", choices=("texto", "csv"), default="texto")
    parser.add_argument("--bloqueados")
    parser.add_argument("--acumulado")
    parser.add_argument("--saida-acumulado")
    args = parser.parse_args(argv)
    try:
        pago_antes = viagens.ler_acumulado(_linhas(args.acumulado)) if args.acumulado else {}
        bloqueados = viagens.ler_bloqueados(_linhas(args.bloqueados)) if args.bloqueados else set()
        lidas, rejeitadas = viagens.ler_viagens(_linhas(args.arquivo), tarifacao.TARIFAS,
                                                tarifacao.FATOR_TIPO, bloqueados)
    except (OSError, ValueError) as e:
        print(f"erro: {e}", file=sys.stderr)
        return 2
    cobrancas = tarifacao.tarifar(lidas, pago_antes)
    if args.saida_acumulado:
        with open(args.saida_acumulado, "w", encoding="utf-8", newline="") as f:
            f.write(relatorio.gerar_acumulado(pago_antes, cobrancas))
    if args.cartao is not None:
        alvo = viagens.normalizar_cartao(args.cartao)
        cobrancas = [c for c in cobrancas if c["cartao"] == alvo]
    if args.formato == "csv":
        sys.stdout.write(relatorio.gerar_csv(cobrancas))
    else:
        print(relatorio.gerar_relatorio(cobrancas, rejeitadas))
    return 1 if rejeitadas else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
