# 01 - Pipeline de Posologia de Medicamentos

Use a biblioteca padrão. Entregue validacao.py, candidatas.py, avaliador.py e posologia.py na raiz.

## Exceções (em `validacao.py`)

- `class ErroValidacaoPosologia(ValueError)`: erro de tipo, formato ou domínio nos dados de entrada.
- `class ErroContratoPosologia(ValueError)`: violação de contrato intermediário recebido por uma etapa posterior (`candidatas.py`, `avaliador.py` ou `posologia.py`).

Nenhuma função de nenhum módulo pode mutar seus argumentos de entrada (mesmo ao lançar exceção).

## Etapa 1 — `validacao.py`

```python
def normalizar_nome_medicamento(nome: str) -> str: ...
def normalizar_prescricoes(
    prescricoes: list[dict],
    inicio_iso: str,
    horas_horizonte: int,
    pausa_diaria: tuple[str, str] | None = None,
) -> dict: ...
```

- normalizar_nome_medicamento exige string não vazia após NFC e colapso de espaços. É idempotente.
- normalizar_prescricoes recebe list[dict] com medicamento, intervalo_horas e dose_mg. Intervalo e dose são positivos. Opcionais: dose_inicial_mg, max_diario_mg e max_24h_mg positivos ou None (padrão); inicio_offset_horas >=0 (padrão 0); max_doses inteiro >=1 ou None; prioridade inteira >=1 (padrão 100, menor primeiro); incompativel_com list[str] (padrão []); janela_conflito_min inteiro >=1 (120); ignorar_pausa bool (False). Numéricos são finitos, sem bool; converta horas e mg via Decimal(str(v)).
- Chave é nome normalizado em casefold, sem duplicatas. Normalize incompatibilidades, rejeite a própria chave, ignore ausentes e simetrize com a maior janela das duas prescrições.
- inicio_iso exige YYYY-MM-DDTHH:MM válido, em ASCII. Horizonte inteiro >=0. Pausa None ou par de HH:MM ASCII válidos e distintos até 23:59; converta para minutos desde meia-noite. Erros desta etapa levantam ErroValidacaoPosologia.

### Contrato intermediário 1 (`plano_normalizado: dict`)
```python
{
    "inicio": datetime,                     # naive, second=0, microsecond=0
    "horas_horizonte": int,                 # >= 0
    "pausa_diaria_min": tuple[int, int] | None,
    "prescricoes": [                        # na ordem de entrada
        {
            "chave": str,                   # medicamento.casefold()
            "medicamento": str,             # NFC + espaços colapsados
            "intervalo_horas": Decimal,
            "dose_mg": Decimal,
            "dose_inicial_mg": Decimal | None,
            "inicio_offset_horas": Decimal,
            "max_diario_mg": Decimal | None,
            "max_24h_mg": Decimal | None,
            "max_doses": int | None,
            "prioridade": int,
            "ignorar_pausa": bool,
        },
    ],
    "incompatibilidades": {chave: {outra_chave: janela_efetiva_min}},  # simétrico
}
```

## Etapa 2 — `candidatas.py`

```python
def gerar_candidatas(plano_normalizado: dict) -> list[dict]: ...
```

- **Validação de junção (1→2)**: exige `plano_normalizado` conforme o Contrato 1 (chaves obrigatórias, `inicio` `datetime` naive de minuto, `horas_horizonte` `int >= 0`, `medicamento` já normalizado em NFC sem espaços extras, `chave == medicamento.casefold()` sem duplicatas, campos numéricos em `Decimal` finito na faixa válida — rejeitando `float`, `pausa_diaria_min` válida, grafo `incompatibilidades` simétrico com chaves exatas de `prescricoes`). Qualquer violação levanta `ErroContratoPosologia`.
- **Geração**: em aritmética `Decimal` exata, para cada prescrição gere `desloc = inicio_offset_horas + k * intervalo_horas` (`k = 0, 1, ...`) enquanto `desloc < Decimal(horas_horizonte)`. O instante é `inicio + timedelta(minutes=int(desloc * 60))` (truncado para minutos inteiros).
- **Ordenação global**: crescente por `(instante, prioridade, chave, medicamento, indice_dose)`.

