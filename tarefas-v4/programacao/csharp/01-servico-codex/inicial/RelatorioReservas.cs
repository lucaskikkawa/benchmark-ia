namespace Solucao;

public record LinhaEstoque(string Sku, int Livre, int Reservado, int Confirmado);

public record OperacaoReserva(
    string Tipo, string Codigo, IReadOnlyDictionary<string, int>? Itens = null);

public static class RelatorioReservas
{
    public static IReadOnlyList<LinhaEstoque> Gerar(
        Estoque estoque, IEnumerable<IReadOnlyDictionary<string, int>> ativas) => [];

    public static IReadOnlyList<LinhaEstoque> Gerar(
        IReadOnlyDictionary<string, int> iniciais, Func<string, int> saldo,
        IEnumerable<IReadOnlyDictionary<string, int>> ativas) => [];

    public static IReadOnlyList<DiferencaEstoque> Comparar(
        IReadOnlyList<LinhaEstoque> antes, IReadOnlyList<LinhaEstoque> depois) => [];
}
