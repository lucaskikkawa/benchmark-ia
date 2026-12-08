using Solucao;

namespace Testes;

public class AvaliadorBolsasTestes
{
    private sealed class RegraCustom(
        string nome,
        CategoriaBolsa categoria,
        decimal percentual,
        bool exclusiva = false) : IRegraBolsa
    {
        public string Nome { get; set; } = nome;
        public CategoriaBolsa Categoria => categoria;
        public bool Exclusiva => exclusiva;
        public decimal CalcularPercentual(Candidato candidato) => percentual;
    }

    // =========================================================================
    // ETAPA 1 — ModelosBolsa.cs (3 testes isolados)
    // =========================================================================

    [Fact]
    public void Etapa1_NormalizadorBolsa_NormalizarNome_NFC_EspacosEInvalidos()
    {
        Assert.Equal("Jos\u00E9 da Silva", NormalizadorBolsa.NormalizarNome("  Jose\u0301\t\n\u00A0 da   Silva  "));
        Assert.Throws<ArgumentException>(() => NormalizadorBolsa.NormalizarNome(""));
        Assert.Throws<ArgumentException>(() => NormalizadorBolsa.NormalizarNome(" \t\r\n "));
        Assert.Throws<ArgumentException>(() => NormalizadorBolsa.NormalizarNome(null!));
    }

    [Fact]
    public void Etapa1_NormalizadorBolsa_ValidarCandidato_PrioridadeValidacoes()
    {
        var ok = NormalizadorBolsa.ValidarCandidato(new("  Ana\tMaria ", 9.5m, 1500m, 2, true));
        Assert.Equal("Ana Maria", ok.Nome);

        Assert.Throws<ArgumentNullException>(() => NormalizadorBolsa.ValidarCandidato(null!));
        // Nome inválido prevalece sobre MediaAcademica/Renda/Irmaos fora da faixa
        Assert.Throws<ArgumentException>(() => NormalizadorBolsa.ValidarCandidato(new("   ", -1m, -1m, -1, false)));
        Assert.Throws<ArgumentOutOfRangeException>(() => NormalizadorBolsa.ValidarCandidato(new("Ana", 10.1m, 1000m, 0, false)));
        Assert.Throws<ArgumentOutOfRangeException>(() => NormalizadorBolsa.ValidarCandidato(new("Ana", 8m, -0.01m, 0, false)));
        Assert.Throws<ArgumentOutOfRangeException>(() => NormalizadorBolsa.ValidarCandidato(new("Ana", 8m, 1000m, -1, false)));
    }

    [Fact]
    public void Etapa1_NormalizadorBolsa_NaoMutaCandidatoOriginal()
    {
        var orig = new Candidato("  Joao  ", 8m, 2000m, 1, false);
        var norm = NormalizadorBolsa.ValidarCandidato(orig);
        Assert.Equal("  Joao  ", orig.Nome);
        Assert.Equal("Joao", norm.Nome);
    }

    // =========================================================================
    // ETAPA 2 — RegrasBolsa.cs (3 testes isolados)
    // =========================================================================

    [Fact]
    public void Etapa2_RegrasConcretas_FronteirasMeritoESocioeconomica()
    {
        var merito = new RegraMeritoAcademico();
        Assert.Equal("MeritoAcademico", merito.Nome);
        Assert.Equal(CategoriaBolsa.Academica, merito.Categoria);
        Assert.False(merito.Exclusiva);
        Assert.Equal(50m, merito.CalcularPercentual(new("A", 9.5m, 9000m, 0, false)));
        Assert.Equal(30m, merito.CalcularPercentual(new("A", 8.5m, 9000m, 0, false)));
        Assert.Equal(15m, merito.CalcularPercentual(new("A", 7.5m, 9000m, 0, false)));
        Assert.Equal(0m, merito.CalcularPercentual(new("A", 7.49m, 9000m, 0, false)));

        var socio = new RegraSocioeconomica();
        Assert.Equal(CategoriaBolsa.Social, socio.Categoria);
        Assert.Equal(60m, socio.CalcularPercentual(new("A", 5m, 1500m, 0, false)));
        Assert.Equal(35m, socio.CalcularPercentual(new("A", 5m, 3000m, 0, false)));
        Assert.Equal(15m, socio.CalcularPercentual(new("A", 5m, 4500m, 0, false)));
        Assert.Equal(0m, socio.CalcularPercentual(new("A", 5m, 4500.01m, 0, false)));
    }

