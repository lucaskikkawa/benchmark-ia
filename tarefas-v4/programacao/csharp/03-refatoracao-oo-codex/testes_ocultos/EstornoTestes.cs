using Solucao;

namespace Testes;

public class EstornoTestes
{
    private sealed class PoliticaEspia(string meio, long retorno) : IPoliticaEstorno
    {
        public string Meio => meio;
        public List<(long Produto, long Frete, bool Falha)> Chamadas { get; } = [];

        public long Calcular(long valorProduto, long frete, bool falhaDaLoja)
        {
            Chamadas.Add((valorProduto, frete, falhaDaLoja));
            return retorno;
        }
    }

    [Fact]
    public void PixMantemFreteCondicional()
    {
        var calculadora = new CalculadoraEstorno();
        Assert.Equal(900L, calculadora.Calcular("pix", 900, 80));
        Assert.Equal(980L, calculadora.Calcular("pix", 900, 80, true));
    }

    [Fact]
    public void CartaoDescontaTaxaSoSemFalhaDaLoja()
    {
        var calculadora = new CalculadoraEstorno();
        Assert.Equal(750L, calculadora.Calcular("cartao", 900, 80));
        Assert.Equal(980L, calculadora.Calcular("cartao", 900, 80, true));
    }

    [Fact]
    public void TaxaDeCartaoNaoProduzEstornoNegativo()
    {
        var calculadora = new CalculadoraEstorno();
        Assert.Equal(0L, calculadora.Calcular("cartao", 149, 900));
        Assert.Equal(0L, calculadora.Calcular("cartao", 150, 900));
    }

    [Fact]
    public void ValeTruncaBonusECalculaEmLong()
    {
        var calculadora = new CalculadoraEstorno();
        Assert.Equal(19L, calculadora.Calcular("vale", 19, 10));
        Assert.Equal(6_300_000_017L, calculadora.Calcular("vale", 6_000_000_017L, 0));
        Assert.Equal(31L, calculadora.Calcular("vale", 20, 10, true));
    }

    [Fact]
    public void PoliticasPadraoPodemSerUsadasSeparadamente()
    {
        IPoliticaEstorno[] politicas = [new PoliticaPix(), new PoliticaCartao(), new PoliticaVale()];
        Assert.Equal(new[] { "pix", "cartao", "vale" }, politicas.Select(p => p.Meio));
        Assert.Equal(new long[] { 200, 50, 210 }, politicas.Select(p => p.Calcular(200, 30, false)));
    }

    [Fact]
    public void DelegaUmaVezComArgumentosOriginais()
    {
        var espia = new PoliticaEspia("carteira", 61);
        var calculadora = new CalculadoraEstorno(new[] { espia });
        Assert.Equal(61L, calculadora.Calcular("carteira", 120, 23, true));
        Assert.Equal((120L, 23L, true), Assert.Single(espia.Chamadas));
    }

    [Fact]
    public void PoliticaAdicionalPodeSobrescreverPadrao()
    {
        var espia = new PoliticaEspia("pix", 7);
        var calculadora = new CalculadoraEstorno(new[] { espia });
        Assert.Equal(7L, calculadora.Calcular("pix", 120, 23));
        Assert.Equal((120L, 23L, false), Assert.Single(espia.Chamadas));
        Assert.Equal(850L, calculadora.Calcular("cartao", 1000, 0));
    }

    [Fact]
    public void DuplicatasUsamUltimaPolitica()
    {
        var primeira = new PoliticaEspia("vale", 2);
        var ultima = new PoliticaEspia("vale", 5);
        var calculadora = new CalculadoraEstorno(new[] { primeira, ultima });
        Assert.Equal(5L, calculadora.Calcular("vale", 100, 0));
        Assert.Empty(primeira.Chamadas);
        Assert.Single(ultima.Chamadas);
    }

    [Fact]
    public void MeiosComparamCaixaExatamente()
    {
        var calculadora = new CalculadoraEstorno(new[] { new PoliticaEspia("PIX", 7) });
        Assert.Equal(7L, calculadora.Calcular("PIX", 300, 0));
        Assert.Equal(300L, calculadora.Calcular("pix", 300, 0));
        Assert.Throws<ArgumentException>(() => calculadora.Calcular("Pix", 0, 0));
    }

    [Fact]
    public void ValorInvalidoNaoChegaAPolitica()
    {
        var espia = new PoliticaEspia("pix", 62);
        var calculadora = new CalculadoraEstorno(new[] { espia });
        Assert.Throws<ArgumentOutOfRangeException>(() => calculadora.Calcular("pix", -1, 0));
        Assert.Throws<ArgumentOutOfRangeException>(() => calculadora.Calcular("pix", 1, -1));
        Assert.Empty(espia.Chamadas);
    }
}
