# 02 - Correção de Monitor de Reservatórios Hídricos e Alertas (C# / .NET 10)

O arquivo `MonitorReservatorio.cs` já existe no projeto (`Solucao.csproj`, `net10.0`), mas possui múltiplos bugs: divisão inteira no cálculo de percentual, ordem de verificação invertida nos níveis de alerta, uso de ordem de inserção em vez de ordem cronológica, duplicação de leituras com mesmo timestamp, divisor incorreto na média móvel e sinal invertido na tendência.

Corrija `MonitorReservatorio.cs` preservando integralmente o namespace e a interface pública. **Não altere `Solucao.csproj`.**

## Contrato Público (`namespace Solucao`)

```csharp
namespace Solucao;

public enum NivelAlerta { Normal, Atencao, Critico }
public enum TendenciaNivel { Subindo, Estavel, Caindo }
public record LeituraReservatorio(DateTime Timestamp, int VolumeAtualM3);

public class MonitorReservatorio
{
    public string Nome { get; }
    public int CapacidadeMaximaM3 { get; }

    public MonitorReservatorio(string nome, int capacidadeMaximaM3);
    public void RegistrarLeitura(DateTime timestamp, int volumeAtualM3);
    public double PercentualAtual();
    public NivelAlerta ClassificarAlerta();
    public double MediaMovelPercentual(int janela);
    public TendenciaNivel CalcularTendencia(int janela = 3);
    public IReadOnlyList<LeituraReservatorio> ObterHistorico();
}
```

## Especificação Correta

### 1. Construtor e registro de leituras
- `nome` nulo/vazio/só espaços -> `ArgumentException`.
- `capacidadeMaximaM3 <= 0` -> `ArgumentOutOfRangeException`.
- `RegistrarLeitura(timestamp, volumeAtualM3)`:
  - Se `volumeAtualM3 < 0` ou `volumeAtualM3 > CapacidadeMaximaM3` -> `ArgumentOutOfRangeException`.
  - Leituras podem chegar **fora de ordem cronológica**.
  - Se já existir uma leitura com o **exato mesmo `Timestamp`**, a nova leitura **substitui** a anterior (não duplica).

### 2. Percentual atual e classificação de alerta
- `PercentualAtual()`:
  - Se não houver leituras registradas -> `InvalidOperationException`.
  - Considera a leitura com o **maior `Timestamp`** (mais recente cronologicamente).
  - Calcula `(double)volume * 100.0 / CapacidadeMaximaM3` arredondado para **2 casas decimais** com `MidpointRounding.AwayFromZero`.
- `ClassificarAlerta()`:
  - Usa `PercentualAtual()` (lança `InvalidOperationException` se não houver leituras):
    - `<= 15.0` -> `NivelAlerta.Critico`
    - `> 15.0` e `<= 30.0` -> `NivelAlerta.Atencao`
    - `> 30.0` -> `NivelAlerta.Normal`

### 3. Média móvel e tendência
- `MediaMovelPercentual(int janela)`:
  - Se `janela < 1` -> `ArgumentOutOfRangeException`.
  - Se não houver leituras -> `InvalidOperationException`.
  - Considera as `k = Math.Min(janela, totalLeituras)` leituras **mais recentes em ordem cronológica**.
  - Calcula a média aritmética dos percentuais exatos `(double)v * 100.0 / CapacidadeMaximaM3` dessas `k` leituras (dividindo por `k`, nunca por `janela` quando `totalLeituras < janela`) e arredonda para **2 casas decimais** (`MidpointRounding.AwayFromZero`).
- `CalcularTendencia(int janela = 3)`:
  - Se `janela < 2` -> `ArgumentOutOfRangeException`.
  - Se houver menos de 2 leituras registradas -> `TendenciaNivel.Estavel`.
  - Toma as `Math.Min(janela, totalLeituras)` leituras mais recentes ordenadas cronologicamente e calcula `delta = pctMaisRecente - pctMaisAntigaDaJanela`. A comparação usa a variação exata em pontos percentuais, sem arredondar as leituras individuais:
    - `delta >= 1.0` -> `TendenciaNivel.Subindo`
    - `delta <= -1.0` -> `TendenciaNivel.Caindo`
    - `Math.Abs(delta) < 1.0` -> `TendenciaNivel.Estavel`
- `ObterHistorico()`: retorna todas as leituras ordenadas crescentemente por `Timestamp`.

## Arquivo a entregar
- `MonitorReservatorio.cs` corrigido na raiz do diretório de trabalho.
