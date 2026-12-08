namespace Solucao;

public interface IPoliticaEstorno
{
    string Meio { get; }
    long Calcular(long valorProduto, long frete, bool falhaDaLoja);
}

public sealed class PoliticaPix : IPoliticaEstorno
{
    public string Meio => "pix";

    public long Calcular(long valorProduto, long frete, bool falhaDaLoja) =>
        valorProduto + (falhaDaLoja ? frete : 0);
}

public sealed class PoliticaCartao : IPoliticaEstorno
{
    public string Meio => "cartao";

    public long Calcular(long valorProduto, long frete, bool falhaDaLoja) =>
        falhaDaLoja ? valorProduto + frete : Math.Max(0, valorProduto - 150);
}

public sealed class PoliticaVale : IPoliticaEstorno
{
    public string Meio => "vale";

    public long Calcular(long valorProduto, long frete, bool falhaDaLoja)
    {
        var bonus = valorProduto / 20;
        var reembolsoDoFrete = falhaDaLoja ? frete : 0;
        return valorProduto + bonus + reembolsoDoFrete;
    }
}
