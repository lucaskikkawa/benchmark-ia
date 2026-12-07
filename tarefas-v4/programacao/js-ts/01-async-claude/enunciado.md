# Tarefa: API do painel de chegadas — concorrência, retry, timeout, cache (TypeScript, 4 módulos)

O painel das paradas de ônibus consulta um serviço de previsões lento e instável. Crie 4 módulos no
diretório de trabalho (TypeScript executado pelo Node 24 com *type stripping*: só sintaxe apagável —
sem `enum`, `namespace` ou *parameter properties*; imports com extensão `.ts`; sem npm):
`previsoes.ts` (consultas assíncronas) → `painel.ts` (exibição) → `cache.ts` → `servidor.ts` (API HTTP).

## 1. `previsoes.ts`

```ts
export interface Relogio {
  dormir(ms: number): Promise<void>;   // resolve depois de `ms` milissegundos
}

export type Erro = "timeout" | "falha" | "inexistente" | "cancelada";

export type Resultado =
  | { parada: string; ok: true; minutos: number }
  | { parada: string; ok: false; erro: Erro };

export interface Opcoes {
  concorrencia: number;   // máximo de paradas em processamento ao mesmo tempo (>= 1)
  tentativas: number;     // total de tentativas por parada (>= 1)
  timeoutMs: number;      // limite de cada tentativa
  esperaBaseMs: number;   // base do backoff exponencial
  esperaMaxMs?: number;   // teto de cada espera do backoff (padrão: sem teto)
  relogio?: Relogio;      // padrão: relógio real baseado em setTimeout
  sinal?: AbortSignal;    // cancelamento global (opcional)
}

export type Buscar = (parada: string, sinal: AbortSignal) => Promise<number>;
export function consultarPrevisoes(paradas: string[], buscar: Buscar, opcoes: Opcoes): Promise<Resultado[]>;
```

- O resultado tem **um item por elemento de `paradas`, na mesma ordem**. Lista vazia → `[]`.
- Paradas são comparadas **sem espaços nas pontas** (`trim()`): `buscar` recebe o texto sem
  espaços, e cada item do resultado traz em `parada` o texto **original** daquela posição.
  Parada vazia depois do `trim` → `{ok: false, erro: "inexistente"}` sem chamar `buscar` e sem
  ocupar vaga.
- **Paradas repetidas** (mesmo texto após o `trim`) são consultadas **uma única vez**: todas as
  ocorrências recebem o resultado dessa consulta. Só as paradas distintas ocupam vaga de concorrência, e
  elas começam na ordem da primeira ocorrência de cada uma.
- **Concorrência**: no máximo `concorrencia` paradas em processamento ao mesmo tempo (uma parada
  está "em processamento" desde a primeira tentativa até seu resultado final, incluindo esperas
  de backoff). Assim que uma termina, a próxima da lista começa — use toda a concorrência
  disponível.
- **Tentativa**: chama `buscar(parada, sinal)` com um `AbortSignal` novo por tentativa. Ela
  **falha** se `buscar` rejeitar ou lançar exceção (mesmo síncrona), e dá **timeout** se não
  terminar em `timeoutMs` — medido **exclusivamente** com `relogio.dormir(timeoutMs)` (nunca use
  `setTimeout`/`Date` diretamente quando um `relogio` for passado). No timeout, aborte o sinal
  daquela tentativa. Uma resposta que chegue depois do timeout é ignorada (se for um erro, não
  pode virar rejeição não tratada). Se `buscar` resolver com algo que **não** seja um número
  finito `>= 0` (ex.: `NaN`, `-1`, `"3"`), a tentativa conta como **falha**.
- **Inexistente**: se o erro lançado/rejeitado tiver `name === "NaoEncontrado"`, a parada termina
  na hora com `{ok: false, erro: "inexistente"}` — **sem** novas tentativas nem espera.
- **Retry**: após a tentativa *k* (1, 2, ...) falhar ou dar timeout, se ainda houver tentativas,
  espere `min(esperaBaseMs * 2^(k-1), esperaMaxMs)` com `relogio.dormir` e tente de novo.
