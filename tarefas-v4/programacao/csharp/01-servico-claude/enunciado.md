# Tarefa: bilheteria de um teatro — sala, fechamento e comandos (C#, 3 classes colaborando)

O diretório de trabalho tem `Solucao.csproj` (biblioteca .NET 10; não altere). Crie, no namespace
`Solucao`, três partes que colaboram: `SalaTeatro` (regras da sala) → `Fechamento` (relatório a
partir de um instantâneo das reservas) → `Bilheteria` (comandos de texto sobre a sala + fechamento).

## 1. `SalaTeatro`

```csharp
namespace Solucao;

public sealed class SalaTeatro
{
    public const int MaxPorCliente = 8;
    public const decimal PrecoFrente = 47.50m;   // fileiras A, B e C
    public const decimal PrecoDemais = 33.30m;   // demais fileiras
    public SalaTeatro(int fileiras, int assentosPorFileira);
    public int Livres { get; }
    public bool EstaLivre(string assento);
    public void Bloquear(string assento);
    public IReadOnlyList<string> Reservar(string cliente, int quantidade, bool preferirCentro = false);
    public void ReservarEspecificos(string cliente, IEnumerable<string> assentos);
    public int Cancelar(string cliente);
    public int Cancelar(string cliente, IEnumerable<string> assentos);
    public int Transferir(string de, string para, IEnumerable<string> assentos);
    public decimal ValorDe(string cliente);
    public IReadOnlyList<string> AssentosDe(string cliente);
    public int Bloqueados { get; }                 // assentos bloqueados
    public int Capacidade { get; }                 // fileiras * assentosPorFileira
    public static decimal ValorDos(IEnumerable<string> assentos);
    public IReadOnlyDictionary<string, IReadOnlyList<string>> Reservas();
}
```

## Regras

- Fileiras são letras maiúsculas a partir de `A` (a mais próxima do palco); assentos numerados
  de 1 a `assentosPorFileira`. Código de assento: letra + número sem zeros à esquerda (`"A1"`,
  `"C12"`). Construtor: `ArgumentOutOfRangeException` se `fileiras` não estiver entre 1 e 26
  ou `assentosPorFileira < 1`.
- Código inválido (formato errado, minúscula, `"A01"`, fileira ou número fora da sala, `null`)
  → `ArgumentException` (em todo método que recebe códigos).
- `cliente` nulo, vazio ou só espaços → `ArgumentException` (em todos os métodos que o recebem).
  Clientes são comparados **sem os espaços das pontas e sem diferenciar maiúsculas**, de forma
  independente da cultura atual (`" Ana "`, `"ANA"` e `"ana"` são o mesmo cliente).
- `Livres`: quantidade de assentos nem reservados nem bloqueados.
- `Bloquear(assento)`: o assento fica fora de uso (não está livre, não pode ser reservado e
  **interrompe** blocos contíguos). Já bloqueado → nada acontece; reservado →
  `InvalidOperationException`.
- **Limite**: um cliente pode ter no máximo `MaxPorCliente` (8) assentos ao mesmo tempo; uma
  reserva que passaria disso → `InvalidOperationException` (nada muda). Erros de argumento
  (`ArgumentException`/`ArgumentOutOfRangeException`) têm precedência sobre ele.
- `Reservar(cliente, quantidade)`: reserva `quantidade` assentos **contíguos na mesma fileira**,
  escolhendo a fileira mais próxima do palco que tenha um bloco possível (A antes de B...) e,
  nela, o bloco mais à esquerda (menores números) — ou, com `preferirCentro = true`, o bloco
  cujo centro fica mais perto do centro da fileira (empate → o mais à esquerda). Retorna os
  códigos em ordem crescente de número.
  `quantidade < 1` → `ArgumentOutOfRangeException`; não existe bloco possível →
  `InvalidOperationException` (nada muda).
- `ReservarEspecificos(cliente, assentos)`: reserva exatamente esses assentos, **tudo ou nada**:
  se algum código for inválido ou repetido na lista → `ArgumentException`; se algum já estiver
  reservado (por qualquer cliente) ou bloqueado → `InvalidOperationException`. Em erro, nada é
  reservado. Lista vazia → `ArgumentException`.
- `Cancelar(cliente)`: libera todos os assentos do cliente e retorna quantos eram (0 se nenhum).
- `Cancelar(cliente, assentos)`: libera só esses assentos, **tudo ou nada**, e retorna quantos.
  Lista vazia, código inválido ou repetido → `ArgumentException`; algum assento que não seja
  desse cliente → `InvalidOperationException`.
