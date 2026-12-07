import {
  ErroAbortado, ErroTimeout, ErroValidacao, prepararPlano,
  type MetricasColeta, type OpcoesColeta, type Relogio, type TarefaEstacao, type TarefaNormalizada,
} from "./normalizador.ts";
import { executarTarefa, type DesfechoExecucao, type MotivoEncerramento } from "./executor.ts";
import { consolidarResultados, type ResultadoEstacao } from "./agregador.ts";

export { ErroAbortado, ErroTimeout, ErroValidacao };
export type { MetricasColeta, OpcoesColeta, Relogio, ResultadoEstacao, TarefaEstacao };

export async function coletarEstacoes<T>(
  tarefas: readonly TarefaEstacao<T>[], opcoes: OpcoesColeta,
): Promise<ResultadoEstacao<T>[]> {
  const plano = prepararPlano(tarefas, opcoes);
  if (plano.totalTarefas === 0 || opcoes.sinal?.aborted) {
    const pre: DesfechoExecucao<T>[] = plano.lideres.map((l) => ({
      indice: l.indice, id: l.id, ok: false, erro: new ErroAbortado(), tentativas: 0, encerramentoGlobal: "abort",
    }));
    return consolidarResultados(plano.totalTarefas, plano.lideres, pre, 0, opcoes.aoFinalizar).resultados;
  }

  const { politica, lideres } = plano;
  const acGlobal = new AbortController();
  const pendentes: TarefaNormalizada<T>[] = [...lideres];
  const ativosGrupo = new Map<string, number>();
  const desfechos: DesfechoExecucao<T>[] = [];
  let motivo: MotivoEncerramento = null;
  let cancelarGlobal: (() => void) | null = null;
  let emVoo = 0, pico = 0;

  const ctx = { inicioMs: politica.relogio.agora(), sinalGlobal: acGlobal.signal, motivoEncerramento: () => motivo };
  const limiteGrupo = politica.concorrenciaPorGrupo;

  return new Promise<ResultadoEstacao<T>[]>((resolve) => {
    let resolvida = false;
    const limpar = () => { cancelarGlobal?.(); cancelarGlobal = null; opcoes.sinal?.removeEventListener("abort", onAbort); };
    const verificarFim = () => {
      if (!resolvida && desfechos.length === lideres.length) {
        resolvida = true; limpar();
        resolve(consolidarResultados(plano.totalTarefas, lideres, desfechos, pico, opcoes.aoFinalizar).resultados);
      }
    };
    const encerrar = (m: "abort" | "prazo") => {
      if (motivo !== null) return;
      motivo = m; limpar(); acGlobal.abort();
      while (pendentes.length > 0) {
        const it = pendentes.shift()!;
        const erro = m === "abort" ? new ErroAbortado() : new ErroTimeout("Prazo global excedido");
        desfechos.push({ indice: it.indice, id: it.id, ok: false, erro, tentativas: 0, encerramentoGlobal: m });
      }
      verificarFim();
    };
    const onAbort = () => encerrar("abort");
    opcoes.sinal?.addEventListener("abort", onAbort, { once: true });
    if (politica.prazoGlobalMs !== undefined) {
      cancelarGlobal = politica.relogio.agendar(politica.prazoGlobalMs, () => {
        cancelarGlobal = null; encerrar(opcoes.sinal?.aborted ? "abort" : "prazo");
      });
    }
    const despachar = () => {
      while (motivo === null && emVoo < politica.concorrencia && pendentes.length > 0) {
        const idx = limiteGrupo === undefined ? 0 : pendentes.findIndex((t) => !t.grupoNorm || (ativosGrupo.get(t.grupoNorm) ?? 0) < limiteGrupo);
        if (idx < 0) break;
        const item = pendentes.splice(idx, 1)[0];
        emVoo += 1;
        if (emVoo > pico) pico = emVoo;
        if (item.grupoNorm) ativosGrupo.set(item.grupoNorm, (ativosGrupo.get(item.grupoNorm) ?? 0) + 1);
        executarTarefa(item, politica, ctx).then((d) => {
          desfechos.push(d); emVoo -= 1;
          if (item.grupoNorm) ativosGrupo.set(item.grupoNorm, (ativosGrupo.get(item.grupoNorm) ?? 1) - 1);
          verificarFim(); despachar();
        });
      }
    };
    despachar();
  });
}