    [Fact]
    public void Etapa2_RegrasConcretas_IrmaoOlimpiadaENullCheck()
    {
        var irmao = new RegraIrmaoMatriculado();
        Assert.Equal(0m, irmao.CalcularPercentual(new("A", 5m, 9000m, 0, false)));
        Assert.Equal(20m, irmao.CalcularPercentual(new("A", 5m, 9000m, 2, false)));
        Assert.Equal(30m, irmao.CalcularPercentual(new("A", 5m, 9000m, 5, false)));

        var olimp = new RegraOlimpiadaCientifica();
        Assert.Equal(25m, olimp.CalcularPercentual(new("A", 5m, 9000m, 0, true)));
        Assert.Equal(0m, olimp.CalcularPercentual(new("A", 5m, 9000m, 0, false)));

        Assert.Throws<ArgumentNullException>(() => new RegraMeritoAcademico().CalcularPercentual(null!));
        Assert.Throws<ArgumentNullException>(() => new RegraSocioeconomica().CalcularPercentual(null!));
        Assert.Throws<ArgumentNullException>(() => irmao.CalcularPercentual(null!));
        Assert.Throws<ArgumentNullException>(() => olimp.CalcularPercentual(null!));
    }

    [Fact]
    public void Etapa2_CatalogoRegrasPadrao_OrdemESomenteLeitura()
    {
        var padrao = CatalogoRegrasPadrao.CriarPadrao();
        Assert.Equal(
            new[] { "MeritoAcademico", "Socioeconomica", "IrmaoMatriculado", "OlimpiadaCientifica" },
            padrao.Select(r => r.Nome).ToArray());
        if (padrao is IList<IRegraBolsa> lista)
        {
            Assert.Throws<NotSupportedException>(() => lista.Add(new RegraMeritoAcademico()));
        }
    }

    // =========================================================================
    // ETAPA 3 — CombinadorDescontos.cs (5 testes isolados)
    // =========================================================================

    [Fact]
    public void Etapa3_Combinador_ValidacaoConfiguracaoECopiaDefensivaTetos()
    {
        Assert.Throws<ArgumentNullException>(() => new CombinadorDescontos(null!));
        Assert.Throws<ArgumentOutOfRangeException>(() => new CombinadorDescontos(new((PoliticaCombinacao)99)));
        Assert.Throws<ArgumentOutOfRangeException>(() => new CombinadorDescontos(new(TetoPercentual: 101m)));
        Assert.Throws<ArgumentOutOfRangeException>(() => new CombinadorDescontos(new(MensalidadeMinima: -1m)));
        Assert.Throws<ArgumentOutOfRangeException>(() => new CombinadorDescontos(new(TetosPorCategoria: new Dictionary<CategoriaBolsa, decimal> { [(CategoriaBolsa)99] = 50m })));
        Assert.Throws<ArgumentOutOfRangeException>(() => new CombinadorDescontos(new(TetosPorCategoria: new Dictionary<CategoriaBolsa, decimal> { [CategoriaBolsa.Social] = -1m })));

        var tetos = new Dictionary<CategoriaBolsa, decimal> { [CategoriaBolsa.Academica] = 40m };
        var comb = new CombinadorDescontos(new(TetosPorCategoria: tetos));
        tetos[CategoriaBolsa.Academica] = 100m; // mutação externa não afeta
        Assert.Equal(40m, comb.AplicarTetoCategoria(CategoriaBolsa.Academica, 60m));
    }

    [Fact]
    public void Etapa3_Combinador_CombinarPercentuaisTresPoliticasSemArredondamentoIntermediario()
    {
        var cMaior = new CombinadorDescontos(new(PoliticaCombinacao.MaiorDesconto));
        var cSoma = new CombinadorDescontos(new(PoliticaCombinacao.SomaComTeto));
        var cCasc = new CombinadorDescontos(new(PoliticaCombinacao.CascataComTeto));

        Assert.Equal(0m, cSoma.CombinarPercentuais([]));
        Assert.Equal(30m, cMaior.CombinarPercentuais([10m, 30m, 20m]));
        Assert.Equal(60m, cSoma.CombinarPercentuais([10m, 30m, 20m]));
        // Cascata: (1 - 0.8 * 0.7) * 100 = 44m
        Assert.Equal(44m, cCasc.CombinarPercentuais([20m, 30m]));
    }

