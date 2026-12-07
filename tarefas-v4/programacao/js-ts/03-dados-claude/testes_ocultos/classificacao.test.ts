import { test } from "node:test";
import assert from "node:assert/strict";
import { melhoresMarcas, pontuacaoPorClube, quadroDeMedalhas } from "../classificacao.ts";
import type { Registro } from "../classificacao.ts";

const r = (atleta: string, clube: string, prova: string, marca: string, vento?: number): Registro =>
  vento === undefined ? { atleta, clube, prova, marca } : { atleta, clube, prova, marca, vento };

const REGISTROS: Registro[] = [
  r("Ana Lima", "Pinheiros", "100m", "12.10"),
  r(" Ana  Lima ", "Orcampi", "100m", "11.95"),
  r("Bia Souza", "Vasco", "100m", "DNF"),
  r("Bia Souza", "Vasco", "100m", "12.00"),
  r("Caio Reis", "Pinheiros", "100m", "11.95"),
  r("Duda Melo", "Sesi", "100m", "DQ"),
  r("Eli Costa", "Sesi", "100m", "12.40"),
  r("Fábio", "Vasco", "800m", "1:59.80"),
  r("Gil", "Sesi", "800m", "2:01.05"),
  r("Hugo", "Orcampi", "800m", "1:59.80"),
  r("Iara", "Pinheiros", "800m", "2:03.00"),
  r("Juca", "Pinheiros", "800m", "2:00.00"),
];

test("melhoresMarcas: menor marca, nome normalizado, clube da melhor marca", () => {
  assert.deepEqual(melhoresMarcas(REGISTROS, "100m"), [
    { atleta: "Ana Lima", clube: "Orcampi", marca: "11.95" },
    { atleta: "Caio Reis", clube: "Pinheiros", marca: "11.95" },
    { atleta: "Bia Souza", clube: "Vasco", marca: "12.00" },
    { atleta: "Eli Costa", clube: "Sesi", marca: "12.40" },
  ]);
});

test("quadro de medalhas: empate no 3º lugar dá dois bronzes", () => {
  const regs = [
    r("A", "C1", "100m", "10.00"),
    r("B", "C2", "100m", "10.10"),
    r("C", "C3", "100m", "10.20"),
    r("D", "C4", "100m", "10.20"),
    r("E", "C5", "100m", "10.30"),
  ];
  assert.deepEqual(quadroDeMedalhas(regs), [
    { clube: "C1", ouro: 1, prata: 0, bronze: 0 },
    { clube: "C2", ouro: 0, prata: 1, bronze: 0 },
    { clube: "C3", ouro: 0, prata: 0, bronze: 1 },
    { clube: "C4", ouro: 0, prata: 0, bronze: 1 },
  ]);
});


test("campo: maior marca vence e formato M.cc", () => {
  const regs = [
    r("Ana", "A", "salto em distância", "6.45"),
    r("Bia", "B", "salto em distância", "6.80"),
    r(" Ana ", "C", "salto em distância", "6.90"),
    r("Caio", "D", "salto em distância", "DNF"),
    r("Duda", "E", "arremesso de peso", "15.02"),
    r("Eli", "F", "arremesso de peso", "85.30"),
  ];
  assert.deepEqual(melhoresMarcas(regs, "salto em distância"), [
    { atleta: "Ana", clube: "C", marca: "6.90" },
    { atleta: "Bia", clube: "B", marca: "6.80" },
  ]);
  assert.deepEqual(melhoresMarcas(regs, "arremesso de peso").map((m) => m.marca), ["85.30", "15.02"]);
});

test("vento acima de 2.0 invalida a marca", () => {
  const regs = [
    r("Ana", "A", "100m", "10.90", 2.1),
    r("Ana", "B", "100m", "11.20", 2.0),
    r("Bia", "C", "100m", "11.00", 3.5),
    r("Caio", "D", "100m", "11.10"),
    r("Duda", "E", "salto em distância", "8.00", 2.4),
    r("Duda", "F", "salto em distância", "7.10", -1.0),
  ];
  assert.deepEqual(melhoresMarcas(regs, "100m"), [
    { atleta: "Caio", clube: "D", marca: "11.10" },
    { atleta: "Ana", clube: "B", marca: "11.20" },
  ]);
  assert.deepEqual(melhoresMarcas(regs, "salto em distância"), [{ atleta: "Duda", clube: "F", marca: "7.10" }]);
});

