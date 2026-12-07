import { ErroGrade, type DisciplinaNormalizada } from "./parser.ts";

export interface DisciplinaBloqueada { codigo: string; faltando: string[]; creditosFaltantes: number; }
export interface GrafoValidado { ordemTopologica: string[]; dependentes: Map<string, string[]>; }
export interface AnaliseGrafo {
  ordemTopologica: string[]; elegiveis: string[]; bloqueadas: DisciplinaBloqueada[];
  conjuntoU: Set<string>; alturaCritica: Map<string, number>;
  dependentesDiretosNaoConcluidos: Map<string, number>; semestresMinimosRestantes: number;
}

export function cmpLex(a: string, b: string): number {
  return a < b ? -1 : a > b ? 1 : 0;
}

export function validarGrafo(mapa: Map<string, DisciplinaNormalizada>): GrafoValidado {
  const dependentes = new Map<string, string[]>(), grauEntrada = new Map<string, number>();
  for (const [cod, d] of mapa.entries()) { dependentes.set(cod, []); grauEntrada.set(cod, d.prerequisitos.length); }
  for (const [cod, d] of mapa.entries()) {
    for (const pre of d.prerequisitos) {
      if (!mapa.has(pre)) throw new ErroGrade(`Pré-requisito inexistente '${pre}'`, "PREREQUISITO_INEXISTENTE");
      dependentes.get(pre)!.push(cod);
    }
  }
  const fila: string[] = [];
  for (const [cod, g] of grauEntrada.entries()) if (g === 0) fila.push(cod);
  const ordemTopologica: string[] = [];
  for (let head = 0; head < fila.length; head += 1) {
    const atual = fila[head];
    ordemTopologica.push(atual);
    for (const dep of dependentes.get(atual)!) {
      const ng = grauEntrada.get(dep)! - 1;
      grauEntrada.set(dep, ng);
      if (ng === 0) fila.push(dep);
    }
  }
  if (ordemTopologica.length !== mapa.size) throw new ErroGrade("Ciclo de pré-requisitos", "CICLO_PREREQUISITOS");
  return { ordemTopologica, dependentes };
}

export function analisarGrafo(
  mapa: Map<string, DisciplinaNormalizada>,
  grafo: GrafoValidado,
  concluidas: Set<string>,
  cursando: Set<string>,
  creditosConcluidos: number,
): AnaliseGrafo {
  const elegiveis: string[] = [];
  const bloqueadas: DisciplinaBloqueada[] = [];
  for (const d of mapa.values()) {
    if (concluidas.has(d.codigo) || cursando.has(d.codigo)) continue;
    const faltando = d.prerequisitos.filter((p) => !concluidas.has(p));
    const creditosFaltantes = Math.max(0, d.minCreditos - creditosConcluidos);
    if (faltando.length === 0 && creditosFaltantes === 0) elegiveis.push(d.codigo);
    else { faltando.sort(cmpLex); bloqueadas.push({ codigo: d.codigo, faltando, creditosFaltantes }); }
  }
  elegiveis.sort(cmpLex);
  bloqueadas.sort((a, b) => cmpLex(a.codigo, b.codigo));

  const conjuntoU = new Set<string>(), visitadas = new Set<string>(), pilha: string[] = [];
  for (const d of mapa.values()) if (d.obrigatoria && !concluidas.has(d.codigo)) pilha.push(d.codigo);
  while (pilha.length > 0) {
    const atual = pilha.pop()!;
    if (visitadas.has(atual)) continue;
    visitadas.add(atual);
    if (!concluidas.has(atual)) conjuntoU.add(atual);
    for (const pre of mapa.get(atual)!.prerequisitos) if (!visitadas.has(pre)) pilha.push(pre);
  }

  const prof = new Map<string, number>();
  let semestresMinimosRestantes = 0;
  for (const cod of grafo.ordemTopologica) {
    if (!conjuntoU.has(cod)) continue;
    let maxPre = 0;
    for (const pre of mapa.get(cod)!.prerequisitos) maxPre = Math.max(maxPre, prof.get(pre) ?? 0);
    const v = 1 + maxPre;
    prof.set(cod, v);
    if (v > semestresMinimosRestantes) semestresMinimosRestantes = v;
  }

  const alturaCritica = new Map<string, number>();
  for (let i = grafo.ordemTopologica.length - 1; i >= 0; i -= 1) {
    const cod = grafo.ordemTopologica[i];
    if (!conjuntoU.has(cod)) continue;
    let maxDep = 0;
    for (const dep of grafo.dependentes.get(cod)!) maxDep = Math.max(maxDep, alturaCritica.get(dep) ?? 0);
    alturaCritica.set(cod, 1 + maxDep);
  }

  const dependentesDiretosNaoConcluidos = new Map<string, number>();
  for (const cod of elegiveis) {
    let c = 0;
    for (const dep of grafo.dependentes.get(cod)!) if (!concluidas.has(dep)) c += 1;
    dependentesDiretosNaoConcluidos.set(cod, c);
  }

  return {
    ordemTopologica: grafo.ordemTopologica, elegiveis, bloqueadas, conjuntoU,
    alturaCritica, dependentesDiretosNaoConcluidos, semestresMinimosRestantes,
  };
}