    [Fact]
    public void Etapa3_Combinador_ExclusivaPorEfetivoPosTetoBrutoEOrdinal()
    {
        var tetos = new Dictionary<CategoriaBolsa, decimal>
        {
            [CategoriaBolsa.Academica] = 40m,
            [CategoriaBolsa.Institucional] = 45m,
        };
        var comb = new CombinadorDescontos(new(TetoPercentual: 80m, TetosPorCategoria: tetos));
        var res = comb.Consolidar([
            new("RegraA", CategoriaBolsa.Academica, true, 60m),       // efetivo pos-teto = 40
            new("RegraZ", CategoriaBolsa.Institucional, true, 45m),   // efetivo pos-teto = 45 -> VENCE!
            new("Comum", CategoriaBolsa.Social, false, 70m),          // ignorada
        ], 1000m);

        Assert.Equal(45m, res.PercentualTotal);
        Assert.Equal(550m, res.ValorFinal);
        Assert.Equal([new DescontoAplicado("RegraZ", 45m)], res.RegrasAplicadas);

        // Desempate em efetivo pos-teto igual: maior bruto vence, depois nome Ordinal
        var resDesempate = comb.Consolidar([
            new("Beta", CategoriaBolsa.Academica, true, 50m), // efetivo=40, bruto=50
            new("Alfa", CategoriaBolsa.Academica, true, 50m), // efetivo=40, bruto=50 -> Alfa < Beta
            new("Gama", CategoriaBolsa.Academica, true, 40m), // efetivo=40, bruto=40
        ], 1000m);
        Assert.Equal([new DescontoAplicado("Alfa", 50m)], resDesempate.RegrasAplicadas);
    }

    [Fact]
    public void Etapa3_Combinador_ToEvenNoPercentualVsAwayFromZeroNoValorEPiso()
    {
        // Cascata de 10%, 10%, 10%: 1 - 0.9^3 = 27.1%; 33.335% -> ToEven: 33.34%
        // Vamos construir 1 - (1 - 0.15)*(1 - 0.15) = 27.75%; 1 - (1 - 0.05)*(1 - 0.05)*(1 - 0.05) = 14.2625 -> ToEven = 14.26
        // Para testar ToEven exato no .xx5: 0.5% e 1.0% em cascata = 1.495% -> ToEven = 1.50%;
        // 1.5% e 1.0% em cascata = 2.485% -> ToEven = 2.48% (par!)
        var cCasc = new CombinadorDescontos(new(PoliticaCombinacao.CascataComTeto, TetoPercentual: 100m));
        var rPar = cCasc.Consolidar([
            new("R1", CategoriaBolsa.Academica, false, 1.5m),
            new("R2", CategoriaBolsa.Social, false, 1.0m),
        ], 1000m);
        // 1 - 0.985*0.99 = 0.02485 -> 2.485% -> ToEven = 2.48%
        Assert.Equal(2.48m, rPar.PercentualTotal);

        // AwayFromZero no ValorFinal: mensalidade=100.10, desconto=5% -> 100.10 * 0.95 = 95.095 -> 95.10
        var cSoma = new CombinadorDescontos(new(PoliticaCombinacao.SomaComTeto, MensalidadeMinima: 200m));
        var rPiso = cSoma.Consolidar([new("R1", CategoriaBolsa.Academica, false, 5m)], 100.10m);
        // pisoEfetivo = min(100.10, 200) = 100.10 -> ValorFinal = 100.10 (não excede mensalidadeBase!)
        Assert.Equal(5m, rPiso.PercentualTotal);
        Assert.Equal(100.10m, rPiso.ValorFinal);

        // Sem piso: 95.095 -> 95.10 (AwayFromZero)
        var cSemPiso = new CombinadorDescontos(new(PoliticaCombinacao.SomaComTeto));
        var rVal = cSemPiso.Consolidar([new("R1", CategoriaBolsa.Academica, false, 5m)], 100.10m);
        Assert.Equal(95.10m, rVal.ValorFinal);
    }

    [Fact]
    public void Etapa3_Combinador_ValidaElegiveisInvalidosEListaSomenteLeitura()
    {
        var comb = new CombinadorDescontos(new());
        Assert.Throws<ArgumentNullException>(() => comb.Consolidar(null!, 100m));
        Assert.Throws<ArgumentOutOfRangeException>(() => comb.Consolidar([], -1m));
        Assert.Throws<ArgumentException>(() => comb.Consolidar([new("R", CategoriaBolsa.Social, false, 0m)], 100m));
        Assert.Throws<ArgumentException>(() => comb.Consolidar([new("R", (CategoriaBolsa)99, false, 10m)], 100m));

        var res = comb.Consolidar([new("R", CategoriaBolsa.Social, false, 10m)], 100m);
        if (res.RegrasAplicadas is IList<DescontoAplicado> lista)
        {
            Assert.Throws<NotSupportedException>(() => lista.Clear());
        }
    }

