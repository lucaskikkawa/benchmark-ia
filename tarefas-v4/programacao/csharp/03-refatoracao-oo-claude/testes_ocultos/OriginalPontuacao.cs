namespace Original;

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
                // goleada (10 ou mais de diferença) vale 3
                if (placarMandante - placarVisitante >= 10) return (3, 0);
                if (placarVisitante - placarMandante >= 10) return (0, 3);
                if (placarMandante > placarVisitante) return (2, 0);
                if (placarMandante < placarVisitante) return (0, 2);
                return (1, 1);
            default:
                throw new ArgumentException("modalidade desconhecida: " + modalidade);
        }
    }

    // Máximo de pontos que um time pode ganhar numa partida da modalidade.
    public static int MaximoPorPartida(string modalidade)
    {
        switch (modalidade.ToLowerInvariant())
        {
            case "futebol": return 3;
            case "volei": return 3;
            case "basquete": return 2;
            case "handebol": return 3;
            default: throw new ArgumentException("modalidade desconhecida: " + modalidade);
        }
    }

    // Linhas "Time: pontos", por pontos desc, vitórias desc, saldo desc, placar pró desc e depois nome
    // (ordinal). Times com 0 ponto aparecem. Nomes sem espaços nas pontas e comparados sem diferenciar
    // maiúsculas (OrdinalIgnoreCase); a linha mostra a grafia da primeira partida em que o time apareceu.
    public static List<string> Classificacao(string modalidade, List<(string Mandante, int PlacarMandante, int PlacarVisitante, string Visitante)> partidas)
    {
        var t = Tabela(modalidade, partidas);
        var lista = t.Pontos.Keys.ToList();
        lista.Sort((x, y) =>
        {
            if (t.Pontos[x] != t.Pontos[y]) return t.Pontos[y].CompareTo(t.Pontos[x]);
            if (t.Vitorias[x] != t.Vitorias[y]) return t.Vitorias[y].CompareTo(t.Vitorias[x]);
            if (t.Saldo[x] != t.Saldo[y]) return t.Saldo[y].CompareTo(t.Saldo[x]);
            if (t.Pro[x] != t.Pro[y]) return t.Pro[y].CompareTo(t.Pro[x]);
            return string.CompareOrdinal(t.Nome[x], t.Nome[y]);
        });
        var linhas = new List<string>();
        foreach (var k in lista) linhas.Add(t.Nome[k] + ": " + t.Pontos[k]);
        return linhas;
    }

    // Aproveitamento em % inteiro: 100 * pontos / (jogos * MaximoPorPartida), arredondado com meio para
    // cima (12,5 -> 13). Valida as partidas como Classificacao; time (sem espaços nas pontas, sem
    // diferenciar maiúsculas) que não jogou, nulo ou vazio -> ArgumentException.
    public static int Aproveitamento(string modalidade, List<(string Mandante, int PlacarMandante, int PlacarVisitante, string Visitante)> partidas, string time)
    {
        var t = Tabela(modalidade, partidas);
        var k = time == null ? "" : time.Trim();
        if (k == "" || !t.Pontos.ContainsKey(k)) throw new ArgumentException("time não jogou: " + time);
        var d = t.Jogos[k] * MaximoPorPartida(modalidade);
        return (200 * t.Pontos[k] + d) / (2 * d);
    }

    // Relatório de vários campeonatos a partir de linhas "modalidade;mandante;placar;placar;visitante".
    // Campos sem espaços nas pontas; linha vazia ou começando com '#' é ignorada. Linha inválida (não tem
    // 5 campos, placar que não é só dígitos, modalidade desconhecida, placar inválido da modalidade,
    // nomes vazios ou iguais) é pulada e seu número (1-based) vai para "invalidas". Para cada
    // modalidade (minúsculas, ordem ordinal): "== modalidade ==", as linhas de Classificacao e
    // "lider: <time> (<aproveitamento>%)". No fim, se houver, "invalidas: 3, 7".
    public static List<string> Relatorio(IEnumerable<string> linhas)
    {
        var grupos = new SortedDictionary<string, List<(string, int, int, string)>>(StringComparer.Ordinal);
        var invalidas = new List<int>();
        var n = 0;
        foreach (var bruta in linhas)
        {
            n++;
            var l = bruta == null ? "" : bruta.Trim();
            if (l == "" || l.StartsWith("#")) continue;
            var c = l.Split(';');
            if (c.Length != 5) { invalidas.Add(n); continue; }
            for (var i = 0; i < 5; i++) c[i] = c[i].Trim();
            int pm, pv;
            if (!int.TryParse(c[2], System.Globalization.NumberStyles.None, System.Globalization.CultureInfo.InvariantCulture, out pm)
                || !int.TryParse(c[3], System.Globalization.NumberStyles.None, System.Globalization.CultureInfo.InvariantCulture, out pv))
            { invalidas.Add(n); continue; }
            var mod = c[0].ToLowerInvariant();
            var lista = grupos.ContainsKey(mod) ? grupos[mod] : new List<(string, int, int, string)>();
            var tentativa = new List<(string, int, int, string)>(lista) { (c[1], pm, pv, c[4]) };
            try { Tabela(mod, tentativa); }
            catch (ArgumentException) { invalidas.Add(n); continue; }
            grupos[mod] = tentativa;
        }
        var saida = new List<string>();
        foreach (var g in grupos)
        {
            saida.Add("== " + g.Key + " ==");
            var cl = Classificacao(g.Key, g.Value);
            saida.AddRange(cl);
            var lider = cl[0].Substring(0, cl[0].LastIndexOf(": "));
            saida.Add("lider: " + lider + " (" + Aproveitamento(g.Key, g.Value, lider) + "%)");
        }
        if (invalidas.Count > 0) saida.Add("invalidas: " + string.Join(", ", invalidas));
        return saida;
    }

    private sealed class Dados
    {
        public Dictionary<string, int> Pontos = new(StringComparer.OrdinalIgnoreCase);
        public Dictionary<string, int> Vitorias = new(StringComparer.OrdinalIgnoreCase);
        public Dictionary<string, int> Saldo = new(StringComparer.OrdinalIgnoreCase);
        public Dictionary<string, int> Pro = new(StringComparer.OrdinalIgnoreCase);
        public Dictionary<string, int> Jogos = new(StringComparer.OrdinalIgnoreCase);
        public Dictionary<string, string> Nome = new(StringComparer.OrdinalIgnoreCase);
    }

    private static Dados Tabela(string modalidade, List<(string Mandante, int PlacarMandante, int PlacarVisitante, string Visitante)> partidas)
    {
        var t = new Dados();
        foreach (var p in partidas)
        {
            var (a, b) = Calcular(modalidade, p.PlacarMandante, p.PlacarVisitante);
            var m = p.Mandante == null ? "" : p.Mandante.Trim();
            var v = p.Visitante == null ? "" : p.Visitante.Trim();
            if (m == "" || v == "") throw new ArgumentException("nome de time vazio");
            if (string.Equals(m, v, StringComparison.OrdinalIgnoreCase)) throw new ArgumentException("time contra ele mesmo");
            foreach (var x in new[] { m, v })
            {
                if (!t.Pontos.ContainsKey(x))
                {
                    t.Pontos[x] = 0; t.Vitorias[x] = 0; t.Saldo[x] = 0; t.Pro[x] = 0; t.Jogos[x] = 0; t.Nome[x] = x;
                }
            }
            t.Pontos[m] += a;
            t.Pontos[v] += b;
            // vitória = recebeu mais pontos que o adversário na partida
            if (a > b) t.Vitorias[m] += 1;
            if (b > a) t.Vitorias[v] += 1;
            t.Saldo[m] += p.PlacarMandante - p.PlacarVisitante;
            t.Saldo[v] += p.PlacarVisitante - p.PlacarMandante;
            t.Pro[m] += p.PlacarMandante;
            t.Pro[v] += p.PlacarVisitante;
            t.Jogos[m] += 1;
            t.Jogos[v] += 1;
        }
        return t;
    }
}
