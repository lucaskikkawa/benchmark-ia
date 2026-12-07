"""Etapa 1: transforma o log de saídas/devoluções em empréstimos (intervalos)."""

from collections import deque


def _dia(texto: str) -> int:
    texto = texto.strip()
    digitos = texto[1:] if texto.startswith("-") else texto
    if not (digitos.isascii() and digitos.isdigit()):
        raise ValueError(f"dia inválido: {texto!r}")
    return int(texto)


def ler_log(linhas) -> tuple[list[tuple[str, str, int, int | None]], list[int]]:
    """Linhas "dia;biblioteca;livro;evento" (evento S = saída, D = devolução, sem diferenciar
    maiúsculas), processadas na ordem; biblioteca e livro sem espaços nas pontas e em maiúsculas.

    Cada S abre um empréstimo (biblioteca, livro, inicio, None). Cada D fecha o empréstimo
    ABERTO MAIS ANTIGO do mesmo par (biblioteca, livro), definindo fim = dia; se não houver
    aberto, ou se o mais antigo tiver inicio > dia, a linha é rejeitada (nada muda). Linhas em
    branco são ignoradas; malformadas são rejeitadas. Retorna (emprestimos na ordem das saídas,
    números 1-based das linhas rejeitadas). O(n) com uma fila por par.
    """
    emprestimos: list[list] = []
    abertos: dict[tuple[str, str], deque[int]] = {}
    rejeitadas = []
    for numero, linha in enumerate(linhas, start=1):
        if not linha.strip():
            continue
        campos = linha.split(";")
        try:
            if len(campos) != 4:
                raise ValueError("campos")
            dia = _dia(campos[0])
            chave = (campos[1].strip().upper(), campos[2].strip().upper())
            evento = campos[3].strip().upper()
            if not chave[0] or not chave[1] or evento not in ("S", "D"):
                raise ValueError("campo inválido")
        except ValueError:
            rejeitadas.append(numero)
            continue
        if evento == "S":
            abertos.setdefault(chave, deque()).append(len(emprestimos))
            emprestimos.append([chave[0], chave[1], dia, None])
            continue
        fila = abertos.get(chave)
        if not fila or emprestimos[fila[0]][2] > dia:
            rejeitadas.append(numero)
            continue
        emprestimos[fila.popleft()][3] = dia
    return [tuple(e) for e in emprestimos], rejeitadas
