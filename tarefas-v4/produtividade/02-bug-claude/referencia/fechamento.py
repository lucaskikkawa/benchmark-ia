"""Fechamento mensal: soma as multas por usuário e emite o relatório em JSON.

Uso: python fechamento.py DEVOLUCOES.csv [--feriados ARQ] [--carencia N] [--saldos ARQ.json]
Sucesso: JSON do relatório no stdout, código 0. Arquivo inexistente ou ValueError em qualquer
etapa: mensagem no stderr, nada no stdout, código 2.
"""

import argparse
import json
import sys
from datetime import date

from calendario import ler_feriados
from multas import REINCIDENCIA_A_PARTIR_DE, calcular_multa, com_acrescimo
from registros import ler_devolucoes, normalizar_usuario

VALOR_MINIMO_COBRANCA = 500  # totais abaixo disso são dispensados


def resumo_multas(devolucoes: list[tuple[str, str, date, date | None]], carencia_dias: int = 0,
                  totais: dict[str, int] | None = None,
                  feriados: frozenset[date] = frozenset()) -> dict[str, int]:
    """Soma as multas por usuário (devoluções no formato de registros.ler_devolucoes).

    Pendentes (devolucao None) não geram multa. Reincidência: na ordem da lista, da
    REINCIDENCIA_A_PARTIR_DE-ésima devolução COM MULTA (> 0) do mesmo usuário em diante, a multa
    (já com o teto) passa por com_acrescimo. `totais` (opcional, NÃO é modificado) traz saldos
    iniciais e não conta para a reincidência. Retorna dict NOVO só com totais > 0.
    """
    totais = {} if totais is None else dict(totais)
    com_multa: dict[str, int] = {}
    for usuario, tipo, prevista, devolucao in devolucoes:
        if devolucao is None:
            continue
        multa = calcular_multa(prevista, devolucao, tipo, carencia_dias, feriados)
        if multa > 0:
            com_multa[usuario] = com_multa.get(usuario, 0) + 1
            if com_multa[usuario] >= REINCIDENCIA_A_PARTIR_DE:
                multa = com_acrescimo(multa)
        totais[usuario] = totais.get(usuario, 0) + multa
    return {usuario: total for usuario, total in totais.items() if total > 0}


def formatar_reais(centavos: int) -> str:
    """12345678 -> 'R$ 123.456,78' (milhar com ponto, decimal com vírgula)."""
    reais, cent = divmod(centavos, 100)
    return f"R$ {reais:,}".replace(",", ".") + f",{cent:02d}"


def montar_relatorio(resumo: dict[str, int], pendentes: int) -> dict:
    """Cobrados (total >= VALOR_MINIMO_COBRANCA) por total decrescente e nome crescente;
    dispensados (abaixo do mínimo) só pelo nome; total_geral soma só os cobrados."""
    cobrados = sorted(((u, t) for u, t in resumo.items() if t >= VALOR_MINIMO_COBRANCA),
                      key=lambda par: (-par[1], par[0]))
    return {
        "usuarios": [{"usuario": u, "total": t, "total_fmt": formatar_reais(t)} for u, t in cobrados],
        "dispensados": sorted(u for u, t in resumo.items() if t < VALOR_MINIMO_COBRANCA),
        "total_geral": sum(t for _, t in cobrados),
        "pendentes": pendentes,
    }


def ler_saldos(texto: str) -> dict[str, int]:
    """Saldos iniciais em JSON {usuario: centavos}; chaves normalizadas como em registros
    (chaves que coincidem são somadas); valor que não é int >= 0 (bool não) -> ValueError."""
    dados = json.loads(texto)  # JSONDecodeError é ValueError
    if not isinstance(dados, dict):
        raise ValueError("saldos devem ser um objeto JSON")
    saldos: dict[str, int] = {}
    for nome, valor in dados.items():
        if type(valor) is not int or valor < 0:
            raise ValueError(f"saldo inválido para {nome!r}")
        chave = normalizar_usuario(nome)
        saldos[chave] = saldos.get(chave, 0) + valor
    return saldos


def _linhas(caminho: str) -> list[str]:
    with open(caminho, encoding="utf-8-sig", newline="") as f:
        return f.read().splitlines()


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Fechamento de multas da biblioteca.")
    parser.add_argument("devolucoes")
    parser.add_argument("--feriados")
    parser.add_argument("--carencia", type=int, default=0)
    parser.add_argument("--saldos")
    args = parser.parse_args(argv)
    try:
        feriados = ler_feriados(_linhas(args.feriados)) if args.feriados else frozenset()
        saldos = ler_saldos("\n".join(_linhas(args.saldos))) if args.saldos else None
        devolucoes = ler_devolucoes(_linhas(args.devolucoes))
        resumo = resumo_multas(devolucoes, args.carencia, saldos, feriados)
    except (OSError, ValueError) as e:  # ErroRegistro é ValueError
        print(f"erro: {e}", file=sys.stderr)
        return 2
    pendentes = sum(1 for d in devolucoes if d[3] is None)
    print(json.dumps(montar_relatorio(resumo, pendentes), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
