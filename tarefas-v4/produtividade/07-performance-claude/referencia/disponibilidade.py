"""Painel de empréstimos: quantos livros estão emprestados em cada dia."""

from bisect import bisect_right
from itertools import accumulate


def _normalizar(emprestimos):
    """Lista de (inicio, fim, copias); valida tudo. Aceita qualquer iterável (lido uma vez)."""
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


def _eventos(normalizados):
    """(dia, variação) ordenados; no mesmo dia as devoluções vêm antes dos inícios."""
    eventos = []
    for inicio, fim, copias in normalizados:
        if fim == inicio:
            continue  # nunca fica ativo
        eventos.append((inicio, copias))
        if fim is not None:
            eventos.append((fim, -copias))
    eventos.sort()
    return eventos


def ativos_por_dia(emprestimos, consultas):
    """Para cada dia em `consultas` (qualquer ordem, com repetições), quantas cópias estão
    emprestadas nele. O resultado segue a ordem de `consultas`.

    ativos(d) = soma das variações com dia <= d: prefixo sobre eventos ordenados + bisect,
    O((n + q) log n).
    """
    eventos = _eventos(_normalizar(emprestimos))
    dias = [dia for dia, _ in eventos]
    acumulado = [0, *accumulate(delta for _, delta in eventos)]
    return [acumulado[bisect_right(dias, dia)] for dia in consultas]


def pico(emprestimos):
    """(máximo de cópias emprestadas ao mesmo tempo, PRIMEIRO dia em que esse máximo ocorre).
    Sem nenhum dia com cópia emprestada -> (0, None). Varredura de eventos, O(n log n)."""
    melhor, melhor_dia, ativos = 0, None, 0
    for dia, delta in _eventos(_normalizar(emprestimos)):
        ativos += delta
        if ativos > melhor:
            melhor, melhor_dia = ativos, dia
    return melhor, melhor_dia


def dias_acima(emprestimos, limite):
    """Quantos dias (inteiros) têm MAIS de `limite` cópias emprestadas; None se forem infinitos.
    ValueError se limite < 0. Varredura: soma o comprimento dos trechos acima do limite."""
    normalizados = _normalizar(emprestimos)
    if limite < 0:
        raise ValueError("limite negativo")
    total, ativos, desde = 0, 0, None
    for dia, delta in _eventos(normalizados):
        if desde is not None:
            total += dia - desde
        ativos += delta
        desde = dia if ativos > limite else None
    return None if desde is not None else total
