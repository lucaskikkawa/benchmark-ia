import type { DisciplinaNormalizada } from "./parser.ts";

export interface DisciplinaBloqueada { codigo: string; faltando: string[]; creditosFaltantes: number; }
export interface GrafoValidado { ordemTopologica: string[]; dependentes: Map<string, string[]>; }
export interface AnaliseGrafo {
  ordemTopologica: string[]; elegiveis: string[]; bloqueadas: DisciplinaBloqueada[];
  conjuntoU: Set<string>; alturaCritica: Map<string, number>;
  dependentesDiretosNaoConcluidos: Map<string, number>; semestresMinimosRestantes: number;
}

export function cmpLex(a: string, b: string): number {
  throw new Error("Implemente a comparação lexicográfica");
}

export function validarGrafo(mapa: Map<string, DisciplinaNormalizada>): GrafoValidado {
  throw new Error("Implemente a validação e a ordem topológica");
}

export function analisarGrafo(
  mapa: Map<string, DisciplinaNormalizada>,
  grafo: GrafoValidado,
  concluidas: Set<string>,
  cursando: Set<string>,
  creditosConcluidos: number,
): AnaliseGrafo {
  throw new Error("Implemente a análise de viabilidade e caminhos");
}
