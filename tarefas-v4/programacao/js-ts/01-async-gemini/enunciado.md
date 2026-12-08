# 01 - Coletor Assíncrono de Estações com Concorrência, Retry e Coalescência (TypeScript / Node 24)

Entregue normalizador.ts, executor.ts, agregador.ts e coletor.ts. Use módulos nativos do Node 24, imports .ts e TypeScript apagável, sem npm.

### 1. `normalizador.ts`
Exporte:
- Interfaces/tipos:
  - `Relogio { agora(): number; agendar(ms: number, fn: () => void): () => void; }`
  - `TarefaEstacao<T> { id: string; executar: (tentativa: number, sinal?: AbortSignal) => Promise<T>; prioridade?: number; grupo?: string; chaveIdempotencia?: string; }`
  - `MetricasColeta { totalTarefas: number; executadas: number; reutilizadas: number; sucessos: number; falhas: number; tentativasTotais: number; picoConcorrencia: number; }`
  - `OpcoesColeta { concorrencia: number; timeoutMs: number; maxTentativas: number; backoffBaseMs: number; backoffMaxMs?: number; prazoGlobalMs?: number; concorrenciaPorGrupo?: number; relogio?: Relogio; deveRetentar?: (erro: unknown) => boolean; sinal?: AbortSignal; aoFinalizar?: (metricas: MetricasColeta) => void; }`
  - `PoliticaExecucao`: `OpcoesColeta` sem `sinal`/`aoFinalizar`, com `relogio: Relogio` e `deveRetentar: (erro: unknown) => boolean` obrigatórios.
  - `TarefaNormalizada<T> { indice: number; id: string; executar: ...; prioridade: number; grupoNorm?: string; chaveNorm?: string; seguidores: Array<{ indice: number; id: string }>; }`
  - `PlanoExecucao<T> { totalTarefas: number; politica: PoliticaExecucao; lideres: TarefaNormalizada<T>[]; }`
- Classes de erro (subclasses de `Error` com `this.name` igual ao nome da classe): `ErroValidacao`, `ErroTimeout` (mensagem padrão `"Tempo limite excedido"`), `ErroAbortado` (mensagem padrão `"Operação abortada"`).
- Funções e constante:
  - `RELOGIO_PADRAO: Relogio` (usa `Date.now` e `setTimeout`/`clearTimeout`).
  - `normalizarChave(texto: string): string`: aplica `.normalize("NFC").trim().replace(/\s+/g, " ").toLowerCase()`.
  - `normalizarErro(erro: unknown): Error`: retorna o próprio `erro` se `instanceof Error`, senão `new Error(String(erro))`.
  - `prepararPlano<T>(tarefas: readonly TarefaEstacao<T>[], op: OpcoesColeta): PlanoExecucao<T>`:
    - Valida com `ErroValidacao`: `concorrencia` e `maxTentativas` inteiros `>= 1`; `timeoutMs` finito `> 0`; `backoffBaseMs` finito `>= 0`; `backoffMaxMs` se definido finito `>= 0`; `prazoGlobalMs` se definido finito `> 0`; `concorrenciaPorGrupo` se definido inteiro `>= 1`; cada tarefa com `id` string não vazia, `executar` função, `prioridade` finita (padrão `0`), `grupo` e `chaveIdempotencia` (se definidos) strings não vazias após `normalizarChave`.
    - Ordena todas as tarefas por: `prioridade` decrescente, `id` crescente lexicográfico (`a.id < b.id ? -1 : a.id > b.id ? 1 : 0`), `indice` original crescente.
    - **Coalescência**: tarefas com a mesma `chaveNorm` elegem como **líder** a primeira na ordem acima; as demais viram `seguidores` (`{ indice, id }`) desse líder e não entram em `lideres`.

### 2. `executor.ts`
Exporte:
- `MotivoEncerramento = null | "abort" | "prazo"`
- `ContextoExecucao { inicioMs: number; sinalGlobal: AbortSignal; motivoEncerramento: () => MotivoEncerramento; }`
- `DesfechoExecucao<T>`: união discriminada por `ok`:
  - `{ indice: number; id: string; ok: true; valor: T; tentativas: number; encerramentoGlobal: null }`
  - `{ indice: number; id: string; ok: false; erro: Error; tentativas: number; encerramentoGlobal: MotivoEncerramento }`
