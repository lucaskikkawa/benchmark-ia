using Solucao;

namespace Testes;

public class PontuacaoTestes
{
    private sealed class RegraRugby : IRegraPontuacao
    {
        public string Modalidade => "Rugby";
        public int PontosMaximos => 4;
        public (int Mandante, int Visitante) Pontos(int m, int v) => m > v ? (4, 0) : m < v ? (0, 4) : (2, 2);
    }

    private sealed class RegraFalsaFutebol : IRegraPontuacao
    {
        public string Modalidade => "FUTEBOL";
        public int PontosMaximos => 10;
        public (int Mandante, int Visitante) Pontos(int m, int v) => (10, 10);
    }

    [Fact]
    public void FutebolEHandebol()
    {
        IRegraPontuacao f = new RegraFutebol(), h = new RegraHandebol();
        Assert.Equal((3, 0), f.Pontos(2, 1));
        Assert.Equal((0, 3), f.Pontos(0, 4));
        Assert.Equal((1, 1), f.Pontos(2, 2));
        Assert.Equal((2, 0), h.Pontos(30, 29));
        Assert.Equal((0, 2), h.Pontos(20, 25));
        Assert.Equal((1, 1), h.Pontos(0, 0));
    }

    [Fact]
    public void VoleiEBasquete()
    {
        IRegraPontuacao v = new RegraVolei(), b = new RegraBasquete();
        Assert.Equal((3, 0), v.Pontos(3, 0));
        Assert.Equal((3, 0), v.Pontos(3, 1));
        Assert.Equal((2, 1), v.Pontos(3, 2));
        Assert.Equal((1, 2), v.Pontos(2, 3));
        Assert.Equal((0, 3), v.Pontos(1, 3));
        foreach (var (m, s) in new[] { (3, 3), (2, 1), (4, 0), (0, 0) })
            Assert.Throws<ArgumentException>(() => v.Pontos(m, s));
        Assert.Equal((2, 1), b.Pontos(90, 80));
        Assert.Equal((1, 2), b.Pontos(70, 71));
        Assert.Throws<ArgumentException>(() => b.Pontos(80, 80));
    }

    [Fact]
    public void PlacarNegativoEmTodasAsRegras()
    {
        IRegraPontuacao[] regras = { new RegraFutebol(), new RegraVolei(), new RegraBasquete(), new RegraHandebol() };
        foreach (var r in regras)
        {
            Assert.Throws<ArgumentOutOfRangeException>(() => r.Pontos(-1, 0));
            Assert.Throws<ArgumentOutOfRangeException>(() => r.Pontos(3, -2));
        }
        // vôlei/basquete: negativo é verificado antes da validação da modalidade
        Assert.Throws<ArgumentOutOfRangeException>(() => new RegraVolei().Pontos(-1, -1));
        Assert.Throws<ArgumentOutOfRangeException>(() => new RegraBasquete().Pontos(-3, -3));
    }

    [Fact]
    public void NomesDasModalidades()
    {
        Assert.Equal("futebol", new RegraFutebol().Modalidade);
        Assert.Equal("volei", new RegraVolei().Modalidade);
        Assert.Equal("basquete", new RegraBasquete().Modalidade);
        Assert.Equal("handebol", new RegraHandebol().Modalidade);
    }

    [Fact]
    public void CatalogoPadraoSemDiferenciarMaiusculas()
    {
        var c = CatalogoRegras.Padrao();
        Assert.IsType<RegraFutebol>(c.Obter("futebol"));
        Assert.IsType<RegraVolei>(c.Obter("VOLEI"));
        Assert.IsType<RegraBasquete>(c.Obter("Basquete"));
        Assert.IsType<RegraHandebol>(c.Obter("handeBOL"));
        Assert.Throws<ArgumentException>(() => c.Obter("xadrez"));
        Assert.Throws<ArgumentException>(() => new CatalogoRegras().Obter("futebol"));
    }

