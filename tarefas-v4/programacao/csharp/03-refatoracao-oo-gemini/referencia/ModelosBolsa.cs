using System.Text;

namespace Solucao;

public enum PoliticaCombinacao { MaiorDesconto, SomaComTeto, CascataComTeto }

public enum CategoriaBolsa { Academica, Social, Familiar, Institucional }

public record Candidato(
    string Nome,
    decimal MediaAcademica,
    decimal RendaPerCapita,
    int IrmaosMatriculados,
    bool MedalhistaOlimpiada);

public record DescontoAplicado(string NomeRegra, decimal Percentual);

public record ElegibilidadeRegra(
    string NomeNormalizado,
    CategoriaBolsa Categoria,
    bool Exclusiva,
    decimal Percentual);

public record ResultadoAvaliacao(
    string NomeCandidato,
    decimal MensalidadeBase,
    decimal PercentualTotal,
    decimal ValorFinal,
    IReadOnlyList<DescontoAplicado> RegrasAplicadas);

public record AlocacaoCandidato(
    ResultadoAvaliacao Avaliacao,
    bool Concedida,
    decimal DescontoConcedido,
    decimal ValorCobrado);

public record ResultadoOrcamento(
    decimal OrcamentoTotal,
    decimal OrcamentoConsumido,
    decimal OrcamentoRestante,
    int Concedidas,
    int Recusadas,
    IReadOnlyList<AlocacaoCandidato> Alocacoes);

public static class NormalizadorBolsa
{
    public static string NormalizarNome(string texto)
    {
        if (string.IsNullOrWhiteSpace(texto))
            throw new ArgumentException("Nome não pode ser nulo ou vazio.", nameof(texto));
        string nfc = texto.Normalize(NormalizationForm.FormC);
        return string.Join(' ', nfc.Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries));
    }

    public static Candidato ValidarCandidato(Candidato candidato)
    {
        ArgumentNullException.ThrowIfNull(candidato);
        string nome = NormalizarNome(candidato.Nome);
        if (candidato.MediaAcademica < 0m || candidato.MediaAcademica > 10m)
            throw new ArgumentOutOfRangeException(nameof(candidato), "MediaAcademica deve estar entre 0 e 10.");
        if (candidato.RendaPerCapita < 0m)
            throw new ArgumentOutOfRangeException(nameof(candidato), "RendaPerCapita deve ser >= 0.");
        if (candidato.IrmaosMatriculados < 0)
            throw new ArgumentOutOfRangeException(nameof(candidato), "IrmaosMatriculados deve ser >= 0.");
        return candidato with { Nome = nome };
    }
}