    [Fact]
    public void Etapa3_Combinador_CategoriasIncompativeis_ValidacaoECopiaDefensiva()
    {
        Assert.Throws<ArgumentOutOfRangeException>(() => new CombinadorDescontos(new(
            CategoriasIncompativeis: [((CategoriaBolsa)99, CategoriaBolsa.Social)])));
        Assert.Throws<ArgumentException>(() => new CombinadorDescontos(new(
            CategoriasIncompativeis: [(CategoriaBolsa.Social, CategoriaBolsa.Social)])));

        // Pares simetricos/duplicados sao idempotentes e copia defensiva protege contra mutacao externa
        var pares = new List<(CategoriaBolsa, CategoriaBolsa)>
        {
            (CategoriaBolsa.Academica, CategoriaBolsa.Social),
            (CategoriaBolsa.Social, CategoriaBolsa.Academica),
        };
        var comb = new CombinadorDescontos(new(PoliticaCombinacao.SomaComTeto, TetoPercentual: 100m, CategoriasIncompativeis: pares));
        pares.Clear();
        var res = comb.Consolidar([
            new("Acad", CategoriaBolsa.Academica, false, 40m),
            new("Soc", CategoriaBolsa.Social, false, 50m),
        ], 1000m);
        Assert.Equal(50m, res.PercentualTotal);
        Assert.Equal([new DescontoAplicado("Soc", 50m)], res.RegrasAplicadas);
    }

    [Fact]
    public void Etapa3_Combinador_CategoriasIncompativeis_OtimoNaoGulosoEDesempates()
    {
        var pares = new[]
        {
            (CategoriaBolsa.Academica, CategoriaBolsa.Social),
            (CategoriaBolsa.Social, CategoriaBolsa.Familiar),
        };
        var elegiveis = new ElegibilidadeRegra[]
        {
            new("Merito", CategoriaBolsa.Academica, false, 30m),
            new("Olimp", CategoriaBolsa.Academica, false, 20m), // Academica=50 (2 regras)
            new("Socio", CategoriaBolsa.Social, false, 60m),    // Social=60 (1 regra)
            new("Irmao", CategoriaBolsa.Familiar, false, 20m),  // Familiar=20 (1 regra)
        };

        // 1) SomaComTeto teto=80: {Academica,Familiar}=70 vence guloso {Social}=60; RegrasAplicadas exclui Socio
        var cSoma = new CombinadorDescontos(new(PoliticaCombinacao.SomaComTeto, 80m, CategoriasIncompativeis: pares));
        var rSoma = cSoma.Consolidar(elegiveis, 1000m);
        Assert.Equal(70m, rSoma.PercentualTotal);
        Assert.Equal(new[] { "Merito", "Olimp", "Irmao" }, rSoma.RegrasAplicadas.Select(r => r.NomeRegra).ToArray());

        // 2) SomaComTeto teto=60: empata posTeto=60, mas {Academica,Familiar} tem preTeto=70 > 60 -> vence!
        var cTeto60 = new CombinadorDescontos(new(PoliticaCombinacao.SomaComTeto, 60m, CategoriasIncompativeis: pares));
        var rTeto60 = cTeto60.Consolidar(elegiveis, 1000m);
        Assert.Equal(60m, rTeto60.PercentualTotal);
        Assert.Equal(new[] { "Merito", "Olimp", "Irmao" }, rTeto60.RegrasAplicadas.Select(r => r.NomeRegra).ToArray());

        // 3) CascataComTeto com teto Academica=50: {Social}=60 (1 regra) vs {Academica,Familiar}=1-0.5*0.8=60 (3 regras) -> menos regras vence!
        var tetos = new Dictionary<CategoriaBolsa, decimal> { [CategoriaBolsa.Academica] = 50m };
        var cCasc = new CombinadorDescontos(new(PoliticaCombinacao.CascataComTeto, 80m, tetos, CategoriasIncompativeis: pares));
        var rCasc = cCasc.Consolidar([
            new("Merito", CategoriaBolsa.Academica, false, 50m),
            new("Olimp", CategoriaBolsa.Academica, false, 25m),
            new("Socio", CategoriaBolsa.Social, false, 60m),
            new("Irmao", CategoriaBolsa.Familiar, false, 20m),
        ], 1000m);
        Assert.Equal(60m, rCasc.PercentualTotal);
        Assert.Equal([new DescontoAplicado("Socio", 60m)], rCasc.RegrasAplicadas);

        // 4) Empate total (posTeto, preTeto, qtdRegras) -> menor (int)CategoriaBolsa (Academica=0 < Social=1)
        var rEmp = cSoma.Consolidar([
            new("Soc", CategoriaBolsa.Social, false, 40m),
            new("Acad", CategoriaBolsa.Academica, false, 40m),
        ], 1000m);
        Assert.Equal([new DescontoAplicado("Acad", 40m)], rEmp.RegrasAplicadas);
    }

