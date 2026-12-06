using Solucao;

namespace Testes;

public class ReservaServicoTestes
{
    private static readonly DateTime BaseDia = new(2026, 6, 15, 19, 0, 0);

    [Fact]
    public void SelecionaMenorCapacidadeEDesempataPorCodigoOrdinal()
    {
        var srv = new ReservaServico();
        srv.AdicionarMesa("M02", 4);
        srv.AdicionarMesa("M01", 4);
        srv.AdicionarMesa("M03", 6);

        var r1 = srv.CriarReserva("Ana", 3, BaseDia, TimeSpan.FromHours(1));
        var r2 = srv.CriarReserva("Bia", 4, BaseDia, TimeSpan.FromHours(1));
        var r3 = srv.CriarReserva("Caio", 2, BaseDia, TimeSpan.FromHours(1));

        Assert.Equal("M01", r1.CodigoMesa);
        Assert.Equal("M02", r2.CodigoMesa);
        Assert.Equal("M03", r3.CodigoMesa);
        Assert.Equal(StatusReserva.Confirmada, r1.Status);
    }

    [Fact]
    public void PreferenciaEExigenciaDeAreaExterna()
    {
        var srv = new ReservaServico();
        srv.AdicionarMesa("INT-2", 2, areaExterna: false);
        srv.AdicionarMesa("EXT-4", 4, areaExterna: true);

        // Prefere área externa: escolhe EXT-4 mesmo tendo INT-2 menor
        var r1 = srv.CriarReserva("Ana", 2, BaseDia, TimeSpan.FromHours(1), prefereAreaExterna: true);
        Assert.Equal("EXT-4", r1.CodigoMesa);

        // Exige área externa quando externa está ocupada -> exceção
        Assert.Throws<SemMesaDisponivelException>(() =>
            srv.CriarReserva("Bia", 2, BaseDia, TimeSpan.FromHours(1), exigirAreaExterna: true));

        // Apenas prefere área externa -> fallback para INT-2
        var r2 = srv.CriarReserva("Bia", 2, BaseDia, TimeSpan.FromHours(1), prefereAreaExterna: true);
        Assert.Equal("INT-2", r2.CodigoMesa);
    }

    [Fact]
    public void IntervaloLimpezaSimetricoAntesEDepois()
    {
        var srv = new ReservaServico(TimeSpan.FromMinutes(15));
        srv.AdicionarMesa("M1", 4);

        // Reserva [19:00, 20:00)
        srv.CriarReserva("Ana", 2, BaseDia, TimeSpan.FromHours(1));

        // Depois: 20:10 viola 15min de limpeza; 20:15 passa
        Assert.Throws<SemMesaDisponivelException>(() =>
            srv.CriarReserva("Bia", 2, BaseDia.AddMinutes(70), TimeSpan.FromHours(1)));
        srv.CriarReserva("Bia", 2, BaseDia.AddMinutes(75), TimeSpan.FromHours(1));

        // Antes: [17:50, 18:50) termina 10min antes de 19:00 -> viola limpeza!
        Assert.Throws<SemMesaDisponivelException>(() =>
            srv.CriarReserva("Caio", 2, BaseDia.AddMinutes(-70), TimeSpan.FromHours(1)));
        // [17:45, 18:45) termina exatamente 15min antes de 19:00 -> permitido!
        var rAntes = srv.CriarReserva("Caio", 2, BaseDia.AddMinutes(-75), TimeSpan.FromHours(1));
        Assert.Equal("M1", rAntes.CodigoMesa);
    }

    [Fact]
    public void LimpezaZeroPermiteReservasAdjacentes()
    {
        var srv = new ReservaServico(TimeSpan.Zero);
        srv.AdicionarMesa("M1", 4);

        srv.CriarReserva("A", 2, BaseDia, TimeSpan.FromHours(1));
        var r2 = srv.CriarReserva("B", 2, BaseDia.AddHours(1), TimeSpan.FromHours(1));
        Assert.Equal("M1", r2.CodigoMesa);
    }

    [Fact]
    public void CancelarLiberaMesaImediatamente()
    {
        var srv = new ReservaServico();
        srv.AdicionarMesa("M1", 4);

        var r1 = srv.CriarReserva("Ana", 4, BaseDia, TimeSpan.FromHours(2));
        var cancelada = srv.CancelarReserva(r1.Id);
        Assert.Equal(StatusReserva.Cancelada, cancelada.Status);

        var r2 = srv.CriarReserva("Bruno", 4, BaseDia, TimeSpan.FromHours(2));
        Assert.Equal("M1", r2.CodigoMesa);
    }

    [Fact]
    public void TransicoesDeEstadoInvalidasLancamExcecoes()
    {
        var srv = new ReservaServico();
        srv.AdicionarMesa("M1", 4);

        Assert.Throws<KeyNotFoundException>(() => srv.ConfirmarCheckIn(Guid.Empty));
        Assert.Throws<KeyNotFoundException>(() => srv.CancelarReserva(Guid.Empty));

        var r1 = srv.CriarReserva("Ana", 2, BaseDia, TimeSpan.FromHours(1));
        var checkedIn = srv.ConfirmarCheckIn(r1.Id);
        Assert.Equal(StatusReserva.CheckInRealizado, checkedIn.Status);

        // Não pode cancelar nem fazer check-in novamente após check-in
        Assert.Throws<InvalidOperationException>(() => srv.CancelarReserva(r1.Id));
        Assert.Throws<InvalidOperationException>(() => srv.ConfirmarCheckIn(r1.Id));

        var r2 = srv.CriarReserva("Bia", 2, BaseDia.AddHours(2), TimeSpan.FromHours(1));
        srv.CancelarReserva(r2.Id);
        // Não pode cancelar duas vezes nem fazer check-in de cancelada
        Assert.Throws<InvalidOperationException>(() => srv.CancelarReserva(r2.Id));
        Assert.Throws<InvalidOperationException>(() => srv.ConfirmarCheckIn(r2.Id));
    }

