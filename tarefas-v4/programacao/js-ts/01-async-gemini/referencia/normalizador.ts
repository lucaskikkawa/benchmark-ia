export interface Relogio {
  agora(): number;
  agendar(ms: number, fn: () => void): () => void;
}
export interface TarefaEstacao<T> {
  id: string; executar: (tentativa: number, sinal?: AbortSignal) => Promise<T>;
  prioridade?: number; grupo?: string; chaveIdempotencia?: string;
}
export interface MetricasColeta {
  totalTarefas: number; executadas: number; reutilizadas: number;
  sucessos: number; falhas: number; tentativasTotais: number; picoConcorrencia: number;
}
export interface OpcoesColeta {
  concorrencia: number; timeoutMs: number; maxTentativas: number; backoffBaseMs: number;
  backoffMaxMs?: number; prazoGlobalMs?: number; concorrenciaPorGrupo?: number;
  relogio?: Relogio; deveRetentar?: (erro: unknown) => boolean;
  sinal?: AbortSignal; aoFinalizar?: (metricas: MetricasColeta) => void;
}
export type PoliticaExecucao = Omit<OpcoesColeta, "relogio" | "deveRetentar" | "sinal" | "aoFinalizar"> & {
  relogio: Relogio; deveRetentar: (erro: unknown) => boolean;
};
export interface TarefaNormalizada<T> {
  indice: number; id: string; executar: (tentativa: number, sinal?: AbortSignal) => Promise<T>;
  prioridade: number; grupoNorm?: string; chaveNorm?: string;
  seguidores: Array<{ indice: number; id: string }>;
}
export interface PlanoExecucao<T> {
  totalTarefas: number; politica: PoliticaExecucao; lideres: TarefaNormalizada<T>[];
}

export class ErroValidacao extends Error { constructor(msg: string) { super(msg); this.name = "ErroValidacao"; } }
export class ErroTimeout extends Error { constructor(msg = "Tempo limite excedido") { super(msg); this.name = "ErroTimeout"; } }
export class ErroAbortado extends Error { constructor(msg = "Operação abortada") { super(msg); this.name = "ErroAbortado"; } }

export const RELOGIO_PADRAO: Relogio = {
  agora: () => Date.now(),
  agendar: (ms, fn) => { const h = setTimeout(fn, ms); return () => clearTimeout(h); },
};
export const normalizarChave = (texto: string): string =>
  texto.normalize("NFC").trim().replace(/\s+/g, " ").toLowerCase();
export const normalizarErro = (erro: unknown): Error =>
  erro instanceof Error ? erro : new Error(String(erro));

const exigir = (ok: boolean, msg: string) => { if (!ok) throw new ErroValidacao(msg); };
const ehNum = (v: unknown, min: number, estrito = false): boolean =>
  typeof v === "number" && Number.isFinite(v) && (estrito ? v > min : v >= min);
const ehIntPos = (v: unknown): boolean => Number.isInteger(v) && (v as number) >= 1;

function normCampo(val: unknown, nome: string, id: string): string | undefined {
  if (val === undefined) return undefined;
  exigir(typeof val === "string", `${nome} inválido em ${id}`);
  const norm = normalizarChave(val as string);
  exigir(norm.length > 0, `${nome} vazio em ${id}`);
  return norm;
}

export function prepararPlano<T>(tarefas: readonly TarefaEstacao<T>[], op: OpcoesColeta): PlanoExecucao<T> {
  exigir(ehIntPos(op.concorrencia), "concorrencia inválida");
  exigir(ehNum(op.timeoutMs, 0, true), "timeoutMs inválido");
  exigir(ehIntPos(op.maxTentativas), "maxTentativas inválido");
  exigir(ehNum(op.backoffBaseMs, 0), "backoffBaseMs inválido");
  exigir(op.backoffMaxMs === undefined || ehNum(op.backoffMaxMs, 0), "backoffMaxMs inválido");
  exigir(op.prazoGlobalMs === undefined || ehNum(op.prazoGlobalMs, 0, true), "prazoGlobalMs inválido");
  exigir(op.concorrenciaPorGrupo === undefined || ehIntPos(op.concorrenciaPorGrupo), "concorrenciaPorGrupo inválido");

  const itens: TarefaNormalizada<T>[] = tarefas.map((t, indice) => {
    exigir(typeof t.id === "string" && t.id.length > 0, `id inválido na posição ${indice}`);
    exigir(typeof t.executar === "function", `executar inválido em ${t.id}`);
    exigir(t.prioridade === undefined || (typeof t.prioridade === "number" && Number.isFinite(t.prioridade)), `prioridade inválida em ${t.id}`);
    return {
      indice, id: t.id, executar: t.executar, prioridade: t.prioridade ?? 0,
      grupoNorm: normCampo(t.grupo, "grupo", t.id), chaveNorm: normCampo(t.chaveIdempotencia, "chaveIdempotencia", t.id),
      seguidores: [],
    };
  });
  itens.sort((a, b) => (b.prioridade - a.prioridade) || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0) || (a.indice - b.indice));

  const porChave = new Map<string, TarefaNormalizada<T>>();
  const lideres: TarefaNormalizada<T>[] = [];
  for (const item of itens) {
    if (item.chaveNorm !== undefined) {
      const lider = porChave.get(item.chaveNorm);
      if (lider) { lider.seguidores.push({ indice: item.indice, id: item.id }); continue; }
      porChave.set(item.chaveNorm, item);
    }
    lideres.push(item);
  }
  const { sinal: _s, aoFinalizar: _a, ...resto } = op;
  return {
    totalTarefas: tarefas.length,
    politica: { ...resto, relogio: op.relogio ?? RELOGIO_PADRAO, deveRetentar: op.deveRetentar ?? (() => true) },
    lideres,
  };
}
