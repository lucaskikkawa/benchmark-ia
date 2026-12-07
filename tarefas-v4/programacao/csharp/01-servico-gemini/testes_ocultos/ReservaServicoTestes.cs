using Solucao;

namespace Testes;

public class ReservaServicoTestes
{
    private static DateTime Dt(int ano, int mes, int dia, int hora, int min = 0) =>
        new(ano, mes, dia, hora, min, 0, DateTimeKind.Unspecified);

    // =========================================================================
    // ETAPA 1 — ValidadorReserva (3 testes isolados)
    // =========================================================================

    [Fact]
    public void Etapa1_NormalizarTextoECodigo_NFC_EspacosEInvalidos()
    {
        string nfd = "  Jose\u0301\t\u00A0  da\nSilva  ";
        Assert.Equal("Jos\u00E9 da Silva", ValidadorReserva.NormalizarTexto(nfd));
        Assert.Equal("A 01", ValidadorReserva.NormalizarCodigo("  a\t\u00A001 "));

        Assert.Throws<ArgumentException>(() => ValidadorReserva.NormalizarTexto(""));
        Assert.Throws<ArgumentException>(() => ValidadorReserva.NormalizarTexto(" \t\n\u00A0 "));
        Assert.Throws<ArgumentException>(() => ValidadorReserva.NormalizarCodigo("   "));
    }

    [Fact]
    public void Etapa1_ValidarMesaESemFuso_OrdemExcecoes()
    {
        var mesa = ValidadorReserva.ValidarMesa("  m-02 ", 4, true);
        Assert.Equal(new Mesa("M-02", 4, true), mesa);

        Assert.Throws<ArgumentException>(() => ValidadorReserva.ValidarMesa("  ", 0));
        Assert.Throws<ArgumentOutOfRangeException>(() => ValidadorReserva.ValidarMesa("M1", 0));

        ValidadorReserva.ValidarSemFuso(Dt(2026, 5, 10, 19), "inicio");
        Assert.Throws<ArgumentException>(() => ValidadorReserva.ValidarSemFuso(new DateTime(2026, 5, 10, 19, 0, 0, DateTimeKind.Utc), "inicio"));
        Assert.Throws<ArgumentException>(() => ValidadorReserva.ValidarSemFuso(new DateTime(2026, 5, 10, 19, 0, 0, DateTimeKind.Local), "inicio"));
    }

    [Fact]
    public void Etapa1_NormalizarSolicitacao_PrioridadeValidacoesEFim()
    {
        var inicio = Dt(2024, 2, 29, 23, 0);
        var norm = ValidadorReserva.NormalizarSolicitacao(
            new SolicitacaoReserva("  Ana\tMaria ", 3, inicio, TimeSpan.FromHours(2), true, false, "  ch\u00A01 "));
        Assert.Equal("Ana Maria", norm.Cliente);
        Assert.Equal("ch 1", norm.ChaveIdempotencia);
        Assert.Equal(Dt(2024, 3, 1, 1, 0), norm.Fim);

        Assert.Throws<ArgumentNullException>(() => ValidadorReserva.NormalizarSolicitacao(null!));
        // Cliente inválido prevalece sobre pessoas=0 e duração<=0
        Assert.Throws<ArgumentException>(() => ValidadorReserva.NormalizarSolicitacao(new("  ", 0, inicio, TimeSpan.Zero)));
        // Chave só espaços prevalece sobre pessoas=0
        Assert.Throws<ArgumentException>(() => ValidadorReserva.NormalizarSolicitacao(new("Ana", 0, inicio, TimeSpan.Zero, ChaveIdempotencia: " \t ")));
        // Fuso prevalece sobre pessoas=0
        Assert.Throws<ArgumentException>(() => ValidadorReserva.NormalizarSolicitacao(new("Ana", 0, DateTime.SpecifyKind(inicio, DateTimeKind.Utc), TimeSpan.Zero)));
        // Pessoas < 1 e Duracao <= 0
        Assert.Throws<ArgumentOutOfRangeException>(() => ValidadorReserva.NormalizarSolicitacao(new("Ana", 0, inicio, TimeSpan.FromHours(1))));
        Assert.Throws<ArgumentOutOfRangeException>(() => ValidadorReserva.NormalizarSolicitacao(new("Ana", 2, inicio, TimeSpan.Zero)));
    }

    // =========================================================================
    // ETAPA 2 — AgendaMesas (4 testes isolados)
    // =========================================================================

    [Fact]
    public void Etapa2_AgendaMesas_JuncaoNormalizacaoEDuplicidade()
    {
        Assert.Throws<ArgumentOutOfRangeException>(() => new AgendaMesas(TimeSpan.FromMinutes(-1)));
        var agenda = new AgendaMesas();
        Assert.Equal(TimeSpan.FromMinutes(15), agenda.IntervaloLimpeza);

        // Exige código previamente normalizado
        Assert.Throws<ArgumentException>(() => agenda.RegistrarMesa(new Mesa("m1", 4, false)));
        Assert.Throws<ArgumentException>(() => agenda.RegistrarMesa(new Mesa(" M1 ", 4, false)));
        Assert.Throws<ArgumentOutOfRangeException>(() => agenda.RegistrarMesa(new Mesa("M1", 0, false)));

        agenda.RegistrarMesa(new Mesa("M1", 4, false));
        Assert.Equal(1, agenda.TotalMesas);
        Assert.Equal(new Mesa("M1", 4, false), agenda.ObterMesa("M1"));
        Assert.Throws<InvalidOperationException>(() => agenda.RegistrarMesa(new Mesa("M1", 6, true)));
        Assert.Throws<KeyNotFoundException>(() => agenda.ObterMesa("m1"));
    }