    [Fact]
    public void ListarReservasFiltraEOrdenaCorretamente()
    {
        var srv = new ReservaServico(TimeSpan.Zero);
        srv.AdicionarMesa("M2", 4);
        srv.AdicionarMesa("M1", 4);

        var rTarde = srv.CriarReserva("Tarde", 2, BaseDia.AddHours(2), TimeSpan.FromHours(1));
        var rM1 = srv.CriarReserva("C1", 2, BaseDia, TimeSpan.FromHours(1));
        var rM2 = srv.CriarReserva("C2", 2, BaseDia, TimeSpan.FromHours(1));
        srv.CancelarReserva(rTarde.Id);

        var ativas = srv.ListarReservas();
        Assert.Equal(new[] { rM1.Id, rM2.Id }, ativas.Select(r => r.Id).ToArray());

        var todas = srv.ListarReservas(incluirCanceladas: true);
        Assert.Equal(3, todas.Count);
        Assert.Equal(rTarde.Id, todas[2].Id);

        var soM2 = srv.ListarReservas(codigoMesa: "M2");
        Assert.Single(soM2);
        Assert.Equal(rM2.Id, soM2[0].Id);
    }

    [Fact]
    public void TaxaOcupacaoRecortaParcialmenteEIgnoraCanceladasELimpeza()
    {
        var srv = new ReservaServico(TimeSpan.FromMinutes(30));
        srv.AdicionarMesa("M1", 4);
        srv.AdicionarMesa("M2", 4);

        // Janela [19:00, 21:00) -> 2 mesas * 120 min = 240 mesa-minutos
        // M1 reservada [18:30, 20:00) -> sobrepõe 60 min na janela (limpeza não conta!)
        srv.CriarReserva("A", 2, BaseDia.AddMinutes(-30), TimeSpan.FromMinutes(90));
        // Reserva [20:30, 22:00) -> sobrepõe 30 min na janela
        srv.CriarReserva("B", 2, BaseDia.AddMinutes(90), TimeSpan.FromMinutes(90));
        // Reserva cancelada dentro da janela -> ignorada!
        var rc = srv.CriarReserva("C", 2, BaseDia, TimeSpan.FromMinutes(60));
        srv.CancelarReserva(rc.Id);

        // Total ocupado = 60 + 30 = 90 / 240 = 0.375
        var taxa = srv.CalcularTaxaOcupacao(BaseDia, BaseDia.AddHours(2));
        Assert.Equal(0.375, taxa);
    }

    [Fact]
    public void TaxaOcupacaoSemMesasOuSemReservasRetornaZero()
    {
        var srv = new ReservaServico();
        Assert.Equal(0.0, srv.CalcularTaxaOcupacao(BaseDia, BaseDia.AddHours(1)));
        srv.AdicionarMesa("M1", 4);
        Assert.Equal(0.0, srv.CalcularTaxaOcupacao(BaseDia, BaseDia.AddHours(1)));
    }

    [Fact]
    public void ValidacoesConstrutorECadastroMesa()
    {
        Assert.Throws<ArgumentOutOfRangeException>(() => new ReservaServico(TimeSpan.FromMinutes(-1)));
        var srv = new ReservaServico();
        Assert.Throws<ArgumentException>(() => srv.AdicionarMesa("  ", 4));
        Assert.Throws<ArgumentOutOfRangeException>(() => srv.AdicionarMesa("M1", 0));
        srv.AdicionarMesa("M1", 4);
        Assert.Throws<InvalidOperationException>(() => srv.AdicionarMesa("M1", 6));
    }

    [Fact]
    public void ValidacoesCriarReservaEJanelaOcupacao()
    {
        var srv = new ReservaServico();
        srv.AdicionarMesa("M1", 4);
        Assert.Throws<ArgumentException>(() => srv.CriarReserva("", 2, BaseDia, TimeSpan.FromHours(1)));
        Assert.Throws<ArgumentOutOfRangeException>(() => srv.CriarReserva("Ana", 0, BaseDia, TimeSpan.FromHours(1)));
        Assert.Throws<ArgumentOutOfRangeException>(() => srv.CriarReserva("Ana", 2, BaseDia, TimeSpan.Zero));
        Assert.Throws<ArgumentException>(() => srv.CalcularTaxaOcupacao(BaseDia, BaseDia));
        Assert.Throws<ArgumentException>(() => srv.CalcularTaxaOcupacao(BaseDia.AddHours(1), BaseDia));
    }

    [Fact]
    public void GrupoMaiorQueTodasMesasLancaSemMesaDisponivel()
    {
        var srv = new ReservaServico();
        srv.AdicionarMesa("M1", 4);
        srv.AdicionarMesa("M2", 6);
        Assert.Throws<SemMesaDisponivelException>(() =>
            srv.CriarReserva("Festa", 8, BaseDia, TimeSpan.FromHours(2)));
    }

    [Fact]
    public void IntervaloPadraoDeLimpezaEDeQuinzeMinutos()
    {
        var srv = new ReservaServico();
        srv.AdicionarMesa("M1", 4);
        srv.CriarReserva("Ana", 2, BaseDia, TimeSpan.FromHours(1));

        Assert.Throws<SemMesaDisponivelException>(() =>
            srv.CriarReserva("Bia", 2, BaseDia.AddMinutes(74), TimeSpan.FromHours(1)));
        Assert.Equal("M1",
            srv.CriarReserva("Bia", 2, BaseDia.AddMinutes(75), TimeSpan.FromHours(1)).CodigoMesa);
    }
}
