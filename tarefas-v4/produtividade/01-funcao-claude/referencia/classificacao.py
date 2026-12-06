"""Tabela de classificação a partir de placares em texto."""

import re

_PLACAR = re.compile(r"^\s*(.+?)\s+(\d+)\s+[xX]\s+(\d+)\s+(.+?)\s*$")


def _ler_partida(linha: str) -> tuple[str, int, int, str]:
    m = _PLACAR.match(linha)
    if not m:
        raise ValueError(f"partida inválida: {linha!r}")
    mandante, gm, gv, visitante = m.group(1).strip(), int(m.group(2)), int(m.group(3)), m.group(4).strip()
    if not mandante or not visitante:
        raise ValueError(f"time vazio: {linha!r}")
    if mandante == visitante:
        raise ValueError(f"time contra ele mesmo: {linha!r}")
    return mandante, gm, gv, visitante


def classificar(partidas: list[str]) -> list[tuple[str, int, int, int, int, int]]:
    """Retorna (time, pontos, jogos, vitorias, saldo, gols_pro) ordenado pelos desempates."""
    tabela: dict[str, list[int]] = {}  # time -> [pontos, jogos, vitorias, gols_pro, gols_contra]
    for linha in partidas:
        if not linha.strip():
            continue
        mandante, gm, gv, visitante = _ler_partida(linha)
        for time, pro, contra in ((mandante, gm, gv), (visitante, gv, gm)):
            t = tabela.setdefault(time, [0, 0, 0, 0, 0])
            t[1] += 1
            t[3] += pro
            t[4] += contra
            if pro > contra:
                t[0] += 3
                t[2] += 1
            elif pro == contra:
                t[0] += 1
    linhas = [(time, p, j, v, gp - gc, gp) for time, (p, j, v, gp, gc) in tabela.items()]
    linhas.sort(key=lambda r: (-r[1], -r[3], -r[4], -r[5], r[0]))
    return linhas
