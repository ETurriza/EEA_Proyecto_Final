"""Convertidores: data/raw/**/fuente/ (descargas originales) → archivos normalizados en data/raw/.

Cada módulo se corre solo, desde la raíz del repo:
    uv run python -m scripts.convertir.<fuente>

o todos juntos con:
    uv run python -m scripts.convertir
"""

import csv
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent.parent
RAW = RAIZ / "data" / "raw"


def escribir_csv(ruta: Path, columnas: list[str], filas: list[dict]) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with ruta.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=columnas, extrasaction="ignore")
        w.writeheader()
        w.writerows(filas)
    print(f"{ruta.relative_to(RAIZ)}: {len(filas)} filas")


def escribir_jsonl(ruta: Path, registros: list[dict]) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with ruta.open("w", encoding="utf-8") as f:
        for r in registros:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"{ruta.relative_to(RAIZ)}: {len(registros)} registros")


def limpio(valor: str | None) -> str:
    return " ".join((valor or "").split())