    [Fact]
    public void Etapa2_AgendaMesas_LimpezaSimetricaEAdjacenciaZero()
    {
        var agenda = new AgendaMesas(TimeSpan.FromMinutes(20));
        agenda.RegistrarMesa(new Mesa("M1", 4, false));
        var id1 = new Guid("00000000-0000-0000-0000-000000000001");
        agenda.AlocarSlot("M1", id1, Dt(2026, 6, 1, 19, 0), Dt(2026, 6, 1, 20, 0));

        // Antes: 18:41 termina a 19 min (< 20) -> conflita; 18:40 termina exatamente a 20 min -> livre
        Assert.False(agenda.MesaEstaLivre("M1", Dt(2026, 6, 1, 17, 41), Dt(2026, 6, 1, 18, 41)));
        Assert.True(agenda.MesaEstaLivre("M1", Dt(2026, 6, 1, 17, 40), Dt(2026, 6, 1, 18, 40)));
        // Depois: 20:19 conflita; 20:20 livre
        Assert.False(agenda.MesaEstaLivre("M1", Dt(2026, 6, 1, 20, 19), Dt(2026, 6, 1, 21, 0)));
        Assert.True(agenda.MesaEstaLivre("M1", Dt(2026, 6, 1, 20, 20), Dt(2026, 6, 1, 21, 0)));
        // Ignorar própria reserva
        Assert.True(agenda.MesaEstaLivre("M1", Dt(2026, 6, 1, 19, 0), Dt(2026, 6, 1, 20, 30), id1));

        // Intervalo zero permite adjacência exata
        var agendaZero = new AgendaMesas(TimeSpan.Zero);
        agendaZero.RegistrarMesa(new Mesa("M1", 2, false));
        agendaZero.AlocarSlot("M1", new Guid("00000000-0000-0000-0000-000000000002"), Dt(2026, 6, 1, 19, 0), Dt(2026, 6, 1, 20, 0));
        Assert.True(agendaZero.MesaEstaLivre("M1", Dt(2026, 6, 1, 18, 0), Dt(2026, 6, 1, 19, 0)));
        Assert.True(agendaZero.MesaEstaLivre("M1", Dt(2026, 6, 1, 20, 0), Dt(2026, 6, 1, 21, 0)));
    }

    [Fact]
    public void Etapa2_AgendaMesas_SelecaoAreaExternaFallbackEDesempate()
    {
        var agenda = new AgendaMesas(TimeSpan.Zero);
        agenda.RegistrarMesa(new Mesa("B2", 4, false));
        agenda.RegistrarMesa(new Mesa("A1", 4, false));
        agenda.RegistrarMesa(new Mesa("E1", 6, true));
        var ini = Dt(2026, 6, 2, 19, 0);
        var fim = Dt(2026, 6, 2, 20, 0);

        // Sem preferência: menor capacidade (4), desempate Ordinal -> A1
        Assert.Equal("A1", agenda.SelecionarMesa(3, ini, fim).Codigo);
        // Prefere externa -> E1 mesmo tendo capacidade 6
        Assert.Equal("E1", agenda.SelecionarMesa(3, ini, fim, prefereAreaExterna: true).Codigo);
        // Ocupando E1: prefere faz fallback para A1; exigir lança SemMesaDisponivelException
        agenda.AlocarSlot("E1", new Guid("00000000-0000-0000-0000-000000000003"), ini, fim);
        Assert.Equal("A1", agenda.SelecionarMesa(3, ini, fim, prefereAreaExterna: true).Codigo);
        Assert.Throws<SemMesaDisponivelException>(() => agenda.SelecionarMesa(3, ini, fim, prefereAreaExterna: true, exigirAreaExterna: true));
    }

    [Fact]
    public void Etapa2_AgendaMesas_AlocarERemoverSlotValidacoes()
    {
        var agenda = new AgendaMesas(TimeSpan.Zero);
        agenda.RegistrarMesa(new Mesa("M1", 4, false));
        var id = new Guid("00000000-0000-0000-0000-000000000004");
        var ini = Dt(2026, 6, 3, 19, 0);
        var fim = Dt(2026, 6, 3, 21, 0);

        Assert.Throws<ArgumentException>(() => agenda.AlocarSlot("M1", Guid.Empty, ini, fim));
        agenda.AlocarSlot("M1", id, ini, fim);
        Assert.Throws<SemMesaDisponivelException>(() => agenda.AlocarSlot("M1", new Guid("00000000-0000-0000-0000-000000000005"), ini, fim));
        // Remover com fim errado retorna false
        Assert.False(agenda.RemoverSlot("M1", id, ini, fim.AddMinutes(30)));
        Assert.True(agenda.RemoverSlot("M1", id, ini, fim));
        Assert.False(agenda.RemoverSlot("M1", id, ini, fim));
        Assert.True(agenda.MesaEstaLivre("M1", ini, fim));
    }

