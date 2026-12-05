# Imagen para desplegar el sistema en Cloud Run (bono de despliegue).
# Sirve la UI de ADK (adk web) con los 6 agentes y el sistema completo.
# La llave y el modelo NO van en la imagen: Cloud Run los pasa como variables
# (GOOGLE_API_KEY desde Secret Manager, MODELO). Pasos en docs/DESPLIEGUE_Y_DEMO.md.
FROM python:3.12-slim

RUN pip install --no-cache-dir uv==0.11.32
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy

# Dependencias primero (se cachean mientras no cambie uv.lock).
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

# Código y datos fijos; la base se construye dentro de la imagen.
COPY . .
RUN uv sync --frozen --no-dev && uv run --no-sync python -m scripts.construir_base

ENV PORT=8080 GOOGLE_GENAI_USE_VERTEXAI=FALSE
EXPOSE 8080
# Cloud Run fija $PORT. Los casos que registra el Gestor se guardan en la base del
# contenedor y se pierden cuando se reinicia (suficiente para la demo).
CMD ["sh", "-c", "uv run --no-sync adk web --host 0.0.0.0 --port \"$PORT\" agentes"]
