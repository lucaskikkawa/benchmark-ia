"""Escolha e reserva de assentos numa fila ("." livre, "X" ocupado)."""


def _validar_fila(fila: str) -> None:
    if any(c not in ".X" for c in fila):
        raise ValueError("fila inválida")


def primeiro_bloco_livre(fila: str, n: int, preferencia: str = "esquerda") -> int:
    """Índice do primeiro assento de um bloco de `n` assentos livres consecutivos.

    Candidatos = todos os índices i em que fila[i:i+n] está todo livre (blocos podem se sobrepor).
    - preferencia "esquerda": o menor i.
    - preferencia "centro": o i cujo centro do bloco (i + (n - 1) / 2) fica mais perto do centro
      da fila ((len(fila) - 1) / 2); empate -> o menor i.
    Retorna -1 se não houver bloco (inclusive se n > len(fila)). ValueError se n <= 0, se `fila`
    tiver outro caractere ou se `preferencia` não for "esquerda" nem "centro".
    """
    if n <= 0:
        raise ValueError("n deve ser positivo")
    _validar_fila(fila)
    if preferencia not in ("esquerda", "centro"):
        raise ValueError(f"preferência inválida: {preferencia!r}")
    candidatos = []
    seguidos = 0
    for i, assento in enumerate(fila[:-1]):
        seguidos = seguidos + 1 if assento == "." else 0
        if seguidos >= n:
            candidatos.append(i - n + 1)
    if not candidatos:
        return -1
    if preferencia == "esquerda":
        return candidatos[0]
    # distâncias em dobro para ficar em inteiros: |2i + n - 1 - (len - 1)|
    return min(candidatos, key=lambda i: (abs(2 * i + n - len(fila)), i))


def ocupar(fila: str, inicio: int, n: int) -> str:
    """Nova fila com fila[inicio:inicio+n] marcados "X" (a original não muda, str é imutável).

    ValueError se o trecho sair da fila, se algum assento dele já estiver ocupado ou n <= 0.
    """
    _validar_fila(fila)
    if n <= 0 or inicio < 0 or inicio + n > len(fila):
        raise ValueError("trecho fora da fila")
    if "X" in fila[inicio:inicio + n]:
        raise ValueError("assento já ocupado")
    return fila[:inicio] + "X" * n + fila[inicio + n:]