    [Fact]
    public void CatalogoRegistrarExtensivelEValidado()
    {
        var c = CatalogoRegras.Padrao();
        c.Registrar(new RegraRugby());
        Assert.IsType<RegraRugby>(c.Obter("rugby"));
        Assert.Throws<ArgumentException>(() => c.Registrar(new RegraFalsaFutebol()));
        Assert.Throws<ArgumentException>(() => c.Registrar(new RegraRugby()));
        Assert.Throws<ArgumentNullException>(() => c.Registrar(null!));
        Assert.IsType<RegraFutebol>(c.Obter("futebol"));
        Assert.Throws<ArgumentException>(() => CatalogoRegras.Padrao().Obter("rugby"));
    }

    [Fact]
    public void CampeonatoUsaARegraRecebida()
    {
        var camp = new Campeonato(new RegraRugby());
        camp.RegistrarPartida("Tupis", 20, 10, "Jacarés");
        camp.RegistrarPartida("Jacarés", 7, 7, "Onças");
        // Jacarés e Onças empatam em pontos e vitórias; Onças têm saldo melhor (0 x -10)
        Assert.Equal(new[] { "Tupis: 4", "Onças: 2", "Jacarés: 2" }, camp.Classificacao());
    }

    [Fact]
    public void CampeonatoNaoRegistraPartidaInvalida()
    {
        var camp = new Campeonato(new RegraBasquete());
        camp.RegistrarPartida("Franca", 90, 80, "Bauru");
        Assert.Throws<ArgumentException>(() => camp.RegistrarPartida("Flamengo", 70, 70, "Minas"));
        Assert.Throws<ArgumentOutOfRangeException>(() => camp.RegistrarPartida("Flamengo", -1, 70, "Minas"));
        Assert.Equal(new[] { "Franca: 2", "Bauru: 1" }, camp.Classificacao());
        Assert.Empty(new Campeonato(new RegraFutebol()).Classificacao());
    }

    [Fact]
    public void CalcularCompativel()
    {
        Assert.Equal((3, 0), Pontuacao.Calcular("Futebol", 1, 0));
        Assert.Equal((2, 1), Pontuacao.Calcular("volei", 3, 2));
        Assert.Equal((1, 2), Pontuacao.Calcular("BASQUETE", 1, 2));
        Assert.Equal((1, 1), Pontuacao.Calcular("handebol", 5, 5));
        Assert.Throws<ArgumentException>(() => Pontuacao.Calcular("xadrez", 1, 0));
        Assert.Throws<ArgumentOutOfRangeException>(() => Pontuacao.Calcular("xadrez", -1, 0));
        Assert.Throws<ArgumentException>(() => Pontuacao.Calcular("volei", 3, 3));
    }

    [Fact]
    public void ClassificacaoCompativel()
    {
        var partidas = new List<(string, int, int, string)>
        {
            ("Bahia", 2, 0, "Ávila"), ("atlético", 1, 1, "Bahia"), ("Ávila", 3, 1, "Ceará"),
            ("Ceará", 0, 0, "atlético"), ("Ceará", 0, 1, "Zumbi"),
        };
        Assert.Equal(new List<string> { "Bahia: 4", "Zumbi: 3", "Ávila: 3", "atlético: 2", "Ceará: 1" },
                     Pontuacao.Classificacao("futebol", partidas));
        // empate em 2 pontos: Zumbi e Ávila com 1 vitória (saldo 1 x 0), atlético sem vitória
        Assert.Equal(new List<string> { "Bahia: 3", "Zumbi: 2", "Ávila: 2", "atlético: 2", "Ceará: 1" },
                     Pontuacao.Classificacao("Handebol", partidas));
    }

    [Fact]
    public void ClassificacaoCompativelNasBordas()
    {
        Assert.Empty(Pontuacao.Classificacao("xadrez", new List<(string, int, int, string)>()));
        Assert.Throws<ArgumentOutOfRangeException>(() =>
            Pontuacao.Classificacao("xadrez", new List<(string, int, int, string)> { ("A", -1, 0, "B") }));
        Assert.Throws<ArgumentException>(() =>
            Pontuacao.Classificacao("xadrez", new List<(string, int, int, string)> { ("A", 1, 0, "B") }));
        Assert.Equal(new List<string> { "A: 3", "B: 0" },
            Pontuacao.Classificacao("volei", new List<(string, int, int, string)> { ("A", 3, 1, "B") }));
    }

