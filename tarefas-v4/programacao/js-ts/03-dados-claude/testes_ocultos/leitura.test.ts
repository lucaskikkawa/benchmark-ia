import { test } from "node:test";
import assert from "node:assert/strict";
import { ErroLeitura, lerCsv } from "../leitura.ts";

test("lerCsv: cabeçalho em qualquer ordem, BOM, vento opcional e linhas em branco", () => {
  const texto = "﻿Prova; MARCA ;Atleta;Clube;Vento;obs\r\n100m; 10.52 ; Ana  Lima ;Pinheiros; 1.5;x\n\n" +
    "salto em distância;7.45;Bia;  Vasco ;;y\n100m;DNF;Caio;X;-0.3;\n";
  assert.deepEqual(lerCsv(texto), [
    { atleta: "Ana  Lima", clube: "Pinheiros", prova: "100m", marca: "10.52", vento: 1.5 },
    { atleta: "Bia", clube: "Vasco", prova: "salto em distância", marca: "7.45" },
    { atleta: "Caio", clube: "X", prova: "100m", marca: "DNF", vento: -0.3 },
  ]);
  assert.deepEqual(lerCsv("atleta;clube;prova;marca\nAna;A;400m;1:01.20"), [
    { atleta: "Ana", clube: "A", prova: "400m", marca: "1:01.20" }]);
  assert.deepEqual(lerCsv("atleta;clube;prova;marca\n"), []);
});

test("lerCsv: erros com o número da linha", () => {
  const casos: [string, number][] = [
    ["atleta;clube;marca\nAna;A;10.00", 1],
    ["atleta;clube;prova;marca\nAna;A;100m;10.00\n\nBia;B;100m", 4],
    ["atleta;clube;prova;marca;vento\nAna;A;100m;10.00;forte", 2],
    ["atleta;clube;prova;marca;vento\nAna;A;100m;10.00;1,5", 2],
    ["atleta;clube;prova;marca\n;A;100m;10.00", 2],
    ["atleta;clube;prova;marca\nAna;A;100m;10.00\nBia;B;  ;10.00", 3],
  ];
  for (const [texto, linha] of casos) {
    assert.throws(() => lerCsv(texto), (e: unknown) => e instanceof ErroLeitura && e.linha === linha
      && e.message.includes(`linha ${linha}`) && e instanceof Error, texto);
  }
});

test("lerCsv: marca validada conforme o tipo da prova", () => {
  assert.throws(() => lerCsv("atleta;clube;prova;marca\nAna;A;100m;10.00\nBia;B;salto triplo;1:20.00"),
    (e: unknown) => e instanceof ErroLeitura && e.linha === 3);
  assert.throws(() => lerCsv("atleta;clube;prova;marca\nAna;A;arremesso de peso;10.5"),
    (e: unknown) => e instanceof ErroLeitura && e.linha === 2);
  assert.equal(lerCsv("atleta;clube;prova;marca\nAna;A;arremesso de peso;19.05")[0].marca, "19.05");
});
