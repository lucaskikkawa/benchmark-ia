export interface Disciplina {
  codigo: string;
  nome: string;
  creditos: number;
  prerequisitos: string[];
  obrigatoria: boolean;
}

export interface RegistroHistorico {
  codigo: string;
  semestre: string;
  nota: number | null;
  status: "aprovado" | "reprovado" | "trancado" | "cursando";
}

export interface DisciplinaBloqueada {
  codigo: string;
  faltando: string[];
}

export interface RelatorioGrade {
  creditosConcluidos: number;
  creditosObrigatoriosPendentes: number;
  cr: number | null;
  elegiveis: string[];
  bloqueadas: DisciplinaBloqueada[];
  semestresMinimosRestantes: number;
}

export class ErroGrade extends Error {
  constructor(mensagem: string) {
    super(mensagem);
    this.name = "ErroGrade";
  }
}

function cmpLex(a: string, b: string): number {
  return a < b ? -1 : a > b ? 1 : 0;
}

function detectarCiclo(porCodigo: Map<string, Disciplina>): void {
  // 0 = não visitado, 1 = visitando, 2 = visitado
  const estado = new Map<string, number>();

  const dfs = (codigo: string): void => {
    estado.set(codigo, 1);
    const disc = porCodigo.get(codigo)!;
    for (const pre of disc.prerequisitos) {
      const st = estado.get(pre) ?? 0;
      if (st === 1) {
        throw new ErroGrade(`Ciclo de pré-requisitos detectado envolvendo '${pre}'`);
      }
      if (st === 0) {
        dfs(pre);
      }
    }
    estado.set(codigo, 2);
  };

  for (const codigo of porCodigo.keys()) {
    if ((estado.get(codigo) ?? 0) === 0) {
      dfs(codigo);
    }
  }
}

export function analisarGrade(
  disciplinas: Disciplina[],
  historico: RegistroHistorico[],
): RelatorioGrade {
  const porCodigo = new Map<string, Disciplina>();
  for (const d of disciplinas) {
    if (typeof d.codigo !== "string" || d.codigo.trim().length === 0) {
      throw new ErroGrade("Código de disciplina inválido");
    }
    if (porCodigo.has(d.codigo)) {
      throw new ErroGrade(`Disciplina duplicada: ${d.codigo}`);
    }
    if (!Number.isInteger(d.creditos) || d.creditos < 1) {
      throw new ErroGrade(`Créditos inválidos para ${d.codigo}`);
    }
    porCodigo.set(d.codigo, d);
  }

  for (const d of disciplinas) {
    for (const pre of d.prerequisitos) {
      if (!porCodigo.has(pre)) {
        throw new ErroGrade(`Pré-requisito inexistente '${pre}' em '${d.codigo}'`);
      }
    }
  }

  detectarCiclo(porCodigo);

  const concluidas = new Set<string>();
  const cursandoBruto = new Set<string>();
  let somaPonderada = 0;
  let somaCreditosCr = 0;

  for (const reg of historico) {
    const disc = porCodigo.get(reg.codigo);
    if (!disc) {
      throw new ErroGrade(`Disciplina '${reg.codigo}' do histórico não existe na grade`);
    }
    if (reg.status === "aprovado" || reg.status === "reprovado") {
      if (typeof reg.nota !== "number" || !Number.isFinite(reg.nota) || reg.nota < 0 || reg.nota > 10) {
        throw new ErroGrade(`Nota inválida no histórico de '${reg.codigo}'`);
      }
      somaPonderada += reg.nota * disc.creditos;
      somaCreditosCr += disc.creditos;
      if (reg.status === "aprovado") {
        concluidas.add(reg.codigo);
      }
    } else if (reg.status === "cursando") {
      cursandoBruto.add(reg.codigo);
    }
  }

  const cursando = new Set<string>();
  for (const c of cursandoBruto) {
    if (!concluidas.has(c)) {
      cursando.add(c);
    }
  }

  let creditosConcluidos = 0;
  let creditosObrigatoriosPendentes = 0;
  const elegiveis: string[] = [];
  const bloqueadas: DisciplinaBloqueada[] = [];

  for (const d of disciplinas) {
    if (concluidas.has(d.codigo)) {
      creditosConcluidos += d.creditos;
      continue;
    }
    if (d.obrigatoria) {
      creditosObrigatoriosPendentes += d.creditos;
    }
    if (cursando.has(d.codigo)) {
      continue;
    }
    const faltandoSet = new Set<string>();
    for (const pre of d.prerequisitos) {
      if (!concluidas.has(pre)) {
        faltandoSet.add(pre);
      }
    }
    if (faltandoSet.size === 0) {
      elegiveis.push(d.codigo);
    } else {
      bloqueadas.push({
        codigo: d.codigo,
        faltando: Array.from(faltandoSet).sort(cmpLex),
      });
    }
  }

  elegiveis.sort(cmpLex);
  bloqueadas.sort((a, b) => cmpLex(a.codigo, b.codigo));

  // Subconjunto U: obrigatórias não concluídas + seus pré-requisitos não concluídos
  const conjuntoU = new Set<string>();
  const visitadas = new Set<string>();
  const coletarU = (codigo: string): void => {
    if (visitadas.has(codigo)) return;
    visitadas.add(codigo);
    if (!concluidas.has(codigo)) {
      conjuntoU.add(codigo);
    }
    const d = porCodigo.get(codigo)!;
    for (const pre of d.prerequisitos) {
      coletarU(pre);
    }
  };
  for (const d of disciplinas) {
    if (d.obrigatoria && !concluidas.has(d.codigo)) {
      coletarU(d.codigo);
    }
  }

  const memoProf = new Map<string, number>();
  const profundidade = (codigo: string): number => {
    const cached = memoProf.get(codigo);
    if (cached !== undefined) return cached;
    const d = porCodigo.get(codigo)!;
    let maxPre = 0;
    for (const pre of d.prerequisitos) {
      if (conjuntoU.has(pre)) {
        maxPre = Math.max(maxPre, profundidade(pre));
      }
    }
    const res = 1 + maxPre;
    memoProf.set(codigo, res);
    return res;
  };

  let semestresMinimosRestantes = 0;
  for (const c of conjuntoU) {
    semestresMinimosRestantes = Math.max(semestresMinimosRestantes, profundidade(c));
  }

  const cr = somaCreditosCr > 0 ? Math.round((somaPonderada / somaCreditosCr) * 100) / 100 : null;

  return {
    creditosConcluidos,
    creditosObrigatoriosPendentes,
    cr,
    elegiveis,
    bloqueadas,
    semestresMinimosRestantes,
  };
}
