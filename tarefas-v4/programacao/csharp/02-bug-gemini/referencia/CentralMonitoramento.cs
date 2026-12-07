using System.Collections.ObjectModel;

namespace Solucao;

public class CentralMonitoramento
{
    private readonly Dictionary<string, MonitorReservatorio> _reservatorios = new(StringComparer.OrdinalIgnoreCase);
    private readonly Dictionary<string, ((string Origem, string Destino, DateTime TsUtc, int Volume) Payload, ResultadoTransferencia Resultado)> _transferencias = new(StringComparer.Ordinal);

    public void AdicionarReservatorio(MonitorReservatorio monitor)
    {
        ArgumentNullException.ThrowIfNull(monitor);
        if (!_reservatorios.TryAdd(monitor.Nome, monitor)) throw new InvalidOperationException($"Reservatório '{monitor.Nome}' já cadastrado.");
    }

    public MonitorReservatorio ObterReservatorio(string nome)
    {
        var norm = SerieLeituras.NormalizarTexto(nome);
        return _reservatorios.TryGetValue(norm, out var monitor) ? monitor : throw new KeyNotFoundException($"Reservatório '{norm}' não encontrado.");
    }

    public void RegistrarLoteBacia(IEnumerable<(string NomeReservatorio, LeituraReservatorio Leitura)> entradas)
    {
        ArgumentNullException.ThrowIfNull(entradas);
        var validadas = new List<(MonitorReservatorio Monitor, LeituraReservatorio Leitura)>();
        foreach (var (nome, leitura) in entradas)
        {
            var monitor = ObterReservatorio(nome);
            if (leitura is null) throw new ArgumentException("Leitura nula.", nameof(entradas));
            if (leitura.VolumeAtualM3 < 0 || leitura.VolumeAtualM3 > monitor.CapacidadeMaximaM3) throw new ArgumentOutOfRangeException(nameof(entradas));
            validadas.Add((monitor, leitura));
        }
        foreach (var (monitor, leitura) in validadas) monitor.RegistrarLeitura(leitura.Timestamp, leitura.VolumeAtualM3);
    }

    public int PurgarTodosAntesDe(DateTime limite) => _reservatorios.Values.Sum(m => m.PurgarAntesDe(limite));

    public ResultadoTransferencia TransferirVolume(string origem, string destino, DateTime timestamp, int volumeTransferidoM3, string? chaveIdempotencia = null)
    {
        var origemNorm = SerieLeituras.NormalizarTexto(origem);
        var destinoNorm = SerieLeituras.NormalizarTexto(destino);
        string? chaveNorm = chaveIdempotencia is null ? null : SerieLeituras.NormalizarTexto(chaveIdempotencia);
        if (volumeTransferidoM3 <= 0) throw new ArgumentOutOfRangeException(nameof(volumeTransferidoM3));
        var monOrigem = ObterReservatorio(origemNorm);
        var monDestino = ObterReservatorio(destinoNorm);
        if (ReferenceEquals(monOrigem, monDestino)) throw new ArgumentException("Origem e destino devem ser distintos.");
        var tsUtc = SerieLeituras.NormalizarUtc(timestamp);
        var payload = (monOrigem.Nome, monDestino.Nome, tsUtc, volumeTransferidoM3);
        if (chaveNorm is not null && _transferencias.TryGetValue(chaveNorm, out var registro))
        {
            if (registro.Payload != payload) throw new InvalidOperationException("Chave reutilizada com payload divergente.");
            return registro.Resultado with { Reprocessado = true };
        }
        if (monOrigem.Serie.ObterUltimasAte(tsUtc, 1).Count == 0 || monDestino.Serie.ObterUltimasAte(tsUtc, 1).Count == 0)
            throw new InvalidOperationException("Origem e destino devem possuir leitura até o instante.");
        var planoOrigem = monOrigem.Serie.PrepararAjusteAPartirDe(tsUtc, -volumeTransferidoM3);
        var planoDestino = monDestino.Serie.PrepararAjusteAPartirDe(tsUtc, volumeTransferidoM3);
        int volOrigem = monOrigem.Serie.AplicarAjustePreparado(planoOrigem);
        int volDestino = monDestino.Serie.AplicarAjustePreparado(planoDestino);
        var res = new ResultadoTransferencia(monOrigem.Nome, monDestino.Nome, tsUtc, volOrigem, volDestino, false);
        if (chaveNorm is not null) _transferencias[chaveNorm] = (payload, res);
        return res;
    }