    [Fact]
    public void HandebolGoleadaValeTres()
    {
        IRegraPontuacao h = new RegraHandebol();
        Assert.Equal((3, 0), h.Pontos(30, 20));
        Assert.Equal((2, 0), h.Pontos(29, 20));
        Assert.Equal((0, 3), h.Pontos(5, 15));
        Assert.Equal((1, 1), h.Pontos(12, 12));
        Assert.Equal((3, 0), Pontuacao.Calcular("handebol", 40, 0));
    }

    [Fact]
    public void DesempatePorVitoriasAntesDoSaldo()
    {
        var camp = new Campeonato(new RegraFutebol());
        camp.RegistrarPartida("Alfa", 0, 0, "Beta");
        camp.RegistrarPartida("Alfa", 0, 0, "Gama");
        camp.RegistrarPartida("Alfa", 5, 0, "Delta");   // Alfa: 5 pts, 1 vitória, saldo 5
        camp.RegistrarPartida("Zeta", 1, 0, "Beta");
        camp.RegistrarPartida("Zeta", 0, 1, "Gama");
        camp.RegistrarPartida("Zeta", 1, 0, "Delta");   // Zeta: 6 pts
        camp.RegistrarPartida("Omega", 1, 0, "Epsilon");
        camp.RegistrarPartida("Omega", 0, 0, "Teta");
        camp.RegistrarPartida("Omega", 0, 0, "Iota");   // Omega: 5 pts, 1 vitória, saldo 1
        camp.RegistrarPartida("Kappa", 1, 1, "Epsilon");
        camp.RegistrarPartida("Kappa", 2, 0, "Teta");   // Kappa: 4 pts
        var linhas = camp.Classificacao();
        Assert.Equal(new[] { "Zeta: 6", "Alfa: 5", "Omega: 5", "Kappa: 4", "Gama: 4" }, linhas.Take(5));

        // handebol: Q tem 1 vitória e saldo -4, P tem 0 vitória e saldo 0 -> Q na frente
        var hand = new Campeonato(new RegraHandebol());
        hand.RegistrarPartida("Q", 21, 20, "R");
        hand.RegistrarPartida("Q", 15, 20, "S");
        hand.RegistrarPartida("P", 10, 10, "U");
        hand.RegistrarPartida("P", 12, 12, "T");
        Assert.Equal(new[] { "S: 2", "Q: 2", "P: 2", "T: 1", "U: 1", "R: 0" }, hand.Classificacao());
    }

    [Fact]
    public void VitoriaDefinidaPelosPontosDaRegra()
    {
        // vôlei 3x2: vencedor ganha 2 e perdedor 1 -> conta vitória; regra própria com empate de pontos não conta
        var volei = new Campeonato(new RegraVolei());
        volei.RegistrarPartida("A", 3, 2, "B");
        volei.RegistrarPartida("C", 0, 3, "D");
        volei.RegistrarPartida("C", 3, 2, "B");
        Assert.Equal(new[] { "D: 3", "A: 2", "C: 2", "B: 2" }, volei.Classificacao());
        var rugby = new Campeonato(new RegraRugby());
        rugby.RegistrarPartida("X", 10, 10, "Y");
        rugby.RegistrarPartida("Y", 3, 30, "W");
        rugby.RegistrarPartida("X", 0, 0, "W");
        Assert.Equal(new[] { "W: 6", "X: 4", "Y: 2" }, rugby.Classificacao());
    }

