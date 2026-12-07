using Solucao;

namespace Testes;

public class RoteiroTestes
{
    private static readonly Dictionary<DateOnly,(TimeOnly,TimeOnly)> Vazio = [];
    private static long H(int horas) => TimeSpan.FromHours(horas).Ticks;
    private static DateTime Em(int dia,int hora) => new(2026,12,dia,hora,0,0);

    [Fact]
    public void TrechosSeparamMeiaNoiteExclusiva()
    {
        Assert.Equal(new Trecho(H(22),H(24)), Janelas.NoDia(new(22,0),new(3,0)));
        Assert.Equal(new Trecho(0,H(3)), Janelas.Continuacao(new(22,0),new(3,0)));
        Assert.Null(Janelas.Continuacao(new(9,0),new(0,0)));
    }

    [Fact]
    public void JanelaVaziaNaPropriaData()
    {
        Assert.Null(Janelas.NoDia(new(8,0),new(8,0)));
    }

    [Fact]
    public void UniaoJuntaContiguidadeOrdenaEAchataDuplicatas()
    {
        Assert.Equal([new Trecho(1,9),new Trecho(11,12)],
            Janelas.Unir([new(5,9),new(11,12),new(1,5),new(3,4),new(5,9)]));
    }

    [Fact]
    public void SubtracaoCortaAmbasAsMargens()
    {
        Assert.Equal([new Trecho(5,7),new Trecho(9,10),new Trecho(16,17)],
            Janelas.Subtrair([new(4,10),new(15,20)],[new(7,9),new(2,5),new(17,23),new(12,16)]));
    }

    [Fact]
    public void ResolveTrechosComExcecaoContiguaAMadrugada()
    {
        var dia = new DateOnly(2026,12,5);
        Assert.Equal([new Trecho(0,H(6))], AgendaColeta.TrechosDoDia(dia,[DayOfWeek.Friday],
            new(22,0),new(2,0),new Dictionary<DateOnly,(TimeOnly,TimeOnly)>{{dia,(new(2,0),new(6,0))}},[]));
    }

    [Fact]
    public void BloqueioDescartaTambemAExcecaoDeHoje()
    {
        var dia = new DateOnly(2026,12,5);
        Assert.Empty(AgendaColeta.TrechosDoDia(dia,[DayOfWeek.Friday],
            new(22,0),new(2,0),new Dictionary<DateOnly,(TimeOnly,TimeOnly)>{{dia,(new(2,0),new(6,0))}},[dia]));
    }

    [Fact]
    public void DistribuiSobreDadosProntosEConservaOrdem()
    {
        var plano = Roteiro.Distribuir([new("a",Em(4,9),TimeSpan.FromHours(1)),
            new("b",Em(4,8),TimeSpan.FromHours(1)),new("c",Em(4,9),TimeSpan.FromTicks(1))],
            _ => [new(H(8),H(12))]);
        Assert.Equal([new("a","confirmada"),new("b","confirmada"),new("c","conflito")], plano.Decisoes);
        Assert.Equal([new Trecho(H(8),H(10))], plano.Dias[0].Ocupados);
        Assert.Equal([new Trecho(H(10),H(12))], plano.Dias[0].Livres);
    }

    [Fact]
    public void DistribuicaoRejeitaBuracoAntesDeConflito()
    {
        var plano = Roteiro.Distribuir([new("a",Em(4,9),TimeSpan.FromHours(1)),
            new("b",Em(4,9),TimeSpan.FromHours(3))],
            _ => [new(H(8),H(10)),new(H(11),H(12))]);
        Assert.Equal("fechada",plano.Decisoes[1].Estado);
    }

    [Fact]
    public void DistribuicaoIncluiDiaSemConfirmacao()
    {
        var plano = Roteiro.Distribuir([new("a",Em(5,9),TimeSpan.Zero),
            new("b",Em(4,9),TimeSpan.FromHours(25))], _ => [new(H(8),H(12))]);
        Assert.All(plano.Decisoes, decisao => Assert.Equal("invalida",decisao.Estado));
        Assert.Equal([new DateOnly(2026,12,4),new(2026,12,5)],plano.Dias.Select(x=>x.Data));
        Assert.All(plano.Dias,dia=>Assert.Equal([new Trecho(H(8),H(12))],dia.Livres));
    }


    [Fact]
    public void PrimeiroLivreRespeitaLimiteETestaSomenteTrechosProntos()
    {
        var plano = new PlanoRoteiro([],[
            new(new(2026,12,5),[],[new(H(9),H(12))]),
            new(new(2026,12,4),[],[new(H(9),H(11)),new(H(1),H(2))])]);
        var limite = DateTime.SpecifyKind(Em(4,10),DateTimeKind.Utc);
        var livre = Roteiro.PrimeiroLivre(plano,limite,TimeSpan.FromHours(2));
        Assert.Equal(Em(5,9),livre);
        Assert.Equal(DateTimeKind.Utc,livre!.Value.Kind);
        Assert.Null(Roteiro.PrimeiroLivre(plano,limite,TimeSpan.Zero));
    }

    [Fact]
    public void IntegraFechoAteMeiaNoiteEAgendaMadrugada()
    {
        var plano = Roteiro.Planejar([new("sexta",Em(4,23),TimeSpan.FromHours(1)),
            new("sábado",Em(5,0),TimeSpan.FromHours(2))],
            [DayOfWeek.Friday], new(22,0),new(2,0),Vazio,[]);
        Assert.All(plano.Decisoes, decisao => Assert.Equal("confirmada",decisao.Estado));
        Assert.Equal([new Trecho(H(22),H(23))],plano.Dias[0].Livres);
        Assert.Empty(plano.Dias[1].Livres);
    }

    [Fact]
    public void IntegraExcecaoEContinuidadePermitemUmaUnicaSolicitacao()
    {
        var dia = new DateOnly(2026,12,5);
        var excecoes = new Dictionary<DateOnly,(TimeOnly,TimeOnly)> {{dia,(new(2,0),new(3,0))}};
        var plano = Roteiro.Planejar([new("a",Em(5,1),TimeSpan.FromHours(2))],
            [DayOfWeek.Friday],new(22,0),new(2,0),excecoes,[]);
        Assert.Equal("confirmada",plano.Decisoes[0].Estado);
        Assert.Equal([new Trecho(0,H(1))],plano.Dias[0].Livres);
    }

    [Fact]
    public void IntegraBloqueioDaOrigemCancelaAReservaNaMadrugada()
    {
        var plano = Roteiro.Planejar([new("a",Em(5,1),TimeSpan.FromMinutes(1))],
            [DayOfWeek.Friday], new(22,0),new(2,0),Vazio,[new(2026,12,4)]);
        Assert.Equal("fechada",plano.Decisoes[0].Estado);
        Assert.Empty(plano.Dias[0].Ocupados);
        Assert.Empty(plano.Dias[0].Livres);
    }
}
