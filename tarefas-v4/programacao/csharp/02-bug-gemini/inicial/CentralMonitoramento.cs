namespace Solucao;

public class CentralMonitoramento
{
    private readonly List<MonitorReservatorio> _reservatorios = new();

    public void AdicionarReservatorio(MonitorReservatorio monitor)
    {
        _reservatorios.Add(monitor);
    }

    public MonitorReservatorio ObterReservatorio(string nome)
    {
        var m = _reservatorios.FirstOrDefault(r => r.Nome == nome);
        if (m is null) throw new KeyNotFoundException("Não encontrado.");
        return m;
    }

    public void RegistrarLoteBacia(IEnumerable<(string NomeReservatorio, LeituraReservatorio Leitura)> entradas)
    {
        foreach (var (nome, leitura) in entradas)
        {
            var m = ObterReservatorio(nome);
            m.RegistrarLeitura(leitura.Timestamp, leitura.VolumeAtualM3);
        }
    }

    public int PurgarTodosAntesDe(DateTime limite)
    {
        return _reservatorios.Sum(m => m.PurgarAntesDe(limite));
    }

    public ResultadoTransferencia TransferirVolume(
        string origem,
        string destino,
        DateTime timestamp,
        int volumeTransferidoM3,
        string? chaveIdempotencia = null)
    {
        var monOrigem = ObterReservatorio(origem);
        var monDestino = ObterReservatorio(destino);
        int volOrigem = monOrigem.Serie.AplicarAjusteAPartirDe(timestamp, -volumeTransferidoM3);
        int volDestino = monDestino.Serie.AplicarAjusteAPartirDe(timestamp, volumeTransferidoM3);
        return new ResultadoTransferencia(monOrigem.Nome, monDestino.Nome, timestamp, volOrigem, volDestino, false);
    }

    public IReadOnlyList<MonitorReservatorio> RankearPorRisco()
    {
        return _reservatorios.OrderBy(m => m.ClassificarAlerta()).ToList();
    }

    public RelatorioBacia GerarRelatorio(NivelAlerta nivelMinimoAlerta = NivelAlerta.Atencao, double limiarCritico = 15.0)
    {
        var comLeituras = _reservatorios.Where(m => m.PossuiLeituras).ToList();
        double? pctMedio = comLeituras.Count == 0
            ? null
            : Math.Round(comLeituras.Average(m => m.PercentualAtual()), 2);

        var contagem = comLeituras
            .GroupBy(m => m.ClassificarAlerta())
            .ToDictionary(g => g.Key, g => g.Count());

        var alertas = comLeituras
            .Where(m => m.ClassificarAlerta() > nivelMinimoAlerta)
            .Select(m => new AlertaDespachado(
                m.Nome,
                m.ClassificarAlerta(),
                m.PercentualAtual(),
                m.CalcularTendencia(3),
                m.EstimarHorasAteNivelCritico(limiarCritico, 3)))
            .ToList();

        return new RelatorioBacia(_reservatorios.Count, comLeituras.Count, pctMedio, contagem, alertas);
    }

    public RelatorioBacia GerarRelatorioEm(DateTime instante, NivelAlerta nivelMinimoAlerta = NivelAlerta.Atencao, double limiarCritico = 15.0)
    {
        var comDados = _reservatorios.Where(m => m.Serie.ObterUltimasAte(instante, 1).Count > 0).ToList();
        double? pctMedio = comDados.Count == 0
            ? null
            : Math.Round(comDados.Average(m => m.PercentualEm(instante) ?? 0.0), 2);
        var contagem = comDados.GroupBy(m => m.ClassificarAlerta()).ToDictionary(g => g.Key, g => g.Count());
        var alertas = comDados
            .Where(m => m.ClassificarAlerta() >= nivelMinimoAlerta)
            .Select(m => new AlertaDespachado(
                m.Nome,
                m.ClassificarAlerta(),
                m.PercentualEm(instante) ?? 0.0,
                m.CalcularTendencia(3),
                m.EstimarHorasAteNivelCritico(limiarCritico, 3)))
            .ToList();
        return new RelatorioBacia(_reservatorios.Count, comDados.Count, pctMedio, contagem, alertas);
    }
}
