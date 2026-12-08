namespace Solucao;

// Código legado procedural com estado estático global e sem extensibilidade OO
public class AvaliadorBolsas
{
    public static List<string> UltimasRegrasGlobais = new();

    public double CalcularValorComDesconto(
        string nome,
        double media,
        double renda,
        int irmaos,
        bool olimpiada,
        double mensalidade)
    {
        double desc = 0;
        if (media >= 9.5) { desc += 50; UltimasRegrasGlobais.Add("merito"); }
        else if (media >= 8.5) { desc += 30; UltimasRegrasGlobais.Add("merito"); }
        if (renda <= 1500) { desc += 60; UltimasRegrasGlobais.Add("socio"); }
        if (irmaos > 0) { desc += irmaos * 10; UltimasRegrasGlobais.Add("irmao"); }
        if (olimpiada) { desc += 25; UltimasRegrasGlobais.Add("olimpiada"); }
        return mensalidade * (1.0 - desc / 100.0);
    }
}
