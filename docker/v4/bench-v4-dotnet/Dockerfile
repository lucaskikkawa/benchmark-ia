# bench-v4-dotnet: .NET SDK 10 com o cache NuGet do modelo xUnit pré-restaurado (roda offline)
# Contexto de build: docker/v4/bench-v4-dotnet (modelo/ é cópia de tarefas-v4/_modelos/csharp; ver build.sh)
FROM mcr.microsoft.com/dotnet/sdk:10.0
ENV DOTNET_CLI_TELEMETRY_OPTOUT=1 \
    DOTNET_NOLOGO=1 \
    DOTNET_SKIP_FIRST_TIME_EXPERIENCE=1 \
    DOTNET_GENERATE_ASPNET_CERTIFICATE=false \
    DOTNET_ADD_GLOBAL_TOOLS_TO_PATH=false \
    DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE=1 \
    DOTNET_CLI_HOME=/tmp/dotnet-home \
    NUGET_PACKAGES=/opt/nuget/packages \
    MSBUILDDISABLENODEREUSE=1 \
    DOTNET_CLI_USE_MSBUILD_SERVER=0
COPY modelo/ /opt/modelo/
# Restaura e compila um exemplo com o modelo para popular o cache NuGet; depois deixa o cache só leitura
RUN mkdir -p /opt/nuget/packages /tmp/dotnet-home \
 && cd /opt/modelo \
 && printf 'namespace Solucao;\npublic static class Exemplo { public static int Um() => 1; }\n' > Exemplo.cs \
 && printf 'public class ExemploTestes { [Fact] public void Um() => Assert.Equal(1, Solucao.Exemplo.Um()); }\n' > testes_ocultos/ExemploTestes.cs \
 && dotnet test testes_ocultos/Testes.csproj --nologo \
 && rm -rf /opt/modelo/bin /opt/modelo/obj /opt/modelo/testes_ocultos/bin /opt/modelo/testes_ocultos/obj \
           /opt/modelo/Exemplo.cs /opt/modelo/testes_ocultos/ExemploTestes.cs /tmp/dotnet-home /tmp/NuGetScratch* \
 && chmod -R a+rX /opt/nuget /opt/modelo \
 && mkdir -p /work && chown 1000:1000 /work
USER 1000:1000
WORKDIR /work
CMD ["dotnet", "test", "testes_ocultos/Testes.csproj", "--nologo"]
