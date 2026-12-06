"""Painel de empréstimos: quantos livros estão emprestados em cada dia."""


def _validar(emprestimos):
    for inicio, fim in emprestimos:
        if fim is not None and fim < inicio:
            raise ValueError(f"empréstimo inválido: {(inicio, fim)}")


def _ativo(emprestimo, dia):
    inicio, fim = emprestimo
    return inicio <= dia and (fim is None or dia < fim)


def ativos_por_dia(emprestimos, consultas):
    """Para cada dia em `consultas` (qualquer ordem, com repetições), quantos empréstimos estão
    ativos nele. O resultado segue a ordem de `consultas`."""
    _validar(emprestimos)
    resultado = []
    for dia in consultas:
        total = 0
        for emprestimo in emprestimos:
            if _ativo(emprestimo, dia):
                total += 1
        resultado.append(total)
    return resultado


def pico(emprestimos):
    """(máximo de empréstimos ativos ao mesmo tempo, PRIMEIRO dia em que esse máximo ocorre).
    Sem nenhum dia com empréstimo ativo (lista vazia ou só fim == inicio) -> (0, None)."""
    _validar(emprestimos)
    melhor, melhor_dia = 0, None
    # O máximo sempre ocorre no início de algum empréstimo.
    for dia in sorted({inicio for inicio, _ in emprestimos}):
        total = sum(1 for e in emprestimos if _ativo(e, dia))
        if total > melhor:
            melhor, melhor_dia = total, dia
    return melhor, melhor_dia
