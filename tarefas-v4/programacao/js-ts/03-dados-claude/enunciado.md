# Tarefa: resultados de um torneio de atletismo (TypeScript)

Crie **`atletismo.ts`** no diretório de trabalho (Node 24 com *type stripping*: só sintaxe de
tipos apagável, sem dependências npm) exportando as funções abaixo. Nenhuma função modifica os
arrays/objetos recebidos.

```ts
export interface Registro {
  atleta: string;   // nome
  clube: string;
  prova: string;    // ex.: "100m", "1500m"
  marca: string;    // tempo, ou "DNF" / "DNS" / "DQ"
}

export function centesimos(marca: string): number | null;
export function formatarMarca(centesimos: number): string;
export function melhoresMarcas(registros: Registro[], prova: string): { atleta: string; clube: string; marca: string }[];
export function quadroDeMedalhas(registros: Registro[]): { clube: string; ouro: number; prata: number; bronze: number }[];
```

## `centesimos(marca)`

Converte o tempo em centésimos de segundo (inteiro). Formatos aceitos (espaços nas pontas
ignorados): `"S.cc"` / `"SS.cc"` (ex.: `"9.58"` → 958, `"10.52"` → 1052) e `"M:SS.cc"` /
`"MM:SS.cc"` (ex.: `"1:52.30"` → 11230, `"12:05.07"` → 72507), com **exatamente 2** dígitos de
centésimos e, no formato com minutos, segundos com 2 dígitos de `00` a `59`. `"DNF"`, `"DNS"` e
`"DQ"` → `null`. Qualquer outra coisa (`"10.5"`, `"1:60.00"`, `"abc"`, `""`, `"-9.58"`) →
lança um `Error`.

## `formatarMarca(centesimos)`

Inverso: abaixo de 60 s, `"S.cc"` (`958` → `"9.58"`, `5` → `"0.05"`); a partir de 60 s,
`"M:SS.cc"` (`11230` → `"1:52.30"`, `6000` → `"1:00.00"`).

## `melhoresMarcas(registros, prova)`

Considera só os registros da `prova` (comparação exata). O atleta é identificado pelo nome
**sem espaços nas pontas e com espaços internos repetidos reduzidos a um** (`" Ana  Lima"` e
`"Ana Lima"` são a mesma pessoa; maiúsculas importam). Para cada atleta com pelo menos uma marca
válida (não nula), retorna a **menor** marca, com o `clube` do registro dessa marca e `marca`
normalizada por `formatarMarca`; `atleta` vem normalizado. Ordem: marca crescente; empate →
`atleta` em ordem crescente (comparação simples de string, sem locale). Registros com marca
inválida (que lança em `centesimos`) fazem `melhoresMarcas` lançar o mesmo tipo de `Error`.

## `quadroDeMedalhas(registros)`

Para cada prova presente nos registros, usa `melhoresMarcas` e distribui medalhas por
**posição com empates**: atletas com a mesma marca dividem a posição e a seguinte é pulada
(ex.: dois empatados em 1º → dois ouros, o próximo é 3º → bronze, e não há prata). Posição 1 →
ouro, 2 → prata, 3 → bronze. A medalha vai para o `clube` retornado por `melhoresMarcas`.
Retorna só clubes com pelo menos uma medalha, ordenados por ouro desc, prata desc, bronze desc,
`clube` asc (comparação simples).
