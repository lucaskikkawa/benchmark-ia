# 02 - API REST de Agendamento de Vacinação em Camadas (TypeScript / Node 24)

Entregue validacao.ts, repositorio.ts, servico.ts e servidor.ts. Use módulos nativos do Node 24, imports .ts e TypeScript apagável, sem npm.

### 1. `validacao.ts`
Exporte:
- `CodigoErro = "VALIDACAO" | "NAO_ENCONTRADO" | "CONFLITO" | "PRECONDICAO" | "REGRA_NEGOCIO"`
- `ErroDominio extends Error`: propriedades `readonly codigo: CodigoErro` e `name = "ErroDominio"`; construtor `(codigo: CodigoErro, mensagem: string)`.
- Tipos:
  - `LoteEntrada = { codigo: string; codigo_chave: string; vacina: string; doses_totais: number; validade: string }`
  - `AgendamentoEntrada = { cpf: string; paciente: string; codigo_lote: string; codigo_lote_chave: string; data: string }`
  - `PatchEntrada = { data?: string; codigo_lote?: string; codigo_lote_chave?: string }`
  - `FiltroLotes = { vacina?: string; disponiveis?: boolean }`
- Funções (lançam `ErroDominio("VALIDACAO", ...)` em entrada inválida):
  - `normalizarTexto(valor: unknown): string`: exige `string`, aplica `.normalize("NFC").trim().replace(/\s+/g, " ")`, rejeita vazio.
  - `normalizarCpf(valor: unknown): string`: exige `string`, remove `.` e `-`, exige exatamente 11 dígitos (`/^\d{11}$/`).
  - `validarData(valor: unknown): string`: exige formato `YYYY-MM-DD` e data real no calendário gregoriano (incluindo anos bissextos).
  - `somarUmMes(data: string): string`: valida `data` e soma 1 mês de calendário, ajustando o dia para o último dia do mês destino quando necessário (ex.: `2024-01-31 -> 2024-02-29`, `2025-01-31 -> 2025-02-28`, `2025-12-31 -> 2026-01-31`).
  - `parseIfMatch(header: string | undefined): number | undefined`: se `undefined` retorna `undefined`; senão exige formato exato `"v<N>"` (após `trim()`, inteiro `N >= 1`) e retorna `N`.
  - `validarNovoLote(corpo: unknown): LoteEntrada`: exige objeto não-array com `codigo` (texto; `codigo_chave = codigo.toLowerCase()`), `vacina` (texto), `doses_totais` (inteiro `>= 1`), `validade` (`validarData`).
  - `validarNovoAgendamento(corpo: unknown): AgendamentoEntrada`: objeto com `cpf`, `paciente`, `codigo_lote` (+ `codigo_lote_chave = codigo_lote.toLowerCase()`), `data`.
  - `validarPatchAgendamento(corpo: unknown): PatchEntrada`: objeto com pelo menos um entre `data` (`validarData`) e `codigo_lote` (texto + `codigo_lote_chave`).
  - `validarFiltrosLotes(params: URLSearchParams): FiltroLotes`: `vacina` (se presente, `normalizarTexto`), `disponiveis` (se presente, apenas `"true"` ou `"false"`).

### 2. `repositorio.ts`
Exporte:
- Tipos: `StatusAgendamento = "agendado" | "cancelado" | "concluido"`, `Lote = { codigo, vacina, doses_totais, doses_disponiveis, validade }`, `Agendamento = { id, cpf, paciente, codigo_lote, vacina, data, status, versao }`, `RegistroIdempotencia = { assinatura: string; agendamento: Agendamento }`, `RepositorioVacinacao`.
- `criarRepositorio()` retornando objeto com métodos (sempre retornando cópias defensivas para impedir mutação externa):
  - `salvarLote(codigoChave, lote): Lote` — chave duplicada -> `CONFLITO`.
  - `obterLote(codigoChave): Lote | undefined`
  - `listarLotes(): Lote[]` — ordenado lexicograficamente por `codigo` (`a < b ? -1 : a > b ? 1 : 0`).
  - `ajustarEstoque(codigoChave, delta): void` — ausente -> `NAO_ENCONTRADO`; resultado `< 0` -> `CONFLITO`.
  - `criarAgendamento(dados): Agendamento` — gera `id` sequencial `AG-0001`, `AG-0002`, ..., `versao: 1`; se `status === "agendado"`, registra ativo para `(cpf, vacina)`.
  - `obterAgendamento(id): Agendamento | undefined` e `listarAgendamentos(): Agendamento[]`.
  - `atualizarAgendamento(id, mudancas, versaoEsperada?): Agendamento` — ausente -> `NAO_ENCONTRADO`; `versaoEsperada` divergente -> `PRECONDICAO`; aplica `codigo_lote`/`data`/`status`, incrementa `versao` em 1, remove de ativos se `status !== "agendado"`, e atualiza `ultimaConcluida` (maior data) se `status === "concluido"`.
  - `temAtivo(cpf, vacina): boolean`, `ultimaConcluida(cpf, vacina): string | undefined`, `obterIdempotencia(chave)`, `salvarIdempotencia(chave, registro)`.

