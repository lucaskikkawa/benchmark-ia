"""Etapa 1: leitura do CSV de viagens do bilhete único."""

import csv

COLUNAS = ("cartao", "tipo", "modo", "horario")


def normalizar_cartao(cartao: str) -> str:
    """Sem espaços nas pontas e em maiúsculas (" a1" -> "A1")."""
    return cartao.strip().upper()


def horario_para_minuto(texto: str) -> int:
    """"HH:MM" (2 dígitos cada, 00:00 a 23:59, espaços nas pontas tolerados) -> minutos desde 0h.

    ValueError se fora do formato.
    """
    partes = texto.strip().split(":")
    if len(partes) != 2 or not all(len(p) == 2 and p.isascii() and p.isdigit() for p in partes):
        raise ValueError(f"horário inválido: {texto!r}")
    horas, minutos = int(partes[0]), int(partes[1])
    if horas > 23 or minutos > 59:
        raise ValueError(f"horário inválido: {texto!r}")
    return horas * 60 + minutos


def ler_bloqueados(linhas: list[str]) -> set[str]:
    """Um cartão por linha, normalizado; linhas vazias ignoradas."""
    return {normalizar_cartao(linha) for linha in linhas if linha.strip()}


def ler_acumulado(linhas: list[str]) -> dict[str, int]:
    """Arquivo "cartao;pago": 1ª linha (cabeçalho) ignorada, linhas em branco puladas; cartão
    normalizado, pago inteiro >= 0 em dígitos ASCII; cartão repetido soma. ValueError se inválido."""
    acumulado: dict[str, int] = {}
    for linha in linhas[1:]:
        if not linha.strip():
            continue
        campos = linha.split(";")
        if len(campos) != 2:
            raise ValueError(f"linha inválida no acumulado: {linha!r}")
        cartao, pago = normalizar_cartao(campos[0]), campos[1].strip()
        if not cartao or not (pago.isascii() and pago.isdigit()):
            raise ValueError(f"linha inválida no acumulado: {linha!r}")
        acumulado[cartao] = acumulado.get(cartao, 0) + int(pago)
    return acumulado


def ler_viagens(linhas: list[str], modos_validos, tipos_validos,
                bloqueados: set[str] = frozenset()) -> tuple[list[dict], list[int]]:
    """Converte as linhas do CSV (';', cabeçalho com COLUNAS em qualquer ordem) em viagens.

    Retorna (viagens, rejeitadas): viagens na ordem do arquivo, cada uma
    {"cartao": normalizado, "tipo": minúsculo, "modo": minúsculo, "minuto": int}; rejeitadas é a
    lista dos números de linha (1-based, cabeçalho = 1) com campo faltando, cartão vazio, horário
    inválido, modo/tipo fora dos válidos, cartão em `bloqueados` (já normalizados) ou duplicata (mesmos cartão, modo e minuto de uma viagem
    já aceita, comparados depois de normalizar). Linhas em branco são ignoradas. Cabeçalho sem
    alguma coluna -> ValueError.
    """
    leitor = csv.reader(linhas, delimiter=";")
    cabecalho = [c.strip().lower() for c in next(leitor, [])]
    if any(c not in cabecalho for c in COLUNAS):
        raise ValueError("cabeçalho sem colunas obrigatórias")
    pos = {c: cabecalho.index(c) for c in COLUNAS}
    viagens, rejeitadas = [], []
    vistas: set[tuple[str, str, int]] = set()
    for numero, campos in enumerate(leitor, start=2):
        if not any(c.strip() for c in campos):
            continue
        try:
            if len(campos) < len(cabecalho):
                raise ValueError("campos faltando")
            viagem = {
                "cartao": normalizar_cartao(campos[pos["cartao"]]),
                "tipo": campos[pos["tipo"]].strip().lower(),
                "modo": campos[pos["modo"]].strip().lower(),
                "minuto": horario_para_minuto(campos[pos["horario"]]),
            }
            if not viagem["cartao"] or viagem["modo"] not in modos_validos or viagem["tipo"] not in tipos_validos:
                raise ValueError("campo inválido")
            if viagem["cartao"] in bloqueados:
                raise ValueError("cartão bloqueado")
            chave = (viagem["cartao"], viagem["modo"], viagem["minuto"])
            if chave in vistas:
                raise ValueError("viagem duplicada")
        except ValueError:
            rejeitadas.append(numero)
            continue
        vistas.add(chave)
        viagens.append(viagem)
    return viagens, rejeitadas
