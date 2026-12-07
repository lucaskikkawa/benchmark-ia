# Tarefa: resultados de um torneio de atletismo (TypeScript, pipeline de 4 módulos)

Crie no diretório de trabalho (Node 24 com *type stripping*: só sintaxe de tipos apagável, imports
com extensão `.ts`, sem npm) os módulos `marcas.ts` → `leitura.ts` → `classificacao.ts` →
`relatorio.ts`. Nenhuma função modifica os arrays/objetos recebidos.

```ts
// classificacao.ts
export interface Registro { atleta: string; clube: string; prova: string; marca: string; vento?: number }
export interface Melhor { atleta: string; clube: string; marca: string }
export interface Medalhas { clube: string; ouro: number; prata: number; bronze: number }
export interface Pontuacao { clube: string; pontos: string }
export function melhoresMarcas(registros: Registro[], prova: string): Melhor[];
export function quadroDeMedalhas(registros: Registro[]): Medalhas[];
export function pontuacaoPorClube(registros: Registro[]): Pontuacao[];
// marcas.ts
export function centesimos(marca: string): number | null;
export function formatarMarca(centesimos: number): string;
export function ehCampo(prova: string): boolean;
export function lerMarca(prova: string, marca: string): number | null;    // centímetros no campo, centésimos nas demais
export function formatarPara(prova: string, valor: number): string;       // "M.cc" no campo, formatarMarca nas demais
```

**Clubes**: são o mesmo clube se iguais depois de tirar espaços das pontas, reduzir espaços
internos repetidos a um e passar para minúsculas (`" Pinheiros"`, `"PINHEIROS"`). Em todas as
saídas, o clube aparece com a grafia da **primeira ocorrência** daquele clube no array
`registros` inteiro (qualquer prova), já sem espaços nas pontas e com os internos reduzidos.

## `marcas.ts`: `centesimos(marca)`

Converte o tempo em centésimos de segundo (inteiro). Formatos aceitos (espaços nas pontas
ignorados): `"S.cc"` / `"SS.cc"` (ex.: `"9.58"` → 958, `"10.52"` → 1052) e `"M:SS.cc"` /
`"MM:SS.cc"` (ex.: `"1:52.30"` → 11230, `"12:05.07"` → 72507), com **exatamente 2** dígitos de
centésimos e, no formato com minutos, segundos com 2 dígitos de `00` a `59`. `"DNF"`, `"DNS"` e
`"DQ"` → `null`. Qualquer outra coisa (`"10.5"`, `"1:60.00"`, `"abc"`, `""`, `"-9.58"`) →
lança um `Error`.

## `formatarMarca(centesimos)`

Inverso: abaixo de 60 s, `"S.cc"` (`958` → `"9.58"`, `5` → `"0.05"`); a partir de 60 s,
`"M:SS.cc"` (`11230` → `"1:52.30"`, `6000` → `"1:00.00"`).

## Provas de campo (`marcas.ts`)

Prova cujo nome **começa com** `"salto"` ou `"arremesso"` (comparação exata, em minúsculas; ex.:
`"salto em distância"`) é de campo: a marca é uma distância `"M.cc"` / `"MM.cc"` em metros com exatamente 2 casas
(`"7.45"` → 745 cm; `"1:20.00"`, `"8.1"`, `"120.00"` são inválidas e lançam `Error`; `DNF`/`DNS`/
`DQ` valem como sem marca) e **a maior marca é a melhor**. Nas provas de campo, `melhoresMarcas`
formata a marca sempre como `"M.cc"` (`8530` → `"85.30"`) e ordena por marca **decrescente**.

## `classificacao.ts`: `melhoresMarcas(registros, prova)`

Considera só os registros da `prova` (comparação exata). O atleta é identificado pelo nome
**sem espaços nas pontas e com espaços internos repetidos reduzidos a um** (`" Ana  Lima"` e
`"Ana Lima"` são a mesma pessoa; maiúsculas importam). Para cada atleta com pelo menos uma marca
válida (não nula), retorna a **melhor** marca (a menor; a maior no campo), com o `clube` do
registro dessa marca — se o mesmo atleta repetir a melhor marca, vale o **primeiro** desses
registros na lista — e `marca` normalizada por `formatarPara`; `atleta` vem normalizado.
Ordem: da melhor para a pior marca; empate → `atleta` em ordem crescente (comparação simples de
string, sem locale). Registros com marca inválida fazem `melhoresMarcas` lançar o mesmo tipo de
`Error` (qualquer registro da prova, mesmo que seria ignorado pelas regras abaixo).

