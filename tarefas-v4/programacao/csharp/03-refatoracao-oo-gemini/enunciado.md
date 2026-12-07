# 03 - Refatoração OO de Motor de Avaliação de Bolsas de Estudo (C# / .NET 10)

Refatore o motor em ModelosBolsa.cs, RegrasBolsa.cs, CombinadorDescontos.cs e AvaliadorBolsas.cs, no namespace Solucao. Use Strategy, decimal e composição sem estado estático mutável. Preserve Solucao.csproj.

### 1. `ModelosBolsa.cs`
```csharp
public enum PoliticaCombinacao { MaiorDesconto, SomaComTeto, CascataComTeto }
public enum CategoriaBolsa { Academica, Social, Familiar, Institucional }

public record Candidato(string Nome, decimal MediaAcademica, decimal RendaPerCapita, int IrmaosMatriculados, bool MedalhistaOlimpiada);
public record DescontoAplicado(string NomeRegra, decimal Percentual);
public record ElegibilidadeRegra(string NomeNormalizado, CategoriaBolsa Categoria, bool Exclusiva, decimal Percentual);
public record ResultadoAvaliacao(string NomeCandidato, decimal MensalidadeBase, decimal PercentualTotal, decimal ValorFinal, IReadOnlyList<DescontoAplicado> RegrasAplicadas);
public record AlocacaoCandidato(ResultadoAvaliacao Avaliacao, bool Concedida, decimal DescontoConcedido, decimal ValorCobrado);
public record ResultadoOrcamento(decimal OrcamentoTotal, decimal OrcamentoConsumido, decimal OrcamentoRestante, int Concedidas, int Recusadas, IReadOnlyList<AlocacaoCandidato> Alocacoes);

public static class NormalizadorBolsa
{
    public static string NormalizarNome(string texto);
    public static Candidato ValidarCandidato(Candidato candidato);
}
```
- `NormalizarNome`: nulo/vazio/só espaços -> `ArgumentException`. Aplica Unicode NFC (`NormalizationForm.FormC`), `Trim()` e colapsa sequências contíguas de whitespace (`char.IsWhiteSpace`) em um único `' '`.
- `ValidarCandidato`: valida nesta ordem: `candidato` nulo (`ArgumentNullException`), `Nome` via `NormalizarNome` (`ArgumentException`), `MediaAcademica` fora de `[0, 10]` (`ArgumentOutOfRangeException`), `RendaPerCapita < 0` (`ArgumentOutOfRangeException`), `IrmaosMatriculados < 0` (`ArgumentOutOfRangeException`). Retorna cópia com `Nome` normalizado.

### 2. `RegrasBolsa.cs`
```csharp
public interface IRegraBolsa
{
    string Nome { get; }
    CategoriaBolsa Categoria { get; }
    bool Exclusiva { get; }
    decimal CalcularPercentual(Candidato candidato);
}
public class RegraMeritoAcademico : IRegraBolsa { ... }
public class RegraSocioeconomica : IRegraBolsa { ... }
public class RegraIrmaoMatriculado : IRegraBolsa { ... }
public class RegraOlimpiadaCientifica : IRegraBolsa { ... }
public static class CatalogoRegrasPadrao { public static IReadOnlyList<IRegraBolsa> CriarPadrao(); }
```
- Todas as 4 regras têm `Exclusiva = false` e lançam `ArgumentNullException` se `candidato` for `null`:
  1. `RegraMeritoAcademico` (`"MeritoAcademico"`, `Academica`): `>= 9.5m -> 50m`, `>= 8.5m -> 30m`, `>= 7.5m -> 15m`, senão `0m`.
  2. `RegraSocioeconomica` (`"Socioeconomica"`, `Social`): `<= 1500m -> 60m`, `<= 3000m -> 35m`, `<= 4500m -> 15m`, senão `0m`.
  3. `RegraIrmaoMatriculado` (`"IrmaoMatriculado"`, `Familiar`): `10m * Math.Min(IrmaosMatriculados, 3)` se `> 0`, senão `0m`.
  4. `RegraOlimpiadaCientifica` (`"OlimpiadaCientifica"`, `Academica`): `25m` se `MedalhistaOlimpiada`, senão `0m`.
- `CatalogoRegrasPadrao.CriarPadrao()` retorna coleção somente leitura com as 4 regras na ordem acima.

