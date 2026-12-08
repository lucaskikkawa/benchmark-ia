import { ErroAbortado, ErroTimeout, normalizarErro, type PoliticaExecucao, type TarefaNormalizada } from "./normalizador.ts";

export type MotivoEncerramento = null | "abort" | "prazo";
export interface ContextoExecucao {
  inicioMs: number; sinalGlobal: AbortSignal; motivoEncerramento: () => MotivoEncerramento;
}
export type DesfechoExecucao<T> =
  | { indice: number; id: string; ok: true; valor: T; tentativas: number; encerramentoGlobal: null }
  | { indice: number; id: string; ok: false; erro: Error; tentativas: number; encerramentoGlobal: MotivoEncerramento };

export const calcularBackoffMs = (tentativa: number, baseMs: number, maxMs?: number): number => {
  const bruto = baseMs * (2 ** (tentativa - 1));
  return maxMs !== undefined ? Math.min(bruto, maxMs) : bruto;
};

function motivoAtivo(pol: PoliticaExecucao, ctx: ContextoExecucao): MotivoEncerramento {
  const m = ctx.motivoEncerramento();
  if (m === "abort" || (ctx.sinalGlobal.aborted && m !== "prazo")) return "abort";
  if (m === "prazo" || (pol.prazoGlobalMs !== undefined && pol.relogio.agora() >= ctx.inicioMs + pol.prazoGlobalMs)) return "prazo";
  return null;
}

const erroGlobal = (m: "abort" | "prazo"): Error =>
  m === "abort" ? new ErroAbortado() : new ErroTimeout("Prazo global excedido");

function esperarBackoff(ms: number, pol: PoliticaExecucao, ctx: ContextoExecucao): Promise<void> {
  if (ms <= 0) return Promise.resolve();
  return new Promise<void>((resolve, reject) => {
    let fim = false;
    let cancelar: (() => void) | null = null;
    const onAbort = () => { if (!fim) { fim = true; cancelar?.(); reject(erroGlobal(motivoAtivo(pol, ctx) ?? "abort")); } };
    ctx.sinalGlobal.addEventListener("abort", onAbort, { once: true });
    cancelar = pol.relogio.agendar(ms, () => {
      if (!fim) { fim = true; ctx.sinalGlobal.removeEventListener("abort", onAbort); resolve(); }
    });
  });
}

function executarTentativa<T>(
  tarefa: TarefaNormalizada<T>, tentativa: number, pol: PoliticaExecucao, ctx: ContextoExecucao,
): Promise<T> {
  return new Promise<T>((resolve, reject) => {
    let fim = false;
    let cancelar: (() => void) | null = null;
    const ac = new AbortController();
    const limpar = () => { cancelar?.(); cancelar = null; ctx.sinalGlobal.removeEventListener("abort", onGlobal); };
    const falhar = (erro: Error, abortar: boolean) => {
      if (fim) return;
      fim = true; limpar();
      if (abortar) ac.abort(erro);
      reject(erro);
    };
    const onGlobal = () => falhar(erroGlobal(motivoAtivo(pol, ctx) ?? "abort"), true);
    ctx.sinalGlobal.addEventListener("abort", onGlobal, { once: true });
    cancelar = pol.relogio.agendar(pol.timeoutMs, () => falhar(new ErroTimeout(`Timeout em ${tarefa.id}`), true));
    try {
      Promise.resolve(tarefa.executar(tentativa, ac.signal)).then(
        (v) => { if (!fim) { fim = true; limpar(); resolve(v); } },
        (err) => falhar(normalizarErro(err), false),
      );
    } catch (err) { falhar(normalizarErro(err), false); }
  });
}

function podeRetentar(pol: PoliticaExecucao, tentativa: number, erro: Error): boolean {
  if (tentativa >= pol.maxTentativas) return false;
  try { return Boolean(pol.deveRetentar(erro)); } catch { return false; }
}

export async function executarTarefa<T>(
  tarefa: TarefaNormalizada<T>, pol: PoliticaExecucao, ctx: ContextoExecucao,
): Promise<DesfechoExecucao<T>> {
  const falha = (erro: Error, tentativas: number, encerramentoGlobal: MotivoEncerramento): DesfechoExecucao<T> =>
    ({ indice: tarefa.indice, id: tarefa.id, ok: false, erro, tentativas, encerramentoGlobal });

  for (let tentativa = 1; tentativa <= pol.maxTentativas; tentativa += 1) {
    const mAntes = motivoAtivo(pol, ctx);
    if (mAntes) return falha(erroGlobal(mAntes), tentativa - 1, mAntes);
    try {
      const valor = await executarTentativa(tarefa, tentativa, pol, ctx);
      return { indice: tarefa.indice, id: tarefa.id, ok: true, valor, tentativas: tentativa, encerramentoGlobal: null };
    } catch (bruto) {
      const erro = normalizarErro(bruto);
      const mErro = motivoAtivo(pol, ctx);
      if (mErro) return falha(erroGlobal(mErro), tentativa, mErro);
      if (erro instanceof ErroAbortado) return falha(new ErroAbortado(erro.message), tentativa, null);
      if (!podeRetentar(pol, tentativa, erro)) return falha(erro, tentativa, null);

      const delay = calcularBackoffMs(tentativa, pol.backoffBaseMs, pol.backoffMaxMs);
      if (pol.prazoGlobalMs !== undefined && pol.relogio.agora() + delay >= ctx.inicioMs + pol.prazoGlobalMs) {
        return falha(new ErroTimeout("Backoff excederia o prazo global"), tentativa, "prazo");
      }
      try { await esperarBackoff(delay, pol, ctx); }
      catch (e) {
        const mPos = motivoAtivo(pol, ctx) ?? (e instanceof ErroAbortado ? "abort" : "prazo");
        return falha(erroGlobal(mPos), tentativa, mPos);
      }
    }
  }
  return falha(new Error("Falha inesperada"), 0, null);
}
