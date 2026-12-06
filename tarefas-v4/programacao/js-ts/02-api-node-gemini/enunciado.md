# 02 - API HTTP de Agendamento de Vacinação (`node:http` / TypeScript)

Implemente uma API HTTP em `servidor.ts` na raiz do diretório de trabalho utilizando exclusivamente a biblioteca padrão do **Node 24** (`node:http`, `node:url`, etc.) e sintaxe TypeScript apagável (*type stripping* nativo: sem `enum`, `namespace` ou *parameter properties*; imports locais com extensão `.ts`).

## Exportação Obrigatória (`servidor.ts`)

```ts
import type http from "node:http";

export function criarServidor(): http.Server
```

- Cada chamada a `criarServidor()` deve inicializar seu **próprio estado em memória isolado** (sem estado global compartilhado no módulo).
- Não chame `.listen()` dentro de `criarServidor()`; quem testa controla a porta (ex.: `listen(0, "127.0.0.1")`) e o `.close()`.
- Todas as respostas devem retornar JSON válido com cabeçalho `Content-Type` contendo `application/json`.

## Endpoints e Regras

### Regras gerais de protocolo
- Corpo JSON malformado (ou não-objeto) em `POST`: status **`400`** com `{"erro": "..."}`.
- Rota inexistente: status **`404`** com `{"erro": "..."}`.
- Método HTTP não suportado em rota conhecida (ex.: `DELETE /lotes`, `POST /saude`, `PUT /agendamentos`): status **`405`** com `{"erro": "..."}`.
- Datas válidas devem seguir exatamente `"YYYY-MM-DD"` e representar uma data real do calendário (ex.: `"2026-02-30"` deve ser rejeitada com `400`).
- CPFs são normalizados removendo `.` e `-`; após normalização, devem conter exatamente **11 dígitos numéricos** (`^\d{11}$`), caso contrário `400`.

### 1. `GET /saude`
- Retorna **`200`** com `{"status": "ok"}`.

### 2. `POST /lotes`
Cadastra um lote de vacinas.
- Corpo esperado:
  ```json
  { "codigo": "L-001", "vacina": "Influenza", "doses_totais": 100, "validade": "2026-12-31" }
  ```
- Validações:
  - `codigo` e `vacina`: strings não vazias (após `trim()`).
  - `doses_totais`: inteiro `>= 1`.
  - `validade`: data calendário válida `"YYYY-MM-DD"`.
  - Qualquer violação -> **`400`**.
  - Se já existir lote com o mesmo `codigo` -> **`409`**.
- Sucesso -> **`201`** com:
  ```json
  { "codigo": "L-001", "vacina": "Influenza", "doses_totais": 100, "doses_disponiveis": 100, "validade": "2026-12-31" }
  ```

### 3. `GET /lotes`
- Aceita filtro opcional por query string `?vacina=...` (correspondência exata com `vacina`).
- Retorna **`200`** com `{"lotes": [...]}` ordenados por `codigo` crescente, na ordem lexicográfica dos operadores `<` e `>` do JavaScript.

### 4. `POST /agendamentos`
Agenda uma dose para um paciente.
- Corpo esperado:
  ```json
  { "cpf": "123.456.789-01", "paciente": "Maria Silva", "codigo_lote": "L-001", "data": "2026-06-15" }
  ```
- Validações e regras de negócio (nesta ordem):
  1. Formato dos campos (`cpf` normalizado com 11 dígitos, `paciente` e `codigo_lote` strings não vazias, `data` calendário válida `"YYYY-MM-DD"`) -> **`400`**.
  2. Lote `codigo_lote` não encontrado -> **`404`**.
  3. Lote vencido na data agendada (`data > lote.validade`) -> **`422`**. (Note: `data === lote.validade` é aceita!)
  4. Estoque esgotado (`lote.doses_disponiveis <= 0`) -> **`409`**.
  5. Mesmo `cpf` (normalizado) já possui um agendamento com `status === "agendado"` para a **mesma `vacina`** (mesmo em lote diferente) -> **`409`**. (Um agendamento anterior `"cancelado"` não impede novo agendamento, e o mesmo CPF pode agendar vacinas diferentes.)
- Sucesso: decrementa `doses_disponiveis` do lote em `1` e retorna **`201`** com:
  ```json
  {
    "id": "...",
    "cpf": "12345678901",
    "paciente": "Maria Silva",
    "codigo_lote": "L-001",
    "vacina": "Influenza",
    "data": "2026-06-15",
    "status": "agendado"
  }
  ```

### 5. `DELETE /agendamentos/:id`
Cancela um agendamento existente.
- Se `:id` não existir -> **`404`**.
- Se o agendamento já estiver `"cancelado"` -> **`409`** (e **não** devolve dose novamente ao lote).
- Caso contrário: altera `status` para `"cancelado"`, devolve `+1` dose a `doses_disponiveis` do lote correspondente e retorna **`200`** com o objeto do agendamento atualizado.

### 6. `GET /agendamentos`
- Aceita filtros opcionais: `?cpf=...` (normalizando `.` e `-`) e/ou `?status=agendado|cancelado`.
- Se `status` for informado com valor diferente de `"agendado"` ou `"cancelado"` -> **`400`**.
- Retorna **`200`** com `{"agendamentos": [...]}` na ordem de criação.

## Arquivo a entregar
- `servidor.ts` na raiz do diretório de trabalho.
