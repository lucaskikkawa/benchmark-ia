namespace Solucao;

public class ReservaServico
{
    private readonly record struct PayloadIdempotencia(
        string Cliente, int Pessoas, DateTime Inicio, TimeSpan Duracao, bool PrefereAreaExterna, bool ExigirAreaExterna);

    private readonly AgendaMesas _agenda;
    private readonly PrecificadorReserva _precificador;
    private readonly Dictionary<Guid, Reserva> _reservas = [];
    private readonly Dictionary<string, (Guid ReservaId, PayloadIdempotencia Payload)> _idempotencia = new(StringComparer.Ordinal);
    public ReservaServico(TimeSpan? intervaloLimpeza = null, PoliticaTarifaria? politica = null)
    {
        _agenda = new AgendaMesas(intervaloLimpeza);
        _precificador = new PrecificadorReserva(politica);
    }

    public void AdicionarMesa(string codigo, int capacidade, bool areaExterna = false) =>
        _agenda.RegistrarMesa(ValidadorReserva.ValidarMesa(codigo, capacidade, areaExterna));

    public Reserva CriarReserva(SolicitacaoReserva solicitacao) => CriarReservaInterna(solicitacao, out _, out _);

    private Reserva CriarReservaInterna(SolicitacaoReserva solicitacao, out bool criadaNova, out string? chaveRegistrada)
    {
        criadaNova = false; chaveRegistrada = null;
        var norm = ValidadorReserva.NormalizarSolicitacao(solicitacao);
        var payload = new PayloadIdempotencia(norm.Cliente, norm.Pessoas, norm.Inicio, norm.Duracao, norm.PrefereAreaExterna, norm.ExigirAreaExterna);
        if (norm.ChaveIdempotencia is not null && _idempotencia.TryGetValue(norm.ChaveIdempotencia, out var existente))
            return existente.Payload == payload ? _reservas[existente.ReservaId]
                : throw new InvalidOperationException($"Chave '{norm.ChaveIdempotencia}' já usada com outro payload.");

        var mesa = _agenda.SelecionarMesa(norm.Pessoas, norm.Inicio, norm.Fim, norm.PrefereAreaExterna, norm.ExigirAreaExterna);
        var tarifa = _precificador.CalcularTarifa(norm, mesa);
        var reserva = new Reserva(Guid.NewGuid(), mesa.Codigo, norm.Cliente, norm.Pessoas, norm.Inicio, norm.Duracao, StatusReserva.Confirmada, tarifa.ValorFinal);
        _agenda.AlocarSlot(reserva.CodigoMesa, reserva.Id, norm.Inicio, norm.Fim);
        _reservas[reserva.Id] = reserva;
        criadaNova = true;
        if (norm.ChaveIdempotencia is not null) { _idempotencia[norm.ChaveIdempotencia] = (reserva.Id, payload); chaveRegistrada = norm.ChaveIdempotencia; }
        return reserva;
    }

    public IReadOnlyList<Reserva> CriarReservasEmLote(IEnumerable<SolicitacaoReserva> solicitacoes)
    {
        ArgumentNullException.ThrowIfNull(solicitacoes);
        List<Reserva> resultados = [], novasCriadas = [];
        List<string> novasChaves = [];
        try
        {
            foreach (var item in solicitacoes)
            {
                if (item is null) throw new ArgumentException("Solicitação nula no lote.", nameof(solicitacoes));
                var res = CriarReservaInterna(item, out bool criadaNova, out string? chave);
                if (criadaNova) novasCriadas.Add(res);
                if (chave is not null) novasChaves.Add(chave);
                resultados.Add(res);
            }
        }
        catch { foreach (var r in novasCriadas) { _reservas.Remove(r.Id); _agenda.RemoverSlot(r.CodigoMesa, r.Id, r.Inicio, r.Inicio + r.Duracao); } foreach (var k in novasChaves) _idempotencia.Remove(k); throw; }
        return resultados.AsReadOnly();
    }