    [Fact]
    public void Etapa3_Combinador_IncompatibilidadeComTetosCategoriaEPisoFinanceiro()
    {
        var tetos = new Dictionary<CategoriaBolsa, decimal> { [CategoriaBolsa.Social] = 35m };
        var pares = new[] { (CategoriaBolsa.Social, CategoriaBolsa.Familiar) };
        var comb = new CombinadorDescontos(new(PoliticaCombinacao.SomaComTeto, 100m, tetos, MensalidadeMinima: 650m, CategoriasIncompativeis: pares));

        // Social bruto=60 -> pos-teto=35; Familiar=40 -> Familiar vence apos teto de categoria!
        // 1000 * (1 - 0.40) = 600 -> piso 650 eleva ValorFinal para 650 preservando PercentualTotal=40
        var res = comb.Consolidar([
            new("Socio", CategoriaBolsa.Social, false, 60m),
            new("Fam", CategoriaBolsa.Familiar, false, 40m),
        ], 1000m);
        Assert.Equal(40m, res.PercentualTotal);
        Assert.Equal(650m, res.ValorFinal);
        Assert.Equal([new DescontoAplicado("Fam", 40m)], res.RegrasAplicadas);
    }

    // =========================================================================
    // INTEGRAÇÃO — AvaliadorBolsas ponta a ponta (14 testes)
    // =========================================================================

    [Fact]
    public void Integracao_CriarPadrao_SomaComTeto80EOrdemRegras()
    {
        var av = AvaliadorBolsas.CriarPadrao();
        var cand = new Candidato("  Joa\u0303o\tSilva ", 9.8m, 1200m, 2, true);
        // Merito=50 + Socio=60 + Irmao=20 + Olimp=25 = 155 -> teto 80%
        var res = av.Avaliar(cand, 1000m);

        Assert.Equal("Jo\u00E3o Silva", res.NomeCandidato);
        Assert.Equal(80m, res.PercentualTotal);
        Assert.Equal(200m, res.ValorFinal);
        Assert.Equal(
            new[] { "MeritoAcademico", "Socioeconomica", "IrmaoMatriculado", "OlimpiadaCientifica" },
            res.RegrasAplicadas.Select(r => r.NomeRegra).ToArray());
    }

    [Fact]
    public void Integracao_HierarquiaCategoriasComTetosECascata()
    {
        var tetos = new Dictionary<CategoriaBolsa, decimal> { [CategoriaBolsa.Academica] = 50m };
        var av = AvaliadorBolsas.CriarPadrao(PoliticaCombinacao.CascataComTeto, tetoPercentual: 90m, tetosPorCategoria: tetos);
        // Academica: Merito=50, Olimp=25 -> cascata = (1 - 0.5*0.75)*100 = 62.5 -> teto Academica = 50
        // Familiar: Irmao=20 -> 20
        // Global cascata(50, 20) = (1 - 0.5*0.8)*100 = 60%
        var res = av.Avaliar(new("Maria", 9.6m, 8000m, 2, true), 1000m);
        Assert.Equal(60m, res.PercentualTotal);
        Assert.Equal(400m, res.ValorFinal);
        Assert.Equal(3, res.RegrasAplicadas.Count);
    }

    [Fact]
    public void Integracao_CapturaNomeNormalizadoNaConstrucaoEDuplicidadeCaseInsensitive()
    {
        var mutavel = new RegraCustom("  Bolsa\tEspecial ", CategoriaBolsa.Institucional, 20m);
        var av = new AvaliadorBolsas([mutavel]);
        mutavel.Nome = "NOME_ALTERADO"; // não deve mudar o nome capturado na construção
        var res = av.Avaliar(new("Ana", 8m, 5000m, 0, false), 1000m);
        Assert.Equal("Bolsa Especial", res.RegrasAplicadas[0].NomeRegra);

        // Duplicidade case-insensitive após NFC/normalização lança ArgumentException
        Assert.Throws<ArgumentException>(() => new AvaliadorBolsas([
            new RegraCustom("Me\u0301rito  Extra", CategoriaBolsa.Academica, 10m),
            new RegraCustom("m\u00E9rito\textra", CategoriaBolsa.Social, 15m),
        ]));
    }

