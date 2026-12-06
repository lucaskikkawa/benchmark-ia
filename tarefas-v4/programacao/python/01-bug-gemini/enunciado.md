# 01 - Correção de Agendador de Consultas Médicas

O arquivo `agenda_clinica.py` existente no diretório de trabalho implementa a classe `AgendaClinica` e a exceção `ConflitoAgendaError`, mas contém múltiplos bugs na verificação de sobreposição de horários, no intervalo de higienização entre consultas, na detecção de conflito de paciente entre médicos diferentes, no cancelamento e na busca de horários disponíveis.

Corrija `agenda_clinica.py` mantendo intacta a interface pública abaixo.

## Interface Pública

```python
class ConflitoAgendaError(ValueError):
    ...

class AgendaClinica:
    def __init__(
        self,
        inicio_expediente: str = "08:00",
        fim_expediente: str = "18:00",
        intervalo_higienizacao_min: int = 10,
    ) -> None: ...

    def adicionar_bloqueio(self, medico: str, inicio: str, fim: str) -> None: ...
    def agendar(self, medico: str, paciente: str, inicio: str, duracao_min: int) -> str: ...
    def cancelar(self, consulta_id: str) -> None: ...
    def horarios_disponiveis(self, medico: str, duracao_min: int, passo_min: int = 15) -> list[str]: ...
    def listar_consultas(self, medico: str | None = None) -> list[dict]: ...
```

## Especificação Correta

### Formato de horários e validações
- Horários são strings `"HH:MM"` entre `"00:00"` e `"24:00"` (ex.: `"08:30"`, `"18:00"`). Horários malformados ou fora da faixa levantam `ValueError`.
- No construtor: `inicio_expediente < fim_expediente` e `intervalo_higienizacao_min` inteiro `>= 0` (não `bool`), senão `ValueError`.
- `medico` e `paciente` devem ser strings não vazias (senão `ValueError`).
- `duracao_min` e `passo_min` devem ser inteiros `> 0` (não `bool`), senão `ValueError`.
- Em `adicionar_bloqueio`: `inicio < fim`, senão `ValueError`.

### Regras de agendamento (`agendar`)
Uma consulta ocupa o intervalo semiaberto `[inicio, fim)`, onde `fim = inicio + duracao_min`:
1. **Expediente**: deve satisfazer `inicio >= inicio_expediente` e `fim <= fim_expediente` (senão levanta `ConflitoAgendaError`). O intervalo de higienização aplica-se **entre duas consultas** do mesmo médico, e não exige folga após o fim do expediente nem antes do início do expediente.
2. **Bloqueios do médico**: não pode sobrepor nenhum bloqueio `[b_ini, b_fim)` do mesmo médico (`inicio < b_fim and b_ini < fim`). Intervalos adjacentes que apenas se tocam (ex.: consulta `[11:30, 12:00)` e almoço `[12:00, 13:00)`) **não** conflitam. O intervalo de higienização não se aplica entre consulta e bloqueio.
3. **Consultas do mesmo médico (com higienização simétrica)**: duas consultas `[s1, e1)` e `[s2, e2)` do mesmo médico conflitam se e somente se `s1 < e2 + buffer and s2 < e1 + buffer` (onde `buffer = intervalo_higienizacao_min`).
   - Ou seja, o buffer deve ser respeitado tanto **depois** quanto **antes** de uma consulta já agendada!
   - Quando `buffer == 0`, consultas consecutivas adjacentes como `[09:00, 09:30)` e `[09:30, 10:00)` são permitidas.
4. **Conflito de paciente (dupla marcação)**: o mesmo `paciente` não pode ter duas consultas simultâneas com qualquer médico (mesmo que médicos diferentes): conflitam se `s1 < e2 and s2 < e1`. Consultas adjacentes do mesmo paciente com médicos diferentes (`[09:00, 09:30)` e `[09:30, 10:00)`) são permitidas (sem exigência de buffer para o paciente).
5. Em caso de conflito, levante `ConflitoAgendaError` sem alterar a agenda.
6. Em caso de sucesso, retorne um identificador único `consulta_id` (`str`).

### Cancelamento (`cancelar`)
- Remove a consulta identificada por `consulta_id`, liberando o horário tanto para o médico quanto para o paciente.
- Se `consulta_id` não existir (ou já tiver sido cancelado), levanta `KeyError`.

### Horários disponíveis (`horarios_disponiveis`)
- Percorre candidatos `t = inicio_expediente, inicio_expediente + passo_min, ...` enquanto `t + duracao_min <= fim_expediente`.
- Retorna lista de strings `"HH:MM"` ordenadas crescentemente para todos os candidatos em que `medico` poderia agendar uma consulta de `duracao_min` sem conflitar com consultas existentes (respeitando o buffer de higienização em ambos os lados) nem com bloqueios do médico.

### Listagem (`listar_consultas`)
- Retorna cópias dos registros ativos `{"id": str, "medico": str, "paciente": str, "inicio": str, "fim": str, "duracao_min": int}`, filtrados por `medico` (quando não `None`), ordenados por `(inicio, medico, id)`.

## Arquivo a entregar
- `agenda_clinica.py` corrigido na raiz do diretório de trabalho.
