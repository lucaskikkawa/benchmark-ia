using Solucao;

namespace Testes;

public class AgendaColetaTestes
{
    private static DateTime Em(int dia, int hora, int minuto = 0) => new(2026, 12, dia, hora, minuto, 0);
    private static bool Noturna(DateTime dia, params DayOfWeek[] dias) =>
        AgendaColeta.EstaAberta(dia, dias, new TimeOnly(22, 0), new TimeOnly(2, 0));

    [Fact]
    public void JanelaDiurnaIncluiAberturaEExcluiFechamento()
    {
        var sexta = new[] { DayOfWeek.Friday };
        Assert.True(AgendaColeta.EstaAberta(Em(4, 9), sexta, new TimeOnly(9, 0), new TimeOnly(18, 0)));
        Assert.False(AgendaColeta.EstaAberta(Em(4, 18), sexta, new TimeOnly(9, 0), new TimeOnly(18, 0)));
    }

    [Fact]
    public void JanelaDiurnaRespeitaODia()
    {
        Assert.False(AgendaColeta.EstaAberta(Em(5, 9), new[] { DayOfWeek.Friday },
            new TimeOnly(9, 0), new TimeOnly(18, 0)));
    }

    [Fact]
    public void SextaANoitePertenceASextaHabilitada()
    {
        Assert.True(Noturna(Em(4, 22), DayOfWeek.Friday));
        Assert.False(Noturna(Em(4, 21, 59), DayOfWeek.Friday));
    }

    [Fact]
    public void NumeroDoDiaSeguinteNaoPrecisaEstarHabilitado()
    {
        Assert.True(Noturna(Em(5, 0), DayOfWeek.Friday));
        Assert.True(Noturna(Em(5, 1, 59), DayOfWeek.Friday));
    }

    [Fact]
    public void MadrugadaConsultaODiaAnterior()
    {
        Assert.False(Noturna(Em(4, 1), DayOfWeek.Friday));
        Assert.True(Noturna(Em(4, 1), DayOfWeek.Thursday));
    }

    [Fact]
    public void FechamentoNoDiaSeguinteEExclusivo()
    {
        Assert.False(Noturna(Em(5, 2), DayOfWeek.Friday));
    }

    [Fact]
    public void JanelaCruzaDeSabadoParaDomingo()
    {
        Assert.True(Noturna(Em(6, 1), DayOfWeek.Tuesday, DayOfWeek.Saturday, DayOfWeek.Saturday));
    }

    [Fact]
    public void MadrugadaNoPrimeiroDiaRepresentavel()
    {
        Assert.True(Noturna(DateTime.MinValue, DayOfWeek.Sunday));
        Assert.False(Noturna(DateTime.MinValue, DayOfWeek.Monday));
    }

    [Fact]
    public void HorariosIguaisFormamJanelaVazia()
    {
        var hora = new TimeOnly(22, 0);
        Assert.False(AgendaColeta.EstaAberta(Em(4, 22), new[] { DayOfWeek.Friday }, hora, hora));
    }

    [Fact]
    public void AusenciaDeDiasFechaAJanela()
    {
        Assert.False(Noturna(Em(4, 22)));
        Assert.False(Noturna(Em(5, 1)));
    }
}
