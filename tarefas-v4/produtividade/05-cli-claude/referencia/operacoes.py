"""Regras de negócio sobre o estado em memória.

Cada operação valida TUDO antes de alterar `estado`; se levantar ErroRegra, o estado fica intacto.
"""

import copy

from modelo import MAX_EMPRESTIMOS_POR_USUARIO, ErroRegra, chave_usuario, normalizar_isbn, novo_livro, texto_obrigatorio


def _buscar(estado: dict, isbn: str) -> dict:
    isbn = normalizar_isbn(isbn)
    for livro in estado["livros"]:
        if livro["isbn"] == isbn:
            return livro
    raise ErroRegra(f"ISBN inexistente: {isbn}")


def _emprestimos(estado: dict, usuario: str) -> int:
    chave = chave_usuario(usuario)
    return sum(1 for l in estado["livros"] if l["usuario"] is not None and chave_usuario(l["usuario"]) == chave)


def adicionar(estado: dict, isbn: str, titulo: str, autor: str) -> dict:
    livro = novo_livro(isbn, titulo, autor)
    if any(l["isbn"] == livro["isbn"] for l in estado["livros"]):
        raise ErroRegra(f"ISBN já cadastrado: {livro['isbn']}")
    estado["livros"].append(livro)
    return livro


def emprestar(estado: dict, isbn: str, usuario: str) -> None:
    """Empresta se o livro está disponível e o usuário está abaixo do limite."""
    livro = _buscar(estado, isbn)
    usuario = texto_obrigatorio(usuario, "usuário")
    if livro["usuario"] is not None:
        raise ErroRegra("livro já emprestado")
    if _emprestimos(estado, usuario) >= MAX_EMPRESTIMOS_POR_USUARIO:
        raise ErroRegra("usuário no limite de empréstimos")
    livro["usuario"] = usuario


def reservar(estado: dict, isbn: str, usuario: str) -> int:
    """Entra no fim da fila de um livro emprestado; devolve a posição (1-based)."""
    livro = _buscar(estado, isbn)
    usuario = texto_obrigatorio(usuario, "usuário")
    if livro["usuario"] is None:
        raise ErroRegra("livro disponível não pode ser reservado")
    chave = chave_usuario(usuario)
    if chave == chave_usuario(livro["usuario"]) or any(chave_usuario(u) == chave for u in livro["fila"]):
        raise ErroRegra("usuário já está com o livro ou na fila")
    livro["fila"].append(usuario)
    return len(livro["fila"])


def devolver(estado: dict, isbn: str) -> str | None:
    """Devolve; o livro vai para o primeiro da fila que estiver abaixo do limite (quem está no
    limite sai da fila). Retorna o novo usuário ou None se ficou disponível."""
    livro = _buscar(estado, isbn)
    if livro["usuario"] is None:
        raise ErroRegra("livro não está emprestado")
    livro["usuario"] = None
    while livro["fila"]:
        proximo = livro["fila"].pop(0)
        if _emprestimos(estado, proximo) < MAX_EMPRESTIMOS_POR_USUARIO:
            livro["usuario"] = proximo
            break
    return livro["usuario"]


def cancelar_reserva(estado: dict, isbn: str, usuario: str) -> int:
    """Tira o usuário (mesma chave) da fila do livro; devolve o novo tamanho da fila."""
    livro = _buscar(estado, isbn)
    chave = chave_usuario(texto_obrigatorio(usuario, "usuário"))
    for i, nome in enumerate(livro["fila"]):
        if chave_usuario(nome) == chave:
            del livro["fila"][i]
            return len(livro["fila"])
    raise ErroRegra("usuário não está na fila")


def remover(estado: dict, isbn: str) -> None:
    livro = _buscar(estado, isbn)
    if livro["usuario"] is not None:
        raise ErroRegra("livro emprestado não pode ser removido")
    estado["livros"].remove(livro)


def listar(estado: dict, autor: str | None = None, disponiveis: bool = False,
           usuario: str | None = None) -> list[str]:
    """Linhas "ISBN;Título;Autor;STATUS;RESERVAS" ordenadas por título (casefold) e ISBN."""
    linhas = []
    for l in sorted(estado["livros"], key=lambda l: (l["titulo"].casefold(), l["isbn"])):
        if autor is not None and autor.strip().casefold() not in l["autor"].casefold():
            continue
        if disponiveis and l["usuario"] is not None:
            continue
        if usuario is not None and (l["usuario"] is None or chave_usuario(l["usuario"]) != chave_usuario(usuario)):
            continue
        status = "disponivel" if l["usuario"] is None else f"emprestado:{l['usuario']}"
        linhas.append(f"{l['isbn']};{l['titulo']};{l['autor']};{status};{len(l['fila'])}")
    return linhas


def estatisticas(estado: dict) -> dict:
    emprestados = [l for l in estado["livros"] if l["usuario"] is not None]
    return {"total": len(estado["livros"]), "emprestados": len(emprestados),
            "usuarios": len({chave_usuario(l["usuario"]) for l in emprestados}),
            "reservas": sum(len(l["fila"]) for l in estado["livros"])}


LOTE = {"adicionar": (adicionar, 3), "emprestar": (emprestar, 2), "reservar": (reservar, 2),
        "cancelar": (cancelar_reserva, 2), "devolver": (devolver, 1), "remover": (remover, 1)}


def aplicar_lote(estado: dict, linhas: list[str]) -> int:
    """Aplica as linhas "comando;campo;..." em ordem, tudo ou nada; devolve quantas foram aplicadas.

    Linhas vazias ou iniciadas por "#" são ignoradas. Se alguma falhar, levanta ErroRegra e
    `estado` fica idêntico ao de antes do lote.
    """
    trabalho = copy.deepcopy(estado)
    aplicadas = 0
    for numero, linha in enumerate(linhas, start=1):
        if not linha.strip() or linha.strip().startswith("#"):
            continue
        comando, *campos = [c.strip() for c in linha.split(";")]
        if comando not in LOTE or len(campos) != LOTE[comando][1]:
            raise ErroRegra(f"linha {numero} do lote inválida")
        try:
            LOTE[comando][0](trabalho, *campos)
        except ErroRegra as e:
            raise ErroRegra(f"linha {numero} do lote: {e}") from e
        aplicadas += 1
    estado.clear()
    estado.update(trabalho)
    return aplicadas
