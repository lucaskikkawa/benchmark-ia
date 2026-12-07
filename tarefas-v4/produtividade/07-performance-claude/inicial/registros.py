"""Etapa 1: transforma o log de saídas/devoluções em empréstimos (intervalos)."""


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
    números 1-based das linhas rejeitadas).
    """
    emprestimos = []
    rejeitadas = []
    numero = 0
    for linha in linhas:
        numero += 1
        if not linha.strip():
            continue
        campos = linha.split(";")
        try:
            if len(campos) != 4:
                raise ValueError("campos")
            dia = _dia(campos[0])
            biblioteca = campos[1].strip().upper()
            livro = campos[2].strip().upper()
            evento = campos[3].strip().upper()
            if not biblioteca or not livro or evento not in ("S", "D"):
                raise ValueError("campo inválido")
        except ValueError:
            rejeitadas.append(numero)
            continue
        if evento == "S":
            emprestimos.append([biblioteca, livro, dia, None])
            continue
        alvo = None
        for e in emprestimos:  # procura o aberto mais antigo do par
            if e[0] == biblioteca and e[1] == livro and e[3] is None:
                alvo = e
                break
        if alvo is None or alvo[2] > dia:
            rejeitadas.append(numero)
            continue
        alvo[3] = dia
    return [tuple(e) for e in emprestimos], rejeitadas
