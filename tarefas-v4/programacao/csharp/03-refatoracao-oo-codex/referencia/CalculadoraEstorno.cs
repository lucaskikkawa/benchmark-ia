namespace Solucao;

public class CalculadoraEstorno
{
    private readonly Dictionary<string, IPoliticaEstorno> _politicas = new(StringComparer.Ordinal);

    public CalculadoraEstorno() : this([]) { }

    public CalculadoraEstorno(IEnumerable<IPoliticaEstorno> politicasAdicionais)
    {
        IPoliticaEstorno[] padrao = [new PoliticaPix(), new PoliticaCartao(), new PoliticaVale()];
        foreach (var politica in padrao.Concat(politicasAdicionais))
            _politicas[politica.Meio] = politica;
    }

    public long Calcular(string meio, long valorProduto, long frete, bool falhaDaLoja = false)
    {
        ArgumentOutOfRangeException.ThrowIfNegative(valorProduto);
        ArgumentOutOfRangeException.ThrowIfNegative(frete);

        if (!_politicas.TryGetValue(meio, out var politica))
            throw new ArgumentException("Meio de pagamento desconhecido.", nameof(meio));

        return politica.Calcular(valorProduto, frete, falhaDaLoja);
    }
}
