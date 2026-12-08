"""Etapa 3: relatório final (aproveitamento, posições, zona de rebaixamento) e CSV.

O aproveitamento circula como str com ponto ("66.7") no relatório/JSON e só vira
vírgula decimal na serialização CSV.
"""

from decimal import ROUND_HALF_UP, Decimal


def aproveitamento(pontos: int, jogos: int) -> Decimal:
    """100 * pontos / (3 * jogos) com 1 casa, metade para longe do zero."""
    valor = Decimal(100 * pontos) / Decimal(3 * jogos)
    return valor.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


def formas(jogos: list[tuple[str, int, int, str]], limite: int = 5) -> dict[str, str]:
    """Últimos `limite` resultados de cada time (V/E/D), na ordem da lista de jogos."""
    historico: dict[str, str] = {}
    for mandante, gm, gv, visitante in jogos:
        for time, pro, contra in ((mandante, gm, gv), (visitante, gv, gm)):
            letra = "V" if pro > contra else "E" if pro == contra else "D"
            historico[time] = (historico.get(time, "") + letra)[-limite:]
    return historico


def gerar_relatorio(tabela: list[dict], jogos: list[tuple[str, int, int, str]], rebaixados: int = 2) -> dict:
    """Recebe a tabela já ordenada e os jogos da etapa 1; aproveitamento vai como str com ponto."""
    if type(rebaixados) is not int or rebaixados < 0:
        raise ValueError("rebaixados deve ser inteiro >= 0")
    forma = formas(jogos)
    classificacao = []
    for posicao, linha in enumerate(tabela, start=1):
        classificacao.append({
            "posicao": posicao,
            "time": linha["time"],
            "pontos": linha["pontos"],
            "jogos": linha["jogos"],
            "vitorias": linha["vitorias"],
            "saldo": linha["saldo"],
            "aproveitamento": str(aproveitamento(linha["pontos"], linha["jogos"])),
            "forma": forma[linha["time"]],
        })
    zona = []
    if rebaixados and len(tabela) > 2 * rebaixados:
        zona = [linha["time"] for linha in tabela[-rebaixados:]]
    return {
        "classificacao": classificacao,
        "lider": tabela[0]["time"] if tabela else None,
        "rebaixados": zona,
        "total_jogos": len(jogos),
    }


def para_csv(relatorio: dict) -> str:
    """CSV com ';', cabeçalho fixo e aproveitamento com vírgula decimal."""
    colunas = ("posicao", "time", "pontos", "jogos", "vitorias", "saldo", "aproveitamento", "forma")
    linhas = [";".join(colunas)]
    for item in relatorio["classificacao"]:
        valores = [str(item[c]) for c in colunas]
        valores[6] = valores[6].replace(".", ",")
        linhas.append(";".join(valores))
    return "\n".join(linhas) + "\n"
