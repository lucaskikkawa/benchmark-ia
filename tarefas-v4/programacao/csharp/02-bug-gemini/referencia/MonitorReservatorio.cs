namespace Solucao;

public class MonitorReservatorio
{
    public string Nome { get; }
    public int CapacidadeMaximaM3 => Serie.CapacidadeMaximaM3;
    public bool PossuiLeituras => Serie.Quantidade > 0;
    public SerieLeituras Serie { get; }

    public MonitorReservatorio(string nome, int capacidadeMaximaM3)
    {
        Nome = SerieLeituras.NormalizarTexto(nome);
        Serie = new SerieLeituras(capacidadeMaximaM3);
    }

    private decimal ParaPctDec(long vol) => (decimal)vol * 100m / CapacidadeMaximaM3;
    private double ArredPct(long vol) => (double)Math.Round(ParaPctDec(vol), 2, MidpointRounding.AwayFromZero);

    public void RegistrarLeitura(DateTime timestamp, int volumeAtualM3) => Serie.Registrar(timestamp, volumeAtualM3);
    public void RegistrarLote(IEnumerable<LeituraReservatorio> leituras) => Serie.RegistrarLote(leituras);
    public int PurgarAntesDe(DateTime limite) => Serie.PurgarAntesDe(limite);
    public IReadOnlyList<LeituraReservatorio> ObterHistorico(DateTime? inicio = null, DateTime? fim = null) => Serie.ObterIntervalo(inicio, fim);
    public double PercentualAtual() => ArredPct(Serie.ObterMaisRecente().VolumeAtualM3);

    public double? PercentualEm(DateTime instante)
    {
        var fatia = Serie.ObterUltimasAte(instante, 1);
        return fatia.Count == 0 ? null : ArredPct(fatia[0].VolumeAtualM3);
    }

    internal TendenciaNivel TendenciaDaFatia(IReadOnlyList<LeituraReservatorio> fatia)
    {
        if (fatia.Count < 2) return TendenciaNivel.Estavel;
        decimal delta = ParaPctDec((long)fatia[^1].VolumeAtualM3 - fatia[0].VolumeAtualM3);
        return delta >= 1m ? TendenciaNivel.Subindo : delta <= -1m ? TendenciaNivel.Caindo : TendenciaNivel.Estavel;
    }

    internal NivelAlerta AlertaDaFatia(IReadOnlyList<LeituraReservatorio> fatia)
    {
        var pct = ArredPct(fatia[^1].VolumeAtualM3);
        var nivelBase = pct <= 5.0 ? NivelAlerta.Emergencia : pct <= 15.0 ? NivelAlerta.Critico : pct <= 30.0 ? NivelAlerta.Atencao : NivelAlerta.Normal;
        if (TendenciaDaFatia(fatia) != TendenciaNivel.Caindo) return nivelBase;
        return nivelBase switch { NivelAlerta.Atencao => NivelAlerta.Critico, NivelAlerta.Critico => NivelAlerta.Emergencia, _ => nivelBase };
    }

    internal double? EstimarDaFatia(IReadOnlyList<LeituraReservatorio> fatia, double limiarPercentual)
    {
        if (fatia.Count < 2) return null;
        decimal limiar = (decimal)limiarPercentual, pctUltima = ParaPctDec(fatia[^1].VolumeAtualM3);
        if (pctUltima <= limiar) return 0.0;
        decimal pctPrimeira = ParaPctDec(fatia[0].VolumeAtualM3);
        if (pctUltima >= pctPrimeira) return null;
        decimal horas = (decimal)(fatia[^1].Timestamp - fatia[0].Timestamp).Ticks / TimeSpan.TicksPerHour;
        return (double)Math.Round((pctUltima - limiar) * horas / (pctPrimeira - pctUltima), 2, MidpointRounding.AwayFromZero);
    }

    public NivelAlerta ClassificarAlerta() => PossuiLeituras ? AlertaDaFatia(Serie.ObterUltimas(3)) : throw new InvalidOperationException("Sem leituras.");

