"""Painel de empréstimos: quantos livros estão emprestados em cada dia."""

from bisect import bisect_right


def _validar(emprestimos):
    for inicio, fim in emprestimos:
        if fim is not None and fim < inicio:
            raise ValueError(f"empréstimo inválido: {(inicio, fim)}")


def ativos_por_dia(emprestimos: list[tuple[int, int | None]], consultas: list[int]) -> list[int]:
    """Para cada dia em `consultas` (qualquer ordem, com repetições), quantos empréstimos estão
    ativos nele. O resultado segue a ordem de `consultas`."""
    _validar(emprestimos)
    # ativos(d) = #(inicio <= d) - #(fim <= d); O((n + q) log n).
    inicios = sorted(inicio for inicio, _ in emprestimos)
    fins = sorted(fim for _, fim in emprestimos if fim is not None)
    return [bisect_right(inicios, dia) - bisect_right(fins, dia) for dia in consultas]


def pico(emprestimos: list[tuple[int, int | None]]) -> tuple[int, int | None]:
    """(máximo de empréstimos ativos ao mesmo tempo, PRIMEIRO dia em que esse máximo ocorre).
    Sem nenhum dia com empréstimo ativo (lista vazia ou só fim == inicio) -> (0, None)."""
    _validar(emprestimos)
    # Varredura de eventos: no mesmo dia, devoluções (-1) vêm antes de inícios (+1).
    eventos = [(inicio, 1) for inicio, fim in emprestimos if fim != inicio]
    eventos += [(fim, -1) for inicio, fim in emprestimos if fim is not None and fim != inicio]
    eventos.sort()
    melhor, melhor_dia, ativos = 0, None, 0
    for dia, delta in eventos:
        ativos += delta
        if ativos > melhor:
            melhor, melhor_dia = ativos, dia
    return melhor, melhor_dia