    [Fact]
    public void Etapa2_AgendaMesas_BloqueioConflitosEExcluirMesaNaSelecao()
    {
        var agenda = new AgendaMesas(TimeSpan.FromMinutes(15));
        agenda.RegistrarMesa(new Mesa("A1", 4, false));
        agenda.RegistrarMesa(new Mesa("B1", 4, false));

        var id1 = new Guid("00000000-0000-0000-0000-000000000011");
        var id2 = new Guid("00000000-0000-0000-0000-000000000012");
        agenda.AlocarSlot("A1", id1, Dt(2026, 6, 4, 18, 0), Dt(2026, 6, 4, 19, 0));
        agenda.AlocarSlot("A1", id2, Dt(2026, 6, 4, 20, 0), Dt(2026, 6, 4, 21, 0));

        // Conflito estrito retorna ambos em ordem (Inicio ASC, Id ASC)
        var confl = agenda.ObterReservasConflitantes("A1", Dt(2026, 6, 4, 18, 30), Dt(2026, 6, 4, 20, 30));
        Assert.Equal(new[] { id1, id2 }, confl);
        Assert.Throws<InvalidOperationException>(() => agenda.BloquearJanela("A1", Dt(2026, 6, 4, 18, 30), Dt(2026, 6, 4, 19, 30)));

        // Bloqueio adjacente [19:00, 20:00) nao conflita estritamente com slots e e idempotente
        agenda.BloquearJanela("A1", Dt(2026, 6, 4, 19, 0), Dt(2026, 6, 4, 20, 0));
        agenda.BloquearJanela("A1", Dt(2026, 6, 4, 19, 0), Dt(2026, 6, 4, 20, 0));
        Assert.False(agenda.MesaEstaLivre("A1", Dt(2026, 6, 4, 19, 10), Dt(2026, 6, 4, 19, 40)));
        Assert.Throws<SemMesaDisponivelException>(() => agenda.AlocarSlot("A1", new Guid("00000000-0000-0000-0000-000000000013"), Dt(2026, 6, 4, 19, 10), Dt(2026, 6, 4, 19, 40)));

        // Bloqueio em B1 [18:00, 19:00) usa sobreposicao estrita (sem limpeza): [19:00, 20:00) esta livre!
        agenda.BloquearJanela("B1", Dt(2026, 6, 4, 18, 0), Dt(2026, 6, 4, 19, 0));
        Assert.True(agenda.MesaEstaLivre("B1", Dt(2026, 6, 4, 19, 0), Dt(2026, 6, 4, 20, 0)));

        // SelecionarMesa respeita excluirCodigoMesa
        Assert.Equal("B1", agenda.SelecionarMesa(2, Dt(2026, 6, 4, 22, 0), Dt(2026, 6, 4, 23, 0), excluirCodigoMesa: "A1").Codigo);

        // RemoverBloqueio exige par exato
        Assert.False(agenda.RemoverBloqueio("A1", Dt(2026, 6, 4, 19, 0), Dt(2026, 6, 4, 19, 30)));
        Assert.True(agenda.RemoverBloqueio("A1", Dt(2026, 6, 4, 19, 0), Dt(2026, 6, 4, 20, 0)));
        Assert.False(agenda.RemoverBloqueio("A1", Dt(2026, 6, 4, 19, 0), Dt(2026, 6, 4, 20, 0)));
    }

    [Fact]
    public void Etapa2_AgendaMesas_EscalaConflitosEBloqueiosOLogR()
    {
        var agenda = new AgendaMesas(TimeSpan.Zero);
        agenda.RegistrarMesa(new Mesa("M1", 4, false));
        var baseDt = Dt(2026, 1, 1, 0, 0);
        Guid alvo1 = Guid.Empty, alvo2 = Guid.Empty;
        for (int i = 0; i < 2000; i++)
        {
            var id = new Guid(i + 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0);
            agenda.AlocarSlot("M1", id, baseDt.AddHours(i * 2), baseDt.AddHours(i * 2 + 1));
            if (i == 1000) alvo1 = id;
            if (i == 1001) alvo2 = id;
        }
        var confl = agenda.ObterReservasConflitantes("M1", baseDt.AddHours(2000).AddMinutes(30), baseDt.AddHours(2002).AddMinutes(30));
        Assert.Equal(new[] { alvo1, alvo2 }, confl);
    }

    // =========================================================================
    // ETAPA 3 — PrecificadorReserva (4 testes isolados)
    // =========================================================================

    [Fact]
    public void Etapa3_Precificador_PoliticaTarifariaInvalida()
    {
        Assert.Throws<ArgumentOutOfRangeException>(() => new PrecificadorReserva(new(ValorBasePorPessoaHora: 0m)));
        Assert.Throws<ArgumentOutOfRangeException>(() => new PrecificadorReserva(new(AdicionalAreaExterna: -0.01m)));
        Assert.Throws<ArgumentOutOfRangeException>(() => new PrecificadorReserva(new(DescontoGrupoGrande: 1.01m)));
        Assert.Throws<ArgumentOutOfRangeException>(() => new PrecificadorReserva(new(MinimoGrupoGrande: 0)));
        Assert.Throws<ArgumentOutOfRangeException>(() => new PrecificadorReserva(new(PercentualMultaCancelamento: -0.1m)));
    }

    [Fact]
    public void Etapa3_Precificador_CalcularTarifaArredondamentoAwayFromZero()
    {
        // Política pensada para testar AwayFromZero em cada etapa
        var prec = new PrecificadorReserva(new PoliticaTarifaria(
            ValorBasePorPessoaHora: 10.01m,
            AdicionalAreaExterna: 0.15m,
            DescontoGrupoGrande: 0.10m,
            MinimoGrupoGrande: 6,
            PercentualMultaCancelamento: 0.30m));

        var ini = Dt(2026, 7, 1, 19, 0);
        var dur = TimeSpan.FromMinutes(90); // 1.5h
        // 6 pessoas * 1.5h * 10.01 = 90.09 -> bruto 90.09
        // acrescimo 90.09 * 0.15 = 13.5135 -> 13.51; subtotal = 103.60
        // desconto 103.60 * 0.10 = 10.36; final = 93.24
        var sol = new SolicitacaoNormalizada("Grupo", 6, ini, ini + dur, dur, true, false, null);
        var res = prec.CalcularTarifa(sol, new Mesa("E1", 6, true));
        Assert.Equal(new ResumoFinanceiro(90.09m, 13.51m, 10.36m, 93.24m), res);

        // Teste exato de meio centavo (AwayFromZero): 1 * 0.5h * 10.01 = 5.005 -> 5.01
        var solMeio = new SolicitacaoNormalizada("Solo", 1, ini, ini + TimeSpan.FromMinutes(30), TimeSpan.FromMinutes(30), false, false, null);
        var resMeio = prec.CalcularTarifa(solMeio, new Mesa("I1", 2, false));
        Assert.Equal(new ResumoFinanceiro(5.01m, 0.00m, 0.00m, 5.01m), resMeio);

        // Validação de capacidade e inconsistência de intervalo
        Assert.Throws<InvalidOperationException>(() => prec.CalcularTarifa(sol, new Mesa("P1", 4, true)));
        var solInconsistente = sol with { Fim = ini + TimeSpan.FromHours(1) };
        Assert.Throws<ArgumentException>(() => prec.CalcularTarifa(solInconsistente, new Mesa("E1", 6, true)));
    }

