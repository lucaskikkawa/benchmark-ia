import test from "node:test";
import assert from "node:assert/strict";
import { analisarGrade, ErroGrade, type Disciplina, type RegistroHistorico } from "../grade.ts";

const GRADE_BASE: Disciplina[] = [
  { codigo: "MAT1", nome: "Cálculo I", creditos: 4, prerequisitos: [], obrigatoria: true },
  { codigo: "ALG1", nome: "Algoritmos", creditos: 4, prerequisitos: [], obrigatoria: true },
  { codigo: "MAT2", nome: "Cálculo II", creditos: 4, prerequisitos: ["MAT1"], obrigatoria: true },
  { codigo: "ED1", nome: "Estruturas de Dados", creditos: 4, prerequisitos: ["ALG1"], obrigatoria: true },
  { codigo: "IA1", nome: "Inteligência Artificial", creditos: 2, prerequisitos: ["MAT2", "ED1"], obrigatoria: false },
  { codigo: "TCC", nome: "TCC", creditos: 6, prerequisitos: ["MAT2", "ED1"], obrigatoria: true },
];

test("historico vazio calcula elegiveis, bloqueadas e cadeia critica completa", () => {
  const res = analisarGrade(GRADE_BASE, []);
  assert.equal(res.creditosConcluidos, 0);
  assert.equal(res.creditosObrigatoriosPendentes, 22);
  assert.equal(res.cr, null);
  assert.deepEqual(res.elegiveis, ["ALG1", "MAT1"]);
  assert.deepEqual(res.bloqueadas, [
    { codigo: "ED1", faltando: ["ALG1"] },
    { codigo: "IA1", faltando: ["ED1", "MAT2"] },
    { codigo: "MAT2", faltando: ["MAT1"] },
    { codigo: "TCC", faltando: ["ED1", "MAT2"] },
  ]);
  // Cadeia obrigatória mais longa: MAT1 -> MAT2 -> TCC (3 semestres)
  assert.equal(res.semestresMinimosRestantes, 3);
});

test("aprovacao parcial desbloqueia dependentes e reduz semestres restantes", () => {
  const hist: RegistroHistorico[] = [
    { codigo: "MAT1", semestre: "2025.1", nota: 8.5, status: "aprovado" },
    { codigo: "ALG1", semestre: "2025.1", nota: 7.5, status: "aprovado" },
  ];
  const res = analisarGrade(GRADE_BASE, hist);
  assert.equal(res.creditosConcluidos, 8);
  assert.equal(res.creditosObrigatoriosPendentes, 14);
  assert.equal(res.cr, 8.0);
  assert.deepEqual(res.elegiveis, ["ED1", "MAT2"]);
  assert.equal(res.semestresMinimosRestantes, 2); // MAT2/ED1 -> TCC
});

test("reprovacao seguida de aprovacao conta ambas no CR mas creditos uma vez", () => {
  const hist: RegistroHistorico[] = [
    { codigo: "MAT1", semestre: "2025.1", nota: 4.0, status: "reprovado" },
    { codigo: "MAT1", semestre: "2025.2", nota: 8.0, status: "aprovado" },
    { codigo: "ALG1", semestre: "2025.1", nota: null, status: "trancado" },
    { codigo: "MAT2", semestre: "2026.1", nota: null, status: "cursando" },
  ];
  const res = analisarGrade(GRADE_BASE, hist);
  // Créditos concluídos: apenas MAT1 (4)
  assert.equal(res.creditosConcluidos, 4);
  // CR: (4.0*4 + 8.0*4) / (4 + 4) = 6.0 (trancado e cursando ignorados!)
  assert.equal(res.cr, 6.0);
  // MAT2 está cursando -> não entra em elegiveis nem bloqueadas!
  assert.deepEqual(res.elegiveis, ["ALG1"]);
  assert.ok(!res.bloqueadas.some((b) => b.codigo === "MAT2"));
  // MAT2 ainda conta como pendente (não concluída): ALG1 -> ED1 -> TCC (3 semestres)
  assert.equal(res.semestresMinimosRestantes, 3);
});

test("aprovacao duplicada na mesma disciplina conta creditos apenas uma vez", () => {
  const hist: RegistroHistorico[] = [
    { codigo: "MAT1", semestre: "2025.1", nota: 7.0, status: "aprovado" },
    { codigo: "MAT1", semestre: "2025.2", nota: 9.0, status: "aprovado" },
  ];
  const res = analisarGrade(GRADE_BASE, hist);
  assert.equal(res.creditosConcluidos, 4);
  assert.equal(res.cr, 8.0);
});

test("obrigatorias todas concluidas zera semestres restantes mesmo com optativas pendentes", () => {
  const hist: RegistroHistorico[] = [
    { codigo: "MAT1", semestre: "2024.1", nota: 8, status: "aprovado" },
    { codigo: "ALG1", semestre: "2024.1", nota: 9, status: "aprovado" },
    { codigo: "MAT2", semestre: "2024.2", nota: 7, status: "aprovado" },
    { codigo: "ED1", semestre: "2024.2", nota: 8, status: "aprovado" },
    { codigo: "TCC", semestre: "2025.1", nota: 10, status: "aprovado" },
  ];
  const res = analisarGrade(GRADE_BASE, hist);
  assert.equal(res.creditosObrigatoriosPendentes, 0);
  assert.equal(res.semestresMinimosRestantes, 0);
  assert.deepEqual(res.elegiveis, ["IA1"]);
  assert.deepEqual(res.bloqueadas, []);
});

