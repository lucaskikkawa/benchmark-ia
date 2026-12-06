# Tarefa: serviço de reserva de assentos de um teatro (C#)

O diretório de trabalho tem `Solucao.csproj` (biblioteca .NET 10; não altere). Crie o(s)
arquivo(s) `.cs` com a classe abaixo, no namespace `Solucao`:

```csharp
namespace Solucao;

public sealed class SalaTeatro
{
    public SalaTeatro(int fileiras, int assentosPorFileira);
    public int Livres { get; }
    public bool EstaLivre(string assento);
    public IReadOnlyList<string> Reservar(string cliente, int quantidade);
    public void ReservarEspecificos(string cliente, IEnumerable<string> assentos);
    public int Cancelar(string cliente);
    public IReadOnlyList<string> AssentosDe(string cliente);
}
```

## Regras

- Fileiras são letras maiúsculas a partir de `A` (a mais próxima do palco); assentos numerados
  de 1 a `assentosPorFileira`. Código de assento: letra + número sem zeros à esquerda (`"A1"`,
  `"C12"`). Construtor: `ArgumentOutOfRangeException` se `fileiras` não estiver entre 1 e 26
  ou `assentosPorFileira < 1`.
- Código inválido (formato errado, minúscula, `"A01"`, fileira ou número fora da sala, `null`)
  → `ArgumentException` (em `EstaLivre` e `ReservarEspecificos`).
- `cliente` nulo, vazio ou só espaços → `ArgumentException` (em todos os métodos que o recebem).
  Clientes são comparados exatamente como recebidos.
- `Livres`: quantidade de assentos não reservados.
- `Reservar(cliente, quantidade)`: reserva `quantidade` assentos **contíguos na mesma fileira**,
  escolhendo a fileira livre mais próxima do palco (A antes de B...) e, nela, o bloco mais à
  esquerda (menores números). Retorna os códigos em ordem crescente de número.
  `quantidade < 1` → `ArgumentOutOfRangeException`; não existe bloco possível →
  `InvalidOperationException` (nada muda).
- `ReservarEspecificos(cliente, assentos)`: reserva exatamente esses assentos, **tudo ou nada**:
  se algum código for inválido ou repetido na lista → `ArgumentException`; se algum já estiver
  reservado (por qualquer cliente) → `InvalidOperationException`. Em erro, nada é reservado.
  Lista vazia → `ArgumentException`.
- `Cancelar(cliente)`: libera todos os assentos do cliente e retorna quantos eram (0 se nenhum).
- `AssentosDe(cliente)`: assentos do cliente ordenados por fileira e depois por **número**
  (`"A2"` antes de `"A10"`); lista vazia se nenhum. O retorno é uma cópia.

Os testes são xUnit e usam apenas essa API pública.
