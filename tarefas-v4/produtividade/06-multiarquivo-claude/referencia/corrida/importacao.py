"""Importação de arquivos: inscrições (CSV) e eventos da prova (texto)."""

import csv

from .modelo import Atleta
from .prova import Prova

COLUNAS = ("numero", "nome", "nascimento", "sexo")


class ErroImportacao(ValueError):
    """Erro no arquivo de inscrições; `linha` é 1-based (cabeçalho = 1)."""

    def __init__(self, mensagem: str, linha: int):
        super().__init__(f"linha {linha}: {mensagem}")
        self.linha = linha


def _inteiro(texto: str) -> int:
    texto = texto.strip()
    if not (texto.isascii() and texto.isdigit()):
        raise ValueError(f"não é inteiro: {texto!r}")
    return int(texto)


def ler_inscricoes(linhas: list[str]) -> list[Atleta]:
    """CSV ';' com COLUNAS em qualquer ordem; sexo sem diferenciar maiúsculas.

    Qualquer linha inválida (campo faltando, inteiro inválido, Atleta inválido, número repetido)
    -> ErroImportacao com o número da linha. Linhas em branco são ignoradas.
    """
    leitor = csv.reader(linhas, delimiter=";")
    cabecalho = [c.strip().lower() for c in next(leitor, [])]
    if any(c not in cabecalho for c in COLUNAS):
        raise ErroImportacao("cabeçalho sem colunas obrigatórias", 1)
    pos = {c: cabecalho.index(c) for c in COLUNAS}
    atletas, vistos = [], set()
    for numero_linha, campos in enumerate(leitor, start=2):
        if not any(c.strip() for c in campos):
            continue
        try:
            if len(campos) < len(cabecalho):
                raise ValueError("campos faltando")
            atleta = Atleta(_inteiro(campos[pos["numero"]]), campos[pos["nome"]],
                            _inteiro(campos[pos["nascimento"]]), campos[pos["sexo"]].strip().upper())
            if atleta.numero in vistos:
                raise ValueError(f"número {atleta.numero} repetido")
        except ValueError as e:
            raise ErroImportacao(str(e), numero_linha) from None
        vistos.add(atleta.numero)
        atletas.append(atleta)
    return atletas


def aplicar_eventos(prova: Prova, linhas: list[str]) -> list[int]:
    """Aplica 'CHEGADA <n> <tempo>', 'PENALIDADE <n> <segundos>' e 'DQ <n>' (comando sem
    diferenciar maiúsculas; '#' inicia comentário) na ordem. Linha inválida ou recusada pela
    Prova é pulada (a prova fica como estava) e seu número (1-based) vai para o retorno."""
    rejeitadas = []
    for numero_linha, linha in enumerate(linhas, start=1):
        partes = linha.split("#", 1)[0].split()
        if not partes:
            continue
        comando, args = partes[0].upper(), partes[1:]
        try:
            if comando == "CHEGADA" and len(args) == 2:
                prova.registrar_chegada(_inteiro(args[0]), args[1])
            elif comando == "PENALIDADE" and len(args) == 2:
                prova.penalizar(_inteiro(args[0]), _inteiro(args[1]))
            elif comando == "DQ" and len(args) == 1:
                prova.desclassificar(_inteiro(args[0]))
            else:
                raise ValueError(f"evento inválido: {linha.strip()!r}")
        except ValueError:
            rejeitadas.append(numero_linha)
    return rejeitadas