    [Fact]
    public void Etapa3_Precificador_MultaCancelamentoLimiteDuasHoras()
    {
        var prec = new PrecificadorReserva(new(PercentualMultaCancelamento: 0.35m));
        var inicio = Dt(2026, 7, 5, 20, 0);

        // Exatamente 2h antes -> isento
        Assert.Equal(0.00m, prec.CalcularMultaCancelamento(100.00m, inicio, Dt(2026, 7, 5, 18, 0)));
        // 1h59 antes -> cobra multa com AwayFromZero: 10.01 * 0.35 = 3.5035 -> 3.50; 10.10 * 0.35 = 3.535 -> 3.54
        Assert.Equal(3.54m, prec.CalcularMultaCancelamento(10.10m, inicio, Dt(2026, 7, 5, 18, 1)));
        Assert.Throws<ArgumentOutOfRangeException>(() => prec.CalcularMultaCancelamento(-1m, inicio, Dt(2026, 7, 5, 19, 0)));
        Assert.Throws<ArgumentException>(() => prec.CalcularMultaCancelamento(50m, inicio, DateTime.SpecifyKind(inicio, DateTimeKind.Utc)));
    }

    [Fact]
    public void Etapa3_Precificador_TaxaOcupacaoDecimalExatoERecorte()
    {
        var prec = new PrecificadorReserva();
        var janIni = Dt(2026, 8, 1, 18, 0);
        var janFim = Dt(2026, 8, 1, 21, 0); // 180 min * 2 mesas = 360 min

        var reservas = new[]
        {
            new Reserva(new Guid("00000000-0000-0000-0000-000000000006"), "M1", "A", 2, Dt(2026, 8, 1, 17, 0), TimeSpan.FromHours(2), StatusReserva.Confirmada, 100m), // 60 min dentro
            new Reserva(new Guid("00000000-0000-0000-0000-000000000007"), "M2", "B", 2, Dt(2026, 8, 1, 20, 0), TimeSpan.FromHours(2), StatusReserva.Concluida, 100m),  // 60 min dentro
            new Reserva(new Guid("00000000-0000-0000-0000-000000000008"), "M1", "C", 2, Dt(2026, 8, 1, 19, 0), TimeSpan.FromHours(1), StatusReserva.Cancelada, 50m),   // ignorada
        };
        // 120 / 360 = 0.333333... -> 0.3333
        Assert.Equal(0.3333, prec.CalcularTaxaOcupacao(2, reservas, janIni, janFim));
        Assert.Equal(0.0, prec.CalcularTaxaOcupacao(0, reservas, janIni, janFim));

        // Meio exato em 4 casas: 1 reserva de 27s em janela de 8000s * 1 mesa -> 27/8000 = 0.003375 -> 0.0034; ou 1/8 = 0.125; 1/20000 = 0.00005 -> 0.0001
        var rMeio = new[] { new Reserva(new Guid("00000000-0000-0000-0000-000000000009"), "M1", "D", 1, janIni, TimeSpan.FromSeconds(1), StatusReserva.Confirmada, 1m) };
        Assert.Equal(0.0001, prec.CalcularTaxaOcupacao(1, rMeio, janIni, janIni.AddSeconds(20000)));
        Assert.Throws<ArgumentException>(() => prec.CalcularTaxaOcupacao(1, reservas, janFim, janIni));
    }

    [Fact]
    public void Etapa3_Precificador_CalcularFaturamentoJanelaSemiabertaEValidacoes()
    {
        var prec = new PrecificadorReserva();
        var janIni = Dt(2026, 8, 2, 18, 0);
        var janFim = Dt(2026, 8, 2, 22, 0);
        var reservas = new[]
        {
            // Inicio antes da janela (mesmo sobrepondo em duracao) -> fora do faturamento!
            new Reserva(new Guid("00000000-0000-0000-0000-000000000021"), "M1", "Antes", 2, Dt(2026, 8, 2, 17, 30), TimeSpan.FromHours(2), StatusReserva.Concluida, 100.00m),
            // Inicio exatamente em janIni -> incluido (Confirmada)
            new Reserva(new Guid("00000000-0000-0000-0000-000000000022"), "M1", "Conf", 2, Dt(2026, 8, 2, 18, 0), TimeSpan.FromHours(1), StatusReserva.Confirmada, 50.25m),
            // CheckInRealizado -> soma em ReceitaConfirmada
            new Reserva(new Guid("00000000-0000-0000-0000-000000000023"), "M2", "Check", 2, Dt(2026, 8, 2, 19, 0), TimeSpan.FromHours(1), StatusReserva.CheckInRealizado, 75.50m),
            // Concluida -> soma em ReceitaConcluida
            new Reserva(new Guid("00000000-0000-0000-0000-000000000024"), "M2", "Conc", 4, Dt(2026, 8, 2, 20, 0), TimeSpan.FromHours(1), StatusReserva.Concluida, 120.10m),
            // Cancelada com multa -> soma em ReceitaMultas
            new Reserva(new Guid("00000000-0000-0000-0000-000000000025"), "M3", "Canc", 2, Dt(2026, 8, 2, 21, 0), TimeSpan.FromHours(1), StatusReserva.Cancelada, 80.00m, 24.00m),
            // Inicio exatamente em janFim -> excluido (semiaberto)
            new Reserva(new Guid("00000000-0000-0000-0000-000000000026"), "M3", "Depois", 2, Dt(2026, 8, 2, 22, 0), TimeSpan.FromHours(1), StatusReserva.Confirmada, 99.00m),
        };
        var fat = prec.CalcularFaturamento(reservas, janIni, janFim);
        Assert.Equal(new ResumoFaturamento(125.75m, 120.10m, 24.00m, 269.85m, 3, 1), fat);

        Assert.Throws<ArgumentNullException>(() => prec.CalcularFaturamento(null!, janIni, janFim));
        Assert.Throws<ArgumentException>(() => prec.CalcularFaturamento(new Reserva[] { null! }, janIni, janFim));
        Assert.Throws<ArgumentException>(() => prec.CalcularFaturamento(reservas, janFim, janIni));
        Assert.Throws<ArgumentException>(() => prec.CalcularFaturamento(reservas, DateTime.SpecifyKind(janIni, DateTimeKind.Utc), janFim));
    }

