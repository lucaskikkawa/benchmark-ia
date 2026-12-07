namespace Solucao;

public record ConfiguracaoCombinacao(
    PoliticaCombinacao Politica = PoliticaCombinacao.SomaComTeto,
    decimal TetoPercentual = 100m,
    IReadOnlyDictionary<CategoriaBolsa, decimal>? TetosPorCategoria = null,
    decimal MensalidadeMinima = 0m,
    IReadOnlyCollection<(CategoriaBolsa A, CategoriaBolsa B)>? CategoriasIncompativeis = null);

public record CalculoCombinado(
    decimal PercentualTotal,
    decimal ValorFinal,
    IReadOnlyList<DescontoAplicado> RegrasAplicadas);

public class CombinadorDescontos
{
    private readonly PoliticaCombinacao _politica;
    private readonly decimal _tetoPercentual;
    private readonly Dictionary<CategoriaBolsa, decimal> _tetosPorCategoria = [];
    private readonly HashSet<(CategoriaBolsa, CategoriaBolsa)> _incompativeis = [];
    private readonly decimal _mensalidadeMinima;

    public CombinadorDescontos(ConfiguracaoCombinacao configuracao)
    {
        ArgumentNullException.ThrowIfNull(configuracao);
        if (!Enum.IsDefined(configuracao.Politica))
            throw new ArgumentOutOfRangeException(nameof(configuracao), "Política de combinação inválida.");
        if (configuracao.TetoPercentual < 0m || configuracao.TetoPercentual > 100m)
            throw new ArgumentOutOfRangeException(nameof(configuracao), "Teto percentual deve estar entre 0 e 100.");
        if (configuracao.MensalidadeMinima < 0m)
            throw new ArgumentOutOfRangeException(nameof(configuracao), "Mensalidade mínima deve ser >= 0.");
        if (configuracao.TetosPorCategoria is not null)
        {
            foreach (var (categoria, teto) in configuracao.TetosPorCategoria)
            {
                if (!Enum.IsDefined(categoria) || teto < 0m || teto > 100m)
                    throw new ArgumentOutOfRangeException(nameof(configuracao), $"Teto inválido para categoria {categoria}.");
                _tetosPorCategoria[categoria] = teto;
            }
        }
        if (configuracao.CategoriasIncompativeis is not null)
        {
            foreach (var (a, b) in configuracao.CategoriasIncompativeis)
            {
                if (!Enum.IsDefined(a) || !Enum.IsDefined(b))
                    throw new ArgumentOutOfRangeException(nameof(configuracao), "Categoria inválida em CategoriasIncompativeis.");
                if (a == b)
                    throw new ArgumentException("Categoria não pode ser incompatível consigo mesma.", nameof(configuracao));
                _incompativeis.Add(a < b ? (a, b) : (b, a));
            }
        }
        _politica = configuracao.Politica;
        _tetoPercentual = configuracao.TetoPercentual;
        _mensalidadeMinima = configuracao.MensalidadeMinima;
    }

    public decimal AplicarTetoCategoria(CategoriaBolsa categoria, decimal percentual) =>
        _tetosPorCategoria.TryGetValue(categoria, out var teto) ? Math.Min(percentual, teto) : percentual;

    public decimal CombinarPercentuais(IReadOnlyList<decimal> percentuais)
    {
        ArgumentNullException.ThrowIfNull(percentuais);
        if (percentuais.Count == 0) return 0m;
        return _politica switch
        {
            PoliticaCombinacao.MaiorDesconto => percentuais.Max(),
            PoliticaCombinacao.SomaComTeto => percentuais.Sum(),
            PoliticaCombinacao.CascataComTeto => (1m - percentuais.Aggregate(1m, (acc, p) => acc * (1m - p / 100m))) * 100m,
            _ => throw new ArgumentOutOfRangeException(nameof(_politica)),
        };
    }

    private bool SaoIncompativeis(CategoriaBolsa a, CategoriaBolsa b) =>
        a != b && _incompativeis.Contains(a < b ? (a, b) : (b, a));

    private static int CompararSequencia(int[] a, int[] b)
    {
        int lim = Math.Min(a.Length, b.Length);
        for (int i = 0; i < lim; i++)
            if (a[i] != b[i]) return a[i].CompareTo(b[i]);
        return a.Length.CompareTo(b.Length);
    }

