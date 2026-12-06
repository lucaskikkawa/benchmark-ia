# 03 - Refatoração OO de Motor de Avaliação de Bolsas de Estudo (C# / .NET 10)

O arquivo `AvaliadorBolsas.cs` existente no projeto (`Solucao.csproj`, `net10.0`) implementa o cálculo de bolsas de estudo de forma procedural e monolítica: concentra todas as regras em blocos `if/else` rígidos, usa estado estático global mutável que vaza entre avaliações, utiliza `double` impreciso para valores financeiros e não permite estender regras nem configurar políticas de combinação.

Refatore `AvaliadorBolsas.cs` aplicando princípios orientados a objetos (Strategy / `IRegraBolsa`, composição, imutabilidade e aritmética `decimal`) conforme o contrato abaixo. **Não altere `Solucao.csproj`.**

## Contrato Público (`namespace Solucao`)

```csharp
namespace Solucao;

public enum PoliticaCombinacao
{
    MaiorDesconto,
    SomaComTeto,
    CascataComTeto
}

public record Candidato(
    string Nome,
    decimal MediaAcademica,
    decimal RendaPerCapita,
    int IrmaosMatriculados,
    bool MedalhistaOlimpiada);

public record DescontoAplicado(string NomeRegra, decimal Percentual);

public record ResultadoAvaliacao(
    string NomeCandidato,
    decimal MensalidadeBase,
    decimal PercentualTotal,
    decimal ValorFinal,
    IReadOnlyList<DescontoAplicado> RegrasAplicadas);

public interface IRegraBolsa
{
    string Nome { get; }
    decimal CalcularPercentual(Candidato candidato);
}

public class RegraMeritoAcademico : IRegraBolsa { ... }
public class RegraSocioeconomica : IRegraBolsa { ... }
public class RegraIrmaoMatriculado : IRegraBolsa { ... }
public class RegraOlimpiadaCientifica : IRegraBolsa { ... }

public class AvaliadorBolsas
{
    public AvaliadorBolsas(
        IEnumerable<IRegraBolsa> regras,
        PoliticaCombinacao politica = PoliticaCombinacao.SomaComTeto,
        decimal tetoPercentual = 100m);

    public static AvaliadorBolsas CriarPadrao(
        PoliticaCombinacao politica = PoliticaCombinacao.SomaComTeto,
        decimal tetoPercentual = 80m);

    public ResultadoAvaliacao Avaliar(Candidato candidato, decimal mensalidadeBase);
}
```

## Especificação

### 1. Regras concretas (`IRegraBolsa`)
1. **`RegraMeritoAcademico`** (`Nome = "MeritoAcademico"`):
   - `MediaAcademica >= 9.5m` -> `50m`
   - `MediaAcademica >= 8.5m` -> `30m`
   - `MediaAcademica >= 7.5m` -> `15m`
   - caso contrário -> `0m`
2. **`RegraSocioeconomica`** (`Nome = "Socioeconomica"`):
   - `RendaPerCapita <= 1500m` -> `60m`
   - `RendaPerCapita <= 3000m` -> `35m`
   - `RendaPerCapita <= 4500m` -> `15m`
   - caso contrário -> `0m`
3. **`RegraIrmaoMatriculado`** (`Nome = "IrmaoMatriculado"`):
   - `10m` por irmão matriculado, limitado a no máximo 3 irmãos (`30m`). Se `0`, retorna `0m`.
4. **`RegraOlimpiadaCientifica`** (`Nome = "OlimpiadaCientifica"`):
   - `25m` se `MedalhistaOlimpiada == true`, senão `0m`.

### 2. Construtor, fábrica e isolamento
- `AvaliadorBolsas`:
  - `regras` nulo -> `ArgumentNullException`.
  - `tetoPercentual < 0m` ou `> 100m` -> `ArgumentOutOfRangeException`.
  - Deve copiar internamente a sequência `regras` (alterações posteriores na lista do chamador não podem afetar o avaliador).
  - Não pode manter estado estático mutável compartilhado entre avaliações.
- `CriarPadrao(politica, tetoPercentual)`: cria um `AvaliadorBolsas` registrando as quatro regras concretas na ordem da seção 1 (padrão `SomaComTeto`, teto `80m`).

### 3. Validações e cálculo em `Avaliar(candidato, mensalidadeBase)`
- Validações:
  - `candidato` nulo -> `ArgumentNullException`.
  - `candidato.Nome` nulo/vazio/só espaços -> `ArgumentException`.
  - `candidato.MediaAcademica < 0m` ou `> 10m` -> `ArgumentOutOfRangeException`.
  - `candidato.RendaPerCapita < 0m` -> `ArgumentOutOfRangeException`.
  - `candidato.IrmaosMatriculados < 0` -> `ArgumentOutOfRangeException`.
  - `mensalidadeBase < 0m` -> `ArgumentOutOfRangeException`.
- Execução das regras:
  - Avalia todas as regras configuradas (incluindo regras customizadas que implementem `IRegraBolsa`).
  - Se alguma regra retornar percentual `< 0m` ou `> 100m`, lança `InvalidOperationException`.
  - `RegrasAplicadas` contém apenas as regras cujo percentual retornado foi `> 0m`, na ordem de registro.
- Políticas de combinação (sobre os percentuais `p_i` das regras aplicadas):
  - **`MaiorDesconto`**: `bruto = max(p_i)` (ou `0m` se nenhuma aplicada), limitado por `Math.Min(bruto, tetoPercentual)`.
  - **`SomaComTeto`**: `bruto = sum(p_i)`, limitado por `Math.Min(bruto, tetoPercentual)`.
  - **`CascataComTeto`**: descontos sucessivos multiplicativos: `fatorRestante = Π (1m - p_i / 100m)`, `bruto = (1m - fatorRestante) * 100m`, limitado por `Math.Min(bruto, tetoPercentual)`.
- Arredondamento (`decimal` com `MidpointRounding.AwayFromZero`, 2 casas decimais):
  - `PercentualTotal = Math.Round(percentualEfetivo, 2, MidpointRounding.AwayFromZero)`.
  - `ValorFinal = Math.Round(mensalidadeBase * (1m - PercentualTotal / 100m), 2, MidpointRounding.AwayFromZero)`.

## Arquivo a entregar
- `AvaliadorBolsas.cs` refatorado na raiz do diretório de trabalho.
