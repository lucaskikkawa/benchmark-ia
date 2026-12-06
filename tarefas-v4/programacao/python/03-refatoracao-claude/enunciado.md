# Tarefa: refatorar a agenda do centro cultural

O módulo `agenda.py` (no diretório de trabalho) tem a função `processar(comandos)`, que interpreta
comandos de texto para montar a agenda de salas de um centro cultural e devolve as linhas de
resposta. Funciona, mas é um bloco único com listas indexadas (`e[2]`, `e[5]`...).

**Refatore `agenda.py`** para um desenho orientado a objetos, mantendo `processar` com
**exatamente** o mesmo comportamento (mesma lista de strings para qualquer lista de comandos;
os testes comparam com a versão original em muitas entradas). Leia o código original para
entender os comandos (`ADD`, `DEL`, `LIST`), as mensagens e a ordem das validações.

## Estrutura exigida (em `agenda.py`)

```python
@dataclass(frozen=True)
class Evento:
    id: str
    titulo: str
    data: str      # texto, como veio no comando (ex.: "2026-05-10")
    inicio: int    # minutos desde 0h
    fim: int       # minutos desde 0h
    sala: str

class ErroAgenda(Exception): ...
class IdDuplicado(ErroAgenda): ...
class HorarioInvalido(ErroAgenda): ...
class Conflito(ErroAgenda): ...        # atributo .evento = o Evento já agendado que conflita
class EventoInexistente(ErroAgenda): ...

class Agenda:
    def adicionar(self, evento: Evento) -> None: ...
    def remover(self, id: str) -> None: ...
    def listar(self, data: str | None = None) -> list[Evento]: ...
```

Regras de `Agenda` (as mesmas do código original):

- `adicionar`, nesta ordem: `IdDuplicado` se já existe evento com o mesmo `id`;
  `HorarioInvalido` se `fim <= inicio`; `Conflito` se existe evento na mesma `data` e `sala`
  cujo intervalo se sobrepõe (`inicio < outro.fim and outro.inicio < fim`; encostar não é
  conflito) — `.evento` é o **primeiro** conflitante na ordem em que foram adicionados.
  Em erro, nada muda.
- `remover`: `EventoInexistente` se o id não existe.
- `listar`: eventos (todos, ou só da `data`), ordenados por data, início e id; lista nova a cada
  chamada.

`processar(comandos: list[str]) -> list[str]` deve continuar existindo e usar `Agenda`
(buscando a classe no escopo do módulo no momento da chamada), traduzindo exceções nas mensagens
originais. Use apenas a biblioteca padrão.