    public NivelAlerta? ClassificarAlertaEm(DateTime instante)
    {
        var fatia = Serie.ObterUltimasAte(instante, 3);
        return fatia.Count == 0 ? null : AlertaDaFatia(fatia);
    }

    public double MediaMovelPercentual(int janela)
    {
        if (janela < 1) throw new ArgumentOutOfRangeException(nameof(janela));
        if (!PossuiLeituras) throw new InvalidOperationException("Sem leituras.");
        var fatia = Serie.ObterUltimas(janela);
        long soma = 0;
        foreach (var l in fatia) soma += l.VolumeAtualM3;
        return (double)Math.Round((decimal)soma * 100m / ((decimal)fatia.Count * CapacidadeMaximaM3), 2, MidpointRounding.AwayFromZero);
    }

    public TendenciaNivel CalcularTendencia(int janela = 3)
    {
        if (janela < 2) throw new ArgumentOutOfRangeException(nameof(janela));
        return Serie.Quantidade < 2 ? TendenciaNivel.Estavel : TendenciaDaFatia(Serie.ObterUltimas(janela));
    }

    public double? EstimarHorasAteNivelCritico(double limiarPercentual = 15.0, int janela = 3)
    {
        if (!double.IsFinite(limiarPercentual) || limiarPercentual < 0.0 || limiarPercentual > 100.0) throw new ArgumentOutOfRangeException(nameof(limiarPercentual));
        if (janela < 2) throw new ArgumentOutOfRangeException(nameof(janela));
        return Serie.Quantidade < 2 ? null : EstimarDaFatia(Serie.ObterUltimas(janela), limiarPercentual);
    }

    public IReadOnlyList<LeituraReservatorio> DetectarQuedasAbruptas(double limiarQuedaPp, DateTime? inicio = null, DateTime? fim = null)
    {
        if (!double.IsFinite(limiarQuedaPp) || limiarQuedaPp <= 0.0 || limiarQuedaPp > 100.0) throw new ArgumentOutOfRangeException(nameof(limiarQuedaPp));
        var fatia = Serie.ObterIntervalo(inicio, fim);
        if (fatia.Count < 2) return Array.Empty<LeituraReservatorio>();
        decimal limiar = (decimal)limiarQuedaPp;
        var quedas = new List<LeituraReservatorio>();
        for (int i = 1; i < fatia.Count; i++)
            if (ParaPctDec((long)fatia[i - 1].VolumeAtualM3 - fatia[i].VolumeAtualM3) >= limiar) quedas.Add(fatia[i]);
        return quedas.AsReadOnly();
    }

    public double? MediaPonderadaNoTempoPercentual(DateTime inicio, DateTime fim)
    {
        var iniUtc = SerieLeituras.NormalizarUtc(inicio);
        var fimUtc = SerieLeituras.NormalizarUtc(fim);
        if (iniUtc >= fimUtc) throw new ArgumentException("inicio deve ser estritamente anterior a fim.");
        var baseSlice = Serie.ObterUltimasAte(iniUtc, 1);
        var internas = Serie.ObterIntervalo(iniUtc, fimUtc);
        bool ativo = baseSlice.Count > 0;
        DateTime cursor = iniUtc;
        int volAtual = ativo ? baseSlice[0].VolumeAtualM3 : 0;
        decimal area = 0m, ticksTotais = 0m;
        foreach (var l in internas)
        {
            if (l.Timestamp <= iniUtc) continue;
            if (l.Timestamp >= fimUtc) break;
            if (ativo) { decimal dt = l.Timestamp.Ticks - cursor.Ticks; area += (decimal)volAtual * dt; ticksTotais += dt; }
            cursor = l.Timestamp; volAtual = l.VolumeAtualM3; ativo = true;
        }
        if (!ativo) return null;
        decimal dtFim = fimUtc.Ticks - cursor.Ticks;
        if (dtFim > 0m) { area += (decimal)volAtual * dtFim; ticksTotais += dtFim; }
        return ticksTotais <= 0m ? null : (double)Math.Round(area * 100m / (ticksTotais * CapacidadeMaximaM3), 2, MidpointRounding.AwayFromZero);
    }
}
