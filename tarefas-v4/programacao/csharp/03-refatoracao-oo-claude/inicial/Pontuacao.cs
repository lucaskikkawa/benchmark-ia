namespace Solucao;

public static class Pontuacao
{
    // Pontos (mandante, visitante) de uma partida, conforme a modalidade.
    public static (int Mandante, int Visitante) Calcular(string modalidade, int placarMandante, int placarVisitante)
    {
        if (placarMandante < 0 || placarVisitante < 0)
            throw new ArgumentOutOfRangeException(nameof(placarMandante), "placar negativo");
        switch (modalidade.ToLowerInvariant())
        {
            case "futebol":
                if (placarMandante > placarVisitante) return (3, 0);
                if (placarMandante < placarVisitante) return (0, 3);
                return (1, 1);
            case "volei":
                // placar em sets: um lado com 3 e o outro com 0 a 2
                if (!((placarMandante == 3 && placarVisitante <= 2) || (placarVisitante == 3 && placarMandante <= 2)))
                    throw new ArgumentException("placar de vôlei inválido");
                var setsPerdedor = Math.Min(placarMandante, placarVisitante);
                var ptsVencedor = setsPerdedor == 2 ? 2 : 3;
                var ptsPerdedor = setsPerdedor == 2 ? 1 : 0;
                return placarMandante == 3 ? (ptsVencedor, ptsPerdedor) : (ptsPerdedor, ptsVencedor);
            case "basquete":
                if (placarMandante == placarVisitante) throw new ArgumentException("basquete não tem empate");
                return placarMandante > placarVisitante ? (2, 1) : (1, 2);
            case "handebol":
                if (placarMandante > placarVisitante) return (2, 0);
                if (placarMandante < placarVisitante) return (0, 2);
                return (1, 1);
            default:
                throw new ArgumentException("modalidade desconhecida: " + modalidade);
        }
    }

    // Linhas "Time: pontos", por pontos desc e depois nome (ordinal). Times com 0 ponto aparecem.
    public static List<string> Classificacao(string modalidade, List<(string Mandante, int PlacarMandante, int PlacarVisitante, string Visitante)> partidas)
    {
        var pontos = new Dictionary<string, int>();
        foreach (var p in partidas)
        {
            var (a, b) = Calcular(modalidade, p.PlacarMandante, p.PlacarVisitante);
            if (!pontos.ContainsKey(p.Mandante)) pontos[p.Mandante] = 0;
            if (!pontos.ContainsKey(p.Visitante)) pontos[p.Visitante] = 0;
            pontos[p.Mandante] += a;
            pontos[p.Visitante] += b;
        }
        var lista = pontos.ToList();
        lista.Sort((x, y) => x.Value != y.Value ? y.Value.CompareTo(x.Value) : string.CompareOrdinal(x.Key, y.Key));
        var linhas = new List<string>();
        foreach (var kv in lista) linhas.Add(kv.Key + ": " + kv.Value);
        return linhas;
    }
}
