"""Cargadores de data/raw/ a la base. Un módulo por área, cada uno con su dueño."""

import csv
import json
from collections.abc import Iterator
from pathlib import Path


class ErrorDatos(ValueError):
    """Error en un archivo de data/raw/, con archivo y línea."""


def leer_jsonl(ruta: Path) -> Iterator[tuple[int, dict]]:
    with ruta.open(encoding="utf-8") as f:
        for n, linea in enumerate(f, start=1):
            if not linea.strip():
                continue
            try:
                yield n, json.loads(linea)
            except json.JSONDecodeError as e:
                raise ErrorDatos(f"{ruta}:{n}: JSON inválido ({e.msg})") from e


def leer_csv(ruta: Path) -> Iterator[tuple[int, dict]]:
    with ruta.open(encoding="utf-8", newline="") as f:
        for n, fila in enumerate(csv.DictReader(f), start=2):
            yield n, {k: (v.strip() or None) if isinstance(v, str) else v for k, v in fila.items()}


def exigir(registro: dict, campos: list[str], donde: str) -> None:
    faltan = [c for c in campos if not registro.get(c)]
    if faltan:
        raise ErrorDatos(f"{donde}: faltan campos obligatorios {faltan}")
