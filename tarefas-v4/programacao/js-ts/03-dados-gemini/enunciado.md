# 03 - Analisador de Grade Curricular e Pré-requisitos (TypeScript / Node 24)

Implemente o módulo `grade.ts` na raiz do diretório de trabalho utilizando **Node 24 com type stripping nativo** (zero dependências npm; apenas sintaxe TypeScript apagável — sem `enum`, `namespace` ou *parameter properties* — e imports com extensão `.ts`).

## Tipos e Assinaturas Exportadas (`grade.ts`)

```ts
export interface Disciplina {
  codigo: string;
  nome: string;
  creditos: number;
  prerequisitos: string[];
  obrigatoria: boolean;
}

export interface RegistroHistorico {
  codigo: string;
  semestre: string;
  nota: number | null;
  status: "aprovado" | "reprovado" | "trancado" | "cursando";
}

export interface DisciplinaBloqueada {
  codigo: string;
  faltando: string[];
}

export interface RelatorioGrade {
  creditosConcluidos: number;
  creditosObrigatoriosPendentes: number;
  cr: number | null;
  elegiveis: string[];
  bloqueadas: DisciplinaBloqueada[];
  semestresMinimosRestantes: number;
}

export class ErroGrade extends Error { ... }

export function analisarGrade(
  disciplinas: Disciplina[],
  historico: RegistroHistorico[],
): RelatorioGrade
```

## Especificação

### 1. Validações (levantar `ErroGrade`)
- Código duplicado em `disciplinas` ou `codigo` vazio -> `ErroGrade`.
- `creditos` não inteiro ou `< 1` -> `ErroGrade`.
- Pré-requisito que referencia um `codigo` inexistente em `disciplinas` -> `ErroGrade`.
- **Ciclo de pré-requisitos** (auto-referência ou ciclo de qualquer comprimento no grafo direcionado de pré-requisitos) -> `ErroGrade`.
- Registro em `historico` cujo `codigo` não existe em `disciplinas` -> `ErroGrade`.
- Registro em `historico` com `status` `"aprovado"` ou `"reprovado"` cuja `nota` seja `null`, não finita ou fora do intervalo `[0, 10]` -> `ErroGrade`.

### 2. Regras de cálculo
1. **Estado das disciplinas**:
   - Uma disciplina é considerada **concluída** se houver ao menos um registro em `historico` com `status === "aprovado"` para o seu `codigo` (mesmo que tenha havido reprovação ou trancamento em semestres anteriores).
   - Uma disciplina está **cursando** se **não** estiver concluída e houver ao menos um registro com `status === "cursando"`.
2. **`creditosConcluidos`**:
   - Soma de `creditos` das disciplinas distintas concluídas (se `"aprovado"` aparecer mais de uma vez para o mesmo `codigo`, os créditos contam apenas uma vez).
3. **`creditosObrigatoriosPendentes`**:
   - Soma de `creditos` das disciplinas com `obrigatoria === true` que **não** estão concluídas (disciplinas em `"cursando"` ainda contam como pendentes até serem aprovadas).
4. **`cr`** (Coeficiente de Rendimento):
   - Média ponderada de `nota` pelos `creditos` da disciplina considerando **todos** os registros do `historico` com `status === "aprovado"` ou `"reprovado"` (reprovações entram no cálculo; `"trancado"` e `"cursando"` são ignorados).
   - Arredondado para 2 casas decimais (`Math.round((somaNotasPonderadas / somaCreditos) * 100) / 100`), ou `null` se não houver nenhum registro `"aprovado"` ou `"reprovado"`.
5. **`elegiveis`**:
   - Códigos das disciplinas que **não** estão concluídas e **não** estão `"cursando"`, e cujos **todos** os pré-requisitos diretos já estão concluídos.
   - Ordenados lexicograficamente (`a < b ? -1 : a > b ? 1 : 0`).
6. **`bloqueadas`**:
   - Para cada disciplina que **não** está concluída e **não** está `"cursando"` e possui ao menos 1 pré-requisito direto não concluído: `{ codigo, faltando }`, onde `faltando` é a lista deduplicada e ordenada lexicograficamente dos pré-requisitos diretos ainda não concluídos.
   - Lista ordenada lexicograficamente por `codigo`.
7. **`semestresMinimosRestantes`**:
   - Considere o subconjunto $U$ formado por todas as disciplinas **não concluídas** que são obrigatórias (`obrigatoria === true`) **ou** que sejam pré-requisitos (diretos ou transitivos) de alguma obrigatória não concluída. Ao identificar pré-requisitos transitivos, percorra o grafo completo, inclusive caminhos que passem por disciplinas já concluídas.
   - Se $U$ for vazio (todas as obrigatórias já foram concluídas), retorne `0`.
   - Caso contrário, a profundidade de cada $c \in U$ é $1 + \max(\{0\} \cup \{\text{prof}(p) : p \in \text{prerequisitos}(c) \cap U\})$, e `semestresMinimosRestantes` é o máximo das profundidades em $U$ (assumindo que disciplinas sem dependência entre si podem ser cursadas em paralelo no mesmo semestre, e disciplinas `"cursando"` ainda contam como 1 semestre em andamento).
8. **Imutabilidade**: não modifique `disciplinas`, `historico` nem os objetos/arrays internos recebidos.

## Arquivo a entregar
- `grade.ts` na raiz do diretório de trabalho.
