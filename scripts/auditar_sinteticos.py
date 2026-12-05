"""Auditoría de atajos en los anuncios sintéticos. Dueño: equipo (escrito por Eduardo Medina).

Busca palabras que delaten la etiqueta: una palabra que aparece en buena parte de los
anuncios de una etiqueta y casi nunca en los de las otras. Si existe, un sistema (o una
regla) podría "acertar" a escala por esa palabra sin entender el anuncio, y la medición
no serviría.

No busca una palabra en particular. Así se encontró que en la v1 "semanal" separaba
113/113 trampas sin falsos positivos, y así se encontraría el próximo atajo.

Uso:
    uv run python -m scripts.auditar_sinteticos             # reporta los atajos
    uv run python -m scripts.auditar_sinteticos --umbral 0.2
"""

import argparse
import json
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

ARCHIVO = Path(__file__).resolve().parent.parent / "data" / "raw" / "anuncios" / "sinteticos.jsonl"


def palabras(texto: str) -> set[str]:
    """Palabras de 3 o más letras, sin acentos ni mayúsculas. Los números no cuentan: los
    teléfonos y los montos son distintos en cada anuncio."""
    texto = unicodedata.normalize("NFKD", texto.lower())
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return set(re.findall(r"[a-zñ]{3,}", texto))


def atajos(registros: list[dict], cobertura: float = 0.3, pureza: float = 0.95,
           minimo: int = 10) -> list[dict]:
    """Palabras que aparecen en al menos `cobertura` de los anuncios de una etiqueta y cuya
    proporción de anuncios de esa etiqueta, entre los que la tienen, es al menos `pureza`."""
    por_etiqueta = Counter(r["etiqueta"] for r in registros)
    cuenta: dict[str, Counter] = defaultdict(Counter)
    for r in registros:
        for p in palabras(r["texto"]):
            cuenta[p][r["etiqueta"]] += 1
    hallados = []
    for p, c in cuenta.items():
        total = sum(c.values())
        if total < minimo:
            continue
        etiqueta, n = c.most_common(1)[0]
        if n / total >= pureza and n / por_etiqueta[etiqueta] >= cobertura:
            hallados.append({"palabra": p, "etiqueta": etiqueta, "pureza": round(n / total, 2),
                             "cobertura": round(n / por_etiqueta[etiqueta], 2)})
    return sorted(hallados, key=lambda h: -h["cobertura"])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--umbral", type=float, default=0.3, help="cobertura mínima")
    args = parser.parse_args()
    registros = [json.loads(l) for l in ARCHIVO.read_text(encoding="utf-8").splitlines() if l]
    hallados = atajos(registros, cobertura=args.umbral)
    print(f"{len(registros)} anuncios; {len(hallados)} palabras que delatan la etiqueta "
          f"(cobertura ≥ {args.umbral}, pureza ≥ 0.95)")
    for h in hallados:
        print(f"  {h['palabra']:<20} → {h['etiqueta']:<9} pureza {h['pureza']:.2f}, "
              f"cobertura {h['cobertura']:.2f}")


if __name__ == "__main__":
    main()
