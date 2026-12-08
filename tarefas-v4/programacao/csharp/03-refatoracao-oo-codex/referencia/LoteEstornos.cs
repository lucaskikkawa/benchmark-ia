namespace Solucao;

public readonly record struct PedidoEstorno(
    string Id,
    string Meio,
    long Produto,
    long Frete,
    bool FalhaDaLoja,
    long? Teto);

public readonly record struct CalculoPreparado(
    string Id,
    string? Meio,
    long Elegivel,
    string? Erro);

public readonly record struct LinhaEstorno(
    string Id,
    string? Meio,
    long Elegivel,
    long Pago,
    string Estado);

public readonly record struct ResumoMeio(
    string Meio,
    int Processados,
    long Pago);

public sealed record RelatorioEstornos(
    IReadOnlyList<LinhaEstorno> Linhas,
    IReadOnlyList<ResumoMeio> Meios,
    long Saldo);

public sealed record RelatorioComLimites(
    RelatorioEstornos Relatorio,
    IReadOnlyDictionary<string, long> SaldosPorMeio);

public readonly record struct CalculoPrioritario(CalculoPreparado Calculo, int Prioridade);
public readonly record struct PedidoPrioritario(PedidoEstorno Pedido, int Prioridade);

public static class LoteEstornos
{
    public static RelatorioEstornos Distribuir(IEnumerable<CalculoPreparado> calculos, long saldo) =>
        DistribuirComLimites(calculos, saldo, new Dictionary<string, long>()).Relatorio;

    public static RelatorioComLimites DistribuirComLimites(
        IEnumerable<CalculoPreparado> calculos, long saldo,
        IReadOnlyDictionary<string, long> limitesPorMeio)
    {
        var disponiveis = CopiarLimites(saldo, limitesPorMeio);
        return DistribuirInterno(calculos, saldo, disponiveis);
    }

    public static RelatorioComLimites DistribuirPrioritario(
        IEnumerable<CalculoPrioritario> calculos, long saldo,
        IReadOnlyDictionary<string, long> limitesPorMeio)
    {
        var disponiveis = CopiarLimites(saldo, limitesPorMeio);
        var ordenados = calculos.Select((entrada, indice) => (entrada, indice))
            .OrderByDescending(x => x.entrada.Prioridade)
            .ThenBy(x => x.indice).ToArray();
        var resultado = DistribuirInterno(ordenados.Select(x => x.entrada.Calculo), saldo, disponiveis);
        var linhas = new LinhaEstorno[ordenados.Length];
        for (int i = 0; i < linhas.Length; i++)
            linhas[ordenados[i].indice] = resultado.Relatorio.Linhas[i];

        return resultado with { Relatorio = resultado.Relatorio with { Linhas = linhas } };
    }

    private static Dictionary<string, long> CopiarLimites(long saldo,
        IReadOnlyDictionary<string, long> limitesPorMeio)
    {
        ArgumentOutOfRangeException.ThrowIfNegative(saldo);
        var disponiveis = new Dictionary<string, long>(limitesPorMeio, StringComparer.Ordinal);
        foreach (var limite in disponiveis.Values)
            ArgumentOutOfRangeException.ThrowIfNegative(limite);
        return disponiveis;
    }

    private static RelatorioComLimites DistribuirInterno(
        IEnumerable<CalculoPreparado> calculos, long saldo, Dictionary<string, long> disponiveis)
    {
        // Apenas pedidos elegíveis entram no agrupamento. O saldo é debitado
        // antes da próxima linha, mantendo o total pago dentro do saldo inicial.
        var linhas = new List<LinhaEstorno>();
        var totais = new SortedDictionary<string, ResumoMeio>(StringComparer.Ordinal);

        foreach (var calculo in calculos)
        {
            if (calculo.Erro is string erro)
            {
                linhas.Add(new LinhaEstorno(calculo.Id, calculo.Meio, 0, 0, erro));
                continue;
            }

            var meio = calculo.Meio!;
            var pago = Math.Min(saldo, calculo.Elegivel);
            if (disponiveis.TryGetValue(meio, out var disponivel))
            {
                pago = Math.Min(pago, disponivel);
                disponiveis[meio] = disponivel - pago;
            }
            saldo -= pago;

            var estado = Estado(calculo.Elegivel, pago);
            linhas.Add(new LinhaEstorno(calculo.Id, meio, calculo.Elegivel, pago, estado));

            if (!totais.TryGetValue(meio, out var resumo))
                resumo = new ResumoMeio(meio, 0, 0);

            totais[meio] = resumo with
            {
                Processados = resumo.Processados + 1,
                Pago = resumo.Pago + pago,
            };
        }

        var relatorio = new RelatorioEstornos(linhas, totais.Values.ToArray(), saldo);
        return new RelatorioComLimites(relatorio, disponiveis);
    }

    private static string Estado(long elegivel, long pago)
    {
        if (elegivel == pago)
            return "integral";

        if (pago == 0)
            return "sem_saldo";

        return "parcial";
    }
}
