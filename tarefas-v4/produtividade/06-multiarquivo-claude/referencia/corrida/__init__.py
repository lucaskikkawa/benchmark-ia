"""Resultados de corrida de rua: tempos, atletas e classificação."""

from .atletas import Atleta, categoria
from .resultados import Prova
from .tempos import formatar_tempo, ler_tempo

__all__ = ["ler_tempo", "formatar_tempo", "Atleta", "categoria", "Prova"]
