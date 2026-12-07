"""Etapa 3: rankings sobre os empréstimos de registros.ler_log."""

from collections import Counter


def mais_emprestados(emprestimos, k: int) -> list[tuple[str, int]]:
    """Os k livros com mais saídas (somando todas as bibliotecas), por quantidade decrescente e
    depois código do livro crescente. k < 0 -> ValueError. O(n log n)."""
    if k < 0:
        raise ValueError("k negativo")
    contagem = Counter(livro for _, livro, _, _ in emprestimos)
    return sorted(contagem.items(), key=lambda par: (-par[1], par[0]))[:k]


def mais_tempo_emprestado(emprestimos, ate_dia: int, k: int) -> list[tuple[str, int]]:
    """Os k livros com mais dias emprestados (somando bibliotecas), decrescente e depois código.

    Um empréstimo conta min(fim, ate_dia) - inicio dias (sem fim: ate_dia - inicio), nunca
    menos que 0. k < 0 -> ValueError. O(n log n).
    """
    if k < 0:
        raise ValueError("k negativo")
    dias: dict[str, int] = {}
    for _, livro, inicio, fim in emprestimos:
        termino = ate_dia if fim is None else min(fim, ate_dia)
        dias[livro] = dias.get(livro, 0) + max(0, termino - inicio)
    return sorted(dias.items(), key=lambda par: (-par[1], par[0]))[:k]


def por_biblioteca(emprestimos) -> dict[str, dict[str, int]]:
    """{biblioteca: {"total": saídas, "abertos": sem devolução, "livros": livros distintos}}."""
    resumo: dict[str, dict[str, int]] = {}
    livros: dict[str, set[str]] = {}
    for biblioteca, livro, _, fim in emprestimos:
        r = resumo.setdefault(biblioteca, {"total": 0, "abertos": 0, "livros": 0})
        r["total"] += 1
        r["abertos"] += fim is None
        livros.setdefault(biblioteca, set()).add(livro)
    for biblioteca, conjunto in livros.items():
        resumo[biblioteca]["livros"] = len(conjunto)
    return resumo
