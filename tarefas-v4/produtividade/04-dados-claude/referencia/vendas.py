"""Resumo de vendas de ingressos a partir do CSV da bilheteria."""

import csv
import re
from collections import Counter, defaultdict
from datetime import date

COLUNAS = ("evento", "data", "setor", "quantidade", "preco_unitario")
_PRECO = re.compile(r"^(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d{1,2}))?$")


def _centavos(texto: str) -> int:
    m = _PRECO.match(texto)
    if not m:
        raise ValueError(f"preço inválido: {texto!r}")
    inteiro = int(m.group(1).replace(".", ""))
    fracao = (m.group(2) or "").ljust(2, "0")
    return inteiro * 100 + int(fracao)


def _ler_linha(campos: dict) -> tuple[str, str, int, int]:
    """Valida uma linha; retorna (evento, setor, quantidade, preco_centavos) ou ValueError."""
    valores = {}
    for coluna in COLUNAS:
        valor = campos.get(coluna)
        if valor is None:
            raise ValueError(f"coluna {coluna} ausente")
        valores[coluna] = valor.strip()
    if not valores["evento"] or not valores["setor"]:
        raise ValueError("evento/setor vazio")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", valores["data"]):
        raise ValueError("data inválida")
    date.fromisoformat(valores["data"])
    if not re.fullmatch(r"\d+", valores["quantidade"]) or int(valores["quantidade"]) == 0:
        raise ValueError("quantidade inválida")
    return valores["evento"], valores["setor"], int(valores["quantidade"]), _centavos(valores["preco_unitario"])


def resumo_vendas(caminho: str) -> dict:
    """Agrupa as vendas válidas por evento; valores em centavos."""
    ingressos: Counter[str] = Counter()
    receita: Counter[str] = Counter()
    por_setor: dict[str, Counter[str]] = defaultdict(Counter)
    invalidas = 0
    with open(caminho, encoding="utf-8-sig", newline="") as arquivo:
        leitor = csv.reader(arquivo, delimiter=";")
        cabecalho = [c.strip() for c in next(leitor, [])]
        for linha in leitor:
            if not linha:
                continue
            try:
                if len(linha) < len(cabecalho):
                    raise ValueError("campos faltando")
                evento, setor, qtd, preco = _ler_linha(dict(zip(cabecalho, linha)))
            except ValueError:
                invalidas += 1
                continue
            ingressos[evento] += qtd
            receita[evento] += qtd * preco
            por_setor[evento][setor] += qtd
    eventos = [
        {"evento": ev, "ingressos": ingressos[ev], "receita": receita[ev],
         "setor_mais_vendido": min(por_setor[ev].items(), key=lambda s: (-s[1], s[0]))[0]}
        for ev in ingressos
    ]
    eventos.sort(key=lambda e: (-e["receita"], e["evento"]))
    return {
        "eventos": eventos,
        "total_ingressos": sum(ingressos.values()),
        "receita_total": sum(receita.values()),
        "linhas_invalidas": invalidas,
    }
