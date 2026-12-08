import { ErroAbortado, ErroTimeout, ErroValidacao, type MetricasColeta, type TarefaNormalizada } from "./normalizador.ts";
import type { DesfechoExecucao } from "./executor.ts";

export type ResultadoEstacao<T> =
  | { id: string; ok: true; valor: T; tentativas: number; reutilizado: boolean }
  | { id: string; ok: false; erro: Error; tentativas: number; reutilizado: boolean };
export interface RelatorioColeta<T> { resultados: ResultadoEstacao<T>[]; metricas: MetricasColeta; }

export function consolidarResultados<T>(
  totalTarefas: number,
  lideres: readonly TarefaNormalizada<T>[],
  desfechos: readonly DesfechoExecucao<T>[],
  picoConcorrencia: number,
  aoFinalizar?: (metricas: MetricasColeta) => void,
): RelatorioColeta<T> {
  if (!Number.isInteger(totalTarefas) || totalTarefas < 0) throw new ErroValidacao("totalTarefas inválido");
  if (desfechos.length !== lideres.length) throw new ErroValidacao("Quantidade de desfechos diverge dos líderes");
  const porIndice = new Map<number, DesfechoExecucao<T>>();
  for (const d of desfechos) {
    if (porIndice.has(d.indice)) throw new ErroValidacao(`Desfecho duplicado: ${d.indice}`);
    porIndice.set(d.indice, d);
  }

  const slots: Array<ResultadoEstacao<T> | undefined> = new Array(totalTarefas);
  const gravar = (idx: number, res: ResultadoEstacao<T>) => {
    if (!Number.isInteger(idx) || idx < 0 || idx >= totalTarefas || slots[idx] !== undefined) {
      throw new ErroValidacao(`Índice inválido ou duplicado: ${idx}`);
    }
    slots[idx] = res;
  };

  for (const lider of lideres) {
    const d = porIndice.get(lider.indice);
    if (!d) throw new ErroValidacao(`Desfecho ausente para líder ${lider.id}`);
    gravar(lider.indice, d.ok
      ? { id: lider.id, ok: true, valor: d.valor, tentativas: d.tentativas, reutilizado: false }
      : { id: lider.id, ok: false, erro: d.erro, tentativas: d.tentativas, reutilizado: false });
    for (const seg of lider.seguidores) {
      gravar(seg.indice, d.encerramentoGlobal !== null
        ? { id: seg.id, ok: false, erro: d.encerramentoGlobal === "abort" ? new ErroAbortado() : new ErroTimeout("Prazo global excedido"), tentativas: 0, reutilizado: false }
        : d.ok
          ? { id: seg.id, ok: true, valor: d.valor, tentativas: 0, reutilizado: true }
          : { id: seg.id, ok: false, erro: d.erro, tentativas: 0, reutilizado: true });
    }
  }

  const resultados: ResultadoEstacao<T>[] = new Array(totalTarefas);
  const metricas: MetricasColeta = {
    totalTarefas, executadas: 0, reutilizadas: 0, sucessos: 0, falhas: 0, tentativasTotais: 0,
    picoConcorrencia: totalTarefas === 0 ? 0 : picoConcorrencia,
  };
  for (let i = 0; i < totalTarefas; i += 1) {
    const r = slots[i];
    if (!r) throw new ErroValidacao(`Resultado ausente na posição ${i}`);
    resultados[i] = r;
    if (r.tentativas > 0) metricas.executadas += 1;
    if (r.reutilizado) metricas.reutilizadas += 1;
    if (r.ok) metricas.sucessos += 1; else metricas.falhas += 1;
    metricas.tentativasTotais += r.tentativas;
  }
  if (aoFinalizar) { try { aoFinalizar({ ...metricas }); } catch { /* ignora */ } }
  return { resultados, metricas };
}