    [Fact]
    public void NomesNormalizadosEValidados()
    {
        var camp = new Campeonato(new RegraFutebol());
        camp.RegistrarPartida("  Bahia ", 1, 0, "Vitória");
        camp.RegistrarPartida("Vitória", 1, 1, "Bahia");
        Assert.Equal(new[] { "Bahia: 4", "Vitória: 1" }, camp.Classificacao());
        Assert.ThrowsAny<ArgumentException>(() => camp.RegistrarPartida(" ", 1, 0, "Bahia"));
        Assert.ThrowsAny<ArgumentException>(() => camp.RegistrarPartida("Bahia", 1, 0, null!));
        Assert.Throws<ArgumentException>(() => camp.RegistrarPartida("Bahia ", 1, 0, " Bahia"));
        Assert.Equal(new[] { "Bahia: 4", "Vitória: 1" }, camp.Classificacao());
    }

    [Fact]
    public void OrdemDasValidacoesRegraAntesDosNomes()
    {
        var camp = new Campeonato(new RegraBasquete());
        Assert.Throws<ArgumentOutOfRangeException>(() => camp.RegistrarPartida("", -1, 0, ""));
        Assert.Throws<ArgumentException>(() => camp.RegistrarPartida("A", 70, 70, "A"));
        Assert.Throws<ArgumentOutOfRangeException>(() =>
            Pontuacao.Classificacao("xadrez", new List<(string, int, int, string)> { ("A", -1, 0, "A") }));
        Assert.Throws<ArgumentException>(() =>
            Pontuacao.Classificacao("futebol", new List<(string, int, int, string)> { (" A", 1, 0, "A ") }));
        Assert.Empty(camp.Classificacao());
    }

    [Fact]
    public void ClassificacaoCompativelComNomesComEspacos()
    {
        var partidas = new List<(string, int, int, string)>
        {
            (" Bahia", 30, 10, "Ceará "), ("Ceará", 21, 20, "Bahia "), ("Ávila", 5, 5, " Ceará"),
        };
        Assert.Equal(new List<string> { "Bahia: 3", "Ceará: 3", "Ávila: 1" }, Pontuacao.Classificacao("handebol", partidas));
    }

    [Fact]
    public void AleatorioCompativelComOOriginalEmTodasAsModalidades()
    {
        var rng = new Random(77);
        var times = new[] { "Alfa", "Beta", " Gama", "Delta ", "alfa", "Épsilon" };
        foreach (var modalidade in new[] { "futebol", "handebol", "basquete", "volei" })
        {
            var catalogo = CatalogoRegras.Padrao();
            var camp = new Campeonato(catalogo.Obter(modalidade));
            var partidas = new List<(string, int, int, string)>();
            for (var i = 0; i < 300; i++)
            {
                var m = times[rng.Next(times.Length)];
                var v = times[rng.Next(times.Length)];
                var (pm, pv) = modalidade == "volei"
                    ? (rng.Next(2) == 0 ? (3, rng.Next(3)) : (rng.Next(3), 3))
                    : (rng.Next(0, 35), rng.Next(0, 35));
                if (string.Equals(m.Trim(), v.Trim(), StringComparison.OrdinalIgnoreCase) || (modalidade == "basquete" && pm == pv)) continue;
                camp.RegistrarPartida(m, pm, pv, v);
                partidas.Add((m, pm, pv, v));
            }
            Assert.Equal(Pontuacao.Classificacao(modalidade, partidas), camp.Classificacao());
            Assert.Equal(5, camp.Classificacao().Count);   // "alfa" e "Alfa" são o mesmo time
        }
    }

    // ---- v4d: times sem diferenciar maiúsculas (1ª grafia), desempate por placar pró, aproveitamento ----

    // Membros novos via dynamic/reflexão: o projeto de testes compila mesmo se faltarem.
    private static dynamic D(object o) => o;

    private static T Estatico<T>(string nome, params object?[] args)
    {
        var metodo = typeof(Pontuacao).GetMethod(nome) ?? throw new MissingMethodException(nameof(Pontuacao), nome);
        try
        {
            return (T)metodo.Invoke(null, args)!;
        }
        catch (System.Reflection.TargetInvocationException e) when (e.InnerException is not null)
        {
            System.Runtime.ExceptionServices.ExceptionDispatchInfo.Capture(e.InnerException).Throw();
            throw;
        }
    }

