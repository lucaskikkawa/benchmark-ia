# Tarefa: refatorar a agenda do centro cultural em módulos

O script `agenda.py` (no diretório de trabalho) tem a função `processar(comandos)`, que interpreta
comandos de texto para montar a agenda de salas de um centro cultural, e uma linha de comando
(`python agenda.py COMANDOS.txt`). Funciona, mas é um bloco único com listas indexadas (`e[2]`, `e[5]`...).

**Refatore em 4 módulos** com o mesmo comportamento observável — mesma lista de respostas de
`processar` e mesma saída/código de saída da CLI para qualquer entrada (os testes comparam com a
versão original em muitas entradas):
`modelo.py` (dados e erros) → `agenda.py` (regras, classe `Agenda`, sem parsing de texto) →
`comandos.py` (`processar`, traduz comandos em chamadas à `Agenda` e exceções em mensagens) →
`cli.py` (`main(argv) -> int`, `python cli.py COMANDOS.txt`, no lugar do bloco `__main__` antigo).
Leia o código original para entender os comandos (`ADD`, `DEL`, `LIST`, `MOVE`, `LIVRE`, `OCUP`), as
mensagens e a ordem das validações (em `MOVE` a existência do id é checada **antes** dos horários;
em `ADD` o id duplicado também vem antes dos horários; o título tem os espaços internos colapsados;
ids e salas são comparados sem diferenciar maiúsculas; `OCUP` arredonda décimos de hora
meio-para-cima, p.ex. 135 min → `2.3h`). CLI: lê o arquivo (UTF-8, BOM opcional), imprime uma
resposta por linha; código 0, ou 1 se alguma resposta começa com `ERRO`; arquivo ilegível → stderr e 2.

## Estrutura exigida

`modelo.py`:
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
class ErroFormato(ErroAgenda): ...     # comando com campos faltando/sobrando/vazios

ABERTURA = 480       # 08:00
FECHAMENTO = 1320    # 22:00

def ler_horario(texto: str) -> int: ...   # "HH:MM" (2 dígitos cada, 00-23/00-59) -> minutos; senão HorarioInvalido
def formatar(minutos: int) -> str: ...    # 545 -> "09:05"
```

`agenda.py`:
```python
class Agenda:
    def existe(self, id: str) -> bool: ...
    def adicionar(self, evento: Evento) -> None: ...
    def mover(self, id: str, data: str, inicio: int, fim: int, sala: str) -> None: ...
    def livres(self, data: str, sala: str) -> list[tuple[int, int]]: ...
    def ocupacao(self, data: str, sala: str) -> int: ...
    def remover(self, id: str) -> None: ...
    def listar(self, data: str | None = None) -> list[Evento]: ...
```

Regras de `Agenda` (as mesmas do código original):

- **ids** são comparados com `casefold()` (`"E1"` e `"e1"` são o mesmo evento) em `adicionar`,
  `mover` e `remover`; o `Evento` guarda o id como foi adicionado (`mover("E1", ...)` mantém
  `id == "e1"`). **Salas** também são comparadas com `casefold()` (conflito, `livres`,
  `ocupacao`), mas cada evento guarda a sala como veio.

- `adicionar`, nesta ordem: `IdDuplicado` se já existe evento com o mesmo `id`;
  `HorarioInvalido` se `fim <= inicio`; `Conflito` se existe evento na mesma `data` e `sala`
  cujo intervalo se sobrepõe (`inicio < outro.fim and outro.inicio < fim`; encostar não é
  conflito) — `.evento` é o **primeiro** conflitante na ordem em que foram adicionados.
  Em erro, nada muda.
- `mover`, nesta ordem: `EventoInexistente`; `HorarioInvalido` se `fim <= inicio`; `Conflito`
  com outro evento (o próprio evento é ignorado). Mantém o título e a **posição do evento na
  ordem de inserção** (que define o "primeiro conflitante" em operações futuras). Em erro, nada
  muda.
- `livres`: janelas `(inicio, fim)` em minutos sem nenhum evento daquela data e sala dentro de
  `[ABERTURA, FECHAMENTO)` (eventos que passam da janela são cortados), em ordem crescente;
  sala lotada → `[]`.
- `ocupacao`: total de minutos ocupados por eventos daquela data e sala dentro de
  `[ABERTURA, FECHAMENTO)` (cortados como em `livres`).
- `remover`: `EventoInexistente` se o id não existe.
- `listar`: eventos (todos, ou só da `data`), ordenados por data, início e id (o texto guardado,
  sem casefold); lista nova a cada chamada.

`comandos.processar(comandos: list[str]) -> list[str]` usa `agenda.Agenda` **buscada no módulo
`agenda` no momento da chamada** (`import agenda` e `agenda.Agenda()`; `ADD` chama `adicionar`,
`MOVE` chama `mover`, `LIVRE` usa `livres` e `OCUP` usa `ocupacao`), traduzindo exceções nas
mensagens originais. `cli.main` chama `comandos.processar` (pelo módulo: `import comandos`).
Use apenas a biblioteca padrão.
