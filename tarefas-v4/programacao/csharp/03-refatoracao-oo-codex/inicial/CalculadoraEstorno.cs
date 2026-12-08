namespace Solucao;

public class CalculadoraEstorno
{
    public long Calcular(string meio, long valorProduto, long frete, bool falhaDaLoja = false)
    {
        ArgumentOutOfRangeException.ThrowIfNegative(valorProduto);
        ArgumentOutOfRangeException.ThrowIfNegative(frete);

        return meio switch
        {
            "pix" => valorProduto + (falhaDaLoja ? frete : 0),
            "cartao" => falhaDaLoja ? valorProduto + frete : Math.Max(0, valorProduto - 150),
            "vale" => valorProduto + valorProduto / 20 + (falhaDaLoja ? frete : 0),
            _ => throw new ArgumentException("Meio de pagamento desconhecido.", nameof(meio)),
        };
    }
}
