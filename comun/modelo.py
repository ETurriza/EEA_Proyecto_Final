"""Modelo compartido por todos los agentes.

Cada agente usa `model=modelo()` en lugar del nombre del modelo. Así:
- el nombre se lee de MODELO en el .env, en un solo lugar;
- si Gemini responde 429 (cuota por minuto excedida), 503 (modelo saturado) o 504
  (no respondió a tiempo), se espera y se reintenta en lugar de fallar. Es la misma
  configuración del agente del hackathon, más el 504;
- cada llamada tiene un límite de tiempo (TIMEOUT_MS). Sin él, una llamada a un
  modelo saturado puede quedarse esperando para siempre: el 2-dic una corrida de
  evals se colgó 2.5 horas así. Al vencer el límite, Gemini responde 504 y se
  reintenta.
"""

import os
from pathlib import Path

from dotenv import load_dotenv
from google.adk.models.google_llm import Gemini
from google.genai import types

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

# 90 s por llamada: holgado para una respuesta normal (segundos), corto frente a
# una llamada colgada.
TIMEOUT_MS = 90_000


def modelo() -> Gemini:
    return Gemini(
        model=os.environ["MODELO"],
        # 429 = cuota por minuto excedida, 503 = modelo saturado,
        # 504 = no respondió dentro del límite → esperar y reintentar
        retry_options=types.HttpRetryOptions(
            attempts=4, initial_delay=10, max_delay=60, http_status_codes=[429, 503, 504]
        ),
        client_kwargs={"http_options": types.HttpOptions(timeout=TIMEOUT_MS)},
    )
