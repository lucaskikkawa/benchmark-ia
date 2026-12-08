using Solucao;

namespace Testes;

public class AgendaColetaTestes
{
    private static DateTime Em(int dia, int hora, int minuto = 0) => new(2026, 12, dia, hora, minuto, 0);
    private static bool Noturna(DateTime dia, params DayOfWeek[] dias) =>
        AgendaColeta.EstaAberta(dia, dias, new TimeOnly(22, 0), new TimeOnly(2, 0));

    private static DateOnly Data(int dia) => DateOnly.FromDateTime(Em(dia, 0));
    private static TimeOnly Hora(int h) => new(h, 0);

    [Fact]
    public void IntegraJanelaDiurnaIncluiAberturaEExcluiFechamento()
    {
        var sexta = new[] { DayOfWeek.Friday };
        Assert.True(AgendaColeta.EstaAberta(Em(4, 9), sexta, new TimeOnly(9, 0), new TimeOnly(18, 0)));
        Assert.False(AgendaColeta.EstaAberta(Em(4, 18), sexta, new TimeOnly(9, 0), new TimeOnly(18, 0)));
    }

    [Fact]
    public void IntegraMadrugadaNoPrimeiroDiaRepresentavel()
    {
        Assert.True(Noturna(DateTime.MinValue, DayOfWeek.Sunday));
        Assert.False(Noturna(DateTime.MinValue, DayOfWeek.Monday));
    }

    [Fact]
    public void IntegraHorariosIguaisFormamJanelaVazia()
    {
        var hora = new TimeOnly(22, 0);
        Assert.False(AgendaColeta.EstaAberta(Em(4, 22), new[] { DayOfWeek.Friday }, hora, hora));
    }

    [Fact]
    public void IntegraBloqueioDeOntemVenceExcecaoQuePassariaAMeiaNoite()
    {
        var excecoes = new Dictionary<DateOnly, (TimeOnly, TimeOnly)> { [Data(4)] = (Hora(23), Hora(4)) };
        Assert.True(AgendaColeta.EstaAberta(Em(5, 3), [], Hora(22), Hora(2), excecoes, []));
        Assert.False(AgendaColeta.EstaAberta(Em(5, 3), [], Hora(22), Hora(2), excecoes, [Data(4)]));
    }

    [Fact]
    public void IntegraBloqueioDeHojeTambemImpedeContinuacaoDeOntem()
    {
        var excecoes = new Dictionary<DateOnly, (TimeOnly, TimeOnly)> { [Data(5)] = (Hora(8), Hora(10)) };
        Assert.False(AgendaColeta.EstaAberta(Em(5, 1), [DayOfWeek.Friday], Hora(22), Hora(2), excecoes, [Data(5)]));
        Assert.False(AgendaColeta.EstaAberta(Em(5, 8), [DayOfWeek.Friday], Hora(22), Hora(2), excecoes, [Data(5)]));
    }

    [Fact]
    public void IntegraExcecaoVaziaDeHojeNaoApagaAJanelaAnterior()
    {
        var excecoes = new Dictionary<DateOnly, (TimeOnly, TimeOnly)> { [Data(5)] = (Hora(1), Hora(1)) };
        Assert.True(AgendaColeta.EstaAberta(Em(5, 1), [DayOfWeek.Friday], Hora(22), Hora(2), excecoes, []));
        Assert.False(AgendaColeta.EstaAberta(Em(5, 2), [DayOfWeek.Friday], Hora(22), Hora(2), excecoes, []));
    }

    [Fact]
    public void IntegraJanelasComSeedConferemComIntervalosAbsolutos()
    {
        var inicio = new DateTime(2025, 1, 1);
        var dias = new[] { DayOfWeek.Wednesday, DayOfWeek.Friday };
        var rng = new Random(502);
        var excecoes = new Dictionary<DateOnly, (TimeOnly, TimeOnly)>();
        var bloqueios = new HashSet<DateOnly>();
        var janelas = new List<(DateTime Comeco, DateTime Fim)>();
        for (int i = 0; i < 90; i++)
        {
            var dia = inicio.AddDays(i);
            var data = DateOnly.FromDateTime(dia);
            var (a, f) = (22, 2);
            bool ativo = dias.Contains(dia.DayOfWeek);
            if (rng.Next(3) == 0)
            {
                (a, f) = (rng.Next(24), rng.Next(24));
                excecoes[data] = (Hora(a), Hora(f));
                ativo = true;
            }
            if (rng.Next(5) == 0) bloqueios.Add(data);
            if (ativo && a != f && !bloqueios.Contains(data))
                janelas.Add((dia.AddHours(a), dia.AddHours(f + (a > f ? 24 : 0))));
        }
        for (int i = 0; i < 700; i++)
        {
            var momento = inicio.AddMinutes(rng.Next(1440, 89 * 1440));
            var esperado = !bloqueios.Contains(DateOnly.FromDateTime(momento)) &&
                janelas.Any(j => j.Comeco <= momento && momento < j.Fim);
            Assert.Equal(esperado, AgendaColeta.EstaAberta(momento, dias, Hora(22), Hora(2), excecoes, bloqueios));
        }
    }
}
