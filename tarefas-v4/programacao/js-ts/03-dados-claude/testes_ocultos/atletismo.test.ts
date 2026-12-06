import { test } from "node:test";
import assert from "node:assert/strict";
import { centesimos, formatarMarca, melhoresMarcas, quadroDeMedalhas } from "../atletismo.ts";
import type { Registro } from "../atletismo.ts";

const r = (atleta: string, clube: string, prova: string, marca: string): Registro => ({ atleta, clube, prova, marca });

test("centesimos: formatos válidos", () => {
  assert.equal(centesimos("9.58"), 958);
  assert.equal(centesimos("10.52"), 1052);
  assert.equal(centesimos("1:52.30"), 11230);
  assert.equal(centesimos("12:05.07"), 72507);
  assert.equal(centesimos(" 0.05 "), 5);
  assert.equal(centesimos("1:00.00"), 6000);
});

test("centesimos: sem marca", () => {
  assert.equal(centesimos("DNF"), null);
  assert.equal(centesimos("DNS"), null);
  assert.equal(centesimos(" DQ "), null);
});

test("centesimos: inválidos lançam Error", () => {
  for (const m of ["10.5", "1:60.00", "abc", "", "-9.58", "1:5.00", "10.523", "1:52:30", "dnf", "1.52.30"]) {
    assert.throws(() => centesimos(m), Error, m);
  }
});

test("formatarMarca", () => {
  assert.equal(formatarMarca(958), "9.58");
  assert.equal(formatarMarca(5), "0.05");
  assert.equal(formatarMarca(5999), "59.99");
  assert.equal(formatarMarca(6000), "1:00.00");
  assert.equal(formatarMarca(11230), "1:52.30");
  assert.equal(formatarMarca(72507), "12:05.07");
});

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

test("melhoresMarcas: prova inexistente, maiúsculas e minutos", () => {
  assert.deepEqual(melhoresMarcas(REGISTROS, "200m"), []);
  assert.deepEqual(melhoresMarcas(REGISTROS, "100M"), []);
  assert.deepEqual(melhoresMarcas(REGISTROS, "800m").map((m) => m.marca), ["1:59.80", "1:59.80", "2:00.00", "2:01.05", "2:03.00"]);
  const outros = [r("ana", "X", "100m", "10.00"), r("Ana", "Y", "100m", "10.00"), r("Zé", "Z", "100m", "9.99")];
  assert.deepEqual(melhoresMarcas(outros, "100m").map((m) => m.atleta), ["Zé", "Ana", "ana"]);
});

test("melhoresMarcas: marca inválida lança Error", () => {
  assert.throws(() => melhoresMarcas([...REGISTROS, r("X", "Y", "100m", "12,10")], "100m"), Error);
});

test("quadro de medalhas com empates", () => {
  // 100m: Ana (Orcampi) e Caio (Pinheiros) ouro; Bia (Vasco) bronze
  // 800m: Fábio (Vasco) e Hugo (Orcampi) ouro; Juca (Pinheiros) bronze
  assert.deepEqual(quadroDeMedalhas(REGISTROS), [
    { clube: "Orcampi", ouro: 2, prata: 0, bronze: 0 },
    { clube: "Pinheiros", ouro: 1, prata: 0, bronze: 1 },
    { clube: "Vasco", ouro: 1, prata: 0, bronze: 1 },
  ]);
});

test("quadro de medalhas: desempates de ordenação e provas com poucos atletas", () => {
  const regs = [
    r("A", "Beta", "60m", "7.00"), r("B", "alfa", "60m", "7.10"), r("C", "Alfa", "60m", "7.20"), r("D", "Gama", "60m", "7.30"),
    r("E", "Gama", "salto", "DNS"), r("F", "Gama", "400m", "50.00"),
    r("G", "Beta", "200m", "21.00"), r("H", "Delta", "200m", "21.50"), r("I", "Delta", "200m", "21.50"), r("J", "Eta", "200m", "22.00"),
  ];
  assert.deepEqual(quadroDeMedalhas(regs), [
    { clube: "Beta", ouro: 2, prata: 0, bronze: 0 },
    { clube: "Gama", ouro: 1, prata: 0, bronze: 0 },
    { clube: "Delta", ouro: 0, prata: 2, bronze: 0 },
    { clube: "alfa", ouro: 0, prata: 1, bronze: 0 },
    { clube: "Alfa", ouro: 0, prata: 0, bronze: 1 },
  ]);
  assert.deepEqual(quadroDeMedalhas([]), []);
});

test("não modifica a entrada", () => {
  const copia = JSON.parse(JSON.stringify(REGISTROS));
  melhoresMarcas(REGISTROS, "100m");
  quadroDeMedalhas(REGISTROS);
  assert.deepEqual(REGISTROS, copia);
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