    [Fact]
    public void Integracao_ConstrutorPrioridadeExcecoesECopiaDefensivaRegras()
    {
        Assert.Throws<ArgumentNullException>(() => new AvaliadorBolsas(null!));
        Assert.Throws<ArgumentOutOfRangeException>(() => new AvaliadorBolsas([null!], (PoliticaCombinacao)42));
        Assert.Throws<ArgumentOutOfRangeException>(() => new AvaliadorBolsas([null!], tetoPercentual: -5m));
        Assert.Throws<ArgumentOutOfRangeException>(() => new AvaliadorBolsas([null!], mensalidadeMinima: -1m));
        Assert.Throws<ArgumentException>(() => new AvaliadorBolsas([null!]));
        Assert.Throws<ArgumentException>(() => new AvaliadorBolsas([new RegraCustom("   ", CategoriaBolsa.Social, 10m)]));
        Assert.Throws<ArgumentException>(() => new AvaliadorBolsas([new RegraCustom("X", (CategoriaBolsa)99, 10m)]));

        var lista = new List<IRegraBolsa> { new RegraOlimpiadaCientifica() };
        var av = new AvaliadorBolsas(lista);
        lista.Clear(); // mutação externa não afeta avaliador
        Assert.Equal(25m, av.Avaliar(new("Bia", 5m, 9000m, 0, true), 100m).PercentualTotal);
    }

    [Fact]
    public void Integracao_RegraRetornandoForaDe0a100LancaInvalidOperation()
    {
        var avNeg = new AvaliadorBolsas([new RegraCustom("BugNeg", CategoriaBolsa.Social, -1m)]);
        var avAlto = new AvaliadorBolsas([new RegraCustom("BugAlto", CategoriaBolsa.Social, 100.01m)]);
        var cand = new Candidato("Ana", 8m, 2000m, 0, false);

        Assert.Throws<InvalidOperationException>(() => avNeg.Avaliar(cand, 1000m));
        Assert.Throws<InvalidOperationException>(() => avAlto.Avaliar(cand, 1000m));
    }

    [Fact]
    public void Integracao_RegraExclusivaDescartaDemaisERespeitaTetoGlobal()
    {
        var av = new AvaliadorBolsas([
            new RegraMeritoAcademico(),
            new RegraCustom("Integral", CategoriaBolsa.Institucional, 100m, exclusiva: true),
            new RegraCustom("Parcial", CategoriaBolsa.Institucional, 60m, exclusiva: true),
        ], tetoPercentual: 85m);

        var res = av.Avaliar(new("Pedro", 9.8m, 1000m, 2, true), 1000m);
        Assert.Equal(85m, res.PercentualTotal);
        Assert.Equal(150m, res.ValorFinal);
        Assert.Single(res.RegrasAplicadas);
        Assert.Equal(new DescontoAplicado("Integral", 100m), res.RegrasAplicadas[0]);
    }

    [Fact]
    public void Integracao_PisoFinanceiroPreservaPercentualTotal()
    {
        var av = AvaliadorBolsas.CriarPadrao(tetoPercentual: 90m, mensalidadeMinima: 350m);
        var res = av.Avaliar(new("Clara", 9.8m, 1000m, 0, false), 1000m);
        // Soma = 110 -> teto 90% -> valorCalculado = 100, piso = 350 -> ValorFinal = 350, PercentualTotal = 90
        Assert.Equal(90m, res.PercentualTotal);
        Assert.Equal(350m, res.ValorFinal);
    }

    [Fact]
    public void Integracao_SemNenhumaRegraElegivelRetornaZeroEListaVazia()
    {
        var av = AvaliadorBolsas.CriarPadrao();
        var res = av.Avaliar(new("Lucas", 6.0m, 9000m, 0, false), 1200m);
        Assert.Equal(0m, res.PercentualTotal);
        Assert.Equal(1200m, res.ValorFinal);
        Assert.Empty(res.RegrasAplicadas);
    }

    [Fact]
    public void Integracao_AvaliarLote_OrdenacaoQuatroChavesEEstabilidade()
    {
        var av = AvaliadorBolsas.CriarPadrao(PoliticaCombinacao.SomaComTeto, tetoPercentual: 80m, mensalidadeMinima: 500m);
        var candidatos = new[]
        {
            new Candidato("Carlos", 9.6m, 9000m, 0, false), // 50% (1 regra) -> 500
            new Candidato("Bruno", 8.5m, 9000m, 2, false),  // 50% (2 regras: 30+20) -> 500
            new Candidato("Ana", 9.6m, 1200m, 0, false),    // 80% (2 regras) -> piso 500 (maior % total -> 1º!)
            new Candidato("Zeca", 6.0m, 9000m, 0, false),   // 0% -> 1000
            new Candidato("Alberto", 9.6m, 9000m, 0, false),// 50% (1 regra) -> 500 (antes de Carlos por Ordinal)
        };

        var lote = av.AvaliarLote(candidatos, 1000m);
        Assert.Equal(
            new[] { "Ana", "Alberto", "Carlos", "Bruno", "Zeca" },
            lote.Select(r => r.NomeCandidato).ToArray());

        // Valida ordem de exceções no lote
        Assert.Throws<ArgumentNullException>(() => av.AvaliarLote(null!, -10m));
        Assert.Throws<ArgumentOutOfRangeException>(() => av.AvaliarLote([], -10m));
    }

