// Leitura do CSV de resultados: cabeçalho flexível, vento opcional, validação com número da linha.
import type { Registro } from "./classificacao.ts";
import { lerMarca } from "./marcas.ts";

const OBRIGATORIAS = ["atleta", "clube", "prova", "marca"] as const;
const VENTO = /^[+-]?\d+(\.\d+)?$/;

export class ErroLeitura extends Error {
  linha: number;
  constructor(mensagem: string, linha: number) {
    super(`linha ${linha}: ${mensagem}`);
    this.name = "ErroLeitura";
    this.linha = linha;
  }
}

/**
 * CSV separado por ";" (BOM opcional), cabeçalho com atleta, clube, prova, marca e, opcional,
 * vento, em qualquer ordem e sem diferenciar maiúsculas. Campos com espaços das pontas
 * removidos; vento vazio = ausente. Linha em branco é ignorada. Campo faltando, atleta/clube/
 * prova vazios, vento inválido ou marca inválida para a prova -> ErroLeitura (linha 1-based).
 */
export function lerCsv(texto: string): Registro[] {
  const linhas = texto.replace(/^﻿/, "").split(/\r?\n/);
  const cabecalho = (linhas[0] ?? "").split(";").map((c) => c.trim().toLowerCase());
  for (const c of OBRIGATORIAS) {
    if (!cabecalho.includes(c)) throw new ErroLeitura(`coluna obrigatória ausente: ${c}`, 1);
  }
  const pos = (c: string) => cabecalho.indexOf(c);
  const registros: Registro[] = [];
  linhas.slice(1).forEach((linha, i) => {
    const numero = i + 2;
    if (linha.trim() === "") return;
    const campos = linha.split(";").map((c) => c.trim());
    if (campos.length < cabecalho.length) throw new ErroLeitura("campos faltando", numero);
    const [atleta, clube, prova, marca] = OBRIGATORIAS.map((c) => campos[pos(c)]);
    if (!atleta || !clube || !prova) throw new ErroLeitura("atleta, clube e prova são obrigatórios", numero);
    const registro: Registro = { atleta, clube, prova, marca };
    const vento = pos("vento") >= 0 ? campos[pos("vento")] : "";
    if (vento !== "") {
      if (!VENTO.test(vento)) throw new ErroLeitura(`vento inválido: ${vento}`, numero);
      registro.vento = Number(vento);
    }
    try {
      lerMarca(prova, marca);
    } catch (e) {
      throw new ErroLeitura((e as Error).message, numero);
    }
    registros.push(registro);
  });
  return registros;
}
