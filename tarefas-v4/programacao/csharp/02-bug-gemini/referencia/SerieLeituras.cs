using System.Text;

namespace Solucao;

public enum NivelAlerta { Normal, Atencao, Critico, Emergencia }
public enum TendenciaNivel { Subindo, Estavel, Caindo }
public record LeituraReservatorio(DateTime Timestamp, int VolumeAtualM3);
public record AlertaDespachado(string Reservatorio, NivelAlerta Nivel, double PercentualAtual, TendenciaNivel Tendencia, double? HorasAteCritico);
public record RelatorioBacia(int TotalReservatorios, int ComLeituras, double? PercentualMedioPonderado, IReadOnlyDictionary<NivelAlerta, int> ContagemPorNivel, IReadOnlyList<AlertaDespachado> AlertasPrioritarios);
public record ResultadoTransferencia(string Origem, string Destino, DateTime TimestampUtc, int VolumeOrigemFinal, int VolumeDestinoFinal, bool Reprocessado);

public class SerieLeituras
{
    private readonly Dictionary<DateTime, int> _volumes = new();
    private readonly SortedSet<DateTime> _timestamps = new();
    private static readonly DateTime MinUtc = DateTime.SpecifyKind(DateTime.MinValue, DateTimeKind.Utc);
    private static readonly DateTime MaxUtc = DateTime.SpecifyKind(DateTime.MaxValue, DateTimeKind.Utc);

    public int CapacidadeMaximaM3 { get; }
    public int Quantidade => _timestamps.Count;

    public SerieLeituras(int capacidadeMaximaM3)
    {
        if (capacidadeMaximaM3 <= 0) throw new ArgumentOutOfRangeException(nameof(capacidadeMaximaM3));
        CapacidadeMaximaM3 = capacidadeMaximaM3;
    }

    public static string NormalizarTexto(string texto)
    {
        if (string.IsNullOrWhiteSpace(texto)) throw new ArgumentException("Texto vazio.", nameof(texto));
        var nfc = texto.Normalize(NormalizationForm.FormC).Trim();
        var sb = new StringBuilder(nfc.Length);
        bool emEspaco = false;
        foreach (char ch in nfc)
        {
            if (char.IsWhiteSpace(ch)) { if (!emEspaco) { sb.Append(' '); emEspaco = true; } }
            else { sb.Append(ch); emEspaco = false; }
        }
        return sb.ToString();
    }

    public static DateTime NormalizarUtc(DateTime dt) => dt.Kind switch
    {
        DateTimeKind.Utc => dt,
        DateTimeKind.Local => dt.ToUniversalTime(),
        _ => DateTime.SpecifyKind(dt, DateTimeKind.Utc)
    };

    public void Registrar(DateTime timestamp, int volumeAtualM3)
    {
        if (volumeAtualM3 < 0 || volumeAtualM3 > CapacidadeMaximaM3) throw new ArgumentOutOfRangeException(nameof(volumeAtualM3));
        var ts = NormalizarUtc(timestamp);
        _volumes[ts] = volumeAtualM3;
        _timestamps.Add(ts);
    }

    public void RegistrarLote(IEnumerable<LeituraReservatorio> leituras)
    {
        ArgumentNullException.ThrowIfNull(leituras);
        var validadas = new List<(DateTime Ts, int Vol)>();
        foreach (var item in leituras)
        {
            if (item is null) throw new ArgumentException("Leitura nula.", nameof(leituras));
            if (item.VolumeAtualM3 < 0 || item.VolumeAtualM3 > CapacidadeMaximaM3) throw new ArgumentOutOfRangeException(nameof(leituras));
            validadas.Add((NormalizarUtc(item.Timestamp), item.VolumeAtualM3));
        }
        foreach (var (ts, vol) in validadas) { _volumes[ts] = vol; _timestamps.Add(ts); }
    }

    public LeituraReservatorio ObterMaisRecente()
    {
        if (_timestamps.Count == 0) throw new InvalidOperationException("Nenhuma leitura registrada.");
        var ts = _timestamps.Max;
        return new LeituraReservatorio(ts, _volumes[ts]);
    }

