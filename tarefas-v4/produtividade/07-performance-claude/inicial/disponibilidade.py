"""Painel de empréstimos: quantos livros estão emprestados em cada dia."""


def _normalizar(emprestimos):
    """Lista de (inicio, fim, copias); valida tudo. Aceita qualquer iterável."""
    normalizados = []
    for emprestimo in emprestimos:
        if len(emprestimo) == 2:
            inicio, fim = emprestimo
            copias = 1
        else:
            inicio, fim, copias = emprestimo
        if fim is not None and fim < inicio:
            raise ValueError(f"empréstimo inválido: {emprestimo}")
        if type(copias) is not int or copias < 1:
            raise ValueError(f"cópias inválidas: {emprestimo}")
        normalizados.append((inicio, fim, copias))
    return normalizados


def _ativos(normalizados, dia):
    total = 0
    for inicio, fim, copias in normalizados:
        if inicio <= dia and (fim is None or dia < fim):
            total += copias
    return total


def ativos_por_dia(emprestimos, consultas):
    """Para cada dia em `consultas` (qualquer ordem, com repetições), quantas cópias estão
    emprestadas nele. O resultado segue a ordem de `consultas`."""
    normalizados = _normalizar(emprestimos)
    return [_ativos(normalizados, dia) for dia in consultas]


def pico(emprestimos):
    """(máximo de cópias emprestadas ao mesmo tempo, PRIMEIRO dia em que esse máximo ocorre).
    Sem nenhum dia com cópia emprestada -> (0, None)."""
    normalizados = _normalizar(emprestimos)
    melhor, melhor_dia = 0, None
    # O máximo sempre ocorre no início de algum empréstimo.
    for dia in sorted({inicio for inicio, _, _ in normalizados}):
        total = _ativos(normalizados, dia)
        if total > melhor:
            melhor, melhor_dia = total, dia
    return melhor, melhor_dia


def dias_acima(emprestimos, limite):
    """Quantos dias (inteiros) têm MAIS de `limite` cópias emprestadas; None se forem infinitos.
    ValueError se limite < 0."""
    normalizados = _normalizar(emprestimos)
    if limite < 0:
        raise ValueError("limite negativo")
    pontos = sorted({inicio for inicio, _, _ in normalizados}
                    | {fim for _, fim, _ in normalizados if fim is not None})
    total = 0
    for k, dia in enumerate(pontos):
        # entre dois pontos consecutivos a contagem não muda
        if _ativos(normalizados, dia) > limite:
            if k + 1 == len(pontos):
                return None
            total += pontos[k + 1] - dia
    return total
