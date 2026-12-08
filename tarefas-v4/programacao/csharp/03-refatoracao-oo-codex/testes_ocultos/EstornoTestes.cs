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
    public void IntegraPixMantemFreteCondicional()
    {
        var calculadora = new CalculadoraEstorno();
        Assert.Equal(900L, calculadora.Calcular("pix", 900, 80));
        Assert.Equal(980L, calculadora.Calcular("pix", 900, 80, true));
    }

    [Fact]
    public void IntegraCartaoDescontaTaxaSoSemFalhaDaLoja()
    {
        var calculadora = new CalculadoraEstorno();
        Assert.Equal(750L, calculadora.Calcular("cartao", 900, 80));
        Assert.Equal(980L, calculadora.Calcular("cartao", 900, 80, true));
    }

    [Fact]
    public void IntegraValeTruncaBonusECalculaEmLong()
    {
        var calculadora = new CalculadoraEstorno();
        Assert.Equal(19L, calculadora.Calcular("vale", 19, 10));
        Assert.Equal(6_300_000_017L, calculadora.Calcular("vale", 6_000_000_017L, 0));
        Assert.Equal(31L, calculadora.Calcular("vale", 20, 10, true));
    }

    [Fact]
    public void IntegraDelegaUmaVezComArgumentosOriginais()
    {
        var espia = new PoliticaEspia("carteira", 61);
        var calculadora = new CalculadoraEstorno(new[] { espia });
        Assert.Equal(61L, calculadora.Calcular("carteira", 120, 23, true));
        Assert.Equal((120L, 23L, true), Assert.Single(espia.Chamadas));
    }

    [Fact]
    public void IntegraNormalizaChaveRegistradaEChamadaSemIgnorarCaixa()
    {
        var primeira = new PoliticaEspia(" Café ", 1);
        var ultima = new PoliticaEspia("Cafe\u0301", 2);
        var calculadora = new CalculadoraEstorno([primeira, ultima]);
        Assert.Equal(2L, calculadora.Calcular("\u2003Café ", 30, 0));
        Assert.Empty(primeira.Chamadas);
        Assert.Throws<ArgumentException>(() => calculadora.Calcular("café", 30, 0));
    }

    [Fact]
    public void IntegraCicloEDestinoAusenteSaoErrosDeCalculoETetoTemPrecedencia()
    {
        var calculadora = new CalculadoraEstorno([], new Dictionary<string, string>
            { ["a"] = "b", ["b"] = "a", ["c"] = "ausente" });
        Assert.Throws<ArgumentException>(() => calculadora.Calcular("a", 0, 0));
        Assert.Throws<ArgumentException>(() => calculadora.Calcular("c", 0, 0));
        Assert.Throws<ArgumentOutOfRangeException>(() => calculadora.Calcular("a", 0, 0, false, -1));
    }

    [Fact]
    public void IntegraTetoPosteriorADelegacaoEValorNegativoNaoSaoMascarados()
    {
        var espia = new PoliticaEspia("a", long.MaxValue);
        var invalida = new PoliticaEspia("b", -1);
        var calculadora = new CalculadoraEstorno([espia, invalida]);
        Assert.Equal(0L, calculadora.Calcular("a", 94, 7, true, 0));
        Assert.Equal((94L, 7L, true), Assert.Single(espia.Chamadas));
        Assert.Throws<InvalidOperationException>(() => calculadora.Calcular("b", 1, 0, false, 0));
    }

    [Fact]
    public void IntegraAliasETetoComSeedConferemComFormulasInteiras()
    {
        var calculadora = new CalculadoraEstorno([], new Dictionary<string, string>
            { ["v"] = "vale", ["c"] = "cartao", ["p"] = "pix", ["outro"] = " v " });
        var rng = new Random(503);
        for (int i = 0; i < 500; i++)
        {
            long produto = rng.NextInt64(1L << 60);
            long frete = rng.NextInt64(1L << 59);
            bool falha = rng.Next(2) == 0;
            long? teto = rng.Next(3) == 0 ? null : rng.NextInt64(1L << 60);
            foreach (var (mei, valor) in new[] {
                ("p", produto + (falha ? frete : 0)),
                ("outro", produto + produto / 20 + (falha ? frete : 0)),
                ("c", falha ? produto + frete : Math.Max(0, produto - 150)) })
                Assert.Equal(Math.Min(valor, teto ?? long.MaxValue),
                    calculadora.Calcular(mei, produto, frete, falha, teto));
        }
    }
}
