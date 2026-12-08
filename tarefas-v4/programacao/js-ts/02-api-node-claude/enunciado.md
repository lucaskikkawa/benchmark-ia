# Tarefa: API do acervo de uma biblioteca com persistência (mini-projeto Node + TypeScript)

Implemente 4 módulos no diretório de trabalho (os esqueletos já estão nele). Só módulos `node:*` (sem
npm); TypeScript com *type stripping* do Node 24 (imports com extensão `.ts`, sem `enum`,
`namespace` nem *parameter properties*). Fluxo: `servidor.ts` (HTTP) → `consulta.ts` / `acervo.ts`
(regras) → `armazem.ts` (arquivo JSON).

## Contratos

```ts
// acervo.ts — regras do domínio, síncrono, em memória
export type Livro = { id: number; titulo: string; autor: string; ano: number | null; disponivel: boolean; leitor: string | null };
export type Estado = { proximoId: number; livros: { id: number; titulo: string; autor: string; ano: number | null; leitor: string | null; versao: number }[] };
export class ErroAcervo extends Error { status: number }      // construtor (status: number, mensagem: string)
export function criarAcervo(estado?: Estado): Acervo;          // sem estado: vazio, proximoId 1
export type Acervo = {
  listar(): Livro[];                                           // ordem de id
  obter(id: number): Livro;                                    // 404
  versao(id: number): number;                                  // 404
  criar(dados: unknown): Livro;                                // 400, 409
  atualizar(id: number, dados: unknown, ifMatch?: string): Livro;  // 404 → 412 → 400 → 409
  remover(id: number, ifMatch?: string): void;                 // 404 → 412 → 409
  emprestar(id: number, dados: unknown): Livro;                // 404 → 400 → 409
  devolver(id: number): Livro;                                 // 404 → 409
  exportar(): Estado;                                          // cópia; livros em ordem de id
};
// consulta.ts — filtros/ordem/paginação puros de GET /livros (não modifica `livros`; ErroAcervo 400 se parâmetro inválido)
export function consultar(livros: Livro[], params: URLSearchParams): { total: number; itens: Livro[] };
// armazem.ts — persistência assíncrona do Estado em JSON
export function criarArmazem(arquivo: string): { carregar(): Promise<Estado | null>; salvar(estado: Estado): Promise<void> };
// servidor.ts — servidor NÃO iniciado (os testes chamam listen(0, "127.0.0.1"))
export function criarServidor(opcoes?: { arquivo?: string }): Promise<Server>;
```

Erros de regra são `ErroAcervo` com o `status` HTTP indicado; `disponivel` é `leitor === null`.

## Regras do acervo

- `criar`: `dados` é objeto com `titulo` e `autor` (strings não vazias após `trim`, gravadas sem os
  espaços das pontas) e `ano` opcional (inteiro; ausente ou `null` → `null`). Não objeto ou campo
  inválido → 400. Já existe livro com o mesmo título e autor (sem diferenciar maiúsculas) → 409.
  `id` = `proximoId`, que só cresce (ids removidos nunca voltam, nem após reiniciar).
- **Versão**: 1 ao criar; +1 a cada `atualizar`, `emprestar` ou `devolver` bem-sucedido.
  `ifMatch` (se dado) deve ser igual a `"<versão>"`, com as aspas (ex. `"3"`); senão 412.
- `atualizar`: objeto com pelo menos um de `titulo`, `autor`, `ano` (mesmas regras) e nenhum outro
  campo → senão 400; só os enviados mudam; duplicar **outro** livro → 409.
- `remover`: livro emprestado → 409.
- `emprestar`: `{"leitor": "<nome>"}` (string não vazia após `trim`, gravada sem os espaços das pontas) senão 400; já emprestado → 409;
  um leitor (sem diferenciar maiúsculas) pode ter no máximo **2** livros ao mesmo tempo → 3º = 409.
  `devolver`: livro não emprestado → 409.

## Consulta (`GET /livros`)

Filtros combináveis: `autor=<trecho>` (contém, sem diferenciar maiúsculas nem acentos: compare
`s.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase()`) e `disponivel=true|false`. `ordem=id`
(padrão) `|titulo|-ano`: `titulo` compara a forma normalizada acima com `<` (sem `localeCompare`);
em `-ano` os de `ano` `null` vão para o fim; empates sempre por `id` crescente. Depois de filtrar e
ordenar, `limite` (inteiro 1..100) e `pagina` (inteiro >= 1, padrão 1; ignorada sem `limite`)
paginam. `total` = quantidade após os filtros, antes de paginar. Qualquer outro valor desses
parâmetros → 400.

## Armazém

`carregar()`: arquivo inexistente → `null`; JSON inválido ou sem `proximoId` numérico e `livros`
lista → rejeita. `salvar()` grava o `Estado` como JSON. Chamadas a `salvar` feitas sem esperar as
anteriores são aplicadas **na ordem das chamadas**: ao final o arquivo tem o estado da última e
nunca fica com JSON inválido.

## Servidor HTTP

Com `arquivo`, carrega o estado ao ser criado (rejeita se `carregar` rejeitar) e, a cada operação
que altera o acervo com sucesso, **salva o estado completo antes de responder**; erros não salvam.
Sem `arquivo`, tudo fica só em memória. Cada `criarServidor()` tem seu próprio acervo.

| rota | sucesso |
|---|---|
| `GET /livros` | 200, `itens`, cabeçalho `X-Total-Count: <total>` |
| `POST /livros` | 201, livro, `Location: /livros/<id>` |
| `GET /livros/<id>` | 200, livro |
| `PATCH /livros/<id>` / `DELETE /livros/<id>` | 200, livro / 204 sem corpo (cabeçalho `If-Match` → `ifMatch`) |
| `POST` / `DELETE /livros/<id>/emprestimo` | 200, livro (emprestar / devolver) |

Respostas 200/201 com um livro trazem `ETag: "<versão>"`. Corpo que não é JSON válido → 400. `<id>`
que não é inteiro positivo só com dígitos ou inexistente → 404; outro caminho → 404; caminho
existente com método não suportado → 405. Respostas com corpo são JSON (`Content-Type:
application/json`); erros têm corpo `{"erro": "<mensagem>"}` com o `status` do `ErroAcervo`.
