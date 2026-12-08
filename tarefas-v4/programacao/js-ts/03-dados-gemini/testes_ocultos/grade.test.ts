import test from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

import {
  normalizarTexto,
  normalizarCodigo,
  validarOpcoes,
  normalizarDisciplinas,
  parsearHistoricoCsv,
  ErroGrade,
  type Disciplina,
  type DisciplinaNormalizada,
  type RegistroHistorico,
} from "../parser.ts";
import { validarGrafo, analisarGrafo } from "../grafo.ts";
import { analisarGrade, calcularCrExato } from "../grade.ts";

const DIR_ATUAL = dirname(fileURLToPath(import.meta.url));
const GRADE_TS = resolve(DIR_ATUAL, "../grade.ts");

function criarPrng(seed: number): () => number {
  let s = seed >>> 0;
  return () => {
    s = (s + 0x6d2b79f5) >>> 0;
    let t = Math.imul(s ^ (s >>> 15), 1 | s);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const GRADE_BASE: Disciplina[] = [
  { codigo: "MAT1", nome: "Cálculo I", creditos: 4, prerequisitos: [], obrigatoria: true },
  { codigo: "ALG1", nome: "Algoritmos", creditos: 4, prerequisitos: [], obrigatoria: true },
  { codigo: "MAT2", nome: "Cálculo II", creditos: 4, prerequisitos: ["MAT1"], obrigatoria: true },
  { codigo: "ED1", nome: "Estruturas de Dados", creditos: 4, prerequisitos: ["ALG1"], obrigatoria: true },
  { codigo: "IA1", nome: "Inteligência Artificial", creditos: 2, prerequisitos: ["MAT2", "ED1"], obrigatoria: false },
  { codigo: "TCC", nome: "TCC", creditos: 6, prerequisitos: ["MAT2", "ED1"], obrigatoria: true, minCreditos: 12 },
];

// --- TESTES DE INTEGRACAO (15/21 = 71%) ---

test("integracao: historico vazio calcula elegiveis, bloqueadas, cadeia critica e plano", () => {
  const res = analisarGrade(GRADE_BASE, []);
  assert.equal(res.creditosConcluidos, 0);
  assert.equal(res.creditosObrigatoriosPendentes, 22);
  assert.equal(res.cr, null);
  assert.deepEqual(res.crPorSemestre, []);
  assert.deepEqual(res.elegiveis, ["ALG1", "MAT1"]);
  assert.deepEqual(res.bloqueadas, [
    { codigo: "ED1", faltando: ["ALG1"], creditosFaltantes: 0 },
    { codigo: "IA1", faltando: ["ED1", "MAT2"], creditosFaltantes: 0 },
    { codigo: "MAT2", faltando: ["MAT1"], creditosFaltantes: 0 },
    { codigo: "TCC", faltando: ["ED1", "MAT2"], creditosFaltantes: 12 },
  ]);
  assert.equal(res.semestresMinimosRestantes, 3);
  assert.deepEqual(res.planoProximoSemestre, ["ALG1", "MAT1"]);
});

test("integracao: precedencia de estado (aprovado/reprovado/trancado/cursando) e aprovacao duplicada", () => {
  const hist: RegistroHistorico[] = [
    { codigo: "MAT1", semestre: "2024.2", nota: 4.0, status: "reprovado" },
    { codigo: "MAT1", semestre: "2025.1", nota: 8.0, status: "aprovado" },
    { codigo: "MAT1", semestre: "2025.2", nota: 9.0, status: "aprovado" },
    { codigo: "MAT1", semestre: "2026.1", nota: null, status: "cursando" },
    { codigo: "ALG1", semestre: "2025.1", nota: null, status: "trancado" },
    { codigo: "MAT2", semestre: "2026.1", nota: null, status: "cursando" },
  ];
  const res = analisarGrade(GRADE_BASE, hist);
  assert.equal(res.creditosConcluidos, 4);
  assert.equal(res.cr, 7.0);
  assert.deepEqual(res.crPorSemestre, [
    { semestre: "2024.2", cr: 4.0 },
    { semestre: "2025.1", cr: 8.0 },
    { semestre: "2025.2", cr: 9.0 },
  ]);
  assert.deepEqual(res.elegiveis, ["ALG1"]);
  assert.ok(!res.bloqueadas.some((b) => b.codigo === "MAT2" || b.codigo === "MAT1"));
  assert.equal(res.semestresMinimosRestantes, 3);
});

test("integracao: normalizacao NFC, espacos e casefold atravessa grade, prerequisitos e historico", () => {
  const grade: Disciplina[] = [
    { codigo: "  ca\u0301l   1 ", nome: "Cálculo I", creditos: 4, prerequisitos: [], obrigatoria: true },
    { codigo: "c\u00e1l 2", nome: "Cálculo II", creditos: 4, prerequisitos: ["C\u00c1L 1"], obrigatoria: true },
    { codigo: "  alg\t1 ", nome: "Algoritmos", creditos: 4, prerequisitos: ["ca\u0301l  2"], obrigatoria: true },
  ];
  const res = analisarGrade(grade, [{ codigo: "c\u00e1l   1", semestre: "2025.1", nota: 8.5, status: "aprovado" }]);
  assert.equal(res.creditosConcluidos, 4);
  assert.deepEqual(res.elegiveis, ["C\u00c1L 2"]);
  assert.deepEqual(res.bloqueadas, [{ codigo: "ALG 1", faltando: ["C\u00c1L 2"], creditosFaltantes: 0 }]);
  assert.deepEqual(res.planoProximoSemestre, ["C\u00c1L 2"]);
});

test("integracao: arredondamento exato meio-para-cima vs bancario sem erro IEEE 754", () => {
  const grade: Disciplina[] = [
    { codigo: "D1", nome: "D1", creditos: 2, prerequisitos: [], obrigatoria: true },
    { codigo: "D2", nome: "D2", creditos: 2, prerequisitos: [], obrigatoria: true },
    { codigo: "D3", nome: "D3", creditos: 4, prerequisitos: [], obrigatoria: true },
  ];
  const hist: RegistroHistorico[] = [
    { codigo: "D1", semestre: "2024.1", nota: 1.005, status: "reprovado" },
    { codigo: "D2", semestre: "2024.2", nota: 8.245, status: "aprovado" },
    { codigo: "D3", semestre: "2025.1", nota: 7.155, status: "aprovado" },
    { codigo: "D1", semestre: "2025.2", nota: 7.02, status: "aprovado" },
    { codigo: "D2", semestre: "2025.2", nota: 7.03, status: "aprovado" },
  ];
  const rUp = analisarGrade(grade, hist, { arredondamento: "meio-para-cima" });
  const rBank = analisarGrade(grade, hist, { arredondamento: "bancario" });
  assert.deepEqual(rUp.crPorSemestre, [
    { semestre: "2024.1", cr: 1.01 },
    { semestre: "2024.2", cr: 8.25 },
    { semestre: "2025.1", cr: 7.16 },
    { semestre: "2025.2", cr: 7.03 },
  ]);
  assert.deepEqual(rBank.crPorSemestre, [
    { semestre: "2024.1", cr: 1.0 },
    { semestre: "2024.2", cr: 8.24 },
    { semestre: "2025.1", cr: 7.16 },
    { semestre: "2025.2", cr: 7.02 },
  ]);
  assert.equal(rUp.cr, 6.27);
  assert.equal(rBank.cr, 6.27);
});

test("integracao: notaMinimaAprovacao inclusivo em aprovado e exclusivo em reprovado", () => {
  const ok = analisarGrade(
    GRADE_BASE,
    [
      { codigo: "MAT1", semestre: "2025.1", nota: 6.0, status: "aprovado" },
      { codigo: "ALG1", semestre: "2025.1", nota: 5.99, status: "reprovado" },
    ],
    { notaMinimaAprovacao: 6.0 },
  );
  assert.equal(ok.creditosConcluidos, 4);

  assert.throws(
    () => analisarGrade(GRADE_BASE, [{ codigo: "MAT1", semestre: "2025.1", nota: 5.99, status: "aprovado" }], { notaMinimaAprovacao: 6.0 }),
    (err: unknown) => err instanceof ErroGrade && err.codigo === "HISTORICO_INVALIDO",
  );
  assert.throws(
    () => analisarGrade(GRADE_BASE, [{ codigo: "MAT1", semestre: "2025.1", nota: 6.0, status: "reprovado" }], { notaMinimaAprovacao: 6.0 }),
    (err: unknown) => err instanceof ErroGrade && err.codigo === "HISTORICO_INVALIDO",
  );
});

test("integracao: optativa em U vence obrigatoria isolada e minCreditos bloqueia/desbloqueia no limite", () => {
  const grade: Disciplina[] = [
    { codigo: "OPT", nome: "Optativa Base", creditos: 6, prerequisitos: [], obrigatoria: false },
    { codigo: "OBR1", nome: "Obr 1", creditos: 4, prerequisitos: ["OPT"], obrigatoria: true },
    { codigo: "OBR2", nome: "Obr 2", creditos: 4, prerequisitos: ["OBR1"], obrigatoria: true, minCreditos: 10 },
    { codigo: "ISOLADA", nome: "Isolada", creditos: 8, prerequisitos: [], obrigatoria: true },
  ];
  const r0 = analisarGrade(grade, []);
  assert.equal(r0.semestresMinimosRestantes, 3);
  assert.deepEqual(r0.planoProximoSemestre, ["OPT", "ISOLADA"]);

  const r1 = analisarGrade(grade, [{ codigo: "OPT", semestre: "2025.1", nota: 8, status: "aprovado" }]);
  assert.deepEqual(r1.bloqueadas, [{ codigo: "OBR2", faltando: ["OBR1"], creditosFaltantes: 4 }]);

  const r2 = analisarGrade(grade, [
    { codigo: "OPT", semestre: "2025.1", nota: 8, status: "aprovado" },
    { codigo: "OBR1", semestre: "2025.2", nota: 9, status: "aprovado" },
  ]);
  assert.deepEqual(r2.elegiveis, ["ISOLADA", "OBR2"]);
  assert.deepEqual(r2.bloqueadas, []);
});

test("integracao: desempate em 6 niveis e maxCreditosSemestre inclusivo pulando itens grandes", () => {
  const grade: Disciplina[] = [
    { codigo: "OPT_U2", nome: "Opt U2", creditos: 8, prerequisitos: [], obrigatoria: false },
    { codigo: "OBR_U2", nome: "Obr U2", creditos: 2, prerequisitos: [], obrigatoria: true },
    { codigo: "FIM1", nome: "Fim 1", creditos: 2, prerequisitos: ["OPT_U2", "OBR_U2"], obrigatoria: true },
    { codigo: "OBR_FAN", nome: "Obr Fan", creditos: 2, prerequisitos: [], obrigatoria: true },
    { codigo: "DEP_OPT1", nome: "Dep 1", creditos: 2, prerequisitos: ["OBR_FAN"], obrigatoria: false },
    { codigo: "DEP_OPT2", nome: "Dep 2", creditos: 2, prerequisitos: ["OBR_FAN"], obrigatoria: false },
    { codigo: "DEP_CONC", nome: "Dep Conc", creditos: 2, prerequisitos: ["OBR_C6"], obrigatoria: false },
    { codigo: "OBR_C6", nome: "Obr C6", creditos: 6, prerequisitos: [], obrigatoria: true },
    { codigo: "OBR_B4", nome: "Obr B4", creditos: 4, prerequisitos: [], obrigatoria: true },
    { codigo: "OBR_A4", nome: "Obr A4", creditos: 4, prerequisitos: [], obrigatoria: true },
    { codigo: "OPT_FAN", nome: "Opt Fan", creditos: 2, prerequisitos: [], obrigatoria: false },
    { codigo: "DEP_OPT3", nome: "Dep 3", creditos: 2, prerequisitos: ["OPT_FAN"], obrigatoria: false },
    { codigo: "OPT_Z8", nome: "Opt Z8", creditos: 8, prerequisitos: [], obrigatoria: false },
  ];
  const hist: RegistroHistorico[] = [{ codigo: "DEP_CONC", semestre: "2025.1", nota: 9, status: "aprovado" }];
  const rFull = analisarGrade(grade, hist);
  assert.deepEqual(rFull.planoProximoSemestre, [
    "OBR_U2", "OPT_U2", "OBR_FAN", "OBR_C6", "OBR_A4", "OBR_B4", "OPT_FAN", "OPT_Z8",
  ]);
  // Limite 12 creditos: OBR_U2(2) + OPT_U2(8) + OBR_FAN(2) = 12 exato!
  const rCap12 = analisarGrade(grade, hist, { maxCreditosSemestre: 12 });
  assert.deepEqual(rCap12.planoProximoSemestre, ["OBR_U2", "OPT_U2", "OBR_FAN"]);
  // Limite 6 creditos: OBR_U2(2), pula OPT_U2(8), pega OBR_FAN(2), pula OBR_C6(6)/A4/B4, pega OPT_FAN(2) -> 6!
  const rCap6 = analisarGrade(grade, hist, { maxCreditosSemestre: 6 });
  assert.deepEqual(rCap6.planoProximoSemestre, ["OBR_U2", "OBR_FAN", "OPT_FAN"]);
});

test("integracao: prerequisitos duplicados, travessia de U por concluida e ordem Unicode", () => {
  const grade: Disciplina[] = [
    { codigo: "Á1", nome: "A", creditos: 2, prerequisitos: [], obrigatoria: false },
    { codigo: "a1", nome: "B", creditos: 2, prerequisitos: ["Á1", "á1"], obrigatoria: false },
    { codigo: "C1", nome: "C", creditos: 2, prerequisitos: ["a1"], obrigatoria: false },
    { codigo: "Z1", nome: "D", creditos: 2, prerequisitos: ["C1"], obrigatoria: true },
  ];
  const res = analisarGrade(grade, [{ codigo: "c1", semestre: "2025.1", nota: 8, status: "aprovado" }]);
  assert.deepEqual(res.elegiveis, ["Z1", "Á1"]);
  assert.equal(res.semestresMinimosRestantes, 2);
  assert.deepEqual(res.planoProximoSemestre, ["Á1", "Z1"]);
});

test("integracao: historico CSV RFC 4180 ponta a ponta com BOM, CRLF, aspas e virgulas", () => {
  const grade: Disciplina[] = [
    { codigo: 'CÁL, "I"', nome: "Cálculo I", creditos: 4, prerequisitos: [], obrigatoria: true },
    { codigo: "ALG 1", nome: "Algoritmos", creditos: 4, prerequisitos: ['cál, "i"'], obrigatoria: true },
    { codigo: "OPT 1", nome: "Optativa", creditos: 2, prerequisitos: [], obrigatoria: false },
  ];
  const csv = [
    '\uFEFF"codigo",semestre,nota,status',
    '"  ca\u0301l,  ""i"" ",2025.1,8.245,aprovado',
    '"  alg\t1 ",2025.2,,cursando',
    '"opt 1",2025.1,,trancado',
    "",
  ].join("\r\n");

  const res = analisarGrade(grade, csv, { arredondamento: "meio-para-cima", notaMinimaAprovacao: 6 });
  assert.equal(res.creditosConcluidos, 4);
  assert.equal(res.cr, 8.25);
  assert.deepEqual(res.crPorSemestre, [{ semestre: "2025.1", cr: 8.25 }]);
  assert.deepEqual(res.elegiveis, ["OPT 1"]);
  assert.deepEqual(res.bloqueadas, []);
});

test("integracao: prioridade estrita de erros ErroGrade.codigo entre todas as 6 categorias", () => {
  assert.throws(
    () => analisarGrade([{ codigo: "", nome: "", creditos: 0, prerequisitos: ["X"], obrigatoria: true }], "csv-ruim", { maxCreditosSemestre: 0 }),
    (err: unknown) => err instanceof ErroGrade && err.codigo === "OPCOES_INVALIDAS",
  );
  assert.throws(
    () => analisarGrade([
      { codigo: "A", nome: "A", creditos: 4, prerequisitos: [], obrigatoria: true },
      { codigo: "A", nome: "A2", creditos: 4, prerequisitos: [], obrigatoria: true },
      { codigo: "B", nome: "  ", creditos: 4, prerequisitos: [], obrigatoria: true },
    ], "invalido"),
    (err: unknown) => err instanceof ErroGrade && err.codigo === "DISCIPLINA_INVALIDA",
  );
  assert.throws(
    () => analisarGrade([
      { codigo: "A", nome: "A", creditos: 4, prerequisitos: ["NAO"], obrigatoria: true },
      { codigo: "a", nome: "A2", creditos: 4, prerequisitos: ["A"], obrigatoria: true },
    ], "invalido"),
    (err: unknown) => err instanceof ErroGrade && err.codigo === "CODIGO_DUPLICADO",
  );
  assert.throws(
    () => analisarGrade([
      { codigo: "A", nome: "A", creditos: 4, prerequisitos: ["B"], obrigatoria: true },
      { codigo: "B", nome: "B", creditos: 4, prerequisitos: ["A", "NAO_EXISTE"], obrigatoria: true },
    ], "invalido"),
    (err: unknown) => err instanceof ErroGrade && err.codigo === "PREREQUISITO_INEXISTENTE",
  );
  assert.throws(
    () => analisarGrade([
      { codigo: "A", nome: "A", creditos: 4, prerequisitos: ["B"], obrigatoria: true },
      { codigo: "B", nome: "B", creditos: 4, prerequisitos: ["A"], obrigatoria: true },
    ], [{ codigo: "INEXISTENTE", semestre: "ruim", nota: 99, status: "aprovado" }]),
    (err: unknown) => err instanceof ErroGrade && err.codigo === "CICLO_PREREQUISITOS",
  );
});

test("integracao: grade vazia e imutabilidade profunda das entradas", () => {
  assert.deepEqual(analisarGrade([], []), {
    creditosConcluidos: 0, creditosObrigatoriosPendentes: 0, cr: null, crPorSemestre: [],
    elegiveis: [], bloqueadas: [], semestresMinimosRestantes: 0, planoProximoSemestre: [],
  });
  const grade = structuredClone(GRADE_BASE);
  const hist: RegistroHistorico[] = [{ codigo: "mat1", semestre: "2025.1", nota: 8, status: "aprovado" }];
  const opcoes = { maxCreditosSemestre: 8, arredondamento: "bancario" as const, notaMinimaAprovacao: 6 };
  const cG = structuredClone(grade), cH = structuredClone(hist), cO = structuredClone(opcoes);
  analisarGrade(grade, hist, opcoes);
  assert.deepEqual(grade, cG);
  assert.deepEqual(hist, cH);
  assert.deepEqual(opcoes, cO);
});

test("integracao: CLI subprocesso com grade.json e historico.csv + flags retorna JSON valido", () => {
  const dir = mkdtempSync(join(tmpdir(), "grade-cli-"));
  try {
    const fGrade = join(dir, "grade.json");
    const fHist = join(dir, "hist.csv");
    writeFileSync(fGrade, JSON.stringify(GRADE_BASE), "utf-8");
    writeFileSync(
      fHist,
      "\uFEFFcodigo,semestre,nota,status\nmat1,2025.1,8.245,aprovado\nalg1,2025.1,6.0,aprovado\n",
      "utf-8",
    );
    const proc = spawnSync(
      process.execPath,
      [GRADE_TS, fGrade, fHist, "--max-creditos", "4", "--arredondamento", "bancario", "--nota-minima", "6"],
      { encoding: "utf-8", timeout: 20000 },
    );
    assert.equal(proc.status, 0, proc.stderr);
    const res = JSON.parse(proc.stdout.trim());
    assert.equal(res.creditosConcluidos, 8);
    assert.equal(res.cr, 7.12); // (8.245 + 6.0)/2 = 7.1225 -> 7.12
    assert.deepEqual(res.elegiveis, ["ED1", "MAT2"]);
    assert.deepEqual(res.planoProximoSemestre, ["ED1"]);
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
});

test("integracao: CLI subprocesso com historico.json e erro ErroGrade retorna exit 1 e JSON na stderr", () => {
  const dir = mkdtempSync(join(tmpdir(), "grade-cli-err-"));
  try {
    const fGrade = join(dir, "grade.json");
    const fHistJson = join(dir, "hist.json");
    writeFileSync(fGrade, JSON.stringify(GRADE_BASE), "utf-8");
    writeFileSync(fHistJson, JSON.stringify([{ codigo: "MAT1", semestre: "2025.1", nota: 7.5, status: "aprovado" }]), "utf-8");

    const okProc = spawnSync(process.execPath, [GRADE_TS, fGrade, fHistJson], { encoding: "utf-8", timeout: 20000 });
    assert.equal(okProc.status, 0, okProc.stderr);
    assert.equal(JSON.parse(okProc.stdout.trim()).creditosConcluidos, 4);

    // Erro de ciclo via CLI -> exit code 1 + JSON com erro: CICLO_PREREQUISITOS na stderr
    const fCiclo = join(dir, "ciclo.json");
    writeFileSync(fCiclo, JSON.stringify([
      { codigo: "A", nome: "A", creditos: 2, prerequisitos: ["B"], obrigatoria: true },
      { codigo: "B", nome: "B", creditos: 2, prerequisitos: ["A"], obrigatoria: true },
    ]), "utf-8");
    const errProc = spawnSync(process.execPath, [GRADE_TS, fCiclo, fHistJson], { encoding: "utf-8", timeout: 20000 });
    assert.equal(errProc.status, 1);
    const errObj = JSON.parse(errProc.stderr.trim());
    assert.equal(errObj.erro, "CICLO_PREREQUISITOS");
    assert.equal(typeof errObj.mensagem, "string");

    const semValor = spawnSync(process.execPath, [GRADE_TS, fGrade, fHistJson, "--arredondamento"],
      { encoding: "utf-8", timeout: 20000 });
    assert.equal(semValor.status, 1);
    assert.ok(semValor.stderr.trim());
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
});

test("integracao: invariantes em DAG grande deterministico com PRNG (80 nos)", () => {
  const rand = criarPrng(0x64ade24);
  const N = 80;
  const disciplinas: Disciplina[] = [];
  for (let i = 0; i < N; i += 1) {
    const codigo = `D${String(i).padStart(2, "0")}`;
    const creditos = 2 + Math.floor(rand() * 4) * 2;
    const obrigatoria = rand() < 0.6;
    const minCreditos = rand() < 0.2 ? Math.floor(rand() * 40) : undefined;
    const prerequisitos: string[] = [];
    const numPre = i === 0 ? 0 : Math.floor(rand() * Math.min(4, i + 1));
    for (let k = 0; k < numPre; k += 1) prerequisitos.push(`d${String(Math.floor(rand() * i)).padStart(2, "0")}`);
    disciplinas.push({ codigo, nome: `Disc ${i}`, creditos, prerequisitos, obrigatoria, minCreditos });
  }
  const semestres = ["2024.1", "2024.2", "2025.1", "2025.2", "2026.1"];
  const historico: RegistroHistorico[] = [];
  const pares = new Set<string>();
  for (let i = 0; i < N; i += 1) {
    if (rand() < 0.45) {
      const sem = semestres[Math.floor(rand() * semestres.length)];
      const codigo = disciplinas[i].codigo;
      if (pares.has(`${codigo}|${sem}`)) continue;
      pares.add(`${codigo}|${sem}`);
      const r = rand();
      if (r < 0.5) historico.push({ codigo, semestre: sem, nota: Math.round(rand() * 40 + 60) / 10, status: "aprovado" });
      else if (r < 0.75) historico.push({ codigo, semestre: sem, nota: Math.round(rand() * 55) / 10, status: "reprovado" });
      else if (r < 0.88) historico.push({ codigo, semestre: sem, nota: null, status: "trancado" });
      else historico.push({ codigo, semestre: sem, nota: null, status: "cursando" });
    }
  }
  const maxCred = 18;
  const res = analisarGrade(disciplinas, historico, { maxCreditosSemestre: maxCred, arredondamento: "bancario", notaMinimaAprovacao: 6.0 });
  const mapa = new Map(disciplinas.map((d) => [d.codigo, d]));
  const concluidas = new Set(historico.filter((h) => h.status === "aprovado").map((h) => h.codigo));
  const cursando = new Set(historico.filter((h) => h.status === "cursando" && !concluidas.has(h.codigo)).map((h) => h.codigo));
  const elegSet = new Set(res.elegiveis);
  const bloqSet = new Set(res.bloqueadas.map((b) => b.codigo));
  assert.equal(concluidas.size + cursando.size + elegSet.size + bloqSet.size, N);
  assert.equal(res.creditosConcluidos, disciplinas.filter((d) => concluidas.has(d.codigo)).reduce((s, d) => s + d.creditos, 0));
  assert.equal(res.creditosObrigatoriosPendentes, disciplinas.filter((d) => d.obrigatoria && !concluidas.has(d.codigo)).reduce((s, d) => s + d.creditos, 0));
  assert.ok(res.planoProximoSemestre.reduce((s, c) => s + mapa.get(c)!.creditos, 0) <= maxCred);
  for (let i = 1; i < res.crPorSemestre.length; i += 1) assert.ok(res.crPorSemestre[i - 1].semestre < res.crPorSemestre[i].semestre);
});

test("integracao: escala O((V+E) log V + H) em subprocesso com cadeia profunda de 12000 nos", () => {
  const gradeUrl = pathToFileURL(GRADE_TS).href;
  const script = `
    import assert from "node:assert/strict";
    import { performance } from "node:perf_hooks";
    import { analisarGrade } from ${JSON.stringify(gradeUrl)};
    const CADEIA = 12000, RAMOS = 3000;
    const disciplinas = [];
    for (let i = 0; i < CADEIA; i += 1) {
      disciplinas.push({ codigo: "C" + String(i).padStart(5, "0"), nome: "C " + i, creditos: 2,
        prerequisitos: i === 0 ? [] : ["C" + String(i - 1).padStart(5, "0")], obrigatoria: i === CADEIA - 1 });
    }
    for (let j = 0; j < RAMOS; j += 1) {
      disciplinas.push({ codigo: "R" + String(j).padStart(5, "0"), nome: "R " + j, creditos: 4,
        prerequisitos: ["C" + String((j * 3) % 5000).padStart(5, "0")], obrigatoria: false });
    }
    const historico = [];
    for (let i = 0; i < 2000; i += 1) {
      historico.push({ codigo: "C" + String(i).padStart(5, "0"), semestre: "2024.1", nota: 8.5, status: "aprovado" });
    }
    const t0 = performance.now();
    const res = analisarGrade(disciplinas, historico, { maxCreditosSemestre: 20 });
    const elapsedMs = performance.now() - t0;
    assert.equal(res.creditosConcluidos, 4000);
    assert.equal(res.semestresMinimosRestantes, CADEIA - 2000);
    assert.equal(res.planoProximoSemestre[0], "C02000");
    console.log(JSON.stringify({ elapsedMs }));
  `;
  const proc = spawnSync(process.execPath, ["--input-type=module", "-e", script], { encoding: "utf-8", timeout: 20000 });
  assert.equal(proc.error, undefined);
  assert.equal(proc.status, 0, proc.stderr);
  const { elapsedMs } = JSON.parse(proc.stdout.trim()) as { elapsedMs: number };
  assert.ok(elapsedMs < 2000, `lento demais: ${elapsedMs.toFixed(1)}ms`);
});

// --- TESTES DE CONTRATO E BORDAS DOS MODULOS (6/21 = 29%) ---

test("contrato parser.ts: normalizacao, opcoes e normalizarDisciplinas", () => {
  assert.equal(normalizarTexto("  ca\u0301l\t  1 "), "c\u00e1l 1");
  assert.equal(normalizarCodigo("  ca\u0301l   1 "), "C\u00c1L 1");
  const padrao = validarOpcoes();
  assert.equal(padrao.arredondamento, "meio-para-cima");
  assert.equal(padrao.maxCreditosSemestre, undefined);
  assert.equal(padrao.notaMinimaAprovacao, undefined);
  assert.throws(() => validarOpcoes({ maxCreditosSemestre: 0 }), (e: unknown) => e instanceof ErroGrade && e.codigo === "OPCOES_INVALIDAS");
  assert.throws(() => validarOpcoes({ notaMinimaAprovacao: 10.5 }), (e: unknown) => e instanceof ErroGrade && e.codigo === "OPCOES_INVALIDAS");
  assert.throws(() => validarOpcoes({ arredondamento: "truncar" as never }), (e: unknown) => e instanceof ErroGrade && e.codigo === "OPCOES_INVALIDAS");

  assert.throws(() => normalizarDisciplinas([{ ...GRADE_BASE[0], obrigatoria: "false" as never }]),
    (e: unknown) => e instanceof ErroGrade && e.codigo === "DISCIPLINA_INVALIDA");

  const mapa = normalizarDisciplinas([
    { codigo: " a ", nome: "  Alg  1 ", creditos: 4, prerequisitos: ["b", " B "], obrigatoria: true },
  ]);
  assert.deepEqual(mapa.get("A")?.prerequisitos, ["B"]);
  assert.equal(mapa.get("A")?.minCreditos, 0);
  assert.throws(
    () => normalizarDisciplinas([
      { codigo: "C\u00c1L 1", nome: "A", creditos: 2, prerequisitos: [], obrigatoria: true },
      { codigo: "  ca\u0301l   1 ", nome: "B", creditos: 2, prerequisitos: [], obrigatoria: true },
    ]),
    (e: unknown) => e instanceof ErroGrade && e.codigo === "CODIGO_DUPLICADO",
  );
});

test("contrato parser.ts: parsearHistoricoCsv aceita cabecalho vazio e rejeita malformados", () => {
  assert.deepEqual(parsearHistoricoCsv("codigo,semestre,nota,status\n"), []);
  const ruins = [
    "",
    "cod,semestre,nota,status\nMAT1,2025.1,8,aprovado",
    "codigo,semestre,nota,status\nMAT1,2025.1,8",
    'codigo,semestre,nota,status\n"MAT1,2025.1,8,aprovado',
    'codigo,semestre,nota,status\n"MAT1"x,2025.1,8,aprovado',
    "codigo,semestre,nota,status\nMAT1,2025.1,8abc,aprovado",
    'codigo,semestre,nota,status\nMAT1,2025.1,8,aprovado\n""\n',
  ];
  for (const csv of ruins) {
    assert.throws(() => parsearHistoricoCsv(csv), (e: unknown) => e instanceof ErroGrade && e.codigo === "HISTORICO_INVALIDO");
  }
});

function mapaPronto(disciplinas: Disciplina[]): Map<string, DisciplinaNormalizada> {
  return new Map(disciplinas.map(d => [d.codigo, { ...d, minCreditos: d.minCreditos ?? 0 }]));
}

test("contrato grafo.ts: validarGrafo detecta prerequisito inexistente e ciclos", () => {
  const mInex = mapaPronto([{ codigo: "A", nome: "A", creditos: 2, prerequisitos: ["X"], obrigatoria: true }]);
  assert.throws(() => validarGrafo(mInex), (e: unknown) => e instanceof ErroGrade && e.codigo === "PREREQUISITO_INEXISTENTE");

  const mAuto = mapaPronto([{ codigo: "A", nome: "A", creditos: 2, prerequisitos: ["A"], obrigatoria: true }]);
  assert.throws(() => validarGrafo(mAuto), (e: unknown) => e instanceof ErroGrade && e.codigo === "CICLO_PREREQUISITOS");

  const mCiclo = mapaPronto([
    { codigo: "OK", nome: "OK", creditos: 2, prerequisitos: [], obrigatoria: true },
    { codigo: "A", nome: "A", creditos: 2, prerequisitos: ["C"], obrigatoria: false },
    { codigo: "B", nome: "B", creditos: 2, prerequisitos: ["A"], obrigatoria: false },
    { codigo: "C", nome: "C", creditos: 2, prerequisitos: ["B"], obrigatoria: false },
  ]);
  assert.throws(() => validarGrafo(mCiclo), (e: unknown) => e instanceof ErroGrade && e.codigo === "CICLO_PREREQUISITOS");
});

test("contrato grafo.ts: analisarGrafo calcula conjuntoU, alturaCritica e dependentesDiretosNaoConcluidos", () => {
  const mapa = mapaPronto([
    { codigo: "A", nome: "A", creditos: 4, prerequisitos: [], obrigatoria: false },
    { codigo: "B", nome: "B", creditos: 4, prerequisitos: ["A"], obrigatoria: true },
    { codigo: "C", nome: "C", creditos: 2, prerequisitos: ["A"], obrigatoria: false },
  ]);
  const g = {
    ordemTopologica: ["A", "B", "C"],
    dependentes: new Map([["A", ["B", "C"]], ["B", []], ["C", []]]),
  };
  const ag = analisarGrafo(mapa, g, new Set(), new Set(), 0);
  assert.deepEqual(ag.elegiveis, ["A"]);
  assert.equal(ag.semestresMinimosRestantes, 2);
  assert.equal(ag.alturaCritica.get("A"), 2);
  assert.equal(ag.alturaCritica.get("B"), 1);
  assert.equal(ag.dependentesDiretosNaoConcluidos.get("A"), 2);
  assert.ok(ag.conjuntoU.has("A") && ag.conjuntoU.has("B") && !ag.conjuntoU.has("C"));
});

test("contrato grade.ts: calcularCrExato com BigInt para meio-para-cima, bancario e vazio", () => {
  assert.equal(calcularCrExato([]), null);
  assert.equal(calcularCrExato([{ nota: 1.005, creditos: 2 }], "meio-para-cima"), 1.01);
  assert.equal(calcularCrExato([{ nota: 1.005, creditos: 2 }], "bancario"), 1.0);
  assert.equal(calcularCrExato([{ nota: 8.245, creditos: 4 }], "meio-para-cima"), 8.25);
  assert.equal(calcularCrExato([{ nota: 8.245, creditos: 4 }], "bancario"), 8.24);
  assert.equal(calcularCrExato([{ nota: 7.155, creditos: 4 }], "bancario"), 7.16);
});

test("integracao: validacoes de historico (semestre, duplicata normalizada e nota por status)", () => {
  const checar = (hist: RegistroHistorico[]) =>
    assert.throws(() => analisarGrade(GRADE_BASE, hist), (e: unknown) => e instanceof ErroGrade && e.codigo === "HISTORICO_INVALIDO");
  checar({} as RegistroHistorico[]);
  checar([{ codigo: "DESCONHECIDA", semestre: "2025.1", nota: 8, status: "aprovado" }]);
  checar([{ codigo: "MAT1", semestre: "2025.3", nota: 8, status: "aprovado" }]);
  checar([
    { codigo: "MAT1", semestre: "2025.1", nota: 8, status: "aprovado" },
    { codigo: " mat1 ", semestre: "2025.1", nota: 4, status: "reprovado" },
  ]);
  checar([{ codigo: "MAT1", semestre: "2025.1", nota: null, status: "aprovado" }]);
  checar([{ codigo: "MAT1", semestre: "2025.1", nota: 11, status: "reprovado" }]);
  checar([{ codigo: "MAT1", semestre: "2025.1", nota: 5, status: "trancado" }]);
  checar([{ codigo: "MAT1", semestre: "2025.1", nota: 7, status: "cursando" }]);
});

test("contrato parser.ts: valida a lista toda antes de acusar duplicata", () => {
  const a = {codigo:"a", nome:"A", creditos:1, prerequisitos:[], obrigatoria:true};
  assert.throws(() => normalizarDisciplinas([a, a, {...a, codigo:"b", creditos:0}]),
    (e: unknown) => e instanceof ErroGrade && e.codigo === "DISCIPLINA_INVALIDA");
});

test("contrato parser.ts: normaliza códigos e deduplica pré-requisitos", () => {
  const linhas = [{codigo:" b ", nome:" Bola\t Azul ", creditos:2, prerequisitos:["a"," A "], obrigatoria:false}];
  assert.deepEqual(normalizarDisciplinas(linhas).get("B"), {
    codigo:"B", nome:"Bola Azul", creditos:2, prerequisitos:["A"], obrigatoria:false, minCreditos:0,
  });
  assert.deepEqual(linhas[0].prerequisitos, ["a"," A "]);
});

test("contrato parser.ts: mantém código bruto e converte nota em expoente", () => {
  const linhas = parsearHistoricoCsv('codigo,semestre,nota,status\n" A,1 ", 2025.2 , +8e-1 , aprovado \n');
  assert.deepEqual(linhas, [{codigo:" A,1 ", semestre:"2025.2", nota:0.8, status:"aprovado"}]);
});

test("contrato grafo.ts: topologia preserva arestas sem impor ordem aos independentes", () => {
  const mapa = mapaPronto([
    {codigo:"B", nome:"B", creditos:3, prerequisitos:["A"], obrigatoria:true},
    {codigo:"C", nome:"C", creditos:3, prerequisitos:[], obrigatoria:true},
    {codigo:"A", nome:"A", creditos:3, prerequisitos:[], obrigatoria:true},
  ]);
  const g = validarGrafo(mapa);
  assert.deepEqual(new Set(g.ordemTopologica), new Set(["A","B","C"]));
  assert.ok(g.ordemTopologica.indexOf("A") < g.ordemTopologica.indexOf("B"));
  assert.deepEqual(g.dependentes.get("A"), ["B"]);
});

test("contrato grafo.ts: pré-requisito ausente tem precedência sobre ciclo separado", () => {
  const mapa = mapaPronto([
    {codigo:"A", nome:"A", creditos:3, prerequisitos:["A"], obrigatoria:true},
    {codigo:"B", nome:"B", creditos:3, prerequisitos:["Z"], obrigatoria:true},
  ]);
  assert.throws(() => validarGrafo(mapa),
    (e: unknown) => e instanceof ErroGrade && e.codigo === "PREREQUISITO_INEXISTENTE");
});

test("contrato grafo.ts: pré-requisitos e créditos bloqueiam sobre grafo fixo", () => {
  const mapa = mapaPronto([
    {codigo:"X", nome:"X", creditos:3, prerequisitos:["B","A"], obrigatoria:true, minCreditos:10},
    {codigo:"A", nome:"A", creditos:1, prerequisitos:[], obrigatoria:false},
    {codigo:"B", nome:"B", creditos:2, prerequisitos:[], obrigatoria:false},
  ]);
  const g = { ordemTopologica:["A","B","X"], dependentes:new Map([["A",["X"]],["B",["X"]],["X",[]]]) };
  const r = analisarGrafo(mapa,g,new Set(),new Set(["B"]),9);
  assert.deepEqual(r.elegiveis, ["A"]);
  assert.deepEqual(r.bloqueadas, [{codigo:"X",faltando:["A","B"],creditosFaltantes:1}]);
});

test("contrato grade.ts: CR usa os créditos de cada registro pronto", () => {
  const dados = [{nota:7.99,creditos:2},{nota:10,creditos:3}];
  assert.equal(calcularCrExato(dados,"bancario"),9.2);
  assert.deepEqual(dados,[{nota:7.99,creditos:2},{nota:10,creditos:3}]);
});
