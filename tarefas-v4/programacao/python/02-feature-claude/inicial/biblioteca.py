"""Controle de exemplares e empréstimos de uma biblioteca."""


class LivroDesconhecido(KeyError):
    """ISBN não cadastrado."""


class LivroIndisponivel(Exception):
    """Não há exemplar livre para emprestar."""


class Biblioteca:
    def __init__(self) -> None:
        self._exemplares: dict[str, int] = {}          # isbn -> total de exemplares
        self._emprestimos: dict[str, list[str]] = {}   # isbn -> usuários com exemplar

    def _checar(self, isbn: str) -> None:
        if isbn not in self._exemplares:
            raise LivroDesconhecido(isbn)

    def adicionar_exemplares(self, isbn: str, quantidade: int = 1) -> None:
        """Cadastra o ISBN (se novo) e soma `quantidade` exemplares. ValueError se quantidade < 1."""
        if quantidade < 1:
            raise ValueError("quantidade deve ser >= 1")
        self._exemplares[isbn] = self._exemplares.get(isbn, 0) + quantidade
        self._emprestimos.setdefault(isbn, [])

    def disponiveis(self, isbn: str) -> int:
        """Exemplares livres para empréstimo. LivroDesconhecido se o ISBN não existe."""
        self._checar(isbn)
        return self._exemplares[isbn] - len(self._emprestimos[isbn])

    def emprestar(self, isbn: str, usuario: str) -> None:
        """Empresta um exemplar ao usuário.

        LivroDesconhecido se o ISBN não existe; ValueError se o usuário já tem um exemplar
        desse ISBN; LivroIndisponivel se não há exemplar livre.
        """
        self._checar(isbn)
        if usuario in self._emprestimos[isbn]:
            raise ValueError(f"{usuario} já tem um exemplar de {isbn}")
        if self.disponiveis(isbn) == 0:
            raise LivroIndisponivel(isbn)
        self._emprestimos[isbn].append(usuario)

    def devolver(self, isbn: str, usuario: str) -> None:
        """Devolve o exemplar. LivroDesconhecido se o ISBN não existe; ValueError se o usuário
        não tem exemplar desse ISBN."""
        self._checar(isbn)
        if usuario not in self._emprestimos[isbn]:
            raise ValueError(f"{usuario} não tem exemplar de {isbn}")
        self._emprestimos[isbn].remove(usuario)

    def emprestimos_de(self, usuario: str) -> list[str]:
        """ISBNs emprestados ao usuário, em ordem crescente."""
        return sorted(isbn for isbn, usuarios in self._emprestimos.items() if usuario in usuarios)
