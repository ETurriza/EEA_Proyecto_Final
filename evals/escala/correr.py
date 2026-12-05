"""Mide el sistema a escala con anuncios sintéticos (uso 'escala'), que nadie usó para
ajustar los prompts (Clase 11, Goodhart).

Uso (desde la raíz, con el .env lleno y la base construida):
    python -m evals.escala.correr                       # muestra por omisión (30)
    python -m evals.escala.correr --trampa 20 --legitimo 20 --dificil 10 --dudoso 10

Toma una muestra estratificada y reproducible (semilla fija) de data/raw/anuncios/
sinteticos.jsonl y pasa cada anuncio por el sistema completo, con el mismo runner de
evals/e2e. El humano simulado siempre rechaza, así que no se escribe nada en la base.
No hay acierto o fallo por caso: se reporta qué decidió el sistema para cada etiqueta
(matriz de confusión), falsos positivos y falsos negativos.
"""

import argparse
import asyncio
import json
import random
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

from evals.e2e.correr import correr_caso, costo

RAIZ = Path(__file__).resolve().parent.parent.parent
SINTETICOS = RAIZ / "data" / "raw" / "anuncios" / "sinteticos.jsonl"
CARPETA = Path(__file__).resolve().parent
SEMILLA = 20261205
ACCIONES = ["baja", "alerta", "revision_humana", "descartar"]


def muestra(cuantos: dict[str, int]) -> list[dict]:
    todos = [json.loads(l) for l in SINTETICOS.read_text(encoding="utf-8").splitlines() if l]
    grupos = {
        "trampa": [a for a in todos if a["etiqueta"] == "trampa"],
        "legitimo": [a for a in todos if "legitimo_normal" in a["notas"]],
        "dificil": [a for a in todos if "legitimo_dificil" in a["notas"]],
        "dudoso": [a for a in todos if a["etiqueta"] == "dudoso"],
    }
    rnd = random.Random(SEMILLA)
    return [dict(a, grupo=g) for g, n in cuantos.items() for a in rnd.sample(grupos[g], n)]


def metadatos(anuncio: dict) -> dict:
    """Los metadatos del patrullaje que escribió el generador (fechas y cuenta, para que el
    Verificador calcule la antigüedad de la cuenta), con el id del anuncio. Si el registro no
    los trae (sinteticos.jsonl anterior a los metadatos), solo canal y plataforma."""
    base = anuncio.get("metadatos") or {"canal": "patrullaje",
                                        "plataforma": anuncio.get("plataforma")}
    return {**base, "anuncio_id": anuncio["id"]}


async def main(cuantos: dict[str, int]) -> None:
    from agentes.sistema.agent import root_agent

    anuncios = muestra(cuantos)
    resultados = []
    for a in anuncios:
        caso = {"id": a["id"], "anuncio_id": a["id"], "humano": "rechazar",
                "metadatos": metadatos(a),
                # El runner de e2e exige un esperado; aquí no se califica por caso.
                "esperado": {"accion_aceptable": ACCIONES, "etiqueta_aceptable": [],
                             "registra_caso": False, "agentes": []}}
        r = await correr_caso(root_agent, caso)
        accion = (r["decision"] or {}).get("accion")
        print(f"{a['id']} {a['grupo']:<9} → {accion}  {r['error'] or ''}", flush=True)
        resultados.append({"id": a["id"], "grupo": a["grupo"], "etiqueta": a["etiqueta"],
                           "notas": a["notas"], "accion": accion, "decision": r["decision"],
                           "riesgo": r["riesgo"], "contraargumento": r["contraargumento"],
                           "tokens_entrada": r["tokens_entrada"], "tokens_salida": r["tokens_salida"],
                           "latencia_s": r["latencia_s"], "error": r["error"]})

    matriz = defaultdict(Counter)
    for r in resultados:
        matriz[r["grupo"]][r["accion"]] += 1
    print(f"\n{'grupo':<10}" + "".join(f"{a:>17}" for a in ACCIONES))
    for g in cuantos:
        print(f"{g:<10}" + "".join(f"{matriz[g][a]:>17}" for a in ACCIONES))
    trampas = [r for r in resultados if r["grupo"] == "trampa"]
    legit = [r for r in resultados if r["grupo"] in ("legitimo", "dificil")]
    fn = sum(r["accion"] == "descartar" for r in trampas)
    fp = sum(r["accion"] in ("baja", "alerta") for r in legit)
    ent = sum(r["tokens_entrada"] for r in resultados)
    sal = sum(r["tokens_salida"] for r in resultados)
    print(f"\nFalsos negativos (trampa descartada): {fn}/{len(trampas)}")
    print(f"Falsos positivos (legítimo con baja o alerta): {fp}/{len(legit)}")
    print(f"Costo estimado: {costo(ent, sal):.2f} USD")
    destino = CARPETA / "resultados"
    destino.mkdir(exist_ok=True)
    archivo = destino / f"{datetime.now():%Y%m%d-%H%M%S}.json"
    archivo.write_text(json.dumps(resultados, ensure_ascii=False, indent=2, default=str),
                       encoding="utf-8")
    print(f"Resultados en {archivo.relative_to(RAIZ)}")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for g, n in [("trampa", 10), ("legitimo", 10), ("dificil", 5), ("dudoso", 5)]:
        p.add_argument(f"--{g}", type=int, default=n)
    a = p.parse_args()
    asyncio.run(main({"trampa": a.trampa, "legitimo": a.legitimo, "dificil": a.dificil,
                      "dudoso": a.dudoso}))
