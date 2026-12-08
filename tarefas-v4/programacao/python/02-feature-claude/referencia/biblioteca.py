"""Controle de exemplares, empréstimos e fila de reservas de uma biblioteca."""

import unicodedata


class LivroDesconhecido(KeyError):
    """ISBN não cadastrado."""


class LivroIndisponivel(Exception):
    """Não há exemplar livre para emprestar."""


class LimiteReservas(ValueError):
    """O usuário já está em MAX_RESERVAS_POR_USUARIO filas."""


def normalizar_usuario(usuario: str) -> str:
    """NFC + strip + casefold: " Ana", "ANA" e "ana" são o mesmo usuário. Vazio -> ValueError."""
    nome = unicodedata.normalize("NFC", usuario).strip().casefold()
    if not nome:
        raise ValueError("usuário vazio")
    return nome


PRAZO_RETIRADA = 2       # dias (chamadas de passar_dia) para retirar um exemplar separado
MAX_RESERVAS_POR_USUARIO = 3


class Biblioteca:
    def __init__(self) -> None:
        self._exemplares: dict[str, int] = {}          # isbn -> total de exemplares
        self._emprestimos: dict[str, list[str]] = {}   # isbn -> usuários com exemplar
        self._filas: dict[str, list[str]] = {}         # isbn -> usuários na fila, em ordem
        self._prioritarios: dict[str, set[str]] = {}   # isbn -> usuários prioritários na fila
        self._separados: dict[str, dict[str, int]] = {}  # isbn -> {usuário: dia em que foi separado}
        self._dia = 0

    def _checar(self, isbn: str) -> None:
        if isbn not in self._exemplares:
            raise LivroDesconhecido(isbn)

    def _livres(self, isbn: str) -> int:
        """Exemplares fora de empréstimo (inclui os separados)."""
        return self._exemplares[isbn] - len(self._emprestimos[isbn])

    def _separar(self, isbn: str) -> None:
        """Separa exemplares livres para os primeiros da fila que ainda não têm um (prazo
        contado a partir de hoje)."""
        separados = self._separados[isbn]
        for usuario in self._filas[isbn]:
            if self._livres(isbn) - len(separados) == 0:
                break
            separados.setdefault(usuario, self._dia)

    def _sair_da_fila(self, isbn: str, usuario: str) -> None:
        self._filas[isbn].remove(usuario)
        self._prioritarios[isbn].discard(usuario)
        self._separados[isbn].pop(usuario, None)

    def adicionar_exemplares(self, isbn: str, quantidade: int = 1) -> None:
        """Cadastra o ISBN (se novo) e soma `quantidade` exemplares. ValueError se quantidade < 1."""
        if quantidade < 1:
            raise ValueError("quantidade deve ser >= 1")
        self._exemplares[isbn] = self._exemplares.get(isbn, 0) + quantidade
        self._emprestimos.setdefault(isbn, [])
        self._filas.setdefault(isbn, [])
        self._prioritarios.setdefault(isbn, set())
        self._separados.setdefault(isbn, {})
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
        usuario = normalizar_usuario(usuario)
        self._checar(isbn)
        if usuario in self._emprestimos[isbn]:
            raise ValueError(f"{usuario} já tem um exemplar de {isbn}")
        if usuario in self._separados[isbn]:
            self._sair_da_fila(isbn, usuario)
        elif self.disponiveis(isbn) == 0:
            raise LivroIndisponivel(isbn)
        self._emprestimos[isbn].append(usuario)

    def devolver(self, isbn: str, usuario: str) -> None:
        """Devolve o exemplar (que é separado para a fila, se houver). LivroDesconhecido se o
        ISBN não existe; ValueError se o usuário não tem exemplar desse ISBN."""
        usuario = normalizar_usuario(usuario)
        self._checar(isbn)
        if usuario not in self._emprestimos[isbn]:
            raise ValueError(f"{usuario} não tem exemplar de {isbn}")
        self._emprestimos[isbn].remove(usuario)
        self._separar(isbn)

    def emprestimos_de(self, usuario: str) -> list[str]:
        """ISBNs emprestados ao usuário, em ordem crescente."""
        usuario = normalizar_usuario(usuario)
        return sorted(isbn for isbn, usuarios in self._emprestimos.items() if usuario in usuarios)

    def reservar(self, isbn: str, usuario: str, prioritario: bool = False) -> int:
        """Coloca o usuário na fila e devolve a posição (1 = primeiro). Comum vai para o fim;
        prioritário entra logo depois do último prioritário (antes de todos os comuns).
        Separações já feitas não mudam. Erros na ordem: LivroDesconhecido, disponível, já tem
        exemplar, já está na fila, LimiteReservas."""
        usuario = normalizar_usuario(usuario)
        self._checar(isbn)
        if self.disponiveis(isbn) > 0:
            raise ValueError("há exemplar disponível; empreste direto")
        if usuario in self._emprestimos[isbn]:
            raise ValueError(f"{usuario} já tem um exemplar de {isbn}")
        if usuario in self._filas[isbn]:
            raise ValueError(f"{usuario} já está na fila de {isbn}")
        if sum(usuario in fila for fila in self._filas.values()) >= MAX_RESERVAS_POR_USUARIO:
            raise LimiteReservas(f"{usuario} já tem {MAX_RESERVAS_POR_USUARIO} reservas")
        fila = self._filas[isbn]
        if prioritario:
            # prioritários ficam sempre juntos no começo da fila
            posicao = len(self._prioritarios[isbn])
            self._prioritarios[isbn].add(usuario)
            fila.insert(posicao, usuario)
            return posicao + 1
        fila.append(usuario)
        return len(fila)

    def cancelar_reserva(self, isbn: str, usuario: str) -> None:
        """Tira o usuário da fila; um exemplar separado para ele vai para o próximo."""
        usuario = normalizar_usuario(usuario)
        self._checar(isbn)
        if usuario not in self._filas[isbn]:
            raise ValueError(f"{usuario} não está na fila de {isbn}")
        self._sair_da_fila(isbn, usuario)
        self._separar(isbn)

    def posicao(self, isbn: str, usuario: str) -> int | None:
        """Posição atual do usuário na fila (1 = primeiro) ou None se não está nela."""
        usuario = normalizar_usuario(usuario)
        self._checar(isbn)
        fila = self._filas[isbn]
        return fila.index(usuario) + 1 if usuario in fila else None

    def passar_dia(self, dias: int = 1) -> None:
        """Avança `dias` dias, um de cada vez (igual a chamar passar_dia() `dias` vezes).
        Exemplar separado há PRAZO_RETIRADA dias sem retirada: a reserva do usuário é cancelada
        e o exemplar vai para o próximo da fila (com prazo novo). TypeError se `dias` não é int
        (bool também não); ValueError se dias < 1."""
        if not isinstance(dias, int) or isinstance(dias, bool):
            raise TypeError("dias deve ser int")
        if dias < 1:
            raise ValueError("dias deve ser >= 1")
        for _ in range(dias):
            self._dia += 1
            for isbn, separados in self._separados.items():
                vencidos = [u for u, dia in separados.items() if self._dia - dia >= PRAZO_RETIRADA]
                for usuario in vencidos:
                    self._sair_da_fila(isbn, usuario)
                if vencidos:
                    self._separar(isbn)

    def fila(self, isbn: str) -> list[str]:
        """Usuários na fila, do primeiro ao último (cópia)."""
        self._checar(isbn)
        return list(self._filas[isbn])

    def exportar(self) -> dict:
        """Estado completo: {"dia", "livros": {isbn: {"exemplares", "emprestimos", "fila",
        "prioritarios", "separados"}}}; listas na ordem interna (prioritários na ordem da fila)."""
        livros = {}
        for isbn in sorted(self._exemplares):
            livros[isbn] = {
                "exemplares": self._exemplares[isbn],
                "emprestimos": list(self._emprestimos[isbn]),
                "fila": list(self._filas[isbn]),
                "prioritarios": [u for u in self._filas[isbn] if u in self._prioritarios[isbn]],
                "separados": dict(self._separados[isbn]),
            }
        return {"dia": self._dia, "livros": livros}

    @classmethod
    def importar(cls, dados: dict) -> "Biblioteca":
        """Inverso de exportar(); chaves de reservas ausentes (formato antigo) = vazias."""
        b = cls()
        b._dia = dados.get("dia", 0)
        for isbn, livro in dados["livros"].items():
            b._exemplares[isbn] = livro["exemplares"]
            b._emprestimos[isbn] = list(livro["emprestimos"])
            b._filas[isbn] = list(livro.get("fila", []))
            b._prioritarios[isbn] = set(livro.get("prioritarios", []))
            b._separados[isbn] = dict(livro.get("separados", {}))
        return b
