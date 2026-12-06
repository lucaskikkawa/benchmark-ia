# 01 - Gerador de Agenda de Posologia de Medicamentos

Implemente a função `gerar_agenda_doses` no arquivo `posologia.py` na raiz do diretório de trabalho.

## Assinatura

```python
def gerar_agenda_doses(
    prescricoes: list[dict],
    inicio_iso: str,
    horas_horizonte: int,
) -> dict:
    ...
```

## Especificação

### Parâmetros de entrada
- `prescricoes`: lista de dicionários, cada um representando uma prescrição médica com as chaves:
  - `"medicamento"` (`str`, obrigatório): nome do medicamento (não pode ser vazio nem conter apenas espaços). Não pode haver dois itens com o mesmo nome exato de `"medicamento"`.
  - `"intervalo_horas"` (`int | float`, obrigatório): intervalo entre doses em horas, estritamente maior que `0` (não pode ser `bool`). Pode ser fracionário (ex.: `4.5` horas = 4h30min).
  - `"dose_mg"` (`int | float`, obrigatório): dose por administração em miligramas, estritamente maior que `0` (não pode ser `bool`).
  - `"inicio_offset_horas"` (`int | float`, opcional, padrão `0`): atraso em horas para a primeira dose a partir de `inicio_iso`; deve ser `>= 0` (não pode ser `bool`).
  - `"max_diario_mg"` (`int | float | None`, opcional, padrão `None`): limite máximo acumulado em miligramas por dia civil (`YYYY-MM-DD`). Se informado (não `None`), deve ser estritamente maior que `0` (não pode ser `bool`).
- `inicio_iso` (`str`): data/hora de início no formato ISO-8601 `YYYY-MM-DDTHH:MM` (ex.: `"2026-05-10T08:00"`), sem fuso horário (`tzinfo` deve ser `None`). Qualquer formato inválido ou com fuso horário deve levantar `ValueError`.
- `horas_horizonte` (`int`): duração da janela em horas, inteiro `>= 0` (não pode ser `bool` nem `float`).

Qualquer violação de tipo/valor dos parâmetros acima ou ausência de chave obrigatória deve levantar `ValueError`.

### Regras de agendamento
1. O horizonte é o intervalo semiaberto `[inicio, inicio + horas_horizonte)` — ou seja, doses exatamente em `inicio` são incluídas, mas doses exatamente em `inicio + horas_horizonte` ficam **fora** do horizonte.
2. Para cada prescrição, as doses programadas ocorrem nos instantes `inicio + inicio_offset_horas + k * intervalo_horas` para `k = 0, 1, 2, ...`, enquanto o instante estiver estritamente antes do fim do horizonte.
   - Calcule os horários sem erro acumulado de ponto flutuante (usando `Decimal` ou minutos/segundos inteiros multiplicados por `k`, em vez de somar `float` repetidamente).
   - O campo `"horario"` na saída deve ser formatado como `"YYYY-MM-DDTHH:MM"`, descartando segundos e frações de segundo.
3. **Limite diário (`max_diario_mg`)**:
   - O limite é contabilizado separadamente por medicamento e por dia civil (`YYYY-MM-DD` da data da dose).
   - Use comparação exata com aritmética decimal (`Decimal`) para evitar falsos estouros por ponto flutuante (ex.: três doses de `0.1` mg cabem em `max_diario_mg = 0.3`).
   - Se `acumulado_do_dia + dose_mg <= max_diario_mg` (ou se `max_diario_mg is None`), a dose é administrada (vai para `"doses"`) e soma ao acumulado do dia.
   - Caso contrário, a dose é ignorada naquele horário: é registrada em `"puladas"` com `"motivo": "limite_diario"` e não altera o acumulado do dia. No dia civil seguinte, o acumulado recomeça em `0`.
4. **Imutabilidade**: a função não deve modificar a lista `prescricoes` nem nenhum dicionário interno recebido.

### Formato de retorno
Retorne um dicionário com exatamente três chaves:
- `"doses"`: lista de dicionários `{"horario": str, "medicamento": str, "dose_mg": float}`, ordenada crescentemente por `(horario, medicamento)`.
- `"puladas"`: lista de dicionários `{"horario": str, "medicamento": str, "dose_mg": float, "motivo": "limite_diario"}`, ordenada crescentemente por `(horario, medicamento)`.
- `"total_por_medicamento_mg"`: dicionário `{medicamento: float}` com o total efetivamente administrado (arredondado para 4 casas decimais) para **cada** medicamento presente em `prescricoes` (com valor `0.0` caso nenhuma dose tenha sido administrada no horizonte).

## Arquivo a entregar
- `posologia.py` na raiz do diretório de trabalho.
