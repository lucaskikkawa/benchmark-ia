// Filtros, ordenação e paginação de GET /livros. Ver enunciado.md.
import type { Livro } from "./acervo.ts";

export function consultar(livros: Livro[], params: URLSearchParams): { total: number; itens: Livro[] } {
  throw new Error("não implementado");
}