test("optativa que e prerequisito de obrigatoria entra na cadeia critica", () => {
  const grade: Disciplina[] = [
    { codigo: "OPT", nome: "Optativa Base", creditos: 2, prerequisitos: [], obrigatoria: false },
    { codigo: "OBR", nome: "Obrigatória Final", creditos: 4, prerequisitos: ["OPT"], obrigatoria: true },
  ];
  const res = analisarGrade(grade, []);
  assert.equal(res.creditosObrigatoriosPendentes, 4);
  assert.equal(res.semestresMinimosRestantes, 2); // OPT -> OBR
});

test("prerequisitos duplicados na definicao sao deduplicados em faltando", () => {
  const grade: Disciplina[] = [
    { codigo: "A", nome: "A", creditos: 2, prerequisitos: [], obrigatoria: true },
    { codigo: "B", nome: "B", creditos: 2, prerequisitos: ["A", "A"], obrigatoria: true },
  ];
  const res = analisarGrade(grade, []);
  assert.deepEqual(res.bloqueadas, [{ codigo: "B", faltando: ["A"] }]);
});

test("detecta ciclos diretos e indiretos no grafo de prerequisitos", () => {
  const autoCiclo: Disciplina[] = [
    { codigo: "A", nome: "A", creditos: 2, prerequisitos: ["A"], obrigatoria: true },
  ];
  assert.throws(() => analisarGrade(autoCiclo, []), ErroGrade);

  const ciclo3: Disciplina[] = [
    { codigo: "A", nome: "A", creditos: 2, prerequisitos: ["C"], obrigatoria: true },
    { codigo: "B", nome: "B", creditos: 2, prerequisitos: ["A"], obrigatoria: true },
    { codigo: "C", nome: "C", creditos: 2, prerequisitos: ["B"], obrigatoria: true },
  ];
  assert.throws(() => analisarGrade(ciclo3, []), ErroGrade);
});

test("valida entradas invalidas levantando ErroGrade", () => {
  assert.throws(
    () => analisarGrade([{ codigo: "A", nome: "A", creditos: 0, prerequisitos: [], obrigatoria: true }], []),
    ErroGrade,
  );
  assert.throws(
    () =>
      analisarGrade(
        [
          { codigo: "A", nome: "A", creditos: 2, prerequisitos: [], obrigatoria: true },
          { codigo: "A", nome: "A2", creditos: 2, prerequisitos: [], obrigatoria: true },
        ],
        [],
      ),
    ErroGrade,
  );
  assert.throws(
    () => analisarGrade([{ codigo: "A", nome: "A", creditos: 2, prerequisitos: ["NAO_EXISTE"], obrigatoria: true }], []),
    ErroGrade,
  );
  assert.throws(
    () => analisarGrade(GRADE_BASE, [{ codigo: "DESCONHECIDA", semestre: "2025.1", nota: 8, status: "aprovado" }]),
    ErroGrade,
  );
  assert.throws(
    () => analisarGrade(GRADE_BASE, [{ codigo: "MAT1", semestre: "2025.1", nota: null, status: "aprovado" }]),
    ErroGrade,
  );
  assert.throws(
    () => analisarGrade(GRADE_BASE, [{ codigo: "MAT1", semestre: "2025.1", nota: 11, status: "reprovado" }]),
    ErroGrade,
  );
});

test("arredondamento do CR ponderado por creditos diferentes", () => {
  const grade: Disciplina[] = [
    { codigo: "D1", nome: "D1", creditos: 2, prerequisitos: [], obrigatoria: true },
    { codigo: "D2", nome: "D2", creditos: 4, prerequisitos: [], obrigatoria: true },
    { codigo: "D3", nome: "D3", creditos: 6, prerequisitos: [], obrigatoria: true },
  ];
  const hist: RegistroHistorico[] = [
    { codigo: "D1", semestre: "2025.1", nota: 7.0, status: "aprovado" },
    { codigo: "D2", semestre: "2025.1", nota: 8.5, status: "aprovado" },
    { codigo: "D3", semestre: "2025.1", nota: 9.247, status: "aprovado" },
  ];
  // (14 + 34 + 55.482) / 12 = 8.6235
  assert.equal(analisarGrade(grade, hist).cr, 8.62);
});

test("alcanca optativas pendentes por prerequisito ja concluido", () => {
  const grade: Disciplina[] = [
    { codigo: "A", nome: "A", creditos: 2, prerequisitos: [], obrigatoria: false },
    { codigo: "B", nome: "B", creditos: 2, prerequisitos: ["A"], obrigatoria: false },
    { codigo: "C", nome: "C", creditos: 2, prerequisitos: ["B"], obrigatoria: false },
    { codigo: "D", nome: "D", creditos: 2, prerequisitos: ["C"], obrigatoria: true },
  ];
  const historico: RegistroHistorico[] = [
    { codigo: "C", semestre: "2025.1", nota: 8, status: "aprovado" },
  ];
  const res = analisarGrade(grade, historico);
  assert.deepEqual(res.elegiveis, ["A", "D"]);
  assert.equal(res.semestresMinimosRestantes, 2);
});

test("imutabilidade dos arrays e objetos de entrada", () => {
  const grade = structuredClone(GRADE_BASE);
  const hist: RegistroHistorico[] = [
    { codigo: "MAT1", semestre: "2025.1", nota: 8, status: "aprovado" },
  ];
  const copiaGrade = structuredClone(grade);
  const copiaHist = structuredClone(hist);
  analisarGrade(grade, hist);
  assert.deepEqual(grade, copiaGrade);
  assert.deepEqual(hist, copiaHist);
});

test("grade vazia retorna tudo zerado e cr null", () => {
  assert.deepEqual(analisarGrade([], []), {
    creditosConcluidos: 0,
    creditosObrigatoriosPendentes: 0,
    cr: null,
    elegiveis: [],
    bloqueadas: [],
    semestresMinimosRestantes: 0,
  });
});