- Resultado da parada: `{ok: true, minutos}` na primeira tentativa bem-sucedida; se todas
  falharem, `{ok: false, erro}` com `"timeout"` se a **última** tentativa deu timeout ou
  `"falha"` se ela falhou.
- **Cancelamento** (`sinal`): quando ele é abortado, **no mesmo instante** (sem esperar `buscar`
  nem o relógio): cada parada em processamento aborta o sinal da tentativa em curso (se houver),
  não faz novas tentativas nem esperas e termina com `erro: "cancelada"`; paradas que ainda não
  começaram terminam com `"cancelada"` sem chamar `buscar`; paradas já concluídas mantêm o
  resultado. A promessa **resolve** normalmente. Sinal já abortado na chamada → todas
  `"cancelada"` (menos as vazias, que são `"inexistente"`), sem chamar `buscar`.
- Validação (a promessa rejeita com `RangeError`, sem chamar `buscar`): `concorrencia` ou
  `tentativas` não inteiros ou `< 1`; `timeoutMs` que não é número finito `> 0`; `esperaBaseMs`
  que não é número finito `>= 0`; `esperaMaxMs` (se presente) `NaN` ou `< 0`. A validação vem
  antes de olhar o `sinal`.

Os testes usam um relógio falso (tempo virtual): `buscar` também "demora" usando o mesmo
relógio, e os testes verificam os instantes virtuais em que cada coisa acontece.

## 2. `painel.ts`
- `textoDe(r: Resultado): string`: sucesso → minutos arredondados **para cima** (`Math.ceil`): `0` → `"agora"`, senão `"<n> min"`; erro → `timeout` `"sem resposta"`, `falha` `"indisponível"`, `inexistente` `"parada inexistente"`, `cancelada` `"cancelada"`.
- `montarPainel(resultados): { itens: {parada, texto, minutos}[]; disponiveis: number; proxima: string | null }`: um item por resultado, `parada` sem espaços nas pontas, `minutos` = inteiro arredondado para cima (ou `null` em erro). Ordem: os com previsão por `minutos` crescentes (já arredondados; empate: ordem original), depois os com erro na ordem original. `disponiveis` = quantos têm previsão; `proxima` = parada do primeiro item se ele tiver previsão, senão `null`.

## 3. `cache.ts` — `class CachePrevisoes(validadeMs: number, agora: () => number = Date.now)`
`validadeMs` não finito ou `< 0` → `RangeError`. `guardar(parada, minutos)` (chave = parada com `trim`, momento = `agora()`). `obter(parada): number | undefined`: se a entrada tem idade `< validadeMs`, devolve `max(0, minutos - Math.floor(idade / 60000))`; expirada ou ausente → `undefined` (e a expirada é descartada). `tamanho`: getter com o número de entradas guardadas.

## 4. `servidor.ts`
`export const MAX_PARADAS = 20`; `interface OpcoesServidor extends Omit<Opcoes, "sinal"> { buscar: Buscar; cacheMs: number; agora?: () => number }`.
- `previsoesComCache(paradas, cache, op): Promise<Resultado[]>`: um resultado por parada, na ordem. Paradas não vazias (após `trim`) com previsão válida no `cache` viram `{parada, ok: true, minutos: cache.obter(...)}` **sem** chamar `buscar`; as demais (na ordem) vão juntas para **uma** chamada de `consultarPrevisoes` com as opções de `op` (sem `buscar`/`cacheMs`/`agora`); cada sucesso novo é guardado no cache.
- `criarServidor(op): http.Server` (não chama `listen`), com **um** `CachePrevisoes(op.cacheMs, op.agora)` por servidor. Respostas JSON: rota diferente de `/previsoes` e `/saude` → 404; método diferente de `GET` → 405; `GET /saude` → 200 `{"ok": true}`; `GET /previsoes?paradas=A,B,C` → 200 com `montarPainel(await previsoesComCache(paradas, ...))`, onde `paradas` = parâmetro separado por `,` (sem outro tratamento). Parâmetro ausente ou só espaços → 400; mais de `MAX_PARADAS` itens → 400; erro de `consultarPrevisoes` (ex.: `RangeError` de opções) → 500. Corpos de erro: `{"erro": "<mensagem>"}`.
