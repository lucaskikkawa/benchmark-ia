namespace Solucao;

public class MonitorReservatorio
{
    public string Nome { get; }
    public int CapacidadeMaximaM3 => Serie.CapacidadeMaximaM3;
    public bool PossuiLeituras => Serie.Quantidade > 0;
    public SerieLeituras Serie { get; }

    public MonitorReservatorio(string nome, int capacidadeMaximaM3)
    {
        Serie = new SerieLeituras(capacidadeMaximaM3);
        Nome = nome;
    }

    public void RegistrarLeitura(DateTime timestamp, int volumeAtualM3) => Serie.Registrar(timestamp, volumeAtualM3);
    public void RegistrarLote(IEnumerable<LeituraReservatorio> leituras) => Serie.RegistrarLote(leituras);
    public int PurgarAntesDe(DateTime limite) => Serie.PurgarAntesDe(limite);
    public IReadOnlyList<LeituraReservatorio> ObterHistorico(DateTime? inicio = null, DateTime? fim = null)
        => Serie.ObterIntervalo(inicio, fim);

    public double PercentualAtual()
    {
        var ultima = Serie.ObterMaisRecente();
        return Math.Round((double)(ultima.VolumeAtualM3 / CapacidadeMaximaM3 * 100), 2);
    }

    public double? PercentualEm(DateTime instante)
    {
        var fatia = Serie.ObterUltimasAte(instante, 1);
        if (fatia.Count == 0) return 0.0;
        return Math.Round((double)(fatia[0].VolumeAtualM3 / CapacidadeMaximaM3 * 100), 2);
    }

    public NivelAlerta ClassificarAlerta()
    {
        var pct = PercentualAtual();
        if (pct <= 30.0) return NivelAlerta.Atencao;
        if (pct <= 15.0) return NivelAlerta.Critico;
        if (pct <= 5.0) return NivelAlerta.Emergencia;
        return NivelAlerta.Normal;
    }

    public NivelAlerta? ClassificarAlertaEm(DateTime instante)
    {
        var pct = PercentualEm(instante);
        if (!pct.HasValue) return null;
        var nivel = pct.Value <= 5.0 ? NivelAlerta.Emergencia
            : pct.Value <= 15.0 ? NivelAlerta.Critico
            : pct.Value <= 30.0 ? NivelAlerta.Atencao
            : NivelAlerta.Normal;
        if (CalcularTendencia(3) == TendenciaNivel.Caindo && nivel == NivelAlerta.Atencao)
            return NivelAlerta.Critico;
        return nivel;
    }

    public double MediaMovelPercentual(int janela)
    {
        if (!PossuiLeituras) throw new InvalidOperationException("Sem leituras.");
        var fatia = Serie.ObterUltimas(janela);
        int soma = fatia.Sum(l => l.VolumeAtualM3);
        return Math.Round((double)soma * 100.0 / (janela * CapacidadeMaximaM3), 2);
    }

    public TendenciaNivel CalcularTendencia(int janela = 3)
    {
        if (Serie.Quantidade < 2) return TendenciaNivel.Estavel;
        var fatia = Serie.ObterUltimas(janela);
        var delta = (double)(fatia[0].VolumeAtualM3 - fatia[^1].VolumeAtualM3) * 100.0 / CapacidadeMaximaM3;
        if (delta >= 1.0) return TendenciaNivel.Subindo;
        if (delta <= -1.0) return TendenciaNivel.Caindo;
        return TendenciaNivel.Estavel;
    }

    public double? EstimarHorasAteNivelCritico(double limiarPercentual = 15.0, int janela = 3)
    {
        if (Serie.Quantidade < 2) return null;
        var fatia = Serie.ObterUltimas(janela);
        var horas = (fatia[^1].Timestamp - fatia[0].Timestamp).TotalHours;
        if (horas <= 0) return null;
        var pctPri = (double)fatia[0].VolumeAtualM3 * 100.0 / CapacidadeMaximaM3;
        var pctUlt = (double)fatia[^1].VolumeAtualM3 * 100.0 / CapacidadeMaximaM3;
        var taxa = (pctUlt - pctPri) / horas;
        if (taxa <= 0) return null;
        return Math.Round((pctUlt - limiarPercentual) / taxa, 2);
    }

    public IReadOnlyList<LeituraReservatorio> DetectarQuedasAbruptas(double limiarQuedaPp, DateTime? inicio = null, DateTime? fim = null)
    {
        var fatia = Serie.ObterIntervalo(inicio, fim);
        if (limiarQuedaPp <= 0 || limiarQuedaPp > 100) throw new ArgumentOutOfRangeException(nameof(limiarQuedaPp));
        var quedas = new List<LeituraReservatorio>();
        for (int i = 1; i < fatia.Count; i++)
        {
            double prev = Math.Round((double)fatia[i - 1].VolumeAtualM3 * 100.0 / CapacidadeMaximaM3, 2);
            double curr = Math.Round((double)fatia[i].VolumeAtualM3 * 100.0 / CapacidadeMaximaM3, 2);
            if (prev - curr > limiarQuedaPp) quedas.Add(fatia[i]);
        }
        return quedas;
    }

    public double? MediaPonderadaNoTempoPercentual(DateTime inicio, DateTime fim)
    {
        var fatia = Serie.ObterIntervalo(inicio, fim);
        if (fatia.Count == 0) return 0.0;
        return Math.Round(fatia.Average(l => (double)l.VolumeAtualM3 * 100.0 / CapacidadeMaximaM3), 2);
    }
}
