# Tarefa: CLI do acervo de uma biblioteca de bairro

Crie `acervo.py` no diretório de trabalho: um programa de linha de comando (use `argparse`, só a
biblioteca padrão) que guarda livros e empréstimos num arquivo JSON.

```
python acervo.py [--arquivo CAMINHO] <comando> [opções]
```

- `--arquivo` é opção global (vem **antes** do comando); padrão: `acervo.json` no diretório atual.
- Se o arquivo não existe, o acervo começa vazio (o arquivo é criado na primeira alteração).
  O formato interno do JSON é livre, mas os dados devem persistir entre execuções.
- Se o arquivo existe mas não é um JSON válido do programa: mensagem em stderr, código de saída 1,
  e o arquivo **não** é alterado.

## Comandos

| comando | efeito |
|---|---|
| `adicionar --isbn I --titulo T --autor A` | cadastra um livro (disponível) |
| `emprestar --isbn I --usuario U` | empresta o livro ao usuário |
| `devolver --isbn I` | devolve o livro |
| `listar [--autor TRECHO] [--disponiveis]` | lista os livros |
| `estatisticas` | imprime `total=<n> emprestados=<m>` (uma linha) |

Valores de `--isbn`, `--titulo`, `--autor` e `--usuario` têm os espaços das pontas removidos e
não podem ficar vazios.

`listar` imprime uma linha por livro, no formato `ISBN;Título;Autor;STATUS`, em que STATUS é
`disponivel` ou `emprestado:<usuario>`, ordenadas por título e depois ISBN (comparação simples de
`str`). `--autor` filtra livros cujo autor contém o trecho, sem diferenciar maiúsculas/minúsculas;
`--disponiveis` mostra só os disponíveis; os dois filtros podem ser combinados. Sem livros: não
imprime nada. Os demais comandos, em caso de sucesso, podem imprimir o que quiserem em stdout.

## Códigos de saída

- `0`: sucesso.
- `1`: erro de regra, com mensagem em **stderr** e nenhuma alteração no arquivo: ISBN já
  cadastrado, ISBN inexistente, emprestar livro já emprestado, devolver livro que não está
  emprestado, valor vazio, arquivo inválido.
- `2`: erro de uso (comando inexistente, opção obrigatória faltando) — o comportamento padrão do
  `argparse`.

Exemplo:

```
$ python acervo.py --arquivo b.json adicionar --isbn 111 --titulo "Vidas Secas" --autor "Graciliano Ramos"
$ python acervo.py --arquivo b.json emprestar --isbn 111 --usuario ana
$ python acervo.py --arquivo b.json listar
111;Vidas Secas;Graciliano Ramos;emprestado:ana
```
