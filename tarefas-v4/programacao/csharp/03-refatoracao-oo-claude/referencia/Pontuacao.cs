namespace Solucao;

/// <summary>Fachada compatível com a API antiga; delega para CatalogoRegras e Campeonato.</summary>
public static class Pontuacao
{
    public static (int Mandante, int Visitante) Calcular(string modalidade, int placarMandante, int placarVisitante)
    {
        // A API antiga valida o placar antes de procurar a modalidade.
        RegraBase.ValidarNaoNegativo(placarMandante, placarVisitante);
        return CatalogoRegras.Padrao().Obter(modalidade).Pontos(placarMandante, placarVisitante);
    }

    public static int MaximoPorPartida(string modalidade) => CatalogoRegras.Padrao().Obter(modalidade).PontosMaximos;

    public static List<string> Classificacao(string modalidade, List<(string Mandante, int PlacarMandante, int PlacarVisitante, string Visitante)> partidas) =>
        Montar(modalidade, partidas)?.Classificacao().ToList() ?? new List<string>();

    public static int Aproveitamento(string modalidade, List<(string Mandante, int PlacarMandante, int PlacarVisitante, string Visitante)> partidas, string time) =>
        (Montar(modalidade, partidas) ?? throw new ArgumentException("time não jogou: " + time, nameof(time))).Aproveitamento(time);

    public static List<string> Relatorio(IEnumerable<string> linhas) =>
        RelatorioLiga.Gerar(linhas, CatalogoRegras.Padrao()).ToList();

    // Como na versão antiga: sem partidas a modalidade nem é consultada, e em cada partida
    // o placar negativo é verificado antes da modalidade.
    private static Campeonato? Montar(string modalidade, List<(string Mandante, int PlacarMandante, int PlacarVisitante, string Visitante)> partidas)
    {
        Campeonato? campeonato = null;
        foreach (var p in partidas)
        {
            RegraBase.ValidarNaoNegativo(p.PlacarMandante, p.PlacarVisitante);
            campeonato ??= new Campeonato(CatalogoRegras.Padrao().Obter(modalidade));
            campeonato.RegistrarPartida(p.Mandante, p.PlacarMandante, p.PlacarVisitante, p.Visitante);
        }
        return campeonato;
    }
}
