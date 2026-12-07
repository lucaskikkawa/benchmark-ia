# Tarefa: CLI do acervo de uma biblioteca de bairro (mini-projeto Python, 4 módulos)

Implemente os módulos abaixo (esqueletos no diretório de trabalho), só com a biblioteca padrão:
`modelo.py` (valores e erros) → `repositorio.py` (JSON) → `operacoes.py` (regras sobre o estado em
memória) → `acervo.py` (CLI com `argparse`).

## `modelo.py`
`ErroRegra(Exception)` e `ErroArquivo(ErroRegra)` já estão no esqueleto; `MAX_EMPRESTIMOS_POR_USUARIO = 3`.
- `texto_obrigatorio(valor, campo) -> str`: sem espaços nas pontas; vazio → `ErroRegra`.
- `normalizar_isbn(valor) -> str`: tira espaços das pontas e **todos os hífens**; o resto precisa ser não vazio e só dígitos ASCII `0-9` (senão `ErroRegra`). `" 978-85-01 "` → `"9788501"`.
- `chave_usuario(nome) -> str`: identidade do usuário = sem espaços nas pontas + `casefold()` (`" Ana"` e `"ANA"` são a mesma pessoa). O nome **exibido** é o digitado (sem espaços nas pontas).
- `novo_livro(isbn, titulo, autor) -> dict`: `{"isbn", "titulo", "autor", "usuario": None, "fila": []}` com os valores normalizados/validados.

## `repositorio.py` — formato do arquivo (exato)
```json
{"versao": 1, "livros": [{"isbn": "111", "titulo": "Vidas Secas", "autor": "Graciliano Ramos", "usuario": "Ana", "fila": ["bia"]}]}
```
- `estado_vazio()` → `{"versao": 1, "livros": []}`.
- `validar(dados) -> dict`: devolve `dados` se: for dict com **exatamente** as chaves `versao` (igual a `1`) e `livros` (lista); cada livro tiver exatamente as 5 chaves, `isbn` str só de dígitos, `titulo`/`autor` str não vazias, `usuario` `None` ou str não vazia, `fila` lista de str não vazias, fila vazia quando `usuario` é `None`; sem ISBN repetido. Senão `ErroArquivo`.
- `carregar(caminho)`: arquivo inexistente → `estado_vazio()`; JSON ilegível ou inválido → `ErroArquivo`.
- `serializar(estado) -> str`: forma **canônica** — livros em ordem de ISBN (`str`), `json.dumps(..., ensure_ascii=False, indent=2, sort_keys=True)` + `"\n"`. Serializar, carregar e serializar de novo dá o mesmo texto.
- `salvar(caminho, estado)`: grava `serializar(estado)` em UTF-8.

## `operacoes.py` (recebem e alteram o dict de estado)
Toda operação valida tudo **antes** de alterar: se levantar `ErroRegra`, o estado fica idêntico. ISBN de entrada passa por `normalizar_isbn`; ISBN não cadastrado → `ErroRegra`.
- `adicionar(estado, isbn, titulo, autor) -> dict` (o livro novo; ISBN repetido → erro).
- `emprestar(estado, isbn, usuario)`: livro disponível e usuário com menos de 3 livros (contados pela `chave_usuario`); senão erro.
- `reservar(estado, isbn, usuario) -> int`: só livro **emprestado**; o usuário não pode ser quem está com o livro nem já estar na fila (mesma `chave_usuario`); entra no fim da fila; retorna a posição (1-based).
- `devolver(estado, isbn) -> str | None`: livro precisa estar emprestado. Depois de devolvido, o livro vai **automaticamente** para o primeiro da fila que tiver menos de 3 livros; quem estiver no limite **sai da fila** e é pulado. Retorna o novo usuário ou `None` (ficou disponível, fila vazia).
- `cancelar_reserva(estado, isbn, usuario) -> int`: tira o usuário (mesma `chave_usuario`) da fila do livro; retorna o novo tamanho da fila; usuário fora da fila → erro.
- `remover(estado, isbn)`: livro emprestado não pode ser removido.
- `aplicar_lote(estado, linhas) -> int`: aplica as linhas **em ordem, sobre o mesmo estado** (cada uma vê o efeito das anteriores), com as operações acima. Linha = campos separados por `;` (espaços nas pontas de cada campo ignorados): `adicionar;ISBN;TÍTULO;AUTOR`, `emprestar;ISBN;USUÁRIO`, `reservar;ISBN;USUÁRIO`, `cancelar;ISBN;USUÁRIO`, `devolver;ISBN`, `remover;ISBN` (comando em minúsculas, número **exato** de campos). Linhas vazias/só espaços ou que começam (após espaços) com `#` são ignoradas. Comando desconhecido, nº de campos errado ou qualquer operação que falhe → `ErroRegra` e o estado fica idêntico ao de **antes do lote** (tudo ou nada). Retorna quantas operações aplicou.
- `listar(estado, autor=None, disponiveis=False, usuario=None) -> list[str]`: linhas `ISBN;Título;Autor;STATUS;RESERVAS`, STATUS = `disponivel` ou `emprestado:<nome exibido>`, RESERVAS = tamanho da fila; ordem por título `casefold()` e depois ISBN. Filtros combináveis: `autor` = trecho contido no autor (sem espaços nas pontas, sem diferenciar maiúsculas), `disponiveis`, `usuario` = emprestados àquele usuário (`chave_usuario`).
- `estatisticas(estado) -> dict`: `{"total", "emprestados", "usuarios" (chaves distintas com livro), "reservas" (soma das filas)}`.

## `acervo.py` — `main(argv) -> int` e `python acervo.py [--arquivo CAMINHO] <comando> [opções]`
`--arquivo` só é aceito antes do comando (padrão `acervo.json`). Comandos: `adicionar --isbn --titulo --autor`, `emprestar --isbn --usuario`, `reservar --isbn --usuario`, `devolver --isbn`, `remover --isbn`, `cancelar --isbn --usuario`, `lote ARQ_LOTE` (lê o arquivo de texto UTF-8 e chama `aplicar_lote`; arquivo que não abre → `ErroArquivo`), `listar [--autor T] [--disponiveis] [--usuario U]` (imprime as linhas de `listar`, nada se vazio), `estatisticas` (imprime `total=<n> emprestados=<m> usuarios=<k> reservas=<r>`). Os comandos que alteram gravam o arquivo com `salvar` só em caso de sucesso; `listar`/`estatisticas` nunca gravam (nem criam o arquivo). Saída dos demais comandos em stdout é livre.
Códigos: `0` sucesso; `1` qualquer `ErroRegra`/`ErroArquivo` (mensagem no stderr, nada no stdout, arquivo **intacto**, byte a byte); `2` erro de uso (padrão do `argparse`).
