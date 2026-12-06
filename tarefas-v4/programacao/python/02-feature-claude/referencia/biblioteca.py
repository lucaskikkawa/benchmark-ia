"""Controle de exemplares, empréstimos e fila de reservas de uma biblioteca."""


class LivroDesconhecido(KeyError):
    """ISBN não cadastrado."""


class LivroIndisponivel(Exception):
    """Não há exemplar livre para emprestar."""


class Biblioteca:
    def __init__(self) -> None:
        self._exemplares: dict[str, int] = {}          # isbn -> total de exemplares
        self._emprestimos: dict[str, list[str]] = {}   # isbn -> usuários com exemplar
        self._filas: dict[str, list[str]] = {}         # isbn -> usuários na fila, em ordem
        self._separados: dict[str, set[str]] = {}      # isbn -> usuários da fila com exemplar separado

    def _checar(self, isbn: str) -> None:
        if isbn not in self._exemplares:
            raise LivroDesconhecido(isbn)

    def _livres(self, isbn: str) -> int:
        """Exemplares fora de empréstimo (inclui os separados)."""
        return self._exemplares[isbn] - len(self._emprestimos[isbn])

    def _separar(self, isbn: str) -> None:
        """Separa exemplares livres para os primeiros da fila que ainda não têm um."""
        separados = self._separados[isbn]
        for usuario in self._filas[isbn]:
            if self._livres(isbn) - len(separados) == 0:
                break
            separados.add(usuario)

    def adicionar_exemplares(self, isbn: str, quantidade: int = 1) -> None:
        """Cadastra o ISBN (se novo) e soma `quantidade` exemplares. ValueError se quantidade < 1."""
        if quantidade < 1:
            raise ValueError("quantidade deve ser >= 1")
        self._exemplares[isbn] = self._exemplares.get(isbn, 0) + quantidade
        self._emprestimos.setdefault(isbn, [])
        self._filas.setdefault(isbn, [])
        self._separados.setdefault(isbn, set())
        self._separar(isbn)

    def disponiveis(self, isbn: str) -> int:
        """Exemplares livres para empréstimo (sem contar os separados para a fila).
        LivroDesconhecido se o ISBN não existe."""
        self._checar(isbn)
        return self._livres(isbn) - len(self._separados[isbn])

    def emprestar(self, isbn: str, usuario: str) -> None:
        """Empresta um exemplar ao usuário.

        LivroDesconhecido se o ISBN não existe; ValueError se o usuário já tem um exemplar
        desse ISBN; LivroIndisponivel se não há exemplar livre. Se há exemplar separado para
        o usuário, ele o recebe e sai da fila.
        """
        self._checar(isbn)
        if usuario in self._emprestimos[isbn]:
            raise ValueError(f"{usuario} já tem um exemplar de {isbn}")
        if usuario in self._separados[isbn]:
            self._separados[isbn].remove(usuario)
            self._filas[isbn].remove(usuario)
        elif self.disponiveis(isbn) == 0:
            raise LivroIndisponivel(isbn)
        self._emprestimos[isbn].append(usuario)

    def devolver(self, isbn: str, usuario: str) -> None:
        """Devolve o exemplar (que é separado para a fila, se houver). LivroDesconhecido se o
        ISBN não existe; ValueError se o usuário não tem exemplar desse ISBN."""
        self._checar(isbn)
        if usuario not in self._emprestimos[isbn]:
            raise ValueError(f"{usuario} não tem exemplar de {isbn}")
        self._emprestimos[isbn].remove(usuario)
        self._separar(isbn)

    def emprestimos_de(self, usuario: str) -> list[str]:
        """ISBNs emprestados ao usuário, em ordem crescente."""
        return sorted(isbn for isbn, usuarios in self._emprestimos.items() if usuario in usuarios)

    def reservar(self, isbn: str, usuario: str) -> int:
        """Coloca o usuário no fim da fila e devolve a posição (1 = primeiro)."""
        self._checar(isbn)
        if self.disponiveis(isbn) > 0:
            raise ValueError("há exemplar disponível; empreste direto")
        if usuario in self._emprestimos[isbn]:
            raise ValueError(f"{usuario} já tem um exemplar de {isbn}")
        if usuario in self._filas[isbn]:
            raise ValueError(f"{usuario} já está na fila de {isbn}")
        self._filas[isbn].append(usuario)
        return len(self._filas[isbn])

    def cancelar_reserva(self, isbn: str, usuario: str) -> None:
        """Tira o usuário da fila; um exemplar separado para ele vai para o próximo."""
        self._checar(isbn)
        if usuario not in self._filas[isbn]:
            raise ValueError(f"{usuario} não está na fila de {isbn}")
        self._filas[isbn].remove(usuario)
        self._separados[isbn].discard(usuario)
        self._separar(isbn)

    def fila(self, isbn: str) -> list[str]:
        """Usuários na fila, do primeiro ao último (cópia)."""
        self._checar(isbn)
        return list(self._filas[isbn])
