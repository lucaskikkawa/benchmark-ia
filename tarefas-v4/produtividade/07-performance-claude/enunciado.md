# Tarefa: acelerar o painel de empréstimos da biblioteca

O arquivo `disponibilidade.py` (no diretório de trabalho) tem duas funções que estão **corretas**
mas lentas demais para a rede de bibliotecas da cidade (centenas de milhares de empréstimos).
**Reescreva-as para ficarem rápidas**, mantendo nomes, assinaturas e resultados.

Um empréstimo é uma tupla `(inicio, fim)` de inteiros (dias numerados; podem ser negativos) ou
`(inicio, None)` para livro ainda não devolvido. Ele está **ativo** no dia `d` se
`inicio <= d < fim` (no dia da devolução já não conta); com `fim=None`, está ativo para todo
`d >= inicio`. `fim == inicio` é permitido (nunca fica ativo); `fim < inicio` → `ValueError`.

```python
def ativos_por_dia(emprestimos: list[tuple[int, int | None]], consultas: list[int]) -> list[int]:
    """Para cada dia em `consultas` (qualquer ordem, com repetições), quantos empréstimos estão
    ativos nele. O resultado segue a ordem de `consultas`."""

def pico(emprestimos: list[tuple[int, int | None]]) -> tuple[int, int | None]:
    """(máximo de empréstimos ativos ao mesmo tempo, PRIMEIRO dia em que esse máximo ocorre).
    Sem nenhum dia com empréstimo ativo (lista vazia ou só fim == inicio) -> (0, None)."""
```

As funções não devem modificar as listas recebidas e devem validar todos os empréstimos
(`ValueError` com `fim < inicio`, mesmo que `consultas` seja vazia).

**Desempenho:** serão testadas com até `200_000` empréstimos (dias entre −10⁹ e 10⁹, empréstimos
longos) e `200_000` consultas; cada chamada precisa terminar em **menos de 2 segundos**. A
implementação atual é O(n·q) e não passa. Use apenas a biblioteca padrão.
