namespace Solucao;

public class ServicoDeReservas
{
    private static readonly IReadOnlyDictionary<string, int> Vazio = new Dictionary<string, int>();


    private sealed record LoteRegistrado(IReadOnlyList<OperacaoReserva> Operacoes, AuditoriaReserva Auditoria);

    private readonly Dictionary<string, LoteRegistrado> _lotes = new(StringComparer.Ordinal);
    private Estoque _estoque;
    private Dictionary<string, IReadOnlyDictionary<string, int>> _ativas;

    public ServicoDeReservas(IReadOnlyDictionary<string, int> estoqueInicial)
        : this(new Estoque(estoqueInicial), new(StringComparer.Ordinal))
    {
    }

    private ServicoDeReservas(Estoque estoque, Dictionary<string, IReadOnlyDictionary<string, int>> ativas)
    {
        _estoque = estoque;
        _ativas = ativas;
    }

    public long Revisao { get; private set; }

    public int Saldo(string sku) => _estoque.Saldo(sku);

    public bool Reservar(string codigo, IReadOnlyDictionary<string, int> itens) =>
        !_ativas.ContainsKey(codigo) && Registrar(codigo, Vazio, itens);

    public bool Alterar(string codigo, IReadOnlyDictionary<string, int> itens) =>
        _ativas.TryGetValue(codigo, out var anterior) && Registrar(codigo, anterior, itens);

    private bool Registrar(string codigo, IReadOnlyDictionary<string, int> anterior,
                           IReadOnlyDictionary<string, int> itens)
    {
        if (itens.Count == 0)
            return false;

        var copia = new Dictionary<string, int>(itens, StringComparer.Ordinal);
        if (!_estoque.Trocar(anterior, copia))
            return false;

        _ativas[codigo] = copia;
        Revisao++;
        return true;
    }

    public bool Cancelar(string codigo)
    {
        if (!_ativas.TryGetValue(codigo, out var itens) || !_estoque.Trocar(itens, Vazio))
            return false;

        return Confirmar(codigo);
    }

    public bool Confirmar(string codigo)
    {
        if (!_ativas.Remove(codigo))
            return false;
        Revisao++;
        return true;
    }

    public IReadOnlyList<LinhaEstoque> Resumo() => RelatorioReservas.Gerar(_estoque, _ativas.Values);

    private ServicoDeReservas CopiaProvisoria()
    {
        // Os mapas aceitos são internos e sempre substituídos por inteiro.
        var reservas = new Dictionary<string, IReadOnlyDictionary<string, int>>(
            _ativas, StringComparer.Ordinal);
        return new ServicoDeReservas(_estoque.Copiar(), reservas) { Revisao = Revisao };
    }

    private void Publicar(ServicoDeReservas provisoria)
    {
        _estoque = provisoria._estoque;
        _ativas = provisoria._ativas;
        Revisao = provisoria.Revisao;
    }

    public int? ExecutarLote(IReadOnlyList<OperacaoReserva> operacoes)
    {
        var provisoria = CopiaProvisoria();
        var falha = LoteReservas.PrimeiraFalha(operacoes, provisoria.Executar);
        if (falha is null)
            Publicar(provisoria);
        return falha;
    }

    public AuditoriaReserva ExecutarLoteAuditado(
        IReadOnlyList<OperacaoReserva> operacoes, bool simular = false)
    {
        var provisoria = CopiaProvisoria();
        var antes = Resumo();
        var anterior = antes;
        var passos = new List<PassoReserva>();

        bool Registrar(OperacaoReserva operacao)
        {
            if (!provisoria.Executar(operacao))
                return false;

            var atual = provisoria.Resumo();
            var diferencas = RelatorioReservas.Comparar(anterior, atual);
            passos.Add(new PassoReserva(passos.Count, operacao.Tipo, operacao.Codigo, diferencas));
            anterior = atual;
            return true;
        }

        var falha = LoteReservas.PrimeiraFalha(operacoes, Registrar);
        var auditoria = LoteReservas.GerarAuditoria(falha, antes, anterior, passos.AsReadOnly());
        if (falha is null && !simular)
            Publicar(provisoria);

        return auditoria;
    }


    public AuditoriaReserva ExecutarLoteComChave(
        string chave, IReadOnlyList<OperacaoReserva> operacoes, long? revisaoEsperada = null)
    {
        if (string.IsNullOrEmpty(chave))
            throw new ArgumentException("Chave vazia.", nameof(chave));

        _lotes.TryGetValue(chave, out var anterior);
        if (LoteReservas.ValidarReenvio(anterior?.Operacoes, operacoes, revisaoEsperada, Revisao))
            return anterior!.Auditoria;

        var entrada = LoteReservas.Fotografar(operacoes);
        var auditoria = ExecutarLoteAuditado(entrada);
        if (auditoria.Falha is null)
            _lotes.Add(chave, new LoteRegistrado(entrada, auditoria));

        return auditoria;
    }

    private bool Executar(OperacaoReserva operacao) => operacao.Tipo switch
    {
        "reservar" => Reservar(operacao.Codigo, operacao.Itens!),
        "alterar" => Alterar(operacao.Codigo, operacao.Itens!),
        "cancelar" => Cancelar(operacao.Codigo),
        "confirmar" => Confirmar(operacao.Codigo),
        _ => false,
    };
}
