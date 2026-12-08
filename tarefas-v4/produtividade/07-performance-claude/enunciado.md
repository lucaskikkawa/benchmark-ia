# Tarefa: acelerar o painel de empréstimos da rede de bibliotecas (mini-projeto Python)

O painel (em `inicial/`) é um pipeline de 4 módulos que estão **corretos, mas lentos demais** para a
rede da cidade (centenas de milhares de registros):
`registros.py` (log → empréstimos) → `disponibilidade.py` (contagens por dia) → `ranking.py`
(rankings) → `painel.py` (orquestra e CLI). **Reescreva o que for preciso para ficar rápido**,
mantendo nomes, assinaturas, formatos e resultados (inclusive erros). Só biblioteca padrão.

## `registros.ler_log(linhas) -> (emprestimos, rejeitadas)`
Linhas `dia;biblioteca;livro;evento`, processadas na ordem (`linhas` pode ser qualquer iterável).
`dia` inteiro (sinal `-` opcional, dígitos ASCII); biblioteca e livro sem espaços nas pontas e em
maiúsculas (não vazios); evento `S` (saída) ou `D` (devolução), sem diferenciar maiúsculas.
Cada `S` abre um empréstimo `(biblioteca, livro, inicio, None)`. Cada `D` fecha o empréstimo **aberto
mais antigo** do mesmo par (biblioteca, livro), com `fim = dia`; se não houver aberto, ou se esse
mais antigo tiver `inicio > dia`, a linha é rejeitada e nada muda. Linhas em branco são ignoradas;
malformadas (≠ 4 campos, campo inválido) são rejeitadas. Retorna a lista de tuplas na ordem das
saídas e os números (1-based) das linhas rejeitadas.

## `disponibilidade.py`
Empréstimo = `(inicio, fim)` ou `(inicio, fim, copias)`; ativo no dia `d` se `inicio <= d < fim`
(`fim=None`: para todo `d >= inicio`), contando `copias` (padrão 1). `fim < inicio`, ou `copias` que
não é `int` (`bool` não vale) ou `< 1` → `ValueError` (sempre, validando tudo). Aceitam qualquer
iterável (gerador lido uma vez) e não modificam as entradas.
- `ativos_por_dia(emprestimos, consultas) -> list[int]`: cópias ativas em cada dia consultado (ordem de `consultas`).
- `pico(emprestimos) -> (maximo, primeiro_dia)`; nenhum ativo → `(0, None)`.
- `dias_acima(emprestimos, limite) -> int | None`: quantos dias têm **mais** de `limite` cópias; `None` se infinitos; `limite < 0` → `ValueError`.

## `ranking.py` (recebe as tuplas de `ler_log`)
- `mais_emprestados(emprestimos, k)`: `[(livro, saídas)]`, decrescente e depois livro crescente, no máximo `k`.
- `mais_tempo_emprestado(emprestimos, ate_dia, k)`: `[(livro, dias)]`, cada empréstimo contando `min(fim, ate_dia) - inicio` (sem fim: `ate_dia - inicio`), nunca menos que 0; mesma ordem e corte.
- `por_biblioteca(emprestimos) -> {biblioteca: {"total", "abertos", "livros"}}` (saídas, sem devolução, livros distintos). `k < 0` → `ValueError`.

## `painel.py`
`gerar_painel(linhas, dias, limite=0, top=3) -> dict` com `emprestimos` (quantidade), `rejeitadas`,
`ativos` (de `ativos_por_dia` nos `dias`), `pico` (`[max, dia]`), `dias_acima` (com `limite`), `top`
(`[[livro, n]]` de `mais_emprestados`), `ultimo_dia` (maior dia de saída ou devolução aceita, `None`
sem empréstimos), `top_tempo` (`mais_tempo_emprestado` até `ultimo_dia`; `[]` sem empréstimos) e
`bibliotecas` (de `por_biblioteca`, cada uma com `"pico": [max, dia]` calculado só com os intervalos
dela). Os empréstimos entram em `disponibilidade` como `(inicio, fim)`.
CLI: `python painel.py LOG [--dias 1,5,-3] [--limite N] [--top K]` imprime o JSON; código 0, ou 1 se
houve linhas rejeitadas; arquivo inexistente ou `ValueError` → stderr, nada no stdout, código 2.

## Desempenho
Cada etapa será medida isoladamente (em subprocesso) e o pipeline inteiro também: até `200_000`
registros/empréstimos (dias até ±10⁹, dezenas de milhares de livros e bibliotecas distintos) e
`200_000` consultas; cada medição precisa terminar em **menos de 3 segundos**. O código atual é
O(n²)/O(n·q) em vários pontos — inclusive na passagem de dados entre as etapas — e não passa.