    // =========================================================================
    // INTEGRAÇÃO — ReservaServico ponta a ponta (11 testes)
    // =========================================================================

    [Fact]
    public void Integracao_FluxoCompleto_CadastroReservaTarifaListagem()
    {
        var svc = new ReservaServico();
        svc.AdicionarMesa("  m-02 ", 4, false);
        svc.AdicionarMesa("e-01", 6, true);

        var r1 = svc.CriarReserva(new("  Joa\u0303o\tSilva ", 6, Dt(2026, 9, 10, 19, 0), TimeSpan.FromHours(2), PrefereAreaExterna: true));
        Assert.Equal("E-01", r1.CodigoMesa);
        Assert.Equal("Jo\u00E3o Silva", r1.Cliente);
        Assert.Equal(StatusReserva.Confirmada, r1.Status);
        // 6 * 2h * 25 = 300; +20% = 360; -10% = 324.00
        Assert.Equal(324.00m, r1.ValorFinal);

        var r2 = svc.CriarReserva(new("Maria", 2, Dt(2026, 9, 10, 19, 0), TimeSpan.FromHours(1)));
        Assert.Equal("M-02", r2.CodigoMesa);
        Assert.Equal(50.00m, r2.ValorFinal);

        // Listagem com código normalizado, espaços e ordenação
        Assert.Single(svc.ListarReservas("  e-01 "));
        Assert.Empty(svc.ListarReservas("   "));
        var todas = svc.ListarReservas();
        Assert.Equal(new[] { "E-01", "M-02" }, todas.Select(r => r.CodigoMesa).ToArray());
    }

    [Fact]
    public void Integracao_Idempotencia_RetornaEstadoAtualERejeitaDivergencia()
    {
        var svc = new ReservaServico();
        svc.AdicionarMesa("M1", 4);
        var ini = Dt(2026, 9, 11, 20, 0);

        var s1 = new SolicitacaoReserva("  Ana  Costa ", 2, ini, TimeSpan.FromHours(1), ChaveIdempotencia: " req\t01 ");
        var r1 = svc.CriarReserva(s1);
        svc.ConfirmarCheckIn(r1.Id);

        // Reenvio com equivalência normalizada retorna estado atualizado (CheckInRealizado) sem conflito
        var r2 = svc.CriarReserva(new("Ana Costa", 2, ini, TimeSpan.FromHours(1), ChaveIdempotencia: "req 01"));
        Assert.Equal(r1.Id, r2.Id);
        Assert.Equal(StatusReserva.CheckInRealizado, r2.Status);

        // Payload divergente lança InvalidOperationException
        Assert.Throws<InvalidOperationException>(() =>
            svc.CriarReserva(new("Ana Costa", 3, ini, TimeSpan.FromHours(1), ChaveIdempotencia: "req 01")));
    }

    [Fact]
    public void Integracao_Idempotencia_NaoRegistraChaveEmFalha()
    {
        var svc = new ReservaServico();
        svc.AdicionarMesa("M1", 2);
        var ini = Dt(2026, 9, 12, 19, 0);

        // Falha por falta de mesa para 4 pessoas
        Assert.Throws<SemMesaDisponivelException>(() =>
            svc.CriarReserva(new("Carlos", 4, ini, TimeSpan.FromHours(1), ChaveIdempotencia: "k-falha")));

        // Adiciona mesa maior e reutiliza mesma chave -> deve funcionar
        svc.AdicionarMesa("M2", 4);
        var ok = svc.CriarReserva(new("Carlos", 4, ini, TimeSpan.FromHours(1), ChaveIdempotencia: "k-falha"));
        Assert.Equal("M2", ok.CodigoMesa);
    }

    [Fact]
    public void Integracao_CriarReservasEmLote_SucessoEIdempotenciaInterna()
    {
        var svc = new ReservaServico();
        svc.AdicionarMesa("M1", 4);
        svc.AdicionarMesa("M2", 4);
        var ini = Dt(2026, 9, 13, 19, 0);

        var lote = svc.CriarReservasEmLote([
            new("Ana", 2, ini, TimeSpan.FromHours(1), ChaveIdempotencia: "dup"),
            new("Ana", 2, ini, TimeSpan.FromHours(1), ChaveIdempotencia: " dup "),
            new("Bruno", 4, ini, TimeSpan.FromHours(1), ChaveIdempotencia: "k2"),
        ]);

        Assert.Equal(3, lote.Count);
        Assert.Equal(lote[0].Id, lote[1].Id);
        Assert.NotEqual(lote[0].CodigoMesa, lote[2].CodigoMesa);
        Assert.Equal(2, svc.ListarReservas().Count);
    }