    private static int Aprov(string modalidade, List<(string, int, int, string)> partidas, string time) =>
        Estatico<int>("Aproveitamento", modalidade, partidas, time);

    [Fact]
    public void TimesSemDiferenciarMaiusculasComPrimeiraGrafia()
    {
        var camp = new Campeonato(new RegraFutebol());
        camp.RegistrarPartida(" vasco ", 2, 0, "Bahia");
        camp.RegistrarPartida("BAHIA", 1, 0, "Vasco");
        camp.RegistrarPartida("bahia", 1, 1, "VASCO");
        // vasco: saldo +1; Bahia: saldo -1
        Assert.Equal(new[] { "vasco: 4", "Bahia: 4" }, camp.Classificacao());
        Assert.Throws<ArgumentException>(() => camp.RegistrarPartida("Vasco", 1, 0, " vasco"));
        Assert.Equal(new List<string> { "vasco: 4", "Bahia: 4" }, Pontuacao.Classificacao("futebol",
            new List<(string, int, int, string)> { (" vasco ", 2, 0, "Bahia"), ("BAHIA", 1, 0, "Vasco"), ("bahia", 1, 1, "VASCO") }));
    }

    [Fact]
    public void DesempatePorPlacarProAntesDoNome()
    {
        var camp = new Campeonato(new RegraFutebol());
        camp.RegistrarPartida("Alfa", 1, 1, "Beta");
        camp.RegistrarPartida("Zeta", 3, 3, "Omega");
        // todos com 1 ponto, 0 vitória e saldo 0: Omega e Zeta têm placar pró 3
        Assert.Equal(new[] { "Omega: 1", "Zeta: 1", "Alfa: 1", "Beta: 1" }, camp.Classificacao());
        Assert.Equal(new List<string> { "Omega: 1", "Zeta: 1", "Alfa: 1", "Beta: 1" }, Pontuacao.Classificacao("futebol",
            new List<(string, int, int, string)> { ("Alfa", 1, 1, "Beta"), ("Zeta", 3, 3, "Omega") }));
    }

    [Fact]
    public void PontosMaximosDasRegras()
    {
        Assert.Equal(3, (int)D(new RegraFutebol()).PontosMaximos);
        Assert.Equal(3, (int)D(new RegraVolei()).PontosMaximos);
        Assert.Equal(2, (int)D(new RegraBasquete()).PontosMaximos);
        Assert.Equal(3, (int)D(new RegraHandebol()).PontosMaximos);
        Assert.Equal(2, Estatico<int>("MaximoPorPartida", "BASQUETE"));
        Assert.Throws<ArgumentException>(() => Estatico<int>("MaximoPorPartida", "xadrez"));
    }

    [Fact]
    public void AproveitamentoMeioParaCima()
    {
        var camp = new Campeonato(new RegraFutebol());
        // A: 1 vitória e 7 derrotas = 3 de 24 = 12,5% -> 13
        for (var i = 0; i < 8; i++) camp.RegistrarPartida("A", i == 0 ? 1 : 0, i == 0 ? 0 : 1, $"T{i}");
        Assert.Equal(13, (int)D(camp).Aproveitamento(" a "));
        Assert.Equal(100, (int)D(camp).Aproveitamento("t1"));
        Assert.Equal(0, (int)D(camp).Aproveitamento("T0"));
        var basq = new Campeonato(new RegraBasquete());
        // B: 2 vitórias e 6 derrotas = 4 + 6 = 10 de 16 = 62,5% -> 63
        for (var i = 0; i < 8; i++) basq.RegistrarPartida("B", i < 2 ? 80 : 70, 75, $"U{i}");
        Assert.Equal(63, (int)D(basq).Aproveitamento("B"));
    }