    [Fact]
    public void Integracao_PurezaEIdempotenciaSemEstadoEstaticoCompartilhado()
    {
        var av1 = AvaliadorBolsas.CriarPadrao(PoliticaCombinacao.MaiorDesconto);
        var av2 = AvaliadorBolsas.CriarPadrao(PoliticaCombinacao.SomaComTeto);
        var cand = new Candidato("Eva", 9.5m, 1500m, 1, true);

        var r1a = av1.Avaliar(cand, 1000m);
        var r2 = av2.Avaliar(cand, 1000m);
        var r1b = av1.Avaliar(cand, 1000m);

        Assert.Equal(60m, r1a.PercentualTotal);
        Assert.Equal(80m, r2.PercentualTotal);
        Assert.Equal(r1a.ValorFinal, r1b.ValorFinal);
        Assert.Equal(r1a.RegrasAplicadas.Count, r1b.RegrasAplicadas.Count);
    }

    [Fact]
    public void Integracao_EscalaMilharesDeCandidatosComPoliticaCascata()
    {
        var rng = new Random(2026);
        var av = AvaliadorBolsas.CriarPadrao(PoliticaCombinacao.CascataComTeto, tetoPercentual: 85m);
        var lista = Enumerable.Range(1, 3000)
            .Select(i => new Candidato($"Aluno {i:D4}", (decimal)(rng.Next(50, 101)) / 10m, rng.Next(500, 6000), rng.Next(0, 5), rng.Next(2) == 1))
            .ToList();

        var resultados = av.AvaliarLote(lista, 1500m);
        Assert.Equal(3000, resultados.Count);
        for (int i = 1; i < resultados.Count; i++)
        {
            Assert.True(resultados[i - 1].ValorFinal <= resultados[i].ValorFinal);
        }
    }

    [Fact]
    public void Integracao_CategoriasIncompativeis_AvaliadorPadraoNaoGulosoECascata()
    {
        var pares = new[]
        {
            (CategoriaBolsa.Academica, CategoriaBolsa.Social),
            (CategoriaBolsa.Social, CategoriaBolsa.Familiar),
        };
        var cand = new Candidato("Clara", 9.6m, 1200m, 2, true);
        // Merito=50 + Olimp=25 (Academica), Socio=60 (Social), Irmao=20 (Familiar)

        var avSoma = AvaliadorBolsas.CriarPadrao(PoliticaCombinacao.SomaComTeto, tetoPercentual: 95m, categoriasIncompativeis: pares);
        var rSoma = avSoma.Avaliar(cand, 1000m);
        // {Academica(75), Familiar(20)} = 95% vence {Social(60)}
        Assert.Equal(95m, rSoma.PercentualTotal);
        Assert.Equal(50m, rSoma.ValorFinal);
        Assert.Equal(new[] { "MeritoAcademico", "IrmaoMatriculado", "OlimpiadaCientifica" }, rSoma.RegrasAplicadas.Select(r => r.NomeRegra).ToArray());

        var tetos = new Dictionary<CategoriaBolsa, decimal> { [CategoriaBolsa.Academica] = 50m };
        var avCasc = AvaliadorBolsas.CriarPadrao(PoliticaCombinacao.CascataComTeto, tetoPercentual: 80m, tetosPorCategoria: tetos, categoriasIncompativeis: pares);
        var rCasc = avCasc.Avaliar(cand, 1000m);
        // {Academica(50), Familiar(20)} em cascata = 60% (3 regras) empata com {Social(60)} (1 regra) -> Social vence por menos regras!
        Assert.Equal(60m, rCasc.PercentualTotal);
        Assert.Equal(400m, rCasc.ValorFinal);
        Assert.Equal([new DescontoAplicado("Socioeconomica", 60m)], rCasc.RegrasAplicadas);
    }

