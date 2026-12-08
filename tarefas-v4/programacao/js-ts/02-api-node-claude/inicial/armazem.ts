// Persistência assíncrona do Estado em arquivo JSON. Ver enunciado.md.
import type { Estado } from "./acervo.ts";

export function criarArmazem(arquivo: string): { carregar(): Promise<Estado | null>; salvar(estado: Estado): Promise<void> } {
  throw new Error("não implementado");
}