- `calcularBackoffMs(tentativa: number, baseMs: number, maxMs?: number): number`: `baseMs * 2^(tentativa - 1)` limitado superiormente por `maxMs` se definido.
- `executarTarefa<T>(tarefa: TarefaNormalizada<T>, pol: PoliticaExecucao, ctx: ContextoExecucao): Promise<DesfechoExecucao<T>>`:
  - Antes de cada tentativa, verifica encerramento global (`"abort"` prevalece sobre `"prazo"`, e `relogio.agora() >= inicioMs + prazoGlobalMs` dispara `"prazo"`).
  - Cada tentativa recebe `(tentativa, sinalTentativa)` (1-based) com `AbortController` próprio, abortado em timeout da tentativa (`ErroTimeout`) ou encerramento global; timers sempre limpos ao concluir/falhar; exceção síncrona ou rejeição tardia não deve vazar.
  - Em erro: se houve encerramento global ativo, prevalece o erro global (`ErroAbortado` ou `ErroTimeout`) com `encerramentoGlobal` correspondente; se o erro da tentativa for `ErroAbortado`, não retenta (`encerramentoGlobal: null`); se `tentativa >= maxTentativas` ou `deveRetentar(erro)` retornar falsy ou lançar exceção, preserva o erro original sem retentar.
  - Antes de aguardar backoff `delay = calcularBackoffMs(...)`, se `prazoGlobalMs !== undefined && relogio.agora() + delay >= inicioMs + prazoGlobalMs`, retorna imediatamente falha com `ErroTimeout` e `encerramentoGlobal: "prazo"` sem agendar o timer.

### 3. `agregador.ts`
Exporte:
- `ResultadoEstacao<T>`: `{ id: string; ok: true; valor: T; tentativas: number; reutilizado: boolean } | { id: string; ok: false; erro: Error; tentativas: number; reutilizado: boolean }`
- `RelatorioColeta<T> { resultados: ResultadoEstacao<T>[]; metricas: MetricasColeta; }`
- `consolidarResultados<T>(totalTarefas: number, lideres: readonly TarefaNormalizada<T>[], desfechos: readonly DesfechoExecucao<T>[], picoConcorrencia: number, aoFinalizar?: (metricas: MetricasColeta) => void): RelatorioColeta<T>`:
  - Valida integridade da junção (lança `ErroValidacao`): `totalTarefas` inteiro `>= 0`, `desfechos.length === lideres.length`, sem índices duplicados/inválidos/ausentes cobrindo exatamente `0..totalTarefas-1`.
  - Líder recebe `reutilizado: false`. Seguidores recebem `tentativas: 0`: se `desfecho.encerramentoGlobal !== null`, recebem `ok: false`, erro correspondente (`ErroAbortado` ou `ErroTimeout`) e `reutilizado: false`; caso contrário, herdam `ok` e `valor`/`erro` do líder com `reutilizado: true`.
  - Calcula `metricas` (`executadas` = itens com `tentativas > 0`, `reutilizadas` = itens com `reutilizado === true`, `picoConcorrencia = 0` se `totalTarefas === 0`) e chama `aoFinalizar` com uma **cópia isolada** das métricas, ignorando eventual exceção lançada pelo callback.

### 4. `coletor.ts`
- Reexporta `ErroAbortado`, `ErroTimeout`, `ErroValidacao` e os tipos `MetricasColeta`, `OpcoesColeta`, `Relogio`, `ResultadoEstacao`, `TarefaEstacao`.
- Exporta `async function coletarEstacoes<T>(tarefas: readonly TarefaEstacao<T>[], opcoes: OpcoesColeta): Promise<ResultadoEstacao<T>[]>`:
  - Valida via `prepararPlano` (rejeitando com `ErroValidacao` sem executar tarefas nem chamar `aoFinalizar`).
  - Se lista vazia ou `opcoes.sinal?.aborted`, consolida imediatamente (`ErroAbortado` com `tentativas: 0` e `reutilizado: false` para todas se pré-abortado).
  - Despacha líderes respeitando `concorrencia` e `concorrenciaPorGrupo` (pulando grupos saturados para evitar *head-of-line blocking*; tarefas sem grupo não têm limite por grupo; backoff mantém a vaga ocupada).
  - Gerencia `prazoGlobalMs` e `opcoes.sinal` (com precedência de `sinal` sobre `prazoGlobalMs`), cancelando timers globais ao finalizar, e retorna `consolidarResultados(...).resultados`.
