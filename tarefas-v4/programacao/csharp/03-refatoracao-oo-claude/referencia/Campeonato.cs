namespace Solucao;

/// <summary>Acumula pontos, vitórias, saldo, placar pró e jogos das partidas segundo uma regra.</summary>
public sealed class Campeonato
{
    private sealed class Linha
    {
        public required string Nome; // grafia da primeira partida do time
        public int Pontos;
        public int Vitorias;
        public int Saldo;
        public int Pro;
        public int Jogos;
    }

    private readonly IRegraPontuacao _regra;
    // Times sem diferenciar maiúsculas (ordinal), como no original.
    private readonly Dictionary<string, Linha> _tabela = new(StringComparer.OrdinalIgnoreCase);

    public Campeonato(IRegraPontuacao regra)
    {
        _regra = regra ?? throw new ArgumentNullException(nameof(regra));
    }

    public void RegistrarPartida(string mandante, int placarMandante, int placarVisitante, string visitante)
    {
        // Mesma ordem da versão antiga: primeiro a regra (placar), depois os nomes; nada muda em erro.
        var (a, b) = _regra.Pontos(placarMandante, placarVisitante);
        var m = (mandante ?? "").Trim();
        var v = (visitante ?? "").Trim();
        if (m.Length == 0 || v.Length == 0) throw new ArgumentException("nome de time vazio");
        if (string.Equals(m, v, StringComparison.OrdinalIgnoreCase)) throw new ArgumentException("time contra ele mesmo");
        Somar(m, a, a > b, placarMandante, placarVisitante);
        Somar(v, b, b > a, placarVisitante, placarMandante);
    }

    /// <summary>"time: pontos" por pontos, vitórias, saldo e placar pró (desc) e nome ordinal.</summary>
    public IReadOnlyList<string> Classificacao() =>
        _tabela.Values.OrderByDescending(l => l.Pontos)
               .ThenByDescending(l => l.Vitorias)
               .ThenByDescending(l => l.Saldo)
               .ThenByDescending(l => l.Pro)
               .ThenBy(l => l.Nome, StringComparer.Ordinal)
               .Select(l => $"{l.Nome}: {l.Pontos}")
               .ToList();

    /// <summary>100 * pontos / (jogos * PontosMaximos) em % inteiro, meio para cima.</summary>
    public int Aproveitamento(string time)
    {
        var chave = (time ?? "").Trim();
        if (chave.Length == 0 || !_tabela.TryGetValue(chave, out var linha))
            throw new ArgumentException("time não jogou: " + time, nameof(time));
        var possivel = linha.Jogos * _regra.PontosMaximos;
        // inteiro com meio para cima, igual ao original ((200p + d) / 2d); Math.Round seria bancário
        return (200 * linha.Pontos + possivel) / (2 * possivel);
    }

    private void Somar(string time, int pontos, bool venceu, int pro, int contra)
    {
        if (!_tabela.TryGetValue(time, out var linha)) _tabela[time] = linha = new Linha { Nome = time };
        linha.Pontos += pontos;
        linha.Vitorias += venceu ? 1 : 0;
        linha.Saldo += pro - contra;
        linha.Pro += pro;
        linha.Jogos++;
    }
}
