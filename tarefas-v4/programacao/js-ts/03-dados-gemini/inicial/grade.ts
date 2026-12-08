import type { Disciplina, ModoArredondamento, OpcoesAnalise, RegistroHistorico } from "./parser.ts";
import type { DisciplinaBloqueada } from "./grafo.ts";

export { ErroGrade } from "./parser.ts";
export type { Disciplina, RegistroHistorico, ModoArredondamento, OpcoesAnalise, CodigoErroGrade } from "./parser.ts";
export type { DisciplinaBloqueada } from "./grafo.ts";

export interface CrSemestre { semestre: string; cr: number; }
export interface RelatorioGrade {
  creditosConcluidos: number; creditosObrigatoriosPendentes: number; cr: number | null;
  crPorSemestre: CrSemestre[]; elegiveis: string[]; bloqueadas: DisciplinaBloqueada[];
  semestresMinimosRestantes: number; planoProximoSemestre: string[];
}

export function calcularCrExato(
  itens: Array<{ nota: number; creditos: number }>,
  modo: ModoArredondamento = "meio-para-cima",
): number | null {
  throw new Error("Implemente o CR exato");
}

export function analisarGrade(
  disciplinas: Disciplina[],
  historico: RegistroHistorico[] | string,
  opcoes?: OpcoesAnalise,
): RelatorioGrade {
  throw new Error("Implemente a análise e o plano");
}