### 3. `CombinadorDescontos.cs`
```csharp
public record ConfiguracaoCombinacao(
    PoliticaCombinacao Politica = PoliticaCombinacao.SomaComTeto,
    decimal TetoPercentual = 100m,
    IReadOnlyDictionary<CategoriaBolsa, decimal>? TetosPorCategoria = null,
    decimal MensalidadeMinima = 0m,
    IReadOnlyCollection<(CategoriaBolsa A, CategoriaBolsa B)>? CategoriasIncompativeis = null);
public record CalculoCombinado(decimal PercentualTotal, decimal ValorFinal, IReadOnlyList<DescontoAplicado> RegrasAplicadas);

public class CombinadorDescontos
{
    public CombinadorDescontos(ConfiguracaoCombinacao configuracao);
    public decimal AplicarTetoCategoria(CategoriaBolsa categoria, decimal percentual);
    public decimal CombinarPercentuais(IReadOnlyList<decimal> percentuais);
    public CalculoCombinado Consolidar(IReadOnlyList<ElegibilidadeRegra> elegiveis, decimal mensalidadeBase);
}
```
- Construtor valida na ordem: `configuracao` nulo (`ArgumentNullException`), `!Enum.IsDefined(Politica)`, `TetoPercentual` fora de `[0, 100]`, `MensalidadeMinima < 0`, `TetosPorCategoria` (chaves `Enum.IsDefined`, valores em `[0, 100]`, cópia defensiva — todos com `ArgumentOutOfRangeException`) e `CategoriasIncompativeis` (cada par com `A`/`B` em `Enum.IsDefined` senão `ArgumentOutOfRangeException`, `A != B` senão `ArgumentException`; relação simétrica, pares repetidos/invertidos idempotentes, cópia defensiva).
- `CombinarPercentuais`: `[] -> 0m`; `MaiorDesconto -> max`; `SomaComTeto -> sum`; `CascataComTeto -> (1m - Π (1m - p/100m)) * 100m` (sem arredondamento intermediário).
- `Consolidar`: valida `elegiveis` não nulo (`ArgumentNullException`), `mensalidadeBase >= 0` (`ArgumentOutOfRangeException`), e cada item (`!= null`, `Enum.IsDefined(Categoria)`, `Percentual` em `(0, 100]`, `NomeNormalizado` não vazio -> `ArgumentException`).
  - **Exclusivas**: se houver `>= 1` elegível com `Exclusiva == true`, escolhe apenas a vencedora por: (1) maior efetivo pós-teto da categoria, (2) maior percentual bruto, (3) `NomeNormalizado` crescente (`StringComparer.Ordinal`). `RegrasAplicadas` contém só essa regra (com percentual bruto) e `efetivo = Min(efetivoCat, TetoPercentual)`.
  - **Hierárquica e incompatibilidades**: agrupa por `Categoria` (ordem de primeira aparição), combina dentro da categoria com `Politica` e aplica `AplicarTetoCategoria`. Se houver pares ativos em `CategoriasIncompativeis`, escolhe o subconjunto livre de conflitos entre as categorias ativas que otimiza: (1) maior combinado pós-teto global (`Min(preTeto, TetoPercentual)`), (2) maior combinado pré-teto global (`CombinarPercentuais`), (3) menor quantidade de regras aplicadas, (4) sequência lexicograficamente menor de `(int)Categoria` em ordem crescente (prefixo menor vence). `RegrasAplicadas` contém apenas as elegíveis das categorias selecionadas, na ordem recebida. Sem conflitos, combina todas as categorias ativas com a mesma `Politica` (sem arredondamento intermediário) e aplica `TetoPercentual`.
  - **Arredondamento e piso**: `PercentualTotal = Math.Round(efetivo, 2, MidpointRounding.ToEven)`; `valorCalculado = Math.Round(mensalidadeBase * (1m - PercentualTotal / 100m), 2, MidpointRounding.AwayFromZero)`; `pisoEfetivo = Math.Round(Math.Min(mensalidadeBase, MensalidadeMinima), 2, MidpointRounding.AwayFromZero)`; `ValorFinal = Math.Max(valorCalculado, pisoEfetivo)`. `RegrasAplicadas` deve ser verdadeiramente somente leitura.

