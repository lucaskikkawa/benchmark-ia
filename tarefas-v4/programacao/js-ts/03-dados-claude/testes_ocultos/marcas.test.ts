import { test } from "node:test";
import assert from "node:assert/strict";
import { centesimos, formatarMarca, formatarPara, lerMarca } from "../marcas.ts";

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


test("lerMarca e formatarPara dependem do tipo da prova", () => {
  assert.equal(lerMarca("salto em distância", " 7.45 "), 745);
  assert.equal(lerMarca("arremesso de peso", "DQ"), null);
  assert.equal(lerMarca("100m", "10.05"), 1005);
  for (const [prova, marca] of [["salto triplo", "1:20.00"], ["salto triplo", "8.1"], ["arremesso de dardo", "120.00"],
                                ["100m", "7.45.00"]]) {
    assert.throws(() => lerMarca(prova, marca), Error, `${prova} ${marca}`);
  }
  assert.equal(lerMarca("Salto em altura", "1.80"), 180); // "Salto" com S maiúsculo não é prova de campo
  assert.equal(formatarPara("arremesso de dardo", 8530), "85.30");
  assert.equal(formatarPara("1500m", 8530), "1:25.30");
  assert.equal(formatarPara("salto em altura", 5), "0.05");
});
