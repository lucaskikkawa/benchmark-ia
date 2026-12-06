namespace Solucao;

public enum NivelAlerta { Normal, Atencao, Critico }
public enum TendenciaNivel { Subindo, Estavel, Caindo }
public record LeituraReservatorio(DateTime Timestamp, int VolumeAtualM3);

public class MonitorReservatorio
{
    private readonly SortedDictionary<DateTime, int> _leituras = new();

    public string Nome { get; }
    public int CapacidadeMaximaM3 { get; }

    public MonitorReservatorio(string nome, int capacidadeMaximaM3)
    {
        if (string.IsNullOrWhiteSpace(nome))
        {
            throw new ArgumentException("Nome do reservatório não pode ser vazio.", nameof(nome));
        }
        if (capacidadeMaximaM3 <= 0)
        {
            throw new ArgumentOutOfRangeException(nameof(capacidadeMaximaM3), "Capacidade máxima deve ser > 0.");
        }
        Nome = nome;
        CapacidadeMaximaM3 = capacidadeMaximaM3;
    }

    private double ParaPercentual(int volumeM3) => (double)volumeM3 * 100.0 / CapacidadeMaximaM3;

    public void RegistrarLeitura(DateTime timestamp, int volumeAtualM3)
    {
        if (volumeAtualM3 < 0 || volumeAtualM3 > CapacidadeMaximaM3)
        {
            throw new ArgumentOutOfRangeException(nameof(volumeAtualM3), "Volume fora do intervalo [0, CapacidadeMaximaM3].");
        }
        _leituras[timestamp] = volumeAtualM3;
    }

    public double PercentualAtual()
    {
        if (_leituras.Count == 0)
        {
            throw new InvalidOperationException("Nenhuma leitura registrada.");
        }
        var ultima = _leituras.Last();
        return Math.Round(ParaPercentual(ultima.Value), 2, MidpointRounding.AwayFromZero);
    }

    public NivelAlerta ClassificarAlerta()
    {
        var pct = PercentualAtual();
        if (pct <= 15.0) return NivelAlerta.Critico;
        if (pct <= 30.0) return NivelAlerta.Atencao;
        return NivelAlerta.Normal;
    }

    public double MediaMovelPercentual(int janela)
    {
        if (janela < 1)
        {
            throw new ArgumentOutOfRangeException(nameof(janela), "Janela deve ser >= 1.");
        }
        if (_leituras.Count == 0)
        {
            throw new InvalidOperationException("Nenhuma leitura registrada.");
        }
        var fatia = _leituras.Values.TakeLast(janela).ToList();
        var media = fatia.Average(ParaPercentual);
        return Math.Round(media, 2, MidpointRounding.AwayFromZero);
    }

    public TendenciaNivel CalcularTendencia(int janela = 3)
    {
        if (janela < 2)
        {
            throw new ArgumentOutOfRangeException(nameof(janela), "Janela de tendência deve ser >= 2.");
        }
        if (_leituras.Count < 2)
        {
            return TendenciaNivel.Estavel;
        }
        var fatia = _leituras.Values.TakeLast(janela).ToList();
        var delta = ParaPercentual(fatia[^1] - fatia[0]);
        if (delta >= 1.0) return TendenciaNivel.Subindo;
        if (delta <= -1.0) return TendenciaNivel.Caindo;
        return TendenciaNivel.Estavel;
    }

    public IReadOnlyList<LeituraReservatorio> ObterHistorico() =>
        _leituras.Select(kv => new LeituraReservatorio(kv.Key, kv.Value)).ToList();
}
