using Solucao;

namespace Testes;

public class PontuacaoTestes
{
    private sealed class RegraRugby : IRegraPontuacao
    {
        public string Modalidade => "Rugby";
        public (int Mandante, int Visitante) Pontos(int m, int v) => m > v ? (4, 0) : m < v ? (0, 4) : (2, 2);
    }

    private sealed class RegraFalsaFutebol : IRegraPontuacao
    {
        public string Modalidade => "FUTEBOL";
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
        Assert.Equal(new[] { "Tupis: 4", "Jacarés: 2", "Onças: 2" }, camp.Classificacao());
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
        // empate em 2 pontos: ordem ordinal ('Z' < 'a' < 'Á')
        Assert.Equal(new List<string> { "Bahia: 3", "Zumbi: 2", "atlético: 2", "Ávila: 2", "Ceará: 1" },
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
}
