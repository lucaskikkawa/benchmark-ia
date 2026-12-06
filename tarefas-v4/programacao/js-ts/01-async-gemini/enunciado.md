# 01 - Coletor Assíncrono de Estações Meteorológicas (TypeScript / Node 24)

Implemente o módulo `coletor.ts` na raiz do diretório de trabalho utilizando **Node 24 com type stripping nativo** (zero dependências npm; use apenas sintaxe TypeScript apagável — sem `enum`, `namespace` ou *parameter properties* — e imports com extensão `.ts`).

## Tipos e Assinaturas Exportadas (`coletor.ts`)

```ts
export interface Relogio {
  agora(): number;
  agendar(ms: number, fn: () => void): () => void;
}

export interface TarefaEstacao<T> {
  id: string;
  executar: (tentativa: number, sinal?: AbortSignal) => Promise<T>;
}

export interface OpcoesColeta {
  concorrencia: number;
  timeoutMs: number;
  maxTentativas: number;
  backoffBaseMs: number;
  relogio?: Relogio;
  deveRetentar?: (erro: unknown) => boolean;
  sinal?: AbortSignal;
}

export type ResultadoEstacao<T> =
  | { id: string; ok: true; valor: T; tentativas: number }
  | { id: string; ok: false; erro: Error; tentativas: number };

export class ErroTimeout extends Error { ... }
export class ErroAbortado extends Error { ... }

export async function coletarEstacoes<T>(
  tarefas: TarefaEstacao<T>[],
  opcoes: OpcoesColeta,
): Promise<ResultadoEstacao<T>[]>
```

## Especificação

### 1. Validação de opções
Rejeite a promise (levante `Error`) se:
- `concorrencia` não for inteiro `>= 1`
- `timeoutMs` não for número finito `> 0`
- `maxTentativas` não for inteiro `>= 1`
- `backoffBaseMs` não for número finito `>= 0`

### 2. Relógio injetável
- Se `opcoes.relogio` for fornecido, **todos** os timeouts e pausas de backoff devem usar exclusivamente `relogio.agendar(ms, fn)` (que retorna uma função `cancelar()` para cancelar o timer).
- Se `opcoes.relogio` for omitido, use um relógio padrão baseado em `Date.now` e `setTimeout`/`clearTimeout`.
- **Sem vazamento de timers**: quando uma tentativa termina (resolve ou rejeita) antes do timeout, ou quando ocorre cancelamento via `AbortSignal`, a função `cancelar()` do timer pendente **deve** ser chamada.

### 3. Pool de concorrência limitada e ordem dos resultados
- Execute no máximo `concorrencia` tarefas simultaneamente. Enquanto houver tarefas na fila e vagas no pool, inicie tarefas até preencher as vagas.
- O array retornado deve preservar exatamente a **ordem de entrada** de `tarefas`, independentemente da ordem em que cada tarefa terminar.
- Se `tarefas` for vazio (`[]`), retorne `[]`.

### 4. Timeout por tentativa, retentativas e backoff exponencial
- `tarefa.executar(tentativa, opcoes.sinal)` é chamado com `tentativa` começando em `1` (`1, 2, ..., maxTentativas`).
- Se a promise de `executar` não liquidar dentro de `timeoutMs`, a tentativa falha com uma instância de `ErroTimeout`.
  - Uma resolução ou rejeição tardia da promise que deu timeout **não** pode sobrescrever tentativas futuras nem gerar *unhandled promise rejection*.
- Se a tentativa falhar (por exceção/rejeição ou `ErroTimeout`):
  - Normalize erros não-`Error` para `new Error(String(erro))`.
  - Verifique `deveRetentar` (padrão: `() => true`). `ErroAbortado` nunca é retentado.
  - Se for retentável, `tentativa < maxTentativas` e `sinal?.aborted` for falso:
    - Calcule `delay = backoffBaseMs * (2 ** (tentativa - 1))`.
    - Se `delay > 0`, aguarde `delay` ms usando `relogio.agendar(delay, ...)`.
    - Prossiga para a próxima tentativa.
  - Caso contrário, finalize a tarefa com `{ id, ok: false, erro, tentativas: tentativa }`.
- Em caso de sucesso, finalize com `{ id, ok: true, valor, tentativas: tentativa }`.

### 5. Cancelamento via `AbortSignal` (`opcoes.sinal`)
- Se `sinal.aborted` já for `true` antes de uma tarefa iniciar, **não** invoque `executar`; registre `{ id, ok: false, erro: new ErroAbortado(...), tentativas: 0 }`.
- Se `sinal` for abortado durante uma tentativa ou durante a espera de backoff, cancele imediatamente os timers ativos daquela tarefa e registre `{ id, ok: false, erro: new ErroAbortado(...), tentativas }` (com o número de tentativas efetivamente iniciadas), sem iniciar tarefas restantes na fila (`tentativas: 0`).

## Arquivo a entregar
- `coletor.ts` na raiz do diretório de trabalho.
