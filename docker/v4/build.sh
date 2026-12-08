#!/bin/sh
# Constrói as imagens bench-v4-*. Uso: docker/v4/build.sh [python|node|dotnet ...]
set -eu
AQUI=$(cd "$(dirname "$0")" && pwd)
RAIZ=$(cd "$AQUI/../.." && pwd)
DOCKER=${DOCKER:-"sudo docker"}
ALVOS=${*:-"python node dotnet"}
for a in $ALVOS; do
  ctx="$AQUI/bench-v4-$a"
  if [ "$a" = dotnet ]; then
    rm -rf "$ctx/modelo" && cp -r "$RAIZ/tarefas-v4/_modelos/csharp" "$ctx/modelo"
  fi
  $DOCKER build -t "bench-v4-$a" "$ctx"
  if [ "$a" = dotnet ]; then rm -rf "$ctx/modelo"; fi
done
