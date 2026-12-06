using Solucao;

namespace Testes;

public class AvaliadorBolsasTestes
{
    private class RegraCustomizada : IRegraBolsa
    {
        public string Nome { get; }
        private readonly decimal _valor;
        public RegraCustomizada(string nome, decimal valor) { Nome = nome; _valor = valor; }
        public decimal CalcularPercentual(Candidato candidato) => _valor;
    }

    [Fact]
    public void RegrasIndividuaisFronteirasExatas()
    {
        var merito = new RegraMeritoAcademico();
        Assert.Equal(0m, merito.CalcularPercentual(new Candidato("A", 7.49m, 5000m, 0, false)));
        Assert.Equal(15m, merito.CalcularPercentual(new Candidato("A", 7.5m, 5000m, 0, false)));
        Assert.Equal(30m, merito.CalcularPercentual(new Candidato("A", 8.5m, 5000m, 0, false)));
        Assert.Equal(50m, merito.CalcularPercentual(new Candidato("A", 9.5m, 5000m, 0, false)));

        var socio = new RegraSocioeconomica();
        Assert.Equal(60m, socio.CalcularPercentual(new Candidato("A", 6m, 1500m, 0, false)));
        Assert.Equal(35m, socio.CalcularPercentual(new Candidato("A", 6m, 3000m, 0, false)));
        Assert.Equal(15m, socio.CalcularPercentual(new Candidato("A", 6m, 4500m, 0, false)));
        Assert.Equal(0m, socio.CalcularPercentual(new Candidato("A", 6m, 4500.01m, 0, false)));

        var irmao = new RegraIrmaoMatriculado();
        Assert.Equal(0m, irmao.CalcularPercentual(new Candidato("A", 6m, 5000m, 0, false)));
        Assert.Equal(20m, irmao.CalcularPercentual(new Candidato("A", 6m, 5000m, 2, false)));
        Assert.Equal(30m, irmao.CalcularPercentual(new Candidato("A", 6m, 5000m, 5, false)));

        var olimp = new RegraOlimpiadaCientifica();
        Assert.Equal(25m, olimp.CalcularPercentual(new Candidato("A", 6m, 5000m, 0, true)));
        Assert.Equal(0m, olimp.CalcularPercentual(new Candidato("A", 6m, 5000m, 0, false)));
    }

    [Fact]
    public void PoliticaSomaComTetoAplicaLimiteDe80PorCento()
    {
        var av = AvaliadorBolsas.CriarPadrao(PoliticaCombinacao.SomaComTeto, 80m);
        // Mérito 50% + Socio 60% + Irmão 10% = 120% -> teto 80%
        var cand = new Candidato("Clara", 9.8m, 1200m, 1, false);
        var res = av.Avaliar(cand, 1000m);

        Assert.Equal("Clara", res.NomeCandidato);
        Assert.Equal(80m, res.PercentualTotal);
        Assert.Equal(200m, res.ValorFinal);
        Assert.Equal(3, res.RegrasAplicadas.Count);
        Assert.Equal(new[] { "MeritoAcademico", "Socioeconomica", "IrmaoMatriculado" },
            res.RegrasAplicadas.Select(r => r.NomeRegra).ToArray());
    }

    [Fact]
    public void PoliticaMaiorDescontoEscolheApenasAMaiorRegra()
    {
        var av = AvaliadorBolsas.CriarPadrao(PoliticaCombinacao.MaiorDesconto, 100m);
        // Mérito 30% + Socio 35% + Olimpíada 25% -> maior é 35%
        var cand = new Candidato("Diego", 8.8m, 2500m, 0, true);
        var res = av.Avaliar(cand, 2000m);

        Assert.Equal(35m, res.PercentualTotal);
        Assert.Equal(1300m, res.ValorFinal);
        Assert.Equal(3, res.RegrasAplicadas.Count);
    }

    [Fact]
    public void PoliticaCascataComTetoCalculaDescontosMultiplicativos()
    {
        var av = AvaliadorBolsas.CriarPadrao(PoliticaCombinacao.CascataComTeto, 100m);
        // Mérito 50% + Olimpíada 25% -> 1 - (0.5 * 0.75) = 0.625 -> 62.5%
        var cand = new Candidato("Elena", 9.6m, 6000m, 0, true);
        var res = av.Avaliar(cand, 1000m);

        Assert.Equal(62.5m, res.PercentualTotal);
        Assert.Equal(375m, res.ValorFinal);
    }

    [Fact]
    public void CascataComTetoRespeitaTetoEArredondaAwayFromZero()
    {
        var av = new AvaliadorBolsas(
            new IRegraBolsa[] { new RegraCustomizada("R1", 33.33m), new RegraCustomizada("R2", 15m) },
            PoliticaCombinacao.CascataComTeto,
            tetoPercentual: 100m);
        // 1 - (0.6667 * 0.85) = 1 - 0.566695 = 0.433305 -> 43.3305% -> 43.33%
        var res = av.Avaliar(new Candidato("F", 7m, 5000m, 0, false), 1000m);
        Assert.Equal(43.33m, res.PercentualTotal);
        Assert.Equal(566.70m, res.ValorFinal);

        // Com teto menor que cascata:
        var avTeto = new AvaliadorBolsas(
            new IRegraBolsa[] { new RegraCustomizada("R1", 50m), new RegraCustomizada("R2", 50m) },
            PoliticaCombinacao.CascataComTeto,
            tetoPercentual: 60m);
        var res2 = avTeto.Avaliar(new Candidato("F", 7m, 5000m, 0, false), 1000m);
        Assert.Equal(60m, res2.PercentualTotal);
        Assert.Equal(400m, res2.ValorFinal);
    }

