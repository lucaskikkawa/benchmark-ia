"""Etapa 3: rankings sobre os empréstimos de registros.ler_log."""


def mais_emprestados(emprestimos, k: int) -> list[tuple[str, int]]:
    """Os k livros com mais saídas (somando todas as bibliotecas), por quantidade decrescente e
    depois código do livro crescente. k < 0 -> ValueError."""
    if k < 0:
        raise ValueError("k negativo")
    emprestimos = list(emprestimos)
    livros = sorted({e[1] for e in emprestimos})
    contagem = []
    for livro in livros:
        contagem.append((livro, len([e for e in emprestimos if e[1] == livro])))
    contagem.sort(key=lambda par: -par[1])  # estável: empates continuam em ordem de código
    return contagem[:k]


def mais_tempo_emprestado(emprestimos, ate_dia: int, k: int) -> list[tuple[str, int]]:
    """Os k livros com mais dias emprestados (somando bibliotecas), decrescente e depois código.

    Um empréstimo conta min(fim, ate_dia) - inicio dias (sem fim: ate_dia - inicio), nunca
    menos que 0. k < 0 -> ValueError.
    """
    if k < 0:
        raise ValueError("k negativo")
    emprestimos = list(emprestimos)
    resultado = []
    for livro in sorted({e[1] for e in emprestimos}):
        total = 0
        for _, outro, inicio, fim in emprestimos:
            if outro == livro:
                termino = ate_dia if fim is None else min(fim, ate_dia)
                total += max(0, termino - inicio)
        resultado.append((livro, total))
    resultado.sort(key=lambda par: -par[1])
    return resultado[:k]


def por_biblioteca(emprestimos) -> dict[str, dict[str, int]]:
    """{biblioteca: {"total": saídas, "abertos": sem devolução, "livros": livros distintos}}."""
    emprestimos = list(emprestimos)
    resumo = {}
    for biblioteca in sorted({e[0] for e in emprestimos}):
        dela = [e for e in emprestimos if e[0] == biblioteca]
        resumo[biblioteca] = {"total": len(dela), "abertos": len([e for e in dela if e[3] is None]),
                              "livros": len({e[1] for e in dela})}
    return resumo
