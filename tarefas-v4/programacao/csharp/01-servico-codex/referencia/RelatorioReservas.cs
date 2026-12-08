namespace Solucao;

public record LinhaEstoque(string Sku, int Livre, int Reservado, int Confirmado);

public record OperacaoReserva(
    string Tipo, string Codigo, IReadOnlyDictionary<string, int>? Itens = null);

public static class RelatorioReservas
{
    public static IReadOnlyList<LinhaEstoque> Gerar(
        Estoque estoque, IEnumerable<IReadOnlyDictionary<string, int>> ativas) =>
        Gerar(estoque.SaldosIniciais(), estoque.Saldo, ativas);

    public static IReadOnlyList<LinhaEstoque> Gerar(
        IReadOnlyDictionary<string, int> iniciais,
        Func<string, int> saldo,
        IEnumerable<IReadOnlyDictionary<string, int>> ativas)
    {
        var totais = new Dictionary<string, int>(StringComparer.Ordinal);
        foreach (var reserva in ativas)
        {
            foreach (var (sku, quantidade) in reserva)
                totais[sku] = totais.GetValueOrDefault(sku) + quantidade;
        }

        var linhas = new List<LinhaEstoque>();
        foreach (var (sku, capacidade) in iniciais.OrderBy(x => x.Key, StringComparer.Ordinal))
        {
            int livre = saldo(sku);
            int reservado = totais.GetValueOrDefault(sku);
            int confirmado = capacidade - livre - reservado;
            linhas.Add(new LinhaEstoque(sku, livre, reservado, confirmado));
        }

        return linhas.AsReadOnly();
    }

    public static IReadOnlyList<DiferencaEstoque> Comparar(
        IReadOnlyList<LinhaEstoque> antes,
        IReadOnlyList<LinhaEstoque> depois)
    {
        var anteriores = antes.ToDictionary(linha => linha.Sku, StringComparer.Ordinal);
        var alteradas = new List<DiferencaEstoque>();

        foreach (var atual in depois.OrderBy(linha => linha.Sku, StringComparer.Ordinal))
        {
            var anterior = anteriores[atual.Sku];
            var livre = atual.Livre - anterior.Livre;
            var reservado = atual.Reservado - anterior.Reservado;
            var confirmado = atual.Confirmado - anterior.Confirmado;
            if (livre == 0 && reservado == 0 && confirmado == 0)
                continue;

            alteradas.Add(new DiferencaEstoque(atual.Sku, livre, reservado, confirmado));
        }

        return alteradas.AsReadOnly();
    }
}