    private static int Gravidade(TendenciaNivel t) => t switch { TendenciaNivel.Caindo => 0, TendenciaNivel.Estavel => 1, TendenciaNivel.Subindo => 2, _ => 3 };

    public IReadOnlyList<MonitorReservatorio> RankearPorRisco() =>
        _reservatorios.Values
            .OrderBy(m => m.PossuiLeituras ? 0 : 1)
            .ThenByDescending(m => m.PossuiLeituras ? m.ClassificarAlerta() : NivelAlerta.Normal)
            .ThenBy(m => m.PossuiLeituras ? m.PercentualAtual() : 0.0)
            .ThenBy(m => m.PossuiLeituras ? Gravidade(m.CalcularTendencia(3)) : 0)
            .ThenBy(m => m.Nome, StringComparer.Ordinal)
            .ToList().AsReadOnly();

    public RelatorioBacia GerarRelatorio(NivelAlerta nivelMinimoAlerta = NivelAlerta.Atencao, double limiarCritico = 15.0) => GerarRelatorioInterno(null, nivelMinimoAlerta, limiarCritico);
    public RelatorioBacia GerarRelatorioEm(DateTime instante, NivelAlerta nivelMinimoAlerta = NivelAlerta.Atencao, double limiarCritico = 15.0) => GerarRelatorioInterno(instante, nivelMinimoAlerta, limiarCritico);

    private RelatorioBacia GerarRelatorioInterno(DateTime? instante, NivelAlerta nivelMinimoAlerta, double limiarCritico)
    {
        if (!double.IsFinite(limiarCritico) || limiarCritico < 0.0 || limiarCritico > 100.0) throw new ArgumentOutOfRangeException(nameof(limiarCritico));
        var contagem = new Dictionary<NivelAlerta, int> { [NivelAlerta.Normal] = 0, [NivelAlerta.Atencao] = 0, [NivelAlerta.Critico] = 0, [NivelAlerta.Emergencia] = 0 };
        var avaliados = new List<(MonitorReservatorio Monitor, int VolumeAtual, NivelAlerta Nivel, double Pct, TendenciaNivel Tendencia, double? Horas)>();
        foreach (var monitor in _reservatorios.Values)
        {
            var fatia = instante.HasValue ? monitor.Serie.ObterUltimasAte(instante.Value, 3) : monitor.Serie.ObterUltimas(3);
            if (fatia.Count == 0) continue;
            var ultima = fatia[^1];
            double pct = (double)Math.Round((decimal)ultima.VolumeAtualM3 * 100m / monitor.CapacidadeMaximaM3, 2, MidpointRounding.AwayFromZero);
            avaliados.Add((monitor, ultima.VolumeAtualM3, monitor.AlertaDaFatia(fatia), pct, monitor.TendenciaDaFatia(fatia), monitor.EstimarDaFatia(fatia, limiarCritico)));
        }
        avaliados.Sort((a, b) =>
        {
            int c = b.Nivel.CompareTo(a.Nivel);
            if (c != 0) return c;
            c = a.Pct.CompareTo(b.Pct);
            if (c != 0) return c;
            c = Gravidade(a.Tendencia).CompareTo(Gravidade(b.Tendencia));
            return c != 0 ? c : StringComparer.Ordinal.Compare(a.Monitor.Nome, b.Monitor.Nome);
        });
        var alertas = new List<AlertaDespachado>();
        long somaVolumes = 0, somaCapacidades = 0;
        foreach (var item in avaliados)
        {
            somaVolumes += item.VolumeAtual; somaCapacidades += item.Monitor.CapacidadeMaximaM3; contagem[item.Nivel]++;
            if (item.Nivel >= nivelMinimoAlerta) alertas.Add(new AlertaDespachado(item.Monitor.Nome, item.Nivel, item.Pct, item.Tendencia, item.Horas));
        }
        double? pctMedio = avaliados.Count == 0 ? null : (double)Math.Round((decimal)somaVolumes * 100m / somaCapacidades, 2, MidpointRounding.AwayFromZero);
        return new RelatorioBacia(_reservatorios.Count, avaliados.Count, pctMedio, new ReadOnlyDictionary<NivelAlerta, int>(contagem), alertas.AsReadOnly());
    }
}
