# 01 - Serviço de Reservas de Mesas de Restaurante (C# / .NET 10)

Implemente o serviço de reservas no arquivo `ReservaServico.cs` na raiz do projeto (`Solucao.csproj`, alvo `net10.0`, `Nullable` e `ImplicitUsings` habilitados). **Não altere `Solucao.csproj`.**

## Contrato Público (`namespace Solucao`)

```csharp
namespace Solucao;

public enum StatusReserva
{
    Confirmada,
    CheckInRealizado,
    Cancelada
}

public record Mesa(string Codigo, int Capacidade, bool AreaExterna);

public record Reserva(
    Guid Id,
    string CodigoMesa,
    string Cliente,
    int Pessoas,
    DateTime Inicio,
    TimeSpan Duracao,
    StatusReserva Status);

public class SemMesaDisponivelException : InvalidOperationException
{
    public SemMesaDisponivelException(string message) : base(message) { }
}

public class ReservaServico
{
    public ReservaServico(TimeSpan? intervaloLimpeza = null);
    public void AdicionarMesa(string codigo, int capacidade, bool areaExterna = false);
    public Reserva CriarReserva(
        string cliente,
        int pessoas,
        DateTime inicio,
        TimeSpan duracao,
        bool prefereAreaExterna = false,
        bool exigirAreaExterna = false);
    public Reserva ConfirmarCheckIn(Guid reservaId);
    public Reserva CancelarReserva(Guid reservaId);
    public IReadOnlyList<Reserva> ListarReservas(string? codigoMesa = null, bool incluirCanceladas = false);
    public double CalcularTaxaOcupacao(DateTime inicioJanela, DateTime fimJanela);
}
```

## Especificação

### 1. Construtor e cadastro de mesas
- `intervaloLimpeza`: se `null`, assume `TimeSpan.FromMinutes(15)`. Se `< TimeSpan.Zero`, lança `ArgumentOutOfRangeException`.
- `AdicionarMesa(codigo, capacidade, areaExterna = false)`:
  - `codigo` nulo/vazio/só espaços -> `ArgumentException`.
  - `capacidade < 1` -> `ArgumentOutOfRangeException`.
  - `codigo` duplicado -> `InvalidOperationException`.

### 2. Criação de reservas (`CriarReserva`)
- Validações:
  - `cliente` nulo/vazio/só espaços -> `ArgumentException`.
  - `pessoas < 1` -> `ArgumentOutOfRangeException`.
  - `duracao <= TimeSpan.Zero` -> `ArgumentOutOfRangeException`.
- **Conflito de horário com intervalo de limpeza simétrico**:
  - Uma reserva ocupa `[Inicio, Fim)` onde `Fim = Inicio + Duracao`.
  - Duas reservas ativas (`Status != StatusReserva.Cancelada`) na **mesma mesa**, `[s1, e1)` e `[s2, e2)`, conflitam se e somente se `s1 < e2 + intervaloLimpeza && s2 < e1 + intervaloLimpeza`.
  - Quando `intervaloLimpeza == TimeSpan.Zero`, reservas adjacentes (`[19:00, 20:00)` e `[20:00, 21:00)`) **não** conflitam.
- **Critério de escolha da mesa** (entre mesas livres no horário e com `Capacidade >= pessoas`):
  - Se `exigirAreaExterna` for `true`: considera **apenas** mesas com `AreaExterna == true`.
  - Senão, se `prefereAreaExterna` for `true`: prefere mesas com `AreaExterna == true`; somente se nenhuma mesa externa servir, recorre às mesas internas (`AreaExterna == false`).
  - Senão (`!prefereAreaExterna && !exigirAreaExterna`): considera todas as mesas elegíveis igualmente.
  - Dentro do conjunto candidato, escolhe a de **menor `Capacidade`**, desempatando por **`Codigo` crescente (`StringComparer.Ordinal`)**.
  - Se nenhuma mesa atender, lança `SemMesaDisponivelException`.
- Retorna o `Reserva` criado com `Guid.NewGuid()` e `Status = StatusReserva.Confirmada`.

### 3. Transições de estado (`ConfirmarCheckIn` e `CancelarReserva`)
- `reservaId` desconhecido em ambos os métodos -> `KeyNotFoundException`.
- `ConfirmarCheckIn`: permitido apenas quando `Status == StatusReserva.Confirmada` (caso contrário lança `InvalidOperationException`). Altera para `StatusReserva.CheckInRealizado` e retorna a reserva atualizada.
- `CancelarReserva`: permitido apenas quando `Status == StatusReserva.Confirmada` (não permite cancelar após check-in nem cancelar duas vezes -> `InvalidOperationException`). Altera para `StatusReserva.Cancelada`, liberando imediatamente a mesa para novas reservas, e retorna a reserva atualizada.

### 4. Consultas e taxa de ocupação
- `ListarReservas(codigoMesa = null, incluirCanceladas = false)`:
  - Filtra por `codigoMesa` (se informado) e exclui `Cancelada` (salvo se `incluirCanceladas == true`).
  - Ordena por `Inicio` crescente, desempatando por `CodigoMesa` (`StringComparer.Ordinal`).
- `CalcularTaxaOcupacao(inicioJanela, fimJanela)`:
  - Se `inicioJanela >= fimJanela`, lança `ArgumentException`.
  - Se não houver mesas cadastradas, retorna `0.0`.
  - Calcula a razão entre a soma dos minutos ocupados dentro de `[inicioJanela, fimJanela)` por todas as reservas **não canceladas** (recortando reservas que cruzem parcialmente os limites da janela; o `intervaloLimpeza` **não** entra como tempo ocupado) e o total de mesa-minutos disponíveis (`totalMesas * (fimJanela - inicioJanela).TotalMinutes`).
  - Retorna o resultado arredondado para 4 casas decimais (`Math.Round(taxa, 4)`).

## Arquivo a entregar
- `ReservaServico.cs` na raiz do diretório de trabalho.