    private Reserva ObterReserva(Guid id) => _reservas.TryGetValue(id, out var r) ? r : throw new KeyNotFoundException($"Reserva '{id}' não encontrada.");

    private Reserva AtualizarSlot(Reserva antiga, Reserva nova)
    { _agenda.RemoverSlot(antiga.CodigoMesa, antiga.Id, antiga.Inicio, antiga.Inicio + antiga.Duracao); _agenda.AlocarSlot(nova.CodigoMesa, nova.Id, nova.Inicio, nova.Inicio + nova.Duracao); return _reservas[nova.Id] = nova; }

    private decimal RecalcularValor(Reserva r, Mesa mesa, DateTime inicio, TimeSpan duracao) =>
        _precificador.CalcularTarifa(new(r.Cliente, r.Pessoas, inicio, inicio + duracao, duracao, false, false, null), mesa).ValorFinal;

    public Reserva ConfirmarCheckIn(Guid reservaId)
    {
        var r = ObterReserva(reservaId);
        return r.Status == StatusReserva.Confirmada ? _reservas[reservaId] = r with { Status = StatusReserva.CheckInRealizado }
            : throw new InvalidOperationException("Check-in exige Confirmada.");
    }

    public Reserva EncerrarReserva(Guid reservaId, DateTime horarioSaida)
    {
        ValidadorReserva.ValidarSemFuso(horarioSaida, nameof(horarioSaida));
        var r = ObterReserva(reservaId);
        if (r.Status != StatusReserva.CheckInRealizado) throw new InvalidOperationException("Encerramento exige CheckInRealizado.");
        if (horarioSaida <= r.Inicio) throw new ArgumentOutOfRangeException(nameof(horarioSaida));
        if (!_agenda.MesaEstaLivre(r.CodigoMesa, r.Inicio, horarioSaida, r.Id)) throw new SemMesaDisponivelException("Conflito com outra reserva.");
        var novaDuracao = horarioSaida - r.Inicio;
        return AtualizarSlot(r, r with { Duracao = novaDuracao, Status = StatusReserva.Concluida, ValorFinal = RecalcularValor(r, _agenda.ObterMesa(r.CodigoMesa), r.Inicio, novaDuracao) });
    }

    public Reserva CancelarReserva(Guid reservaId, DateTime? horarioCancelamento = null)
    {
        if (horarioCancelamento.HasValue) ValidadorReserva.ValidarSemFuso(horarioCancelamento.Value, nameof(horarioCancelamento));
        var r = ObterReserva(reservaId);
        if (r.Status != StatusReserva.Confirmada) throw new InvalidOperationException("Somente Confirmada pode ser cancelada.");
        decimal multa = horarioCancelamento.HasValue ? _precificador.CalcularMultaCancelamento(r.ValorFinal, r.Inicio, horarioCancelamento.Value) : 0.00m;
        _agenda.RemoverSlot(r.CodigoMesa, r.Id, r.Inicio, r.Inicio + r.Duracao);
        return _reservas[reservaId] = r with { Status = StatusReserva.Cancelada, MultaCancelamento = multa };
    }

    public Reserva ReagendarReserva(Guid reservaId, DateTime novoInicio, TimeSpan novaDuracao)
    {
        ValidadorReserva.ValidarSemFuso(novoInicio, nameof(novoInicio));
        if (novaDuracao <= TimeSpan.Zero) throw new ArgumentOutOfRangeException(nameof(novaDuracao));
        var r = ObterReserva(reservaId);
        if (r.Status != StatusReserva.Confirmada) throw new InvalidOperationException("Somente Confirmada pode ser reagendada.");
        var novoFim = novoInicio + novaDuracao;
        var mesaAtual = _agenda.ObterMesa(r.CodigoMesa);
        var mesa = _agenda.MesaEstaLivre(r.CodigoMesa, novoInicio, novoFim, r.Id)
            ? mesaAtual : _agenda.SelecionarMesa(r.Pessoas, novoInicio, novoFim, prefereAreaExterna: mesaAtual.AreaExterna, ignorarReservaId: r.Id);
        return AtualizarSlot(r, r with { CodigoMesa = mesa.Codigo, Inicio = novoInicio, Duracao = novaDuracao, ValorFinal = RecalcularValor(r, mesa, novoInicio, novaDuracao) });
    }