test("DQ em qualquer registro exclui o atleta da prova", () => {
  const regs = [
    r("Ana Lima", "A", "400m", "52.00"),
    r(" Ana   Lima", "A", "400m", "DQ"),
    r("Bia", "B", "400m", "55.00"),
    r("Bia", "B", "800m", "DQ"),
  ];
  assert.deepEqual(melhoresMarcas(regs, "400m").map((m) => m.atleta), ["Bia"]);
  assert.deepEqual(quadroDeMedalhas(regs), [{ clube: "B", ouro: 1, prata: 0, bronze: 0 }]);
});

test("mesmo atleta repete a melhor marca: vale o primeiro registro", () => {
  const regs = [
    r("Ana", "Primeiro", "100m", "11.00"),
    r("Ana", "Segundo", "100m", "11.00"),
    r("Bia", "X", "salto com vara", "4.50"),
    r("Bia", "Y", "salto com vara", "4.50"),
  ];
  assert.equal(melhoresMarcas(regs, "100m")[0].clube, "Primeiro");
  assert.equal(melhoresMarcas(regs, "salto com vara")[0].clube, "X");
});

test("aleatório com seed: confere melhores marcas com oráculo", () => {
  let semente = 99;
  const aleatorio = (n: number) => (semente = (semente * 1103515245 + 12345) % 2147483648) % n;
  const provas = ["100m", "1500m", "salto em altura"];
  const regs: Registro[] = [];
  for (let i = 0; i < 400; i++) {
    const prova = provas[aleatorio(3)];
    const atleta = ["Ana", " Ana", "Bia", "Caio", "Duda", "Eli", "Fê"][aleatorio(7)];
    const sorteio = aleatorio(151);
    let marca: string;
    if (sorteio === 0) marca = "DQ";
    else if (sorteio < 15) marca = "DNF";
    else if (prova === "salto em altura") marca = `${1 + aleatorio(2)}.${String(aleatorio(100)).padStart(2, "0")}`;
    else if (prova === "100m") marca = `${10 + aleatorio(3)}.${String(aleatorio(100)).padStart(2, "0")}`;
    else marca = `${3 + aleatorio(2)}:${String(aleatorio(60)).padStart(2, "0")}.${String(aleatorio(100)).padStart(2, "0")}`;
    const vento = aleatorio(4) === 0 ? aleatorio(40) / 10 : undefined;
    regs.push(r(atleta, `C${aleatorio(5)}`, prova, marca, vento));
  }
  for (const prova of provas) {
    const campo = prova.startsWith("salto");
    const valor = (m: string) => {
      const [a, b] = m.split(":");
      return b === undefined ? Math.round(Number(a) * 100) : Number(a) * 6000 + Math.round(Number(b) * 100);
    };
    const dq = new Set(regs.filter((x) => x.prova === prova && x.marca === "DQ").map((x) => x.atleta.trim()));
    const melhor = new Map<string, number>();
    for (const x of regs) {
      if (x.prova !== prova || x.marca === "DQ" || x.marca === "DNF" || dq.has(x.atleta.trim())) continue;
      if (x.vento !== undefined && x.vento > 2) continue;
      const v = valor(x.marca);
      const atual = melhor.get(x.atleta.trim());
      if (atual === undefined || (campo ? v > atual : v < atual)) melhor.set(x.atleta.trim(), v);
    }
    const fmtTempo = (v: number) => {
      const cc = String(v % 100).padStart(2, "0");
      const totSeg = Math.floor(v / 100);
      if (totSeg < 60) return `${totSeg}.${cc}`;
      return `${Math.floor(totSeg / 60)}:${String(totSeg % 60).padStart(2, "0")}.${cc}`;
    };
    const obtido = melhoresMarcas(regs, prova);
    assert.ok(obtido.length >= 2, prova);
    assert.deepEqual(obtido.map((m) => m.atleta).sort(), [...melhor.keys()].sort(), prova);
    for (const m of obtido) {
      const v = melhor.get(m.atleta)!;
      assert.equal(m.marca, campo ? `${Math.floor(v / 100)}.${String(v % 100).padStart(2, "0")}` : fmtTempo(v));
    }
    const vals = obtido.map((m) => melhor.get(m.atleta)!);
    for (let i = 1; i < vals.length; i++) assert.ok(campo ? vals[i - 1] >= vals[i] : vals[i - 1] <= vals[i]);
  }
});

