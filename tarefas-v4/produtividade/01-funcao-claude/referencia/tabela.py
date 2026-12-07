"""Etapa 2: tabela de classificação a partir de jogos já normalizados.

Entrada: a lista de ler_placares() e o dict de ler_punicoes(); esta etapa confia
que os nomes já vêm normalizados e não lê arquivos. Saída: lista de dicts com
CAMPOS, já na ordem final (a etapa 3 não reordena).
"""

CAMPOS = ("time", "pontos", "jogos", "vitorias", "empates", "derrotas", "gols_pro", "gols_contra", "saldo")


def _pontos(pro: int, contra: int) -> int:
    return 3 if pro > contra else 1 if pro == contra else 0


def _acumular(jogos: list[tuple[str, int, int, str]]) -> dict[str, dict]:
    tabela: dict[str, dict] = {}
    for mandante, gm, gv, visitante in jogos:
        for time, pro, contra in ((mandante, gm, gv), (visitante, gv, gm)):
            t = tabela.setdefault(time, {c: 0 for c in CAMPOS[1:]})
            t["pontos"] += _pontos(pro, contra)
            t["jogos"] += 1
            t["vitorias"] += pro > contra
            t["empates"] += pro == contra
            t["derrotas"] += pro < contra
            t["gols_pro"] += pro
            t["gols_contra"] += contra
    return tabela


def _confronto_direto(grupo: set[str], jogos) -> dict[str, int]:
    """Pontos obtidos só nos jogos entre os times do grupo (sem punições)."""
    direto = dict.fromkeys(grupo, 0)
    if len(grupo) < 2:
        return direto
    for mandante, gm, gv, visitante in jogos:
        if mandante in grupo and visitante in grupo:
            direto[mandante] += _pontos(gm, gv)
            direto[visitante] += _pontos(gv, gm)
    return direto


def montar_tabela(jogos: list[tuple[str, int, int, str]], punicoes: dict[str, int]) -> list[dict]:
    """Uma linha (dict com CAMPOS) por time, já ordenada pelos critérios de desempate.

    Nomes já vêm normalizados; punição de time que não jogou é ignorada.
    """
    tabela = _acumular(jogos)
    linhas = []
    for time, t in tabela.items():
        t["pontos"] -= punicoes.get(time, 0)
        t["saldo"] = t["gols_pro"] - t["gols_contra"]
        linhas.append({"time": time, **t})

    def base(r: dict) -> tuple:
        return (-r["pontos"], -r["vitorias"], -r["saldo"], -r["gols_pro"])

    grupos: dict[tuple, set[str]] = {}
    for r in linhas:
        grupos.setdefault(base(r), set()).add(r["time"])
    direto: dict[str, int] = {}
    for grupo in grupos.values():
        direto.update(_confronto_direto(grupo, jogos))

    linhas.sort(key=lambda r: (*base(r), -direto[r["time"]], r["time"]))
    return [{c: r[c] for c in CAMPOS} for r in linhas]