    public IReadOnlyList<Reserva> ListarReservas(string? codigoMesa = null, bool incluirCanceladas = false)
    {
        if (codigoMesa is not null && string.IsNullOrWhiteSpace(codigoMesa)) return Array.Empty<Reserva>();
        string? filtro = codigoMesa is null ? null : ValidadorReserva.NormalizarCodigo(codigoMesa);
        return _reservas.Values
            .Where(r => (filtro is null || string.Equals(r.CodigoMesa, filtro, StringComparison.Ordinal)) && (incluirCanceladas || r.Status != StatusReserva.Cancelada))
            .OrderBy(r => r.Inicio).ThenBy(r => r.CodigoMesa, StringComparer.Ordinal).ThenBy(r => r.Status).ThenBy(r => r.Id)
            .ToList().AsReadOnly();
    }

    public double CalcularTaxaOcupacao(DateTime inicioJanela, DateTime fimJanela) =>
        _precificador.CalcularTaxaOcupacao(_agenda.TotalMesas, _reservas.Values, inicioJanela, fimJanela);

    public ResumoFaturamento CalcularFaturamento(DateTime inicioJanela, DateTime fimJanela) =>
        _precificador.CalcularFaturamento(_reservas.Values, inicioJanela, fimJanela);

    public IReadOnlyList<Reserva> BloquearMesa(string codigoMesa, DateTime inicio, DateTime fim, bool realocarConfirmadas = false)
    {
        string cod = ValidadorReserva.NormalizarCodigo(codigoMesa);
        var conflitantes = _agenda.ObterReservasConflitantes(cod, inicio, fim);
        if (conflitantes.Count == 0) { _agenda.BloquearJanela(cod, inicio, fim); return Array.Empty<Reserva>(); }
        if (!realocarConfirmadas) throw new InvalidOperationException("Existem reservas conflitantes na janela de bloqueio.");
        var originais = conflitantes.Select(id => _reservas[id]).ToList();
        if (originais.Any(r => r.Status != StatusReserva.Confirmada))
            throw new InvalidOperationException("Somente reservas confirmadas podem ser realocadas ao bloquear a mesa.");
        var mesaOrig = _agenda.ObterMesa(cod);
        List<(Reserva Antiga, Reserva Nova)> aplicadas = [];
        try
        {
            foreach (var r in originais)
            {
                var rFim = r.Inicio + r.Duracao;
                var destino = _agenda.SelecionarMesa(r.Pessoas, r.Inicio, rFim, prefereAreaExterna: mesaOrig.AreaExterna, excluirCodigoMesa: cod);
                var nova = r with { CodigoMesa = destino.Codigo, ValorFinal = RecalcularValor(r, destino, r.Inicio, r.Duracao) };
                AtualizarSlot(r, nova);
                aplicadas.Add((r, nova));
            }
            _agenda.BloquearJanela(cod, inicio, fim);
            return aplicadas.Select(x => x.Nova).ToList().AsReadOnly();
        }
        catch
        {
            for (int i = aplicadas.Count - 1; i >= 0; i--) AtualizarSlot(aplicadas[i].Nova, aplicadas[i].Antiga);
            throw;
        }
    }

    public bool DesbloquearMesa(string codigoMesa, DateTime inicio, DateTime fim) =>
        _agenda.RemoverBloqueio(ValidadorReserva.NormalizarCodigo(codigoMesa), inicio, fim);
}
