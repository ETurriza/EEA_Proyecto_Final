"""Corre todos los convertidores: uv run python -m scripts.convertir"""

from . import denue, periodico_cdmx, rag, sat, seguridad

for modulo in (denue, seguridad, sat, periodico_cdmx, rag):
    print(f"== {modulo.__name__.rsplit('.', 1)[-1]}")
    modulo.convertir()
