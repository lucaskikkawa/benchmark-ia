"""Etapa 1: leitura e normalização dos placares e das punições."""


class ErroEntrada(ValueError):
    """Erro de entrada; `linha` é o número (1-based) da linha do arquivo de partidas, ou None."""

    def __init__(self, mensagem: str, linha: int | None = None):
        super().__init__(mensagem)
        self.linha = linha


def normalizar_nome(nome: str) -> str:
    raise NotImplementedError


def ler_placares(linhas: list[str]) -> list[tuple[str, int, int, str]]:
    raise NotImplementedError


def ler_punicoes(dados: object) -> dict[str, int]:
    raise NotImplementedError
