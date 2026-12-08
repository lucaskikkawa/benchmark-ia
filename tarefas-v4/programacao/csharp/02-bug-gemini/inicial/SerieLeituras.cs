namespace Solucao;

public enum NivelAlerta { Normal, Atencao, Critico, Emergencia }
public enum TendenciaNivel { Subindo, Estavel, Caindo }
public record LeituraReservatorio(DateTime Timestamp, int VolumeAtualM3);
public record AlertaDespachado(
    string Reservatorio,
    NivelAlerta Nivel,
    double PercentualAtual,
    TendenciaNivel Tendencia,
    double? HorasAteCritico);
public record RelatorioBacia(
    int TotalReservatorios,
    int ComLeituras,
    double? PercentualMedioPonderado,
    IReadOnlyDictionary<NivelAlerta, int> ContagemPorNivel,
    IReadOnlyList<AlertaDespachado> AlertasPrioritarios);
public record ResultadoTransferencia(
    string Origem,
    string Destino,
    DateTime TimestampUtc,
    int VolumeOrigemFinal,
    int VolumeDestinoFinal,
    bool Reprocessado);

public class SerieLeituras
{
    private readonly List<LeituraReservatorio> _leituras = new();

    public int CapacidadeMaximaM3 { get; }
    public int Quantidade => _leituras.Count;

    public SerieLeituras(int capacidadeMaximaM3)
    {
        CapacidadeMaximaM3 = capacidadeMaximaM3;
    }

    public static string NormalizarTexto(string texto)
    {
        return texto?.Trim() ?? "";
    }

    public static DateTime NormalizarUtc(DateTime dt)
    {
        return DateTime.SpecifyKind(dt, DateTimeKind.Utc);
    }

    public void Registrar(DateTime timestamp, int volumeAtualM3)
    {
        _leituras.Add(new LeituraReservatorio(timestamp, volumeAtualM3));
    }

    public void RegistrarLote(IEnumerable<LeituraReservatorio> leituras)
    {
        foreach (var l in leituras)
            Registrar(l.Timestamp, l.VolumeAtualM3);
    }

    public LeituraReservatorio ObterMaisRecente()
    {
        if (_leituras.Count == 0) throw new InvalidOperationException("Sem leituras.");
        return _leituras[^1];
    }

    public IReadOnlyList<LeituraReservatorio> ObterUltimas(int quantidade)
    {
        return _leituras.TakeLast(quantidade).ToList();
    }

    public IReadOnlyList<LeituraReservatorio> ObterUltimasAte(DateTime instante, int quantidade)
    {
        return _leituras.Where(l => l.Timestamp < instante).TakeLast(quantidade).ToList();
    }

    public int PurgarAntesDe(DateTime limite)
    {
        return _leituras.RemoveAll(l => l.Timestamp <= limite);
    }

    public IReadOnlyList<LeituraReservatorio> ObterIntervalo(DateTime? inicio = null, DateTime? fim = null)
    {
        return _leituras
            .Where(l => (!inicio.HasValue || l.Timestamp > inicio.Value)
                     && (!fim.HasValue || l.Timestamp < fim.Value))
            .ToList();
    }

    public int AplicarAjusteAPartirDe(DateTime instante, int deltaM3)
    {
        var baseLeitura = _leituras.LastOrDefault(l => l.Timestamp <= instante);
        if (baseLeitura is null) return 0;
        int novo = baseLeitura.VolumeAtualM3 + deltaM3;
        _leituras.Add(new LeituraReservatorio(instante, novo));
        for (int i = 0; i < _leituras.Count; i++)
        {
            if (_leituras[i].Timestamp > instante)
                _leituras[i] = _leituras[i] with { VolumeAtualM3 = _leituras[i].VolumeAtualM3 + deltaM3 };
        }
        return novo;
    }
}