// ---- v4d: clubes normalizados (1ª grafia), pontuacaoPorClube com empates e arredondamento por atleta ----

const pontuacao = (regs: Registro[]) => pontuacaoPorClube(regs);

test("clubes: mesma chave, grafia da primeira ocorrência no array inteiro", () => {
  const regs = [
    r("Z", "  Esporte   Clube ", "200m", "25.00"),
    r("A", "esporte clube", "100m", "10.00"),
    r("B", "ESPORTE CLUBE", "100m", "10.20"),
    r("C", "Vasco", "100m", "10.10"),
  ];
  assert.deepEqual(melhoresMarcas(regs, "100m"), [
    { atleta: "A", clube: "Esporte Clube", marca: "10.00" },
    { atleta: "C", clube: "Vasco", marca: "10.10" },
    { atleta: "B", clube: "Esporte Clube", marca: "10.20" },
  ]);
  assert.deepEqual(quadroDeMedalhas(regs), [
    { clube: "Esporte Clube", ouro: 2, prata: 0, bronze: 1 },
    { clube: "Vasco", ouro: 0, prata: 1, bronze: 0 },
  ]);
});

test("pontuacaoPorClube: empate reparte a soma das posições ocupadas", () => {
  const regs = [
    r("A", "C1", "100m", "10.00"), r("B", "C2", "100m", "10.00"),   // 1º-2º: (8+7)/2 = 7.50
    r("C", "C3", "100m", "10.10"),                                   // 3º: 6
    r("D", "C1", "100m", "10.20"), r("E", "C4", "100m", "10.20"), r("F", "C5", "100m", "10.20"), // 4º-6º: (5+4+3)/3 = 4
  ];
  assert.deepEqual(pontuacao(regs), [
    { clube: "C1", pontos: "11.50" }, { clube: "C2", pontos: "7.50" }, { clube: "C3", pontos: "6.00" },
    { clube: "C4", pontos: "4.00" }, { clube: "C5", pontos: "4.00" },
  ]);
});

test("pontuacaoPorClube: arredonda cada atleta (meio para cima) antes de somar", () => {
  const regs: Registro[] = [];
  for (let i = 0; i < 7; i++) regs.push(r(`T${i}`, "Topo", "400m", `${50 + i}.00`)); // 1º..7º: 8+7+6+5+4+3+2 = 35
  for (let i = 0; i < 3; i++) regs.push(r(`X${i}`, "Três", "400m", "59.00"));       // 8º-10º: 1/3 = 0.33 cada
  for (let i = 0; i < 7; i++) regs.push(r(`S${i}`, `S${i}`, "800m", `${2}:0${i}.00`)); // 1º..7º
  for (let i = 0; i < 8; i++) regs.push(r(`O${i}`, i < 3 ? "Oito" : `Outro${i}`, "800m", "2:09.00")); // 8º-15º: 1/8 = 0.125 -> 0.13
  const p = pontuacao(regs);
  assert.deepEqual(p.find((x) => x.clube === "Três"), { clube: "Três", pontos: "0.99" });
  assert.deepEqual(p.find((x) => x.clube === "Oito"), { clube: "Oito", pontos: "0.39" });
  assert.deepEqual(p.find((x) => x.clube === "Outro7"), { clube: "Outro7", pontos: "0.13" });
  assert.deepEqual(p[0], { clube: "Topo", pontos: "35.00" });
});