    [Fact]
    public void AproveitamentoComRegraPropriaEErros()
    {
        var rugby = new Campeonato(new RegraRugby());
        rugby.RegistrarPartida("X", 10, 10, "Y");
        rugby.RegistrarPartida("X", 0, 9, "W");
        rugby.RegistrarPartida("X", 3, 0, "Z");
        Assert.Equal(50, (int)D(rugby).Aproveitamento("x"));      // 6 de 12
        Assert.ThrowsAny<ArgumentException>(() => (object)D(rugby).Aproveitamento("Ninguém"));
        Assert.ThrowsAny<ArgumentException>(() => (object)D(rugby).Aproveitamento("  "));
        Assert.ThrowsAny<ArgumentException>(() => (object)D(rugby).Aproveitamento(null!));
    }

    [Fact]
    public void AproveitamentoDaFachadaCompativel()
    {
        var partidas = new List<(string, int, int, string)> { ("A", 3, 2, "B"), ("b", 3, 0, "C"), ("C", 1, 3, "a") };
        // vôlei: A 2 + 3 = 5 de 6 = 83,3 -> 83; B 1 + 3 = 4 de 6 = 66,7 -> 67; C 0 de 6
        Assert.Equal(83, Aprov("VOLEI", partidas, "a"));
        Assert.Equal(67, Aprov("volei", partidas, " B"));
        Assert.Equal(0, Aprov("volei", partidas, "c"));
        Assert.Throws<ArgumentException>(() => Aprov("volei", partidas, "D"));
        Assert.Throws<ArgumentException>(() => Aprov("futebol", new List<(string, int, int, string)>(), "A"));
        Assert.Throws<ArgumentOutOfRangeException>(() =>
            Aprov("xadrez", new List<(string, int, int, string)> { ("A", -1, 0, "B") }, "A"));
        Assert.Throws<ArgumentException>(() =>
            Aprov("volei", new List<(string, int, int, string)> { ("A", 3, 3, "B") }, "A"));
    }

    [Fact]
    public void AproveitamentoAleatorioConfereComFormula()
    {
        var rng = new Random(1234);
        var nomes = new[] { "Alfa", "alfa ", "Beta", "BETA", "Gama", "Delta" };
        foreach (var modalidade in new[] { "futebol", "handebol", "basquete", "volei" })
        {
            var regra = CatalogoRegras.Padrao().Obter(modalidade);
            var camp = new Campeonato(regra);
            var pontos = new Dictionary<string, int>(StringComparer.OrdinalIgnoreCase);
            var jogos = new Dictionary<string, int>(StringComparer.OrdinalIgnoreCase);
            var partidas = new List<(string, int, int, string)>();
            for (var i = 0; i < 200; i++)
            {
                var m = nomes[rng.Next(nomes.Length)];
                var v = nomes[rng.Next(nomes.Length)];
                var (pm, pv) = modalidade == "volei" ? (rng.Next(2) == 0 ? (3, rng.Next(3)) : (rng.Next(3), 3)) : (rng.Next(0, 30), rng.Next(0, 30));
                if (string.Equals(m.Trim(), v.Trim(), StringComparison.OrdinalIgnoreCase) || (modalidade == "basquete" && pm == pv)) continue;
                camp.RegistrarPartida(m, pm, pv, v);
                partidas.Add((m, pm, pv, v));
                var (a, b) = regra.Pontos(pm, pv);
                foreach (var (t, p) in new[] { (m.Trim(), a), (v.Trim(), b) })
                {
                    pontos[t] = pontos.GetValueOrDefault(t) + p;
                    jogos[t] = jogos.GetValueOrDefault(t) + 1;
                }
            }
            var max = modalidade == "basquete" ? 2 : 3;
            foreach (var t in pontos.Keys)
            {
                var esperado = (int)Math.Round(100m * pontos[t] / (jogos[t] * max), MidpointRounding.AwayFromZero);
                Assert.Equal(esperado, (int)D(camp).Aproveitamento(t.ToUpperInvariant()));
                Assert.Equal(esperado, Aprov(modalidade, partidas, t));
            }
            Assert.Equal(Pontuacao.Classificacao(modalidade, partidas), camp.Classificacao());
        }
    }
}