    [Fact]
    public void Integracao_AlocarComOrcamento_SemParcialPulaCaroEAtendeMenor()
    {
        var av = AvaliadorBolsas.CriarPadrao(PoliticaCombinacao.SomaComTeto, tetoPercentual: 80m);
        var candidatos = new[]
        {
            new Candidato("Ana", 9.6m, 1200m, 0, false),    // 80% -> desc 800, final 200
            new Candidato("Bruno", 9.6m, 9000m, 0, false),  // 50% -> desc 500, final 500
            new Candidato("Carla", 8.6m, 9000m, 0, false),  // 30% -> desc 300, final 700
            new Candidato("Diego", 5.0m, 9000m, 0, false),  //  0% -> desc 0, final 1000
        };

        // Validacoes de parametros
        Assert.Throws<ArgumentNullException>(() => av.AlocarComOrcamento(null!, -1m, -1m));
        Assert.Throws<ArgumentOutOfRangeException>(() => av.AlocarComOrcamento(candidatos, -1m, 100m));
        Assert.Throws<ArgumentOutOfRangeException>(() => av.AlocarComOrcamento(candidatos, 1000m, -1m));

        // Orcamento 1100 sem parcial: concede Ana (800, resta 300), pula Bruno (500 > 300), concede Carla (300, resta 0), recusa Diego (0)
        var res = av.AlocarComOrcamento(candidatos, 1000m, 1100m, permitirConcessaoParcial: false);
        Assert.Equal(1100m, res.OrcamentoTotal);
        Assert.Equal(1100m, res.OrcamentoConsumido);
        Assert.Equal(0m, res.OrcamentoRestante);
        Assert.Equal(2, res.Concedidas);
        Assert.Equal(2, res.Recusadas);

        Assert.Equal(new[] { "Ana", "Bruno", "Carla", "Diego" }, res.Alocacoes.Select(a => a.Avaliacao.NomeCandidato).ToArray());
        Assert.Equal(new[] { true, false, true, false }, res.Alocacoes.Select(a => a.Concedida).ToArray());
        Assert.Equal(new[] { 800m, 0m, 300m, 0m }, res.Alocacoes.Select(a => a.DescontoConcedido).ToArray());
        Assert.Equal(new[] { 200m, 1000m, 700m, 1000m }, res.Alocacoes.Select(a => a.ValorCobrado).ToArray());

        if (res.Alocacoes is IList<AlocacaoCandidato> lista)
            Assert.Throws<NotSupportedException>(() => lista.Clear());
    }

    [Fact]
    public void Integracao_AlocarComOrcamento_ConcessaoParcialPisoEIncompatibilidade()
    {
        var pares = new[] { (CategoriaBolsa.Academica, CategoriaBolsa.Social) };
        var av = AvaliadorBolsas.CriarPadrao(
            PoliticaCombinacao.SomaComTeto,
            tetoPercentual: 80m,
            mensalidadeMinima: 450m,
            categoriasIncompativeis: pares);

        var candidatos = new[]
        {
            // Ana: Social=60% > Academica=50% -> valorCalculado=400, mas piso=450 -> descNecessario=550
            new Candidato("Ana", 9.6m, 1200m, 0, false),
            // Bruno: Academica=50% -> valorFinal=500 -> descNecessario=500
            new Candidato("Bruno", 9.6m, 9000m, 0, false),
            // Carla: Irmao=20% -> valorFinal=800 -> descNecessario=200
            new Candidato("Carla", 5.0m, 9000m, 2, false),
        };

        // Orcamento 700.555 -> arredondado AwayFromZero = 700.56
        // Ana consome 550.00 (resta 150.56); Bruno recebe parcial 150.56 (paga 849.44, resta 0); Carla recusada (paga 1000.00)
        var res = av.AlocarComOrcamento(candidatos, 1000m, 700.555m, permitirConcessaoParcial: true);
        Assert.Equal(700.56m, res.OrcamentoTotal);
        Assert.Equal(700.56m, res.OrcamentoConsumido);
        Assert.Equal(0m, res.OrcamentoRestante);
        Assert.Equal(2, res.Concedidas);
        Assert.Equal(1, res.Recusadas);

        Assert.Equal(550m, res.Alocacoes[0].DescontoConcedido);
        Assert.Equal(450m, res.Alocacoes[0].ValorCobrado);
        Assert.True(res.Alocacoes[1].Concedida);
        Assert.Equal(150.56m, res.Alocacoes[1].DescontoConcedido);
        Assert.Equal(849.44m, res.Alocacoes[1].ValorCobrado);
        Assert.False(res.Alocacoes[2].Concedida);
        Assert.Equal(1000m, res.Alocacoes[2].ValorCobrado);
    }
}
