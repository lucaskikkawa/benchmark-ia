# Tarefa: API HTTP do acervo de uma biblioteca (Node + TypeScript)

Crie **`servidor.ts`** no diretório de trabalho exportando:

```ts
import type { Server } from "node:http";
export function criarServidor(): Server;   // servidor NÃO iniciado; os testes chamam listen(0, "127.0.0.1")
```

Use apenas `node:http` e outros módulos `node:*` (sem npm). O TypeScript roda com *type
stripping* do Node 24: imports com extensão `.ts`, só sintaxe de tipos apagável (sem `enum`,
`namespace`, *parameter properties*). Os dados ficam em memória e **cada chamada de
`criarServidor()` tem o seu próprio acervo**, vazio.

## Recurso livro

```json
{"id": 1, "titulo": "O Cortiço", "autor": "Aluísio Azevedo", "ano": 1890, "disponivel": true, "leitor": null}
```

`id`: inteiro sequencial a partir de 1 (não reaproveitado após remoção). `ano`: inteiro ou `null`.
`leitor`: nome de quem está com o livro, ou `null` se disponível.

## Rotas

| método e caminho | sucesso | erros |
|---|---|---|
| `GET /livros` | 200, lista ordenada por `id` | — |
| `POST /livros` | 201 + cabeçalho `Location: /livros/<id>`, corpo = livro criado | 400 |
| `GET /livros/<id>` | 200, livro | 404 |
| `DELETE /livros/<id>` | 204, sem corpo | 404; 409 se emprestado |
| `POST /livros/<id>/emprestimo` | 200, livro atualizado | 400, 404; 409 se já emprestado |
| `DELETE /livros/<id>/emprestimo` | 200, livro atualizado (devolvido) | 404; 409 se não emprestado |

- `GET /livros` aceita filtros na query string, combináveis: `autor=<trecho>` (autor contém o
  trecho, sem diferenciar maiúsculas/minúsculas) e `disponivel=true|false`.
- `POST /livros`: corpo JSON com `titulo` e `autor` (strings não vazias após remover espaços das
  pontas; são gravadas sem esses espaços) e `ano` opcional (inteiro; ausente ou `null` → `null`).
  Corpo que não é JSON válido, que não é um objeto ou com campos inválidos → 400.
- `POST /livros/<id>/emprestimo`: corpo JSON `{"leitor": "<nome>"}` (string não vazia após
  remover espaços das pontas) → 400 se inválido.
- `<id>` que não é um inteiro positivo, ou id inexistente → 404. Qualquer outro caminho → 404.
  Caminho existente com método não suportado → 405.
- Todas as respostas com corpo são JSON com `Content-Type: application/json` (pode ter
  `; charset=utf-8`). Respostas de erro têm corpo `{"erro": "<mensagem>"}` (mensagem livre).
