export interface Disciplina {
  codigo: string; nome: string; creditos: number; prerequisitos: string[]; obrigatoria: boolean; minCreditos?: number;
}
export interface DisciplinaNormalizada extends Disciplina { minCreditos: number; }
export interface RegistroHistorico {
  codigo: string; semestre: string; nota: number | null; status: "aprovado" | "reprovado" | "trancado" | "cursando";
}
export type ModoArredondamento = "meio-para-cima" | "bancario";
export interface OpcoesAnalise {
  maxCreditosSemestre?: number; arredondamento?: ModoArredondamento; notaMinimaAprovacao?: number;
}
export interface OpcoesResolvidas extends OpcoesAnalise { arredondamento: ModoArredondamento; }
export type CodigoErroGrade =
  | "OPCOES_INVALIDAS" | "DISCIPLINA_INVALIDA" | "CODIGO_DUPLICADO"
  | "PREREQUISITO_INEXISTENTE" | "CICLO_PREREQUISITOS" | "HISTORICO_INVALIDO";

export class ErroGrade extends Error {
  readonly codigo: CodigoErroGrade;
  constructor(mensagem: string, codigo: CodigoErroGrade = "DISCIPLINA_INVALIDA") {
    super(mensagem); this.name = "ErroGrade"; this.codigo = codigo;
  }
}
const NUMERO_CSV_RE = /^[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?$/;
export const normalizarTexto = (texto: string): string => texto.normalize("NFC").trim().replace(/\s+/g, " ");
export const normalizarCodigo = (codigo: string): string => normalizarTexto(codigo).toUpperCase();

export function validarOpcoes(opcoes?: OpcoesAnalise): OpcoesResolvidas {
  const max = opcoes?.maxCreditosSemestre;
  if (max !== undefined && (typeof max !== "number" || !Number.isInteger(max) || max < 1)) throw new ErroGrade("maxCreditosSemestre inválido", "OPCOES_INVALIDAS");
  const { arredondamento = "meio-para-cima" } = opcoes ?? {};
  if (arredondamento !== "meio-para-cima" && arredondamento !== "bancario") throw new ErroGrade("arredondamento inválido", "OPCOES_INVALIDAS");
  const notaMin = opcoes?.notaMinimaAprovacao;
  if (notaMin !== undefined && (typeof notaMin !== "number" || !Number.isFinite(notaMin) || notaMin < 0 || notaMin > 10)) throw new ErroGrade("notaMinimaAprovacao inválida", "OPCOES_INVALIDAS");
  return { maxCreditosSemestre: max, arredondamento, notaMinimaAprovacao: notaMin };
}

export function normalizarDisciplinas(disciplinas: Disciplina[]): Map<string, DisciplinaNormalizada> {
  if (!Array.isArray(disciplinas)) throw new ErroGrade("Lista inválida", "DISCIPLINA_INVALIDA");
  const preparadas: DisciplinaNormalizada[] = disciplinas.map((d) => {
    if (!d || typeof d.codigo !== "string" || typeof d.nome !== "string" || typeof d.obrigatoria !== "boolean") throw new ErroGrade("Disciplina inválida", "DISCIPLINA_INVALIDA");
    const codigo = normalizarCodigo(d.codigo), nome = normalizarTexto(d.nome);
    if (!codigo || !nome) throw new ErroGrade("Código ou nome vazio", "DISCIPLINA_INVALIDA");
    if (typeof d.creditos !== "number" || !Number.isInteger(d.creditos) || d.creditos < 1) throw new ErroGrade("Créditos inválidos", "DISCIPLINA_INVALIDA");
    if (d.minCreditos !== undefined && (typeof d.minCreditos !== "number" || !Number.isInteger(d.minCreditos) || d.minCreditos < 0)) throw new ErroGrade("minCreditos inválido", "DISCIPLINA_INVALIDA");
    if (!Array.isArray(d.prerequisitos)) throw new ErroGrade("prerequisitos inválido", "DISCIPLINA_INVALIDA");
    const preSet = new Set<string>();
    for (const p of d.prerequisitos) {
      if (typeof p !== "string") throw new ErroGrade("Pré-requisito inválido", "DISCIPLINA_INVALIDA");
      const pNorm = normalizarCodigo(p);
      if (!pNorm) throw new ErroGrade("Pré-requisito vazio", "DISCIPLINA_INVALIDA");
      preSet.add(pNorm);
    }
    return { codigo, nome, creditos: d.creditos, obrigatoria: d.obrigatoria, minCreditos: d.minCreditos ?? 0, prerequisitos: Array.from(preSet) };
  });
  const mapa = new Map<string, DisciplinaNormalizada>();
  for (const d of preparadas) {
    if (mapa.has(d.codigo)) throw new ErroGrade(`Duplicado: ${d.codigo}`, "CODIGO_DUPLICADO");
    mapa.set(d.codigo, d);
  }
  return mapa;
}

export function parsearHistoricoCsv(csv: string): RegistroHistorico[] {
  const dados = csv.replace(/^\uFEFF/, "");
  const texto = dados.endsWith("\n") ? dados : dados + "\n";
  // Cada campo termina em vírgula ou fim de registro. Aspas citadas podem conter ambos.
  const campo = /(?:"((?:[^"]|"")*)"|([^",\r\n]*))(,|\r?\n)/gy;
  const linhas: string[][] = [];
  let linha: string[] = [];
  let ultimaNaoVazia = 0;
  while (campo.lastIndex < texto.length) {
    const encontrado = campo.exec(texto);
    if (encontrado === null) throw new ErroGrade("Campo CSV malformado", "HISTORICO_INVALIDO");
    const [bruto, citado, simples, separador] = encontrado;
    const vazia = linha.length === 0 && bruto === separador;
    linha.push(citado === undefined ? simples : citado.replaceAll('""', '"'));
    if (separador !== ",") {
      linhas.push(linha);
      if (!vazia) ultimaNaoVazia = linhas.length;
      linha = [];
    }
  }
  linhas.length = ultimaNaoVazia;

  if (linhas.length === 0) throw new ErroGrade("CSV sem cabeçalho", "HISTORICO_INVALIDO");
  const cab = linhas[0].map((c) => c.trim());
  if (cab.length !== 4 || cab[0] !== "codigo" || cab[1] !== "semestre" || cab[2] !== "nota" || cab[3] !== "status") {
    throw new ErroGrade("Cabeçalho CSV inválido", "HISTORICO_INVALIDO");
  }
  return linhas.slice(1).map((cols) => {
    if (cols.length !== 4) throw new ErroGrade("Linha CSV sem 4 colunas", "HISTORICO_INVALIDO");
    const nb = cols[2].trim();
    let nota: number | null = null;
    if (nb.length > 0) {
      if (!NUMERO_CSV_RE.test(nb)) throw new ErroGrade("Nota CSV malformada", "HISTORICO_INVALIDO");
      const n = Number(nb);
      if (!Number.isFinite(n)) throw new ErroGrade("Nota CSV não finita", "HISTORICO_INVALIDO");
      nota = n;
    }
    return { codigo: cols[0], semestre: cols[1].trim(), nota, status: cols[3].trim() as RegistroHistorico["status"] };
  });
}