- `Transferir(de, para, assentos)`: passa esses assentos de `de` para `para`, **tudo ou nada**,
  e retorna quantos. `ArgumentException` (vêm antes de qualquer outro erro): cliente inválido,
  `de` e `para` sendo o mesmo cliente, lista vazia, código inválido ou repetido. Depois,
  `InvalidOperationException` se algum assento não for de `de`, ou se `para` passaria de
  `MaxPorCliente`. Em erro, nada muda.
- `ValorDe(cliente)`: soma dos preços dos assentos do cliente (`PrecoFrente` nas fileiras A–C,
  `PrecoDemais` nas outras); com **6 ou mais** assentos, desconto de 12,5% sobre a soma,
  arredondado a 2 casas **meio para cima** (`174,825` → `174,83`; atenção: `Math.Round` usa
  arredondamento bancário por padrão). Sem assentos → `0`.
- `AssentosDe(cliente)`: assentos do cliente ordenados por fileira e depois por **número**
  (`"A2"` antes de `"A10"`); lista vazia se nenhum. O retorno é uma cópia.

- `ValorDos(assentos)`: o mesmo cálculo de `ValorDe` para uma lista de códigos, validando só o
  **formato** (letra `A`–`Z` + número sem zero à esquerda; sem olhar o tamanho da sala) →
  `ArgumentException` se inválido; lista vazia → `0`. `ValorDe(c)` = `ValorDos(AssentosDe(c))`.
- `Reservas()`: instantâneo novo `{cliente: AssentosDe(cliente)}` só de clientes com assentos, com
  a chave = cliente **normalizado** (`Trim()` + `ToUpperInvariant()`), em ordem ordinal de chave.

## 2. `Fechamento` (classe estática) e `record LinhaFechamento(string Cliente, int Assentos, decimal Valor)`
- `PorCliente(IReadOnlyDictionary<string, IReadOnlyList<string>> reservas) -> IReadOnlyList<LinhaFechamento>`:
  uma linha por cliente com ao menos um assento, `Valor = SalaTeatro.ValorDos(...)`; ordem: valor
  decrescente, depois cliente (ordinal).
- `Ocupacao(int reservados, int capacidade, int bloqueados) -> decimal`: `100 * reservados /
  (capacidade - bloqueados)` com 1 casa, meio para cima; sem assentos úteis → `0`. Negativos ou
  `reservados + bloqueados > capacidade` → `ArgumentOutOfRangeException`.
- `Texto(IReadOnlyList<LinhaFechamento> linhas, decimal ocupacao) -> string`: uma linha
  `CLIENTE;N;0.00` por item, depois `TOTAL;<soma N>;<soma valores>` e `OCUPACAO;<0.0>%`, cada uma
  terminada em `"\n"`, números com `CultureInfo.InvariantCulture` (`"0.00"` e `"0.0"`).

## 3. `Bilheteria` e `record ResultadoComando(bool Ok, string Mensagem)`
```csharp
public sealed record ResultadoComando(bool Ok, string Mensagem);
public sealed class Bilheteria
{
    public Bilheteria(SalaTeatro sala);
    public ResultadoComando Executar(string linha);
    public IReadOnlyList<ResultadoComando> ExecutarTodos(IEnumerable<string> linhas);
    public string Fechar();
}
```
`Executar(linha)`: separa por brancos (comando e `CENTRO` sem diferenciar maiúsculas):

| comando | mensagem de sucesso |
|---|---|
| `RESERVAR <cliente> <n> [CENTRO]` | `OK A1 A2 A3` (códigos de `Reservar`, `CENTRO` = `preferirCentro`) |
| `ESPECIFICOS <cliente> <A1,B2>` | `OK <quantidade>` |
| `CANCELAR <cliente>` / `CANCELAR <cliente> <A1,B2>` | `OK <liberados>` |
| `TRANSFERIR <de> <para> <A1,B2>` | `OK <quantidade>` |
| `BLOQUEAR <assento>` | `OK` |
| `VALOR <cliente>` | `OK 142.50` (invariante, 2 casas) |
| `LIVRES` | `OK <Livres>` |

Listas separadas por vírgula (cada item vai como está). `<n>` só com dígitos. Comando desconhecido,
número errado de partes ou 4ª parte diferente de `CENTRO` (sem diferenciar maiúsculas) → `(false, "ERRO comando")`;
`ArgumentException` (inclui `ArgumentOutOfRangeException` e `<n>` inválido) → `(false, "ERRO argumento")`;
`InvalidOperationException` → `(false, "ERRO regra")`. `ExecutarTodos(linhas)`: executa em ordem,
pulando linhas vazias e as que começam com `#`. `Fechar()`: `Fechamento.Texto(PorCliente(sala.Reservas()),
Ocupacao(reservados, Capacidade, Bloqueados))`, com reservados = `Capacidade - Livres - Bloqueados`.

Os testes são xUnit e usam apenas essa API pública.
