# 02 - Nova Funcionalidade: Fila de Espera com Prioridade e Mesas Combináveis

O arquivo `salao.py` já contém uma implementação funcional de `GerenciadorSalao` para cadastro de mesas e alocação individual (`adicionar_mesa`, `alocar_grupo`, `liberar_mesa`, `status_mesas`).

Sua tarefa é **estender `salao.py`** preservando toda a funcionalidade existente e adicionando suporte a **mesas adjacentes combináveis** e **fila de espera com prioridade e proteção contra inanição (anti-starvation)**.

## Interface Pública Esperada

```python
class GerenciadorSalao:
    def __init__(self, max_preferenciais_consecutivos: int = 2) -> None: ...
    def adicionar_mesa(self, mesa_id: str, capacidade: int, combinavel: bool = False) -> None: ...
    def conectar_mesas(self, mesa_a: str, mesa_b: str) -> None: ...
    def alocar_grupo(self, cliente: str, pessoas: int) -> list[str] | None: ...
    def liberar_mesa(self, mesa_id: str) -> list[str]: ...
    def status_mesas(self) -> dict[str, dict]: ...
    def entrar_fila(self, cliente: str, pessoas: int, preferencial: bool = False) -> str: ...
    def desistir_fila(self, ticket_id: str) -> None: ...
    def listar_fila(self) -> list[dict]: ...
    def chamar_proximo(self) -> dict | None: ...
```

## Especificação Detalhada

### 1. Construtor e validações
- `max_preferenciais_consecutivos`: inteiro (`int`, não `bool`) `>= 1` (padrão `2`), senão `ValueError`.
- `adicionar_mesa(mesa_id, capacidade, combinavel=False)`: `mesa_id` string não vazia e única (`ValueError` se duplicada/vazia), `capacidade` inteiro `>= 1` (não `bool`), `combinavel` `bool`.
- `conectar_mesas(mesa_a, mesa_b)`: registra adjacência bidirecional entre duas mesas já cadastradas. Levanta `KeyError` se alguma mesa não existir e `ValueError` se `mesa_a == mesa_b`. Chamar novamente para o mesmo par é idempotente.

### 2. Alocação e liberação com mesas combináveis
- `alocar_grupo(cliente, pessoas)`: valida `cliente` (`str` não vazia) e `pessoas` (`int` não `bool`, `>= 1`), senão `ValueError`.
  1. Primeiro tenta encontrar uma **única mesa livre** com `capacidade >= pessoas`. Escolhe a de **menor `capacidade`**; em caso de empate, desempata pelo menor `mesa_id` em ordem lexicográfica.
  2. Se nenhuma mesa única couber, busca todos os **pares de mesas adjacentes livres** `(m1, m2)` (com `m1 < m2`) em que **ambas** possuam `combinavel=True` e `cap(m1) + cap(m2) >= pessoas`. Escolhe o par de **menor capacidade somada**; em caso de empate, desempata lexicograficamente por `(m1, m2)`.
  3. Marca a(s) mesa(s) escolhida(s) como ocupadas pelo `cliente` e retorna a lista ordenada de IDs alocados (1 ou 2 IDs). Se não houver opção, retorna `None`.
- `liberar_mesa(mesa_id)`:
  - Levanta `KeyError` se `mesa_id` não existir e `ValueError` se a mesa já estiver livre.
  - Se `mesa_id` fizer parte de uma alocação combinada (par de mesas do mesmo grupo), libera **todas** as mesas daquela alocação de uma só vez e retorna a lista ordenada de IDs liberados.
- `status_mesas()`: retorna `{mesa_id: {"capacidade": int, "combinavel": bool, "ocupada": bool, "cliente": str | None}}` (cópias independentes).

### 3. Fila de espera com prioridade e anti-starvation
- `entrar_fila(cliente, pessoas, preferencial=False) -> str`:
  - Valida `cliente` (`str` não vazia), `pessoas` (`int` não `bool`, `>= 1`) e `preferencial` (`bool`), senão `ValueError`.
  - Insere o grupo no final da fila e retorna um `ticket_id` único (`str`).
- `desistir_fila(ticket_id) -> None`:
  - Remove o ticket da fila. Levanta `KeyError` se não existir na fila.
- `listar_fila() -> list[dict]`:
  - Retorna cópias `{"ticket_id": str, "cliente": str, "pessoas": int, "preferencial": bool}` na ordem de chegada.
- `chamar_proximo() -> dict | None`:
  - Tenta alocar **um** grupo atualmente na fila que caiba nas mesas livres (usando a mesma lógica de `alocar_grupo`: mesa única preferencialmente, ou par adjacente combinável). Grupos que não cabem no momento são pulados e permanecem na fila em suas posições.
  - **Ordem de prioridade com anti-starvation**:
    - Mantém um contador interno `preferenciais_consecutivos` (inicializado em `0`).
    - Se `preferenciais_consecutivos < max_preferenciais_consecutivos`:
      - Procura primeiro o grupo **preferencial** mais antigo que caiba. Se encontrado, aloca-o e incrementa `preferenciais_consecutivos += 1`.
      - Senão, procura o grupo **normal** mais antigo que caiba. Se encontrado, aloca-o e zera `preferenciais_consecutivos = 0`.
    - Se `preferenciais_consecutivos >= max_preferenciais_consecutivos`:
      - Procura primeiro o grupo **normal** mais antigo que caiba. Se encontrado, aloca-o e zera `preferenciais_consecutivos = 0`.
      - Senão, como fallback, procura o grupo **preferencial** mais antigo que caiba; se encontrado, aloca-o e incrementa `preferenciais_consecutivos += 1`.
  - Se nenhum grupo da fila couber no momento, retorna `None` sem alterar a fila nem o contador.
  - Se um grupo for chamado, remove-o da fila e retorna:
    `{"ticket_id": str, "cliente": str, "pessoas": int, "preferencial": bool, "mesas": list[str]}`.

## Arquivo a entregar
- `salao.py` atualizado na raiz do diretório de trabalho.
