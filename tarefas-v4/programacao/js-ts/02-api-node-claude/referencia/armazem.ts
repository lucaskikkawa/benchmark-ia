// Persistência assíncrona do Estado em JSON: gravações em fila (ordem das chamadas) e atômicas (tmp + rename).
import { readFile, rename, writeFile } from "node:fs/promises";
import type { Estado } from "./acervo.ts";

export function criarArmazem(arquivo: string): { carregar(): Promise<Estado | null>; salvar(estado: Estado): Promise<void> } {
  let fila: Promise<void> = Promise.resolve();

  async function gravar(conteudo: string): Promise<void> {
    const temporario = `${arquivo}.tmp`;
    await writeFile(temporario, conteudo, "utf8");
    await rename(temporario, arquivo);
  }

  return {
    async carregar() {
      let texto: string;
      try {
        texto = await readFile(arquivo, "utf8");
      } catch (erro) {
        if ((erro as NodeJS.ErrnoException).code === "ENOENT") return null;
        throw erro;
      }
      const estado = JSON.parse(texto) as Estado;
      if (typeof estado?.proximoId !== "number" || !Array.isArray(estado.livros)) throw new Error("arquivo de acervo inválido");
      return estado;
    },

    salvar(estado) {
      const conteudo = JSON.stringify(estado); // serializa já: mudanças posteriores no objeto não afetam
      const vez = fila.then(() => gravar(conteudo));
      fila = vez.catch(() => {});
      return vez;
    },
  };
}