    [Fact]
    public void Integracao_CriarReservasEmLote_RollbackTotalDeSlotsReservasEChaves()
    {
        var svc = new ReservaServico();
        svc.AdicionarMesa("M1", 4);
        var ini = Dt(2026, 9, 14, 19, 0);

        Assert.Throws<ArgumentNullException>(() => svc.CriarReservasEmLote(null!));

        // 1º item cria reserva e chave "k-rollback"; 2º item falha por falta de mesa
        Assert.Throws<SemMesaDisponivelException>(() => svc.CriarReservasEmLote([
            new("Ana", 2, ini, TimeSpan.FromHours(1), ChaveIdempotencia: "k-rollback"),
            new("Bruno", 2, ini, TimeSpan.FromHours(1)),
        ]));

        // Estado deve estar completamente limpo: nenhuma reserva e chave livre para novo payload
        Assert.Empty(svc.ListarReservas(incluirCanceladas: true));
        var r = svc.CriarReserva(new("Outro Cliente", 4, ini, TimeSpan.FromHours(2), ChaveIdempotencia: "k-rollback"));
        Assert.Equal("M1", r.CodigoMesa);
        Assert.Equal("Outro Cliente", r.Cliente);

        // Item nulo no meio do lote também faz rollback
        var ini2 = Dt(2026, 9, 15, 19, 0);
        Assert.Throws<ArgumentException>(() => svc.CriarReservasEmLote([
            new("Temp", 2, ini2, TimeSpan.FromHours(1), ChaveIdempotencia: "k-nulo"),
            null!
        ]));
        Assert.Single(svc.ListarReservas());
    }

    [Fact]
    public void Integracao_EncerrarReserva_RecalculaTarifaELiberaOuBloqueiaExtensao()
    {
        var svc = new ReservaServico(TimeSpan.FromMinutes(15));
        svc.AdicionarMesa("M1", 4);

        var r1 = svc.CriarReserva(new("Ana", 2, Dt(2026, 9, 16, 18, 0), TimeSpan.FromHours(2))); // 18-20, 100.00
        var r2 = svc.CriarReserva(new("Bruno", 2, Dt(2026, 9, 16, 20, 30), TimeSpan.FromHours(1))); // 20:30-21:30

        svc.ConfirmarCheckIn(r1.Id);
        // Estender até 20:20 viola limpeza de 15 min com r2 (20:30) -> falha sem alterar r1
        Assert.Throws<SemMesaDisponivelException>(() => svc.EncerrarReserva(r1.Id, Dt(2026, 9, 16, 20, 20)));
        Assert.Equal(StatusReserva.CheckInRealizado, svc.ListarReservas().First(r => r.Id == r1.Id).Status);

        // Encerrar antecipadamente às 19:00 recalcula valor (2 * 1h * 25 = 50.00) e libera horário 19:15..20:15
        var encerrada = svc.EncerrarReserva(r1.Id, Dt(2026, 9, 16, 19, 0));
        Assert.Equal(StatusReserva.Concluida, encerrada.Status);
        Assert.Equal(TimeSpan.FromHours(1), encerrada.Duracao);
        Assert.Equal(50.00m, encerrada.ValorFinal);

        var encaixe = svc.CriarReserva(new("Clara", 2, Dt(2026, 9, 16, 19, 15), TimeSpan.FromHours(1)));
        Assert.Equal("M1", encaixe.CodigoMesa);
    }

    [Fact]
    public void Integracao_CancelarReserva_ComESemMultaELiberaMesa()
    {
        var svc = new ReservaServico();
        svc.AdicionarMesa("M1", 4);
        var ini = Dt(2026, 9, 17, 20, 0);

        var r1 = svc.CriarReserva(new("Ana", 2, ini, TimeSpan.FromHours(2))); // 100.00
        var c1 = svc.CancelarReserva(r1.Id, Dt(2026, 9, 17, 18, 30)); // 1h30 antes -> 30% = 30.00
        Assert.Equal(StatusReserva.Cancelada, c1.Status);
        Assert.Equal(30.00m, c1.MultaCancelamento);

        // Mesa foi liberada; nova reserva no mesmo horário e cancelamento sem horário -> multa 0
        var r2 = svc.CriarReserva(new("Bruno", 2, ini, TimeSpan.FromHours(2)));
        var c2 = svc.CancelarReserva(r2.Id);
        Assert.Equal(0.00m, c2.MultaCancelamento);

        Assert.Empty(svc.ListarReservas());
        Assert.Equal(2, svc.ListarReservas(incluirCanceladas: true).Count);
    }

    [Fact]
    public void Integracao_ReagendarReserva_MantemMesaOuTrocaComAfinidadeERecalculaTarifa()
    {
        var svc = new ReservaServico(TimeSpan.Zero);
        svc.AdicionarMesa("E1", 4, areaExterna: true);
        svc.AdicionarMesa("I1", 4, areaExterna: false);

        // Reserva inicial na externa E1 (2 * 1h * 25 * 1.2 = 60.00)
        var r1 = svc.CriarReserva(new("Ana", 2, Dt(2026, 9, 18, 19, 0), TimeSpan.FromHours(1), ExigirAreaExterna: true));
        Assert.Equal("E1", r1.CodigoMesa);
        Assert.Equal(60.00m, r1.ValorFinal);

        // Ocupa E1 às 20h
        svc.CriarReserva(new("Bloqueio", 2, Dt(2026, 9, 18, 20, 0), TimeSpan.FromHours(1), ExigirAreaExterna: true));

        // Reagendar r1 para 20h por 2h: E1 ocupada, herda preferência (não exigência) -> cai em I1 e recalcula tarifa interna (2 * 2h * 25 = 100.00)
        var reag = svc.ReagendarReserva(r1.Id, Dt(2026, 9, 18, 20, 0), TimeSpan.FromHours(2));
        Assert.Equal("I1", reag.CodigoMesa);
        Assert.Equal(100.00m, reag.ValorFinal);

        // Slot antigo em E1 às 19h ficou livre
        var r3 = svc.CriarReserva(new("Livre", 2, Dt(2026, 9, 18, 19, 0), TimeSpan.FromHours(1), ExigirAreaExterna: true));
        Assert.Equal("E1", r3.CodigoMesa);
    }