- Marca com `vento > 2.0` é ignorada (como se não existisse); `vento` ausente ou `<= 2.0` vale.
- Atleta com `"DQ"` em **qualquer** registro da prova é excluído dessa prova, mesmo que tenha
  outras marcas válidas.

## `quadroDeMedalhas(registros)` e `pontuacaoPorClube(registros)`

Para cada prova presente nos registros, usa `melhoresMarcas` (logo, valem todas as regras
acima, inclusive as de campo) e distribui medalhas por
**posição com empates**: atletas com a mesma marca dividem a posição e a seguinte é pulada
(ex.: dois empatados em 1º → dois ouros, o próximo é 3º → bronze, e não há prata). Posição 1 →
ouro, 2 → prata, 3 → bronze. A medalha vai para o `clube` retornado por `melhoresMarcas`.
Retorna só clubes com pelo menos uma medalha, ordenados por ouro desc, prata desc, bronze desc,
`clube` asc (comparação simples).

`pontuacaoPorClube`: em cada prova, com as mesmas posições com empates, a posição *p* vale
`max(0, 9 - p)` pontos (1º = 8, ..., 8º = 1, 9º em diante = 0). Um grupo de *k* empatados que
ocupa as posições *p* .. *p+k−1* reparte a soma dos pontos dessas posições: **cada** atleta
recebe `soma / k` arredondado a 2 casas, **meio para cima** (ex.: 3 empatados em 6º → (3+2+1)/3 =
`2.00`; 3 empatados em 8º → 1/3 → `0.33`; 8 empatados em 8º → 1/8 → `0.13`), **antes** de somar ao
clube. `pontos` é o total do clube como texto com exatamente 2 casas (`"15.50"`). Retorna só
clubes com total > 0, por `pontos` desc (numérico) e `clube` asc.

## `leitura.ts`
`class ErroLeitura extends Error` com `linha: number` (1-based) e mensagem contendo `linha <N>`.
`lerCsv(texto): Registro[]`: separador `;`, BOM opcional, quebras `\n` ou `\r\n`; cabeçalho com
`atleta`, `clube`, `prova`, `marca` e, opcional, `vento`, em qualquer ordem, sem diferenciar
maiúsculas (extras ignoradas). Cada campo sem espaços nas pontas (sem outra normalização); linha em
branco é ignorada; `vento` vazio = propriedade omitida, senão precisa casar com `^[+-]?\d+(\.\d+)?$` e vira
`number`. `ErroLeitura` da linha se: cabeçalho sem coluna obrigatória (linha 1); menos campos que o
cabeçalho; `atleta`, `clube` ou `prova` vazios; vento inválido; ou marca inválida **para aquela
prova** (`lerMarca` lança). Registros na ordem do arquivo.

## `relatorio.ts`
- `gerarRelatorio(textoCsv, recordes: Record<string, string> = {})`: lê com `lerCsv` (o
  `ErroLeitura` se propaga) e devolve `{provas, medalhas, pontuacao, recordes}`: `provas` com uma
  chave por prova presente (inserida em ordem crescente de nome) com `melhoresMarcas`; `medalhas` e
  `pontuacao` dos registros lidos; `recordes` = `[{prova, atleta, marca}]` (ordem das provas) para cada
  prova com `recordes[prova]` cuja **primeira** melhor marca é **estritamente** melhor que o recorde
  (lido com `lerMarca`; recorde `DNF`/`DNS`/`DQ` = sem recorde, qualquer marca bate; recorde inválido
  lança `Error`).
- `executar(caminhoCsv, caminhoRecordes?): Promise<{codigo, saida}>`: lê os arquivos (UTF-8); sucesso →
  `{codigo: 0, saida: JSON.stringify(gerarRelatorio(...))}`. Arquivo inexistente, JSON de recordes
  inválido ou que não seja um objeto `{prova: string}`, ou qualquer erro do relatório →
  `{codigo: 2, saida: "erro: <mensagem>"}` (com `linha N` quando for `ErroLeitura`).
