"""Modelo compartido por todos los agentes.

Cada agente usa `model=modelo()` en lugar del nombre del modelo. Así:
- el nombre se lee de MODELO en el .env, en un solo lugar;
- si Gemini responde 429 (cuota por minuto excedida) o 503 (modelo saturado), se
  espera y se reintenta en lugar de fallar. Es la misma configuración del agente
  del hackathon.
"""

import os
from pathlib import Path

from dotenv import load_dotenv
from google.adk.models.google_llm import Gemini
from google.genai import types

load_dotenv(Path(__file__).resolve().parent.parent / ".env")


def modelo() -> Gemini:
    return Gemini(
        model=os.environ["MODELO"],
        # 429 = cuota por minuto excedida, 503 = modelo saturado → esperar y reintentar
        retry_options=types.HttpRetryOptions(
            attempts=4, initial_delay=10, max_delay=60, http_status_codes=[429, 503]
        ),
    )