    private (HashSet<CategoriaBolsa> Selecionadas, decimal Efetivo) EscolherSubconjuntoOtimo(
        List<CategoriaBolsa> ordemCat, Dictionary<CategoriaBolsa, decimal> efetivoCat, Dictionary<CategoriaBolsa, List<decimal>> porCat)
    {
        int n = ordemCat.Count;
        decimal bestPos = -1m, bestPre = -1m;
        int bestQtd = int.MaxValue;
        int[] bestSeq = [];
        HashSet<CategoriaBolsa> bestSet = [];

        for (int mask = 1; mask < (1 << n); mask++)
        {
            List<CategoriaBolsa> sub = [];
            bool conflito = false;
            for (int i = 0; i < n && !conflito; i++)
            {
                if ((mask & (1 << i)) == 0) continue;
                var ci = ordemCat[i];
                foreach (var prev in sub)
                    if (SaoIncompativeis(prev, ci)) { conflito = true; break; }
                sub.Add(ci);
            }
            if (conflito) continue;
            decimal pre = CombinarPercentuais(sub.Select(c => efetivoCat[c]).ToList());
            decimal pos = Math.Min(pre, _tetoPercentual);
            int qtd = sub.Sum(c => porCat[c].Count);
            int[] seq = sub.Select(c => (int)c).OrderBy(x => x).ToArray();
            if (pos > bestPos
                || (pos == bestPos && pre > bestPre)
                || (pos == bestPos && pre == bestPre && qtd < bestQtd)
                || (pos == bestPos && pre == bestPre && qtd == bestQtd && CompararSequencia(seq, bestSeq) < 0))
            {
                bestPos = pos; bestPre = pre; bestQtd = qtd; bestSeq = seq;
                bestSet = [.. sub];
            }
        }
        return (bestSet, bestPos);
    }

    public CalculoCombinado Consolidar(IReadOnlyList<ElegibilidadeRegra> elegiveis, decimal mensalidadeBase)
    {
        ArgumentNullException.ThrowIfNull(elegiveis);
        if (mensalidadeBase < 0m) throw new ArgumentOutOfRangeException(nameof(mensalidadeBase));

        ElegibilidadeRegra? melhorExclusiva = null;
        decimal melhorEfetivoCat = -1m;
        foreach (var e in elegiveis)
        {
            if (e is null || !Enum.IsDefined(e.Categoria) || e.Percentual <= 0m || e.Percentual > 100m || string.IsNullOrWhiteSpace(e.NomeNormalizado))
                throw new ArgumentException("Elegibilidade inválida na consolidação.", nameof(elegiveis));
            if (!e.Exclusiva) continue;
            decimal efetivoCat = AplicarTetoCategoria(e.Categoria, e.Percentual);
            if (melhorExclusiva is null || efetivoCat > melhorEfetivoCat
                || (efetivoCat == melhorEfetivoCat && e.Percentual > melhorExclusiva.Percentual)
                || (efetivoCat == melhorEfetivoCat && e.Percentual == melhorExclusiva.Percentual
                    && StringComparer.Ordinal.Compare(e.NomeNormalizado, melhorExclusiva.NomeNormalizado) < 0))
            {
                melhorExclusiva = e;
                melhorEfetivoCat = efetivoCat;
            }
        }

        List<DescontoAplicado> aplicadas;
        decimal efetivo;
        if (melhorExclusiva is not null)
        {
            aplicadas = [new(melhorExclusiva.NomeNormalizado, melhorExclusiva.Percentual)];
            efetivo = Math.Min(melhorEfetivoCat, _tetoPercentual);
        }
        else if (elegiveis.Count == 0)
        {
            aplicadas = [];
            efetivo = 0m;
        }
        else
        {
            List<CategoriaBolsa> ordemCat = [];
            Dictionary<CategoriaBolsa, List<decimal>> porCat = [];
            foreach (var e in elegiveis)
            {
                if (!porCat.TryGetValue(e.Categoria, out var lista)) { lista = []; porCat[e.Categoria] = lista; ordemCat.Add(e.Categoria); }
                lista.Add(e.Percentual);
            }
            var efetivoCat = ordemCat.ToDictionary(c => c, c => AplicarTetoCategoria(c, CombinarPercentuais(porCat[c])));
            bool temConflito = _incompativeis.Count > 0 && ordemCat.Any(c1 => ordemCat.Any(c2 => SaoIncompativeis(c1, c2)));
            if (temConflito)
            {
                var (sel, ef) = EscolherSubconjuntoOtimo(ordemCat, efetivoCat, porCat);
                efetivo = ef;
                aplicadas = elegiveis.Where(e => sel.Contains(e.Categoria)).Select(e => new DescontoAplicado(e.NomeNormalizado, e.Percentual)).ToList();
            }
            else
            {
                efetivo = Math.Min(CombinarPercentuais(ordemCat.Select(c => efetivoCat[c]).ToList()), _tetoPercentual);
                aplicadas = elegiveis.Select(e => new DescontoAplicado(e.NomeNormalizado, e.Percentual)).ToList();
            }
        }

        decimal percentualTotal = Math.Round(efetivo, 2, MidpointRounding.ToEven);
        decimal valorCalculado = Math.Round(mensalidadeBase * (1m - percentualTotal / 100m), 2, MidpointRounding.AwayFromZero);
        decimal pisoEfetivo = Math.Round(Math.Min(mensalidadeBase, _mensalidadeMinima), 2, MidpointRounding.AwayFromZero);
        return new(percentualTotal, Math.Max(valorCalculado, pisoEfetivo), aplicadas.AsReadOnly());
    }
}
