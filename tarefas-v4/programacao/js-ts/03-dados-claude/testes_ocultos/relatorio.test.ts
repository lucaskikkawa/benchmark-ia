import { test } from "node:test";
import assert from "node:assert/strict";
import { mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { ErroLeitura } from "../leitura.ts";
import { executar, gerarRelatorio } from "../relatorio.ts";

const CAB = "atleta;clube;prova;marca;vento";
const CSV = [
  CAB,
  " Ana  Lima ; Pinheiros ;100m;11.90;1.0",
  "Bia Souza;VASCO;100m;11.80;2.1",
  "Bia Souza;vasco;100m;12.05;",
  "Caio Reis;pinheiros;100m;12.05;0.0",
  "Davi;Flamengo;100m;DQ;",
  "Davi;Flamengo;100m;11.00;",
  "Eva;Flamengo;salto em distância;6.10;",
  "Fabi;Vasco ;salto em distância;6.35;2.0",
  "Gil;Pinheiros;salto em distância;6.10;",
  "Ana Lima;Pinheiros;1500m;DNF;",
].join("\n");

function dir(): string {
  return mkdtempSync(join(tmpdir(), "atletismo-"));
}

test("relatório completo: provas ordenadas, medalhas e pontuação", () => {
  assert.deepEqual(gerarRelatorio(CSV), {
    provas: {
      "100m": [
        { atleta: "Ana Lima", clube: "Pinheiros", marca: "11.90" },
        { atleta: "Bia Souza", clube: "VASCO", marca: "12.05" },
        { atleta: "Caio Reis", clube: "Pinheiros", marca: "12.05" },
      ],
      "1500m": [],
      "salto em distância": [
        { atleta: "Fabi", clube: "VASCO", marca: "6.35" },
        { atleta: "Eva", clube: "Flamengo", marca: "6.10" },
        { atleta: "Gil", clube: "Pinheiros", marca: "6.10" },
      ],
    },
    medalhas: [
      { clube: "Pinheiros", ouro: 1, prata: 2, bronze: 0 },
      { clube: "VASCO", ouro: 1, prata: 1, bronze: 0 },
      { clube: "Flamengo", ouro: 0, prata: 1, bronze: 0 },
    ],
    pontuacao: [
      { clube: "Pinheiros", pontos: "21.00" },
      { clube: "VASCO", pontos: "14.50" },
      { clube: "Flamengo", pontos: "6.50" },
    ],
    recordes: [],
  });
});

test("recordes: só quando a melhor marca é estritamente melhor, tempo e campo", () => {
  const rel = gerarRelatorio(CSV, { "100m": "11.95", "salto em distância": "6.35", "1500m": "3:40.00", "200m": "20.00" });
  assert.deepEqual(rel.recordes, [{ prova: "100m", atleta: "Ana Lima", marca: "11.90" }]);
  const rel2 = gerarRelatorio(CSV, { "100m": "11.90", "salto em distância": "6.34" });
  assert.deepEqual(rel2.recordes, [{ prova: "salto em distância", atleta: "Fabi", marca: "6.35" }]);
  const rel3 = gerarRelatorio(CSV, { "100m": "DNF" });
  assert.deepEqual(rel3.recordes, [{ prova: "100m", atleta: "Ana Lima", marca: "11.90" }]);
});

test("recorde com marca inválida lança Error", () => {
  assert.throws(() => gerarRelatorio(CSV, { "salto em distância": "6.3" }), Error);
});

test("erro de leitura atravessa o relatório como ErroLeitura", () => {
  const ruim = CSV + "\nZé;X;100m;11,90;";
  assert.throws(() => gerarRelatorio(ruim), (e: unknown) => e instanceof ErroLeitura && e.linha === 12);
});

test("pontuação por CSV com empate triplo e arredondamento por atleta", () => {
  const linhas = [CAB];
  const marcas = ["10.00", "10.10", "10.20", "10.30", "10.40", "10.50", "10.60", "10.70", "10.70", "10.70"];
  marcas.forEach((m, i) => linhas.push(`A${i};${i < 7 ? "Alfa" : ["Beta", "Gama", "Delta"][i - 7]};100m;${m};`));
  const rel = gerarRelatorio(linhas.join("\n"));
  assert.deepEqual(rel.pontuacao, [
    { clube: "Alfa", pontos: "35.00" },
    { clube: "Beta", pontos: "0.33" },
    { clube: "Delta", pontos: "0.33" },
    { clube: "Gama", pontos: "0.33" },
  ]);
});

test("entrada sem registros", () => {
  assert.deepEqual(gerarRelatorio(CAB + "\n"), { provas: {}, medalhas: [], pontuacao: [], recordes: [] });
});

test("executar: lê arquivos e devolve o JSON", async () => {
  const d = dir();
  writeFileSync(join(d, "r.csv"), "﻿" + CSV, "utf8");
  writeFileSync(join(d, "rec.json"), JSON.stringify({ "100m": "11.95" }), "utf8");
  const r = await executar(join(d, "r.csv"), join(d, "rec.json"));
  assert.equal(r.codigo, 0);
  assert.deepEqual(JSON.parse(r.saida), gerarRelatorio(CSV, { "100m": "11.95" }));
  const sem = await executar(join(d, "r.csv"));
  assert.deepEqual(JSON.parse(sem.saida).recordes, []);
});

test("executar: erros viram código 2 com mensagem", async () => {
  const d = dir();
  writeFileSync(join(d, "r.csv"), CSV + "\nZé;X;100m;abc;", "utf8");
  const r = await executar(join(d, "r.csv"));
  assert.equal(r.codigo, 2);
  assert.ok(r.saida.includes("linha 12"), r.saida);
  assert.equal((await executar(join(d, "nao.csv"))).codigo, 2);
  writeFileSync(join(d, "ok.csv"), CSV, "utf8");
  for (const conteudo of ["[1]", "{nao json", '{"100m": 11.9}', "null"]) {
    writeFileSync(join(d, "rec.json"), conteudo, "utf8");
    assert.equal((await executar(join(d, "ok.csv"), join(d, "rec.json"))).codigo, 2, conteudo);
  }
});

test("vento e DQ atravessam a leitura: marca com vento 2.1 ignorada, DQ exclui o atleta", () => {
  const rel = gerarRelatorio([CAB, "Bia;B;100m;10.00;2.1", "Bia;B;100m;10.50;2.0", "Cid;C;100m;10.20;",
                              "Cid;C;100m;DQ;", "Dan;D;100m;10.40;+1.9"].join("\n"));
  assert.deepEqual(rel.provas["100m"], [{ atleta: "Dan", clube: "D", marca: "10.40" }, { atleta: "Bia", clube: "B", marca: "10.50" }]);
});

test("clubes com grafia da primeira ocorrência em todo o arquivo", () => {
  const rel = gerarRelatorio([CAB, "Ana;  sesc   SP ;salto em altura;1.70;", "Bia;SESC SP;100m;12.00;",
                              "Cai;Sesc sp;100m;12.10;"].join("\n"));
  assert.deepEqual(rel.medalhas, [{ clube: "sesc SP", ouro: 2, prata: 1, bronze: 0 }]);
  assert.deepEqual(rel.pontuacao, [{ clube: "sesc SP", pontos: "23.00" }]);
  assert.equal(rel.provas["100m"][1].clube, "sesc SP");
});
