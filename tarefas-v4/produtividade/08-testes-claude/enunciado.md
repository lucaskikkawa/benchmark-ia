# Tarefa: escrever testes para `ingressos.py`

O diretório de trabalho contém `ingressos.py`, o módulo de venda de ingressos de um centro
cultural. Ele está **correto** e o comportamento de cada função está especificado nas docstrings:

```python
TIPOS = ("inteira", "meia", "cortesia")
MAX_INGRESSOS_POR_PEDIDO = 6
MINIMO_AMIGO10 = 5000

def preco_ingresso(preco_base: int, tipo: str) -> int: ...
def total_pedido(itens: list[tuple[str, int]], preco_base: int, cupom: str | None = None) -> int: ...
def primeiro_bloco_livre(fila: str, n: int) -> int: ...
```

**Não altere `ingressos.py`.** Escreva uma suíte pytest em `tests/test_ingressos.py` (pode criar
outros `tests/test_*.py` e um `tests/conftest.py`) que verifique a especificação das docstrings
da forma mais completa possível, incluindo casos de borda e as exceções documentadas.

Como será avaliado:

- A suíte será executada com `python -m pytest -q tests` a partir do diretório de trabalho
  (com o diretório de trabalho no `sys.path`); importe com `from ingressos import ...`.
  Use só pytest e a biblioteca padrão; sem rede nem arquivos externos.
- Ela **precisa passar** contra o `ingressos.py` fornecido.
- Depois, será executada contra várias versões de `ingressos.py` com um pequeno bug plantado
  cada; quanto mais versões com bug a sua suíte detectar (algum teste falhando), maior a nota.
- Os testes devem ser determinísticos e rápidos (a suíte inteira em poucos segundos).