### Contrato intermediário 2 (`candidatas: list[dict]`)
Cada item tem exatamente:
`{"instante": datetime, "horario": str, "chave": str, "medicamento": str, "prioridade": int, "indice_dose": int}` onde `horario == instante.isoformat(timespec="minutes")`.

## Etapa 3 — `avaliador.py`

```python
def avaliar_candidatas(plano_normalizado: dict, candidatas: list[dict]) -> dict: ...
```

- **Validação de junção (2→3)**: exige `plano_normalizado` conforme o Contrato 1 e `candidatas` sendo `list[dict]` em ordem **não-decrescente** de `"instante"`, com `"instante"` naive de minuto, `"horario" == instante.isoformat(timespec="minutes")`, e `"chave"`/`"medicamento"` consistentes com `plano_normalizado["prescricoes"]`. Violações levantam `ErroContratoPosologia`.
Em ordem das candidatas, use dose_inicial_mg enquanto não houver administração do medicamento e ela estiver definida. Registre a dose calculada inclusive em puladas. O primeiro motivo aplicável impede a administração.

1. pausa_diaria: intervalo semiaberto, inclusive cruzando a meia-noite, salvo ignorar_pausa.
2. limite_total: max_doses atingido.
3. limite_diario: soma do medicamento no dia civil mais dose excede max_diario_mg.
4. limite_24h: soma do medicamento em 0 <= minutos desde administração <1440 mais dose excede max_24h_mg.
5. conflito: última administração de incompatível está a menos da janela efetiva, inclusive no mesmo instante.

Só doses administradas contam. Mantenha janela de 24h incremental e consulte somente a última administração de cada vizinho, para O(N log N + C) no fluxo.

### Contrato intermediário 3 (`resultado_avaliacao: dict`)
```python
{
    "administradas": [{"horario": str, "chave": str, "medicamento": str, "dose_mg": Decimal}],
    "puladas": [{"horario": str, "chave": str, "medicamento": str, "dose_mg": Decimal, "motivo": str}],
    "totais_mg": {medicamento_nfc: Decimal},  # todos os medicamentos de prescricoes (0 se nenhuma dose)
}
```

## Etapa 4 — `posologia.py`

```python
def consolidar_agenda(resultado_avaliacao: dict) -> dict: ...
def gerar_agenda_doses(
    prescricoes: list[dict],
    inicio_iso: str,
    horas_horizonte: int,
    pausa_diaria: tuple[str, str] | None = None,
) -> dict: ...
```

- **Validação de junção (3→4)**: `consolidar_agenda` exige `"administradas"`, `"puladas"` e `"totais_mg"` nos tipos esperados, com `dose_mg` (`Decimal` finito `> 0`), `totais_mg` (`Decimal` finito `>= 0`, chaves `str` não vazias) e `"motivo"` em `{"pausa_diaria", "limite_total", "limite_diario", "limite_24h", "conflito"}`. Violações levantam `ErroContratoPosologia`.
- **Saída final** (dicionário com exatamente 4 chaves):
  - `"doses"`: lista de `{"horario": str, "medicamento": str, "dose_mg": float}` ordenada por `(horario, medicamento.casefold(), medicamento)`.
  - `"puladas"`: lista de `{"horario": str, "medicamento": str, "dose_mg": float, "motivo": str}` ordenada por `(horario, medicamento.casefold(), medicamento)`.
  - `"total_por_medicamento_mg"`: `{medicamento: float}` arredondado para 4 casas decimais com `ROUND_HALF_UP`.
  - `"resumo"`: `{"total_doses": int, "total_puladas": int, "puladas_por_motivo": {motivo: int}}` contendo sempre os 5 motivos válidos (com `0` quando não ocorrerem).
- `gerar_agenda_doses(...)`: orquestra `normalizar_prescricoes` → `gerar_candidatas` → `avaliar_candidatas` → `consolidar_agenda`, propagando `ErroValidacaoPosologia` / `ErroContratoPosologia`.