    [Fact]
    public void Integracao_PrioridadeExcecoesTransicoesEstado()
    {
        var svc = new ReservaServico();
        svc.AdicionarMesa("M1", 4);
        var idDesc = Guid.Parse("11111111-1111-1111-1111-111111111111");
        var utc = new DateTime(2026, 9, 19, 20, 0, 0, DateTimeKind.Utc);

        // Encerrar: fuso > ausente > status > horarioSaida <= Inicio
        Assert.Throws<ArgumentException>(() => svc.EncerrarReserva(idDesc, utc));
        Assert.Throws<KeyNotFoundException>(() => svc.EncerrarReserva(idDesc, Dt(2026, 9, 19, 20, 0)));

        var r = svc.CriarReserva(new("Ana", 2, Dt(2026, 9, 19, 19, 0), TimeSpan.FromHours(1)));
        Assert.Throws<InvalidOperationException>(() => svc.EncerrarReserva(r.Id, Dt(2026, 9, 19, 18, 0)));
        svc.ConfirmarCheckIn(r.Id);
        Assert.Throws<ArgumentOutOfRangeException>(() => svc.EncerrarReserva(r.Id, Dt(2026, 9, 19, 19, 0)));
        Assert.Throws<InvalidOperationException>(() => svc.CancelarReserva(r.Id));
        Assert.Throws<InvalidOperationException>(() => svc.ReagendarReserva(r.Id, Dt(2026, 9, 19, 21, 0), TimeSpan.FromHours(1)));

        // Reagendar: fuso > duracao <= 0 > ausente > status
        Assert.Throws<ArgumentException>(() => svc.ReagendarReserva(idDesc, utc, TimeSpan.Zero));
        Assert.Throws<ArgumentOutOfRangeException>(() => svc.ReagendarReserva(idDesc, Dt(2026, 9, 19, 21, 0), TimeSpan.Zero));
        Assert.Throws<KeyNotFoundException>(() => svc.ReagendarReserva(idDesc, Dt(2026, 9, 19, 21, 0), TimeSpan.FromHours(1)));
        // Cancelar: fuso > ausente
        Assert.Throws<ArgumentException>(() => svc.CancelarReserva(idDesc, utc));
    }

    [Fact]
    public void Integracao_CruzamentoMeiaNoiteBissextoEOcupacao()
    {
        var svc = new ReservaServico(TimeSpan.Zero);
        svc.AdicionarMesa("M1", 4);
        svc.AdicionarMesa("M2", 4);

        var r1 = svc.CriarReserva(new("Virada", 2, Dt(2024, 2, 28, 23, 0), TimeSpan.FromHours(3))); // 28/02 23h -> 29/02 02h
        var r2 = svc.CriarReserva(new("Cancelada", 2, Dt(2024, 2, 29, 0, 0), TimeSpan.FromHours(2)));
        svc.CancelarReserva(r2.Id);

        // Janela 29/02 00:00..04:00 (4h * 2 mesas = 8h); r1 ocupa 2h -> 0.25
        Assert.Equal(0.25, svc.CalcularTaxaOcupacao(Dt(2024, 2, 29, 0, 0), Dt(2024, 2, 29, 4, 0)));
    }

    [Fact]
    public void Integracao_EscalaIndiceOLogR()
    {
        var svc = new ReservaServico(TimeSpan.FromMinutes(15));
        svc.AdicionarMesa("M1", 4);
        var baseDt = Dt(2026, 1, 1, 0, 0);
        const int n = 3000;

        Reserva? doMeio = null;
        for (int i = 0; i < n; i++)
        {
            var r = svc.CriarReserva(new($"Cliente {i}", 2, baseDt.AddHours(i * 2), TimeSpan.FromHours(1)));
            if (i == n / 2) doMeio = r;
        }

        Assert.Equal(n, svc.ListarReservas("M1").Count);
        Assert.Throws<SemMesaDisponivelException>(() =>
            svc.CriarReserva(new("Conflito", 2, doMeio!.Inicio.AddMinutes(30), TimeSpan.FromHours(1))));

        svc.CancelarReserva(doMeio!.Id);
        var reocupada = svc.CriarReserva(new("Novo", 2, doMeio.Inicio, TimeSpan.FromHours(1)));
        Assert.Equal("M1", reocupada.CodigoMesa);
        Assert.Equal(n, svc.ListarReservas("M1").Count);
        Assert.Equal(0.5, svc.CalcularTaxaOcupacao(baseDt, baseDt.AddHours(n * 2)));
    }

    [Fact]
    public void Integracao_BloquearMesa_RealocacaoConfirmadasRecalculoEIdempotencia()
    {
        var svc = new ReservaServico(TimeSpan.Zero);
        svc.AdicionarMesa("E1", 4, areaExterna: true);
        svc.AdicionarMesa("I1", 4, areaExterna: false);

        var r1 = svc.CriarReserva(new("Ana", 2, Dt(2026, 10, 1, 18, 0), TimeSpan.FromHours(1), ExigirAreaExterna: true, ChaveIdempotencia: "k-ana"));
        var r2 = svc.CriarReserva(new("Bruno", 2, Dt(2026, 10, 1, 19, 0), TimeSpan.FromHours(1), ExigirAreaExterna: true));
        Assert.Equal(60.00m, r1.ValorFinal); // externa (+20%)

        // Sem realocarConfirmadas -> falha sem alterar
        Assert.Throws<InvalidOperationException>(() => svc.BloquearMesa("  e1 ", Dt(2026, 10, 1, 18, 0), Dt(2026, 10, 1, 20, 0)));
        Assert.Equal("E1", svc.ListarReservas().First(r => r.Id == r1.Id).CodigoMesa);

        // Com realocarConfirmadas=true -> move ambas para I1 em ordem cronologica e recalcula tarifa interna (50.00)
        var movidas = svc.BloquearMesa("  e1 ", Dt(2026, 10, 1, 18, 0), Dt(2026, 10, 1, 20, 0), realocarConfirmadas: true);
        Assert.Equal(new[] { r1.Id, r2.Id }, movidas.Select(r => r.Id).ToArray());
        Assert.All(movidas, r => { Assert.Equal("I1", r.CodigoMesa); Assert.Equal(50.00m, r.ValorFinal); });

        // Reenvio idempotente retorna estado atualizado (mesa I1 e valor 50.00)
        var replay = svc.CriarReserva(new("Ana", 2, Dt(2026, 10, 1, 18, 0), TimeSpan.FromHours(1), ExigirAreaExterna: true, ChaveIdempotencia: "k-ana"));
        Assert.Equal("I1", replay.CodigoMesa);
        Assert.Equal(50.00m, replay.ValorFinal);

        // E1 esta bloqueada durante 18-20 -> exigir externa falha; apos desbloquear, funciona
        Assert.Throws<SemMesaDisponivelException>(() => svc.CriarReserva(new("Clara", 2, Dt(2026, 10, 1, 18, 30), TimeSpan.FromHours(1), ExigirAreaExterna: true)));
        Assert.True(svc.DesbloquearMesa(" e1 ", Dt(2026, 10, 1, 18, 0), Dt(2026, 10, 1, 20, 0)));
        var nova = svc.CriarReserva(new("Clara", 2, Dt(2026, 10, 1, 18, 30), TimeSpan.FromHours(1), ExigirAreaExterna: true));
        Assert.Equal("E1", nova.CodigoMesa);
    }