    [Fact]
    public void InjetarRegraCustomizadaViaInterfaceIRegraBolsa()
    {
        var av = new AvaliadorBolsas(
            new IRegraBolsa[] { new RegraMeritoAcademico(), new RegraCustomizada("Atleta", 20m) },
            PoliticaCombinacao.SomaComTeto,
            100m);

        var res = av.Avaliar(new Candidato("Gabi", 8.5m, 8000m, 0, false), 1500m);
        Assert.Equal(50m, res.PercentualTotal);
        Assert.Equal(750m, res.ValorFinal);
        Assert.Contains(res.RegrasAplicadas, r => r.NomeRegra == "Atleta" && r.Percentual == 20m);
    }

    [Fact]
    public void SemRegrasElegiveisRetornaZeroDescontoEListaVazia()
    {
        var av = AvaliadorBolsas.CriarPadrao();
        var res = av.Avaliar(new Candidato("Hugo", 6.0m, 8000m, 0, false), 1234.56m);
        Assert.Equal(0m, res.PercentualTotal);
        Assert.Equal(1234.56m, res.ValorFinal);
        Assert.Empty(res.RegrasAplicadas);
    }

    [Fact]
    public void SemEstadoCompartilhadoEntreAvaliacoesConsecutivas()
    {
        var av = AvaliadorBolsas.CriarPadrao();
        var r1 = av.Avaliar(new Candidato("A", 9.9m, 1000m, 2, true), 1000m);
        var r2 = av.Avaliar(new Candidato("B", 5.0m, 9000m, 0, false), 1000m);
        Assert.Equal(4, r1.RegrasAplicadas.Count);
        Assert.Empty(r2.RegrasAplicadas);
        Assert.Equal(1000m, r2.ValorFinal);
    }

    [Fact]
    public void CopiaDefensivaDaListaDeRegrasNoConstrutor()
    {
        var lista = new List<IRegraBolsa> { new RegraCustomizada("R1", 10m) };
        var av = new AvaliadorBolsas(lista);
        lista.Add(new RegraCustomizada("R2", 50m)); // mutação externa não pode afetar av!

        var res = av.Avaliar(new Candidato("Iris", 7m, 5000m, 0, false), 1000m);
        Assert.Equal(10m, res.PercentualTotal);
        Assert.Single(res.RegrasAplicadas);
    }

    [Fact]
    public void RegraRetornandoPercentualForaDaFaixaLancaInvalidOperation()
    {
        var avNeg = new AvaliadorBolsas(new IRegraBolsa[] { new RegraCustomizada("Bad", -5m) });
        Assert.Throws<InvalidOperationException>(() =>
            avNeg.Avaliar(new Candidato("J", 7m, 5000m, 0, false), 1000m));

        var avAlto = new AvaliadorBolsas(new IRegraBolsa[] { new RegraCustomizada("Bad", 120m) });
        Assert.Throws<InvalidOperationException>(() =>
            avAlto.Avaliar(new Candidato("J", 7m, 5000m, 0, false), 1000m));
    }

    [Fact]
    public void ArredondamentoFinanceiroAwayFromZeroNaMensalidade()
    {
        var av = new AvaliadorBolsas(new IRegraBolsa[] { new RegraCustomizada("R", 5m) });
        // 100.10 * 0.95 = 95.095 -> 95.10 (AwayFromZero!)
        var res = av.Avaliar(new Candidato("K", 7m, 5000m, 0, false), 100.10m);
        Assert.Equal(95.10m, res.ValorFinal);
    }

    [Fact]
    public void MensalidadeUsaPercentualTotalJaArredondado()
    {
        var av = new AvaliadorBolsas(new IRegraBolsa[] { new RegraCustomizada("R", 12.345m) });
        var res = av.Avaliar(new Candidato("L", 7m, 5000m, 0, false), 1000m);

        Assert.Equal(12.35m, res.PercentualTotal);
        Assert.Equal(876.50m, res.ValorFinal);
    }

    [Fact]
    public void ValidacoesConstrutorEEntradasInvalidas()
    {
        Assert.Throws<ArgumentNullException>(() => new AvaliadorBolsas(null!));
        Assert.Throws<ArgumentOutOfRangeException>(() => new AvaliadorBolsas(Array.Empty<IRegraBolsa>(), tetoPercentual: -1m));
        Assert.Throws<ArgumentOutOfRangeException>(() => new AvaliadorBolsas(Array.Empty<IRegraBolsa>(), tetoPercentual: 101m));

        var av = AvaliadorBolsas.CriarPadrao();
        Assert.Throws<ArgumentNullException>(() => av.Avaliar(null!, 1000m));
        Assert.Throws<ArgumentException>(() => av.Avaliar(new Candidato(" ", 7m, 1000m, 0, false), 1000m));
        Assert.Throws<ArgumentOutOfRangeException>(() => av.Avaliar(new Candidato("A", 10.5m, 1000m, 0, false), 1000m));
        Assert.Throws<ArgumentOutOfRangeException>(() => av.Avaliar(new Candidato("A", -1m, 1000m, 0, false), 1000m));
        Assert.Throws<ArgumentOutOfRangeException>(() => av.Avaliar(new Candidato("A", 7m, -10m, 0, false), 1000m));
        Assert.Throws<ArgumentOutOfRangeException>(() => av.Avaliar(new Candidato("A", 7m, 1000m, -1, false), 1000m));
        Assert.Throws<ArgumentOutOfRangeException>(() => av.Avaliar(new Candidato("A", 7m, 1000m, 0, false), -100m));
    }
}
