# Tarefa: fila de reservas na biblioteca (feature que atravessa 3 camadas)

O projeto no diretório de trabalho controla exemplares e empréstimos em 3 camadas:
`biblioteca.py` (regras, classe `Biblioteca`) → `armazenamento.py` (JSON) → `cli.py` (linha de comando).
**Adicione uma fila de reservas por ISBN, nas três camadas**, sem mudar nomes/assinaturas existentes;
o comportamento atual deve continuar igual para quem não usa reservas. Só biblioteca padrão.
Usuários são sempre normalizados por `normalizar_usuario` (já existe).

## 1. `biblioteca.py`
Constantes `MAX_RESERVAS_POR_USUARIO = 3`, `PRAZO_RETIRADA = 2`; nova exceção `LimiteReservas(ValueError)`.
- `reservar(isbn, usuario, prioritario=False) -> int`: entra na fila e devolve a posição (1 = primeiro). Comum vai para o fim; prioritário entra logo depois do último prioritário já na fila. Erros (nada muda), nesta ordem: `LivroDesconhecido`; `ValueError` se há exemplar disponível (`disponiveis > 0`); `ValueError` se o usuário já tem exemplar desse ISBN; `ValueError` se já está na fila; `LimiteReservas` se já está em 3 filas.
- `posicao(isbn, usuario) -> int | None`, `fila(isbn) -> list[str]` (cópia, nomes normalizados), `cancelar_reserva(isbn, usuario)` (`ValueError` se não está na fila); todos com `LivroDesconhecido` para ISBN inexistente.
- **Exemplar separado**: quando um exemplar fica livre (devolução ou `adicionar_exemplares`) e há fila, ele é separado para o primeiro da fila que ainda não tem exemplar separado (um por usuário, na ordem da fila). Separado **não** conta em `disponiveis`; só o dono pode emprestá-lo (ao emprestar, recebe-o e sai da fila); outros recebem `LivroIndisponivel` se só restam separados. Cancelar a reserva de quem tem separado repassa o exemplar ao próximo sem separado (ou ele volta a ficar disponível). Um prioritário que entra não desfaz separações.
- `passar_dia(dias=1)`: avança um dia de cada vez. Exemplar separado no dia `d` e não retirado até o dia `d + PRAZO_RETIRADA` é perdido: nesse dia a reserva do usuário é cancelada e o exemplar vai para o próximo (prazo contado do dia do repasse). `dias` não `int` (ou `bool`) → `TypeError`; `dias < 1` → `ValueError`.
- `exportar()` passa a incluir `"dia"` (contador de dias, começa em 0) e, em cada livro, `"fila"` (ordem da fila), `"prioritarios"` (os prioritários, na ordem da fila) e `"separados"` (`{usuario: dia em que foi separado}`); `importar(dados)` faz o inverso e aceita dados **sem** essas chaves (formato antigo: tudo vazio, dia 0).

## 2. `armazenamento.py`
`VERSAO = 2`. `salvar` grava sempre `{"versao": 2, "dia": ..., "livros": {...}}` (o que `exportar` devolve; `sort_keys`, `indent=2`). `carregar` aceita a versão 1 atual (sem reservas) **e** a 2. Na versão 2, `dia` deve ser `int >= 0` (`bool` não vale) e cada livro ter `fila` e `prioritarios` (listas de strings não vazias, podendo estar vazias, como `emprestimos`) e `separados` (dict com valores `int`, `bool` não vale); senão `ArquivoInvalido`. Salvar, carregar e exportar devolve exatamente o mesmo estado (inclusive prioridades e dias de separação).

## 3. `cli.py` — `python cli.py [--arquivo ARQ] <comando>`
Novos comandos (os que alteram salvam o arquivo só em caso de sucesso):
- `reservar --isbn I --usuario U [--prioritario]` → imprime a posição;
- `cancelar --isbn I --usuario U`;
- `fila --isbn I` → um usuário por linha, na ordem, com o sufixo ` (separado)` para quem tem exemplar separado;
- `passar-dia [--dias N]`.
`situacao [--isbn I]` passa a imprimir, para cada ISBN, `{"disponiveis", "emprestados", "fila", "separados"}` (`separados` = nomes em ordem crescente), em JSON com `sort_keys`. Códigos: `0` sucesso; `1` erro de regra (`ValueError` — inclui `LimiteReservas` e `ArquivoInvalido` —, `TypeError`, `LivroDesconhecido`, `LivroIndisponivel`), com mensagem no stderr e arquivo intacto; `2` erro de uso (`argparse`).

Exemplo: 1 exemplar emprestado a `ana`; `bia` e `caio` reservam (posições 1 e 2); `ana` devolve → separado para `bia`; `caio` tenta emprestar → `LivroIndisponivel`; `bia` empresta → fila `["caio"]`.
