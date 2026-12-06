# Modelo C# (tarefas-v4/programacao/csharp)

Layout de uma tarefa C# (o runner monta tudo em `/work`):

```
inicial/Solucao.csproj            <- copie daqui, sem mudar (classlib net10.0, Nullable/ImplicitUsings on)
inicial/*.cs                      <- código inicial (pode ser vazio além do .csproj)
referencia/*.cs                   <- solução de referência (copiada por cima de inicial/)
testes_ocultos/Testes.csproj      <- copie daqui, sem mudar versões nem adicionar pacotes
testes_ocultos/*Testes.cs         <- testes xUnit ([Fact]/[Theory]; `using Xunit` é implícito)
```

- `Solucao.csproj` exclui `testes_ocultos/**` da compilação (e os bin/obj de lá).
- `Testes.csproj` referencia `../Solucao.csproj`; pacotes fixos do `dotnet new xunit` do SDK 10.0.404:
  Microsoft.NET.Test.Sdk 17.14.1, xunit 2.9.3, xunit.runner.visualstudio 3.1.4, coverlet.collector 6.0.4.
  São exatamente os que estão no cache NuGet da imagem `bench-v4-dotnet` (roda offline).
- Comando: `dotnet test testes_ocultos/Testes.csproj --nologo` (cwd = /work).
- Use um namespace próprio (ex.: `namespace Solucao;`) e diga no enunciado as assinaturas públicas testadas.

Exemplo mínimo:

```csharp
// Exemplo.cs
namespace Solucao;
public static class Exemplo { public static int Soma(int a, int b) => a + b; }

// testes_ocultos/ExemploTestes.cs
using Solucao;
namespace Testes;
public class ExemploTestes
{
    [Fact] public void Soma() => Assert.Equal(5, Exemplo.Soma(2, 3));
}
```
