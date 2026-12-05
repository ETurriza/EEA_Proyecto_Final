# Despliegue en Cloud Run y demo (prompt en vivo)

## 1. Prompt en vivo (15 pts): cuidado con la cuota gratis

- `gemini-3.6-flash` gratis permite **20 llamadas al día por proyecto de Google**. **Un anuncio usa de 6 a 12 llamadas** (unas 10): caben 1 o 2 anuncios al día.
- Dos llaves del **mismo** proyecto comparten la cuota. Cada uno, su llave en un proyecto distinto.
- Ensayen **2 días antes**. **No usen la llave de la presentación ese día ni la noche anterior.**
- La cuota se reinicia a medianoche, hora del Pacífico (2 a. m. en CDMX).
- Si sale `429 RESOURCE_EXHAUSTED`, cambien de llave en el `.env`.

Para correrlo en local:

```bash
git pull
uv sync
uv run python -m scripts.construir_base
uv run adk web agentes      # abrir http://localhost:8000, elegir "sistema", pegar un anuncio
```

El Gestor pide aprobación antes de registrar una baja o una alerta: en la demo se puede aprobar o rechazar.

## 2. Bono: desplegar en Cloud Run (+3 pts)

Necesita una cuenta de Google Cloud con facturación activa. Cloud Run tiene capa gratuita, pero pide tarjeta. El `Dockerfile` ya está en la raíz y se probó en local: la imagen se construye, la base se arma dentro y `adk web` sirve los 7 agentes.

```bash
gcloud auth login
gcloud config set project TU_PROYECTO
gcloud services enable run.googleapis.com cloudbuild.googleapis.com secretmanager.googleapis.com artifactregistry.googleapis.com
printf "TU_API_KEY" | gcloud secrets create gemini-key --data-file=-
gcloud run deploy reclutamiento --source . --region us-central1 --allow-unauthenticated \
  --memory 1Gi --set-secrets GOOGLE_API_KEY=gemini-key:latest \
  --set-env-vars MODELO=gemini-3.6-flash,GOOGLE_GENAI_USE_VERTEXAI=FALSE
```

Al terminar, `gcloud` imprime una URL; la UI está en `URL/dev-ui/`.

- **La llave no va en la imagen:** se pasa desde Secret Manager.
- Si la cuenta de servicio de Cloud Run no puede leer el secreto, denle el rol `Secret Manager Secret Accessor`.
- **Qué cambia respecto a `adk web` local:**
  - las sesiones viven en memoria;
  - los casos que registra el Gestor se guardan en la base del contenedor y se pierden cuando se reinicia;
  - no hay usuarios ni contraseña (`--allow-unauthenticated`).
- **Para usarlo de verdad faltaría:** una base persistente (Cloud SQL), autenticación (IAP) y sesiones persistentes (`--session_service_uri`).
- **Costo:** Cloud Run cobra por uso y en la capa gratuita una demo cuesta casi nada. Lo que se gasta es la API de Gemini.
- **Para apagarlo** después de la evaluación: `gcloud run services delete reclutamiento --region us-central1`.
