# Tarefa: refatorar a pontuação de modalidades esportivas para OO (C#)

O arquivo `Pontuacao.cs` (namespace `Solucao`; não altere `Solucao.csproj`) calcula os pontos de
uma partida com um `switch` sobre o nome da modalidade, monta a classificação de um
campeonato e gera o relatório de uma liga com várias modalidades a partir de linhas de texto. Para cada modalidade nova é preciso mexer no `switch`. **Refatore para um desenho
orientado a objetos** (padrão *Strategy*), mantendo a classe estática `Pontuacao` funcionando
**exatamente** como hoje (mesmos resultados e mesmos **tipos** de exceção, na mesma ordem de
verificação), agora delegando para o novo desenho.

## Tipos exigidos (namespace `Solucao`)

```csharp
public interface IRegraPontuacao
{
    string Modalidade { get; }    // nome em minúsculas: "futebol", "volei", "basquete", "handebol"
    int PontosMaximos { get; }    // máximo de pontos de um time numa partida (futebol/vôlei/handebol 3, basquete 2)
    (int Mandante, int Visitante) Pontos(int placarMandante, int placarVisitante);
}

public sealed class RegraFutebol : IRegraPontuacao { ... }
public sealed class RegraVolei : IRegraPontuacao { ... }
public sealed class RegraBasquete : IRegraPontuacao { ... }
public sealed class RegraHandebol : IRegraPontuacao { ... }

public sealed class CatalogoRegras
{
    public static CatalogoRegras Padrao();            // catálogo NOVO a cada chamada, com as 4 regras
    public CatalogoRegras();                          // catálogo vazio
    public void Registrar(IRegraPontuacao regra);
    public IRegraPontuacao Obter(string modalidade);
}

public sealed class Campeonato
{
    public Campeonato(IRegraPontuacao regra);
    public void RegistrarPartida(string mandante, int placarMandante, int placarVisitante, string visitante);
    public IReadOnlyList<string> Classificacao();
    public int Aproveitamento(string time);
}

public sealed record Partida(string Modalidade, string Mandante, int PlacarMandante, int PlacarVisitante, string Visitante);

public static class LeitorPartidas
{
    public static (IReadOnlyList<(int Linha, Partida Partida)> Partidas, IReadOnlyList<int> Invalidas) Ler(IEnumerable<string> linhas);
}

public sealed class Liga
{
    public Liga(CatalogoRegras catalogo);
    public IReadOnlyList<string> Modalidades { get; }
    public void Registrar(Partida partida);
    public Campeonato Campeonato(string modalidade);
}

public static class RelatorioLiga
{
    public static IReadOnlyList<string> Gerar(IEnumerable<string> linhas, CatalogoRegras catalogo);
}
```

## Regras

- Cada `Regra*.Pontos` aplica as regras atuais da sua modalidade (veja o código original —
  atenção à goleada do handebol: diferença de 10 ou mais vale 3 pontos) e
  lança `ArgumentOutOfRangeException` se algum placar for negativo (antes das demais
  validações), e `ArgumentException` nos placares inválidos da modalidade (vôlei fora de
  3×0..2, empate no basquete).
- `CatalogoRegras.Obter`: busca **sem diferenciar maiúsculas/minúsculas**; modalidade
  desconhecida → `ArgumentException`. `Registrar`: `ArgumentException` se já houver regra com a
  mesma modalidade (sem diferenciar maiúsculas/minúsculas); `ArgumentNullException` se `null`.
  Qualquer implementação de `IRegraPontuacao` pode ser registrada.
- `Campeonato` usa **apenas** a regra recebida (qualquer `IRegraPontuacao`).
  `RegistrarPartida` faz as mesmas validações do original, na mesma ordem: primeiro a regra
  (propaga as exceções dela), depois os nomes (sem espaços nas pontas; nulo/vazio ou o mesmo time
  dos dois lados → `ArgumentException`); em qualquer erro não registra nada.
  `Classificacao()` devolve as linhas `"<time>: <pontos>"` no mesmo formato e ordem de
  `Pontuacao.Classificacao`: pontos desc, **vitórias** desc (vitória = recebeu mais pontos que o
  adversário na partida, para qualquer regra), **saldo** (placar pró − contra) desc, **placar
  pró** desc, nome ordinal; times com 0 ponto aparecem. Times são comparados **sem diferenciar
  maiúsculas** (ordinal; `"alfa"` e `"Alfa"` são o mesmo time, inclusive na checagem "mesmo time
  dos dois lados") e aparecem com a grafia da **primeira** partida em que o time entrou.
- `Campeonato.Aproveitamento(time)`: `100 * pontos / (jogos * regra.PontosMaximos)` em
  porcentagem inteira, arredondada **meio para cima** (3 pontos em 8 jogos de futebol = 12,5 →
  `13`); `time` procurado como acima; nulo/vazio ou que não jogou → `ArgumentException`.
- `LeitorPartidas.Ler`: só o **formato** das linhas `"modalidade;mandante;placar;placar;visitante"`
  (como no `Relatorio` original): ignora linhas vazias/só espaços e as que começam com `#` (após
  `Trim`); campos sem espaços nas pontas; modalidade em minúsculas (`ToLowerInvariant`); placares só
  com dígitos (`NumberStyles.None`). Devolve as partidas com o número da linha (1-based) e os números
  das linhas sem 5 campos ou com placar inválido (nomes e regras **não** são checados aqui).
- `Liga`: um `Campeonato` por modalidade (minúsculas, regra obtida do catálogo na primeira partida).
  `Registrar` propaga as exceções do catálogo/regra/campeonato e, em erro, nada muda (a modalidade
  nem passa a existir). `Modalidades`: em minúsculas, as que têm partida, em ordem ordinal. `Campeonato(m)`: busca
  sem diferenciar maiúsculas (com `Trim`); inexistente → `KeyNotFoundException`.
- `RelatorioLiga.Gerar(linhas, catalogo)`: as mesmas linhas do `Pontuacao.Relatorio` original, para
  qualquer catálogo: lê com `LeitorPartidas`, registra numa `Liga` (linha cujo registro lança
  `ArgumentException` é inválida); para cada modalidade, `"== m =="`, a classificação e
  `"lider: <time> (<aproveitamento>%)"`; no fim, se houver, `"invalidas: 3, 7"` (números em ordem).
- `Pontuacao.Calcular`, `Pontuacao.MaximoPorPartida`, `Pontuacao.Classificacao`,
  `Pontuacao.Aproveitamento` e `Pontuacao.Relatorio` mantêm as assinaturas e o comportamento
  (inclusive: placar negativo com modalidade desconhecida → `ArgumentOutOfRangeException`);
  `Relatorio` delega para `RelatorioLiga.Gerar(linhas, CatalogoRegras.Padrao())`.

Os testes são xUnit e usam só a API pública (podem definir suas próprias regras implementando
`IRegraPontuacao`).
