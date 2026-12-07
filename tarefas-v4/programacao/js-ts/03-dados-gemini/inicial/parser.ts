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

export function normalizarTexto(texto: string): string {
  throw new Error("Implemente a normalização de texto");
}

export function normalizarCodigo(codigo: string): string {
  throw new Error("Implemente a normalização de códigos");
}

export function validarOpcoes(opcoes?: OpcoesAnalise): OpcoesResolvidas {
  throw new Error("Implemente a validação das opções");
}

export function normalizarDisciplinas(disciplinas: Disciplina[]): Map<string, DisciplinaNormalizada> {
  throw new Error("Implemente a validação e o mapa da grade");
}

export function parsearHistoricoCsv(csv: string): RegistroHistorico[] {
  throw new Error("Implemente a leitura do histórico CSV");
}