### 4. `AvaliadorBolsas.cs`
```csharp
public class AvaliadorBolsas
{
    public AvaliadorBolsas(
        IEnumerable<IRegraBolsa> regras,
        PoliticaCombinacao politica = PoliticaCombinacao.SomaComTeto,
        decimal tetoPercentual = 100m,
        IReadOnlyDictionary<CategoriaBolsa, decimal>? tetosPorCategoria = null,
        decimal mensalidadeMinima = 0m,
        IReadOnlyCollection<(CategoriaBolsa A, CategoriaBolsa B)>? categoriasIncompativeis = null);
    public static AvaliadorBolsas CriarPadrao(
        PoliticaCombinacao politica = PoliticaCombinacao.SomaComTeto,
        decimal tetoPercentual = 80m,
        IReadOnlyDictionary<CategoriaBolsa, decimal>? tetosPorCategoria = null,
        decimal mensalidadeMinima = 0m,
        IReadOnlyCollection<(CategoriaBolsa A, CategoriaBolsa B)>? categoriasIncompativeis = null);
    public ResultadoAvaliacao Avaliar(Candidato candidato, decimal mensalidadeBase);
    public IReadOnlyList<ResultadoAvaliacao> AvaliarLote(IEnumerable<Candidato> candidatos, decimal mensalidadeBase);
    public ResultadoOrcamento AlocarComOrcamento(IEnumerable<Candidato> candidatos, decimal mensalidadeBase, decimal orcamentoMaximo, bool permitirConcessaoParcial = false);
}
```
- Construtor valida `regras` nulo (`ArgumentNullException`), valida configuração via `CombinadorDescontos`, depois copia defensivamente `regras` validando cada elemento (não nulo, `Enum.IsDefined(Categoria)`, `Nome` normalizado via `NormalizadorBolsa.NormalizarNome` e único em `StringComparer.OrdinalIgnoreCase` -> `ArgumentException`), capturando o nome normalizado na construção. Sem estado estático mutável.
- `Avaliar`: valida candidato via `NormalizadorBolsa.ValidarCandidato`, depois `mensalidadeBase >= 0` (`ArgumentOutOfRangeException`). Avalia todas as regras; retorno fora de `[0, 100]` -> `InvalidOperationException`. Encaminha elegíveis (`> 0m`) a `CombinadorDescontos.Consolidar`.
- `AvaliarLote`: valida `candidatos` nulo (`ArgumentNullException`) antes de `mensalidadeBase < 0` (`ArgumentOutOfRangeException`). Retorna lista somente leitura ordenada estavelmente por `ValorFinal ASC`, `PercentualTotal DESC`, `RegrasAplicadas.Count ASC`, `NomeCandidato ASC` (`Ordinal`).
- `AlocarComOrcamento`: valida `candidatos` nulo (`ArgumentNullException`), `mensalidadeBase >= 0` e `orcamentoMaximo >= 0` (`ArgumentOutOfRangeException`). Usa exatamente a ordem de `AvaliarLote(candidatos, mensalidadeBase)`. Arredonda `orcamentoTotal = Math.Round(orcamentoMaximo, 2, AwayFromZero)` e `baseArred = Math.Round(mensalidadeBase, 2, AwayFromZero)`. Para cada avaliação `av`, calcula `descontoNecessario = Math.Max(0m, Math.Round(mensalidadeBase - av.ValorFinal, 2, AwayFromZero))`:
  - Se `descontoNecessario == 0m`: `Concedida = false`, `DescontoConcedido = 0m`, `ValorCobrado = av.ValorFinal`.
  - Se `descontoNecessario <= saldoRestante`: `Concedida = true`, `DescontoConcedido = descontoNecessario`, `ValorCobrado = av.ValorFinal` e debita `descontoNecessario` de `saldoRestante`.
  - Se `descontoNecessario > saldoRestante`: quando `permitirConcessaoParcial && saldoRestante > 0m`, concede o saldo restante (`Concedida = true`, `DescontoConcedido = saldoRestante`, `ValorCobrado = baseArred - saldoRestante`, `saldoRestante = 0m`); caso contrário, recusa (`Concedida = false`, `DescontoConcedido = 0m`, `ValorCobrado = baseArred`, mantendo `saldoRestante` disponível para candidatos subsequentes).
  - Retorna `ResultadoOrcamento` com `OrcamentoConsumido = OrcamentoTotal - saldoRestante`, `OrcamentoRestante = saldoRestante`, `Concedidas`, `Recusadas` (`Concedidas + Recusadas == Alocacoes.Count`) e `Alocacoes` somente leitura na ordem do lote.
