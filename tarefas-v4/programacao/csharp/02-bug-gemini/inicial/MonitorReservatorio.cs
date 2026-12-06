namespace Solucao;

public enum NivelAlerta { Normal, Atencao, Critico }
public enum TendenciaNivel { Subindo, Estavel, Caindo }
public record LeituraReservatorio(DateTime Timestamp, int VolumeAtualM3);

public class MonitorReservatorio
{
    private readonly List<LeituraReservatorio> _leituras = new();

    public string Nome { get; }
    public int CapacidadeMaximaM3 { get; }

    public MonitorReservatorio(string nome, int capacidadeMaximaM3)
    {
        Nome = nome;
        CapacidadeMaximaM3 = capacidadeMaximaM3;
    }

    public void RegistrarLeitura(DateTime timestamp, int volumeAtualM3)
    {
        // BUG 1: não valida faixa [0, CapacidadeMaximaM3] e não substitui timestamp duplicado
        _leituras.Add(new LeituraReservatorio(timestamp, volumeAtualM3));
    }

    public double PercentualAtual()
    {
        if (_leituras.Count == 0)
            throw new InvalidOperationException("Sem leituras.");

        // BUG 2: pega último inserido (ignora ordem cronológica) e faz divisão inteira!
        var ultima = _leituras[^1];
        return Math.Round((double)(ultima.VolumeAtualM3 / CapacidadeMaximaM3 * 100), 2);
    }

    public NivelAlerta ClassificarAlerta()
    {
        var pct = PercentualAtual();
        // BUG 3: verifica <= 30 antes de <= 15 (Critico nunca é retornado!)
        if (pct <= 30.0) return NivelAlerta.Atencao;
        if (pct <= 15.0) return NivelAlerta.Critico;
        return NivelAlerta.Normal;
    }

    public double MediaMovelPercentual(int janela)
    {
        if (_leituras.Count == 0)
            throw new InvalidOperationException("Sem leituras.");

        // BUG 4: usa ordem de inserção e divide sempre por 'janela' mesmo quando há menos leituras
        var fatia = _leituras.TakeLast(janela);
        var soma = fatia.Sum(l => (double)l.VolumeAtualM3 * 100.0 / CapacidadeMaximaM3);
        return Math.Round(soma / janela, 2);
    }

    public TendenciaNivel CalcularTendencia(int janela = 3)
    {
        if (_leituras.Count < 2)
            return TendenciaNivel.Estavel;

        // BUG 5: ordem de inserção e sinal invertido (primeira - ultima)
        var fatia = _leituras.TakeLast(janela).ToList();
        var pctPrimeira = (double)fatia[0].VolumeAtualM3 * 100.0 / CapacidadeMaximaM3;
        var pctUltima = (double)fatia[^1].VolumeAtualM3 * 100.0 / CapacidadeMaximaM3;
        var delta = pctPrimeira - pctUltima;
        if (delta >= 1.0) return TendenciaNivel.Subindo;
        if (delta <= -1.0) return TendenciaNivel.Caindo;
        return TendenciaNivel.Estavel;
    }

    public IReadOnlyList<LeituraReservatorio> ObterHistorico() => _leituras.AsReadOnly();
}