    public IReadOnlyList<LeituraReservatorio> ObterUltimas(int quantidade)
    {
        if (quantidade < 1) throw new ArgumentOutOfRangeException(nameof(quantidade));
        if (_timestamps.Count == 0) return Array.Empty<LeituraReservatorio>();
        var rev = new List<LeituraReservatorio>(Math.Min(quantidade, _timestamps.Count));
        foreach (var ts in _timestamps.Reverse()) { rev.Add(new LeituraReservatorio(ts, _volumes[ts])); if (rev.Count == quantidade) break; }
        rev.Reverse();
        return rev.AsReadOnly();
    }

    public IReadOnlyList<LeituraReservatorio> ObterUltimasAte(DateTime instante, int quantidade)
    {
        if (quantidade < 1) throw new ArgumentOutOfRangeException(nameof(quantidade));
        if (_timestamps.Count == 0) return Array.Empty<LeituraReservatorio>();
        var rev = new List<LeituraReservatorio>();
        foreach (var ts in _timestamps.GetViewBetween(MinUtc, NormalizarUtc(instante)).Reverse()) { rev.Add(new LeituraReservatorio(ts, _volumes[ts])); if (rev.Count == quantidade) break; }
        rev.Reverse();
        return rev.AsReadOnly();
    }

    public int PurgarAntesDe(DateTime limite)
    {
        var limiteUtc = NormalizarUtc(limite);
        int removidas = 0;
        while (_timestamps.Count > 0 && _timestamps.Min < limiteUtc)
        {
            var menor = _timestamps.Min;
            _timestamps.Remove(menor);
            _volumes.Remove(menor);
            removidas++;
        }
        return removidas;
    }

    public IReadOnlyList<LeituraReservatorio> ObterIntervalo(DateTime? inicio = null, DateTime? fim = null)
    {
        DateTime? iniUtc = inicio.HasValue ? NormalizarUtc(inicio.Value) : null;
        DateTime? fimUtc = fim.HasValue ? NormalizarUtc(fim.Value) : null;
        if (iniUtc.HasValue && fimUtc.HasValue && iniUtc.Value > fimUtc.Value) throw new ArgumentException("Intervalo invertido.");
        if (_timestamps.Count == 0) return Array.Empty<LeituraReservatorio>();
        var res = new List<LeituraReservatorio>();
        foreach (var ts in _timestamps.GetViewBetween(iniUtc ?? MinUtc, fimUtc ?? MaxUtc)) res.Add(new LeituraReservatorio(ts, _volumes[ts]));
        return res.AsReadOnly();
    }

    internal (DateTime TsUtc, int VolInstante, List<(DateTime Ts, int Vol)> Futuros) PrepararAjusteAPartirDe(DateTime instante, int deltaM3)
    {
        var tsUtc = NormalizarUtc(instante);
        var baseSlice = ObterUltimasAte(tsUtc, 1);
        if (baseSlice.Count == 0) throw new InvalidOperationException("Sem leitura até o instante.");
        long volInstante = (long)baseSlice[0].VolumeAtualM3 + deltaM3;
        if (volInstante < 0 || volInstante > CapacidadeMaximaM3) throw new ArgumentOutOfRangeException(nameof(deltaM3));
        var futuros = new List<(DateTime Ts, int Vol)>();
        if (tsUtc < MaxUtc)
        {
            foreach (var ts in _timestamps.GetViewBetween(tsUtc.AddTicks(1), MaxUtc))
            {
                long v = (long)_volumes[ts] + deltaM3;
                if (v < 0 || v > CapacidadeMaximaM3) throw new ArgumentOutOfRangeException(nameof(deltaM3));
                futuros.Add((ts, (int)v));
            }
        }
        return (tsUtc, (int)volInstante, futuros);
    }

    internal int AplicarAjustePreparado((DateTime TsUtc, int VolInstante, List<(DateTime Ts, int Vol)> Futuros) plano)
    {
        _volumes[plano.TsUtc] = plano.VolInstante;
        _timestamps.Add(plano.TsUtc);
        foreach (var (ts, vol) in plano.Futuros) _volumes[ts] = vol;
        return plano.VolInstante;
    }

    public int AplicarAjusteAPartirDe(DateTime instante, int deltaM3) => AplicarAjustePreparado(PrepararAjusteAPartirDe(instante, deltaM3));
}