### 3. `servico.ts`
Exporte:
- Tipos: `ResultadoCriacao = { criado: boolean; agendamento: Agendamento }`, `ResumoVacina = { vacina, lotes, doses_totais, doses_disponiveis, agendados, concluidos, cancelados, taxa_utilizacao }`, `ServicoVacinacao`.
- `calcularTaxaUtilizacao(utilizadas: number, totais: number): number`: se `totais <= 0 || utilizadas <= 0` retorna `0`; senão percentual em `[0, 100]` arredondado para 2 casas decimais em modo **half-up exato** (usando `BigInt`, sem erro de ponto flutuante).
- `criarServico(repo = criarRepositorio())`:
  - `cadastrarLote(e)`: cria lote com `doses_disponiveis = e.doses_totais`.
  - `listarLotes(f = {})`: filtra por `vacina` (exata após normalização) e `disponiveis` (`> 0` vs `=== 0`).
  - `criarAgendamento(e, chaveIdem?)`:
    - Assinatura canônica: `[e.cpf, e.paciente, e.codigo_lote_chave, e.data]`. Se `chaveIdem` já existir: mesma assinatura -> `{ criado: false, agendamento }` (sem consumir nova dose); assinatura diferente -> `CONFLITO`.
    - Valida: lote existe (`NAO_ENCONTRADO`), `e.data <= lote.validade` (`REGRA_NEGOCIO`), `doses_disponiveis > 0` (`CONFLITO`), não há ativo para `(cpf, vacina)` (`CONFLITO`), e se houver dose concluída anterior da mesma vacina exige `e.data >= somarUmMes(ultima)` (`REGRA_NEGOCIO`).
    - Consome 1 dose, cria agendamento (`status: "agendado"`), salva idempotência (se `chaveIdem` definida) e retorna `{ criado: true, agendamento }`.
  - `obterAgendamento(id)`: ausente -> `NAO_ENCONTRADO`.
  - `reagendar(id, patch, versaoEsperada?)`: exige agendamento existente (`NAO_ENCONTRADO`), `versaoEsperada` compatível (`PRECONDICAO`) e `status === "agendado"` (`CONFLITO`). Valida lote destino existente (`NAO_ENCONTRADO`), mesma vacina (`REGRA_NEGOCIO`), `dataEfetiva <= loteAlvo.validade` (`REGRA_NEGOCIO`), regra de reforço (`REGRA_NEGOCIO`). Se trocar de lote, exige `doses_disponiveis > 0` no destino (`CONFLITO`) e transfere 1 dose (+1 antigo, -1 novo) antes de atualizar e incrementar `versao`.
  - `cancelar(id, versaoEsperada?)`: exige ativo (+ `PRECONDICAO`), altera para `"cancelado"` e devolve 1 dose ao lote.
  - `concluir(id, versaoEsperada?)`: exige ativo (+ `PRECONDICAO`), altera para `"concluido"` (sem devolver dose).
  - `resumo()`: agrupa por `vacina` (ordenado lexicograficamente por `vacina`), contabilizando lotes, doses, agendados/concluidos/cancelados e `taxa_utilizacao` sobre `(doses_totais - doses_disponiveis) / doses_totais`.

### 4. `servidor.ts`
Exporte:
- `erroParaStatus(erro: unknown): { status: number; mensagem: string }`: mapeia `VALIDACAO -> 400`, `NAO_ENCONTRADO -> 404`, `CONFLITO -> 409`, `PRECONDICAO -> 412`, `REGRA_NEGOCIO -> 422`, e outros erros -> `500`.
- `criarServidor(servico = criarServico()): http.Server`:
  - Todas as respostas são JSON (`Content-Type: application/json; charset=utf-8`). Erros retornam `{ erro: mensagem }`. JSON malformado -> 400.
  - Rotas:
    - `GET /resumo` -> `200 { vacinas }`
    - `GET /lotes` -> `200 { lotes }` (suporta `?vacina=...&disponiveis=true|false`)
    - `POST /lotes` -> `201 Lote`
    - `POST /agendamentos` -> aceita `Idempotency-Key` (se presente, validado com `normalizarTexto`); retorna `201` (criado) ou `200` (reutilizado) com cabeçalho `ETag: "v<versao>"`
    - `GET /agendamentos/:id` -> `200 Agendamento` + `ETag`
    - `PATCH /agendamentos/:id` -> aceita `If-Match`, retorna `200 Agendamento` + `ETag`
    - `DELETE /agendamentos/:id` -> aceita `If-Match`, retorna `200 Agendamento` + `ETag`
    - `POST /agendamentos/:id/concluir` -> aceita `If-Match`, retorna `200 Agendamento` + `ETag`
    - Método não permitido em rota existente -> `405`; rota inexistente -> `404`.