    [Fact]
    public void Integracao_BloquearMesa_RollbackAtomicoQuandoFaltaVagaOuCheckIn()
    {
        var svc = new ReservaServico(TimeSpan.Zero);
        svc.AdicionarMesa("M1", 4, areaExterna: true);
        svc.AdicionarMesa("M2", 4, areaExterna: false);

        var r1 = svc.CriarReserva(new("Ana", 2, Dt(2026, 10, 2, 18, 0), TimeSpan.FromHours(1), ExigirAreaExterna: true));
        var r2 = svc.CriarReserva(new("Bruno", 2, Dt(2026, 10, 2, 19, 0), TimeSpan.FromHours(1), ExigirAreaExterna: true));
        // Ocupa M2 as 19h -> r1 caberia em M2 as 18h, mas r2 nao cabe em lugar nenhum -> rollback total!
        svc.CriarReserva(new("OcupaM2", 2, Dt(2026, 10, 2, 19, 0), TimeSpan.FromHours(1)));

        Assert.Throws<SemMesaDisponivelException>(() => svc.BloquearMesa("M1", Dt(2026, 10, 2, 18, 0), Dt(2026, 10, 2, 20, 0), realocarConfirmadas: true));
        var r1Pos = svc.ListarReservas().First(r => r.Id == r1.Id);
        Assert.Equal("M1", r1Pos.CodigoMesa);
        Assert.Equal(60.00m, r1Pos.ValorFinal);
        // M1 nao ficou bloqueada: 20h-21h continua livre e 18h-19h em M2 continua livre
        var testeM2 = svc.CriarReserva(new("TesteM2", 2, Dt(2026, 10, 2, 18, 0), TimeSpan.FromHours(1)));
        Assert.Equal("M2", testeM2.CodigoMesa);

        // Cenario B: conflito inclui CheckInRealizado -> InvalidOperationException sem alterar nada
        svc.ConfirmarCheckIn(r2.Id);
        svc.AdicionarMesa("M3", 4, areaExterna: true);
        Assert.Throws<InvalidOperationException>(() => svc.BloquearMesa("M1", Dt(2026, 10, 2, 18, 0), Dt(2026, 10, 2, 20, 0), realocarConfirmadas: true));
        Assert.Equal("M1", svc.ListarReservas().First(r => r.Id == r1.Id).CodigoMesa);
    }

    [Fact]
    public void Integracao_FaturamentoEOcupacaoAposCicloCompletoEBloqueio()
    {
        var svc = new ReservaServico(TimeSpan.Zero);
        svc.AdicionarMesa("E1", 4, areaExterna: true);
        svc.AdicionarMesa("A1", 4, areaExterna: false);

        // r0 comeca as 17h em A1 (fora da janela de faturamento [18,22), mas ocupa 1h dentro da janela de ocupacao)
        var r0 = svc.CriarReserva(new("Antes", 2, Dt(2026, 10, 3, 17, 0), TimeSpan.FromHours(2))); // A1: 17-19, 100.00
        // r1 em E1: 18-20 (externa: 2*2*25*1.2 = 120.00) -> check-in + encerra as 19h (60.00 Concluida)
        var r1 = svc.CriarReserva(new("Conc", 2, Dt(2026, 10, 3, 18, 0), TimeSpan.FromHours(2), ExigirAreaExterna: true));
        svc.ConfirmarCheckIn(r1.Id);
        svc.EncerrarReserva(r1.Id, Dt(2026, 10, 3, 19, 0));
        // r2 em E1: 19-20 (60.00) -> bloqueio de E1 19-20 realoca para A1 (50.00 Confirmada)
        var r2 = svc.CriarReserva(new("Realoc", 2, Dt(2026, 10, 3, 19, 0), TimeSpan.FromHours(1), ExigirAreaExterna: true));
        svc.BloquearMesa("E1", Dt(2026, 10, 3, 19, 0), Dt(2026, 10, 3, 20, 0), realocarConfirmadas: true);
        // r3 em A1: 20-22 (100.00) -> cancelada 1h antes -> multa 30.00
        var r3 = svc.CriarReserva(new("Canc", 2, Dt(2026, 10, 3, 20, 0), TimeSpan.FromHours(2)));
        svc.CancelarReserva(r3.Id, Dt(2026, 10, 3, 19, 0));

        var fat = svc.CalcularFaturamento(Dt(2026, 10, 3, 18, 0), Dt(2026, 10, 3, 22, 0));
        Assert.Equal(new ResumoFaturamento(50.00m, 60.00m, 30.00m, 140.00m, 2, 1), fat);
        // Ocupacao em [18,22) (8h mesa): r0(1h) + r1(1h) + r2(1h) = 3h / 8h = 0.375
        Assert.Equal(0.375, svc.CalcularTaxaOcupacao(Dt(2026, 10, 3, 18, 0), Dt(2026, 10, 3, 22, 0)));
    }
}
