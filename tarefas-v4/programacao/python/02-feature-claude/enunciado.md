# Tarefa: fila de reservas na biblioteca

O módulo `biblioteca.py` (no diretório de trabalho) controla exemplares e empréstimos com a classe
`Biblioteca`. Leia o código: o comportamento atual está nas docstrings e **deve continuar igual**
para quem não usa reservas.

**Adicione uma fila de reservas por ISBN**, editando `biblioteca.py` (sem mudar nomes nem
assinaturas existentes):

### Novos métodos

- `reservar(isbn: str, usuario: str) -> int` — coloca o usuário no fim da fila do ISBN e devolve
  a posição dele (1 = primeiro). Erros (nada muda): `LivroDesconhecido` se o ISBN não existe;
  `ValueError` se há exemplar disponível (`disponiveis(isbn) > 0` — nesse caso deve-se emprestar
  direto), se o usuário já tem um exemplar desse ISBN ou se já está na fila dele.
- `cancelar_reserva(isbn: str, usuario: str) -> None` — tira o usuário da fila.
  `LivroDesconhecido` se o ISBN não existe; `ValueError` se o usuário não está na fila.
- `fila(isbn: str) -> list[str]` — usuários na fila, do primeiro ao último (uma cópia: alterar a
  lista retornada não altera a fila). `LivroDesconhecido` se o ISBN não existe.

### Exemplares separados

- Quando um exemplar fica livre (devolução ou `adicionar_exemplares`) e a fila não está vazia,
  ele é **separado** para o primeiro da fila que ainda não tem exemplar separado (um exemplar
  por usuário, na ordem da fila).
- Exemplar separado **não** conta em `disponiveis` e só pode ser emprestado pelo usuário para
  quem foi separado. Quando esse usuário chama `emprestar`, ele recebe o exemplar separado e
  sai da fila. Um usuário da fila sem exemplar separado segue as regras normais de `emprestar`.
- Se um usuário com exemplar separado cancela a reserva, o exemplar é separado para o próximo
  da fila sem exemplar separado; se não houver, volta a ficar disponível.
- Qualquer outro usuário que tente emprestar quando todos os exemplares livres estão
  separados recebe `LivroIndisponivel`.

Exemplo:

```python
b = Biblioteca()
b.adicionar_exemplares("978-85", 1)
b.emprestar("978-85", "ana")
b.reservar("978-85", "bia")      # 1
b.reservar("978-85", "caio")     # 2
b.devolver("978-85", "ana")      # exemplar separado para bia
b.disponiveis("978-85")          # 0
b.emprestar("978-85", "caio")    # LivroIndisponivel
b.emprestar("978-85", "bia")     # ok; fila agora é ["caio"]
```

Use apenas a biblioteca padrão.
