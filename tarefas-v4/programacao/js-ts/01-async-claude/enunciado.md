# Tarefa: previsões de chegada com concorrência, retry e timeout (TypeScript)

O painel das paradas de ônibus consulta um serviço de previsões que é lento e às vezes falha.
Crie **`previsoes.ts`** no diretório de trabalho (TypeScript executado pelo Node 24 com *type
stripping*: só sintaxe de tipos apagável — sem `enum`, `namespace` ou *parameter properties*;
sem dependências npm) exportando:

```ts
export interface Relogio {
  dormir(ms: number): Promise<void>;   // resolve depois de `ms` milissegundos
}

export type Resultado =
  | { parada: string; ok: true; minutos: number }
  | { parada: string; ok: false; erro: "timeout" | "falha" };

export interface Opcoes {
  concorrencia: number;   // máximo de paradas em processamento ao mesmo tempo (>= 1)
  tentativas: number;     // total de tentativas por parada (>= 1)
  timeoutMs: number;      // limite de cada tentativa
  esperaBaseMs: number;   // base do backoff exponencial
  relogio?: Relogio;      // padrão: relógio real baseado em setTimeout
}

export function consultarPrevisoes(
  paradas: string[],
  buscar: (parada: string, sinal: AbortSignal) => Promise<number>,
  opcoes: Opcoes,
): Promise<Resultado[]>;
```

## Regras

- O resultado tem **um item por elemento de `paradas`, na mesma ordem** (paradas repetidas são
  consultadas de novo). Lista vazia → `[]`.
- **Concorrência**: no máximo `concorrencia` paradas em processamento ao mesmo tempo (uma parada
  está "em processamento" desde a primeira tentativa até seu resultado final, incluindo esperas
  de backoff). Assim que uma termina, a próxima da lista começa — use toda a concorrência
  disponível.
- **Tentativa**: chama `buscar(parada, sinal)` com um `AbortSignal` novo por tentativa. Ela
  **falha** se `buscar` rejeitar ou lançar exceção (mesmo síncrona), e dá **timeout** se não
  terminar em `timeoutMs` — medido **exclusivamente** com `relogio.dormir(timeoutMs)` (nunca use
  `setTimeout`/`Date` diretamente quando um `relogio` for passado). No timeout, aborte o sinal
  daquela tentativa. Uma resposta que chegue depois do timeout é ignorada (se for um erro, não
  pode virar rejeição não tratada).
- **Retry**: após a tentativa *k* (1, 2, ...) falhar ou dar timeout, se ainda houver tentativas,
  espere `esperaBaseMs * 2^(k-1)` com `relogio.dormir` e tente de novo.
- Resultado da parada: `{ok: true, minutos}` na primeira tentativa bem-sucedida; se todas
  falharem, `{ok: false, erro}` com `"timeout"` se a **última** tentativa deu timeout ou
  `"falha"` se ela falhou.
- `concorrencia < 1` ou `tentativas < 1` (ou não inteiros) → a promessa rejeita com `RangeError`
  (sem chamar `buscar`).

Os testes usam um relógio falso (tempo virtual): `buscar` também "demora" usando o mesmo
relógio, e os testes verificam os instantes virtuais em que cada coisa acontece.
