"""Etapa 1: leitura e normalização dos placares e das punições."""

import re

# [0-9] e não \d: \d aceitaria dígitos Unicode ("٣"), que int() converteria.
# "-" x "-" marca jogo adiado/anulado.
_PLACAR = re.compile(r"^\s*(.+?)\s+([0-9]+|-)\s+[xX]\s+([0-9]+|-)\s+(.+?)\s*$")


class ErroEntrada(ValueError):
    """Erro de entrada; `linha` é o número (1-based) da linha do arquivo de partidas, ou None."""

    def __init__(self, mensagem: str, linha: int | None = None):
        super().__init__(mensagem)
        self.linha = linha


def normalizar_nome(nome: str) -> str:
    """Tira espaços das pontas e colapsa espaços internos repetidos."""
    return " ".join(nome.split())


def _ler_linha(texto: str, numero: int) -> tuple[str, int | None, int | None, str]:
    """(mandante, gm, gv, visitante); gols None nos dois lados = jogo adiado."""
    m = _PLACAR.match(texto)
    if not m or (m.group(2) == "-") != (m.group(3) == "-"):
        raise ErroEntrada(f"linha {numero}: placar inválido: {texto.strip()!r}", numero)
    mandante, visitante = normalizar_nome(m.group(1)), normalizar_nome(m.group(4))
    if mandante == visitante:
        raise ErroEntrada(f"linha {numero}: time contra ele mesmo: {mandante!r}", numero)
    if m.group(2) == "-":
        return mandante, None, None, visitante
    return mandante, int(m.group(2)), int(m.group(3)), visitante


def ler_placares(linhas: list[str]) -> list[tuple[str, int, int, str]]:
    """Converte as linhas do arquivo em jogos (mandante, gols_m, gols_v, visitante).

    Um jogo por par mandante->visitante, na ordem da última ocorrência de cada par;
    se a última ocorrência for "- x -" (adiado), o par não entra.
    """
    jogos: dict[tuple[str, str], tuple[int | None, int | None]] = {}
    for numero, linha in enumerate(linhas, start=1):
        texto = linha.split("#", 1)[0]  # comentário: do primeiro "#" até o fim
        if not texto.strip():
            continue
        mandante, gm, gv, visitante = _ler_linha(texto, numero)
        jogos.pop((mandante, visitante), None)  # vale a última ocorrência (e a posição dela)
        jogos[(mandante, visitante)] = (gm, gv)
    return [(m, gm, gv, v) for (m, v), (gm, gv) in jogos.items() if gm is not None]


def ler_punicoes(dados: object) -> dict[str, int]:
    """Valida o objeto de punições e devolve {nome normalizado: total de pontos perdidos}."""
    if not isinstance(dados, dict):
        raise ErroEntrada("punições devem ser um objeto JSON")
    perdas: dict[str, int] = {}
    for time, valor in dados.items():
        if type(valor) is not int or valor < 0:
            raise ErroEntrada(f"punição inválida para {time!r}: {valor!r}")
        nome = normalizar_nome(time)
        if not nome:
            raise ErroEntrada("punição com nome de time vazio")
        perdas[nome] = perdas.get(nome, 0) + valor
    return perdas
