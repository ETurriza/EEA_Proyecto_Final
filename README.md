# Detección de reclutamiento disfrazado de ofertas de empleo

Proyecto final de **COM-11310 IA Agéntica (ITAM)**. Equipo: Adolfo Yunes, Eduardo Medina y Eduardo Turriza.

Sistema multi-agente en **Google ADK** que ayuda a una unidad de policía cibernética a revisar anuncios de empleo que podrían ser reclutamiento del crimen organizado. Recibe anuncios que ya encontró el patrullaje o que llegaron por reportes ciudadanos, verifica los hechos, busca la explicación legítima y recomienda una acción. Si la acción es pedir la baja o emitir una alerta, la prepara y **un analista humano la aprueba antes de enviarla**.

- **Meta ODS:** 8.7 (erradicar el trabajo forzoso, la trata y el reclutamiento de menores); relacionada con la 16.2.
- **Usuario:** la unidad de policía cibernética (ejemplo real: Policía Cibernética de la SSPC). No es un chatbot para el público.

## Arquitectura

```
Lector → Parallel[Verificador ‖ Analista] → Abogado del diablo → Juez → Gestor (aprobación humana)
```

| Agente | Qué hace | Herramientas | Dueño |
|---|---|---|---|
| Lector | Único que ve el texto crudo. Extrae los hechos del anuncio en un formato fijo (cuarentena contra prompt injection). | Ninguna | Adolfo Yunes |
| Verificador de empresa | Revisa si la empresa existe (DENUE, padrón de seguridad privada, listas del SAT), la antigüedad de la cuenta y si el teléfono ya apareció en otros casos. | Funciones propias + MCP de casos (lectura) | Adolfo Yunes |
| Analista de riesgo | Compara el anuncio contra los patrones documentados y asigna un nivel de riesgo con citas. | RAG | Eduardo Medina |
| Abogado del diablo | Busca la explicación legítima antes de acusar. | Ninguna | Eduardo Medina |
| Juez | Decide la acción: `baja`, `alerta`, `revision_humana` o `descartar`. Las reglas fijas (desacuerdo, anuncio vago) se aplican en código. | Ninguna | Eduardo Turriza |
| Gestor de casos | Registra el caso y prepara la solicitud. Es el único que escribe, y solo después de la aprobación humana. | MCP de casos (escritura, `require_confirmation`) | Eduardo Turriza |

Los agentes se pasan la información por el estado de la sesión de ADK. Los contratos de cada salida están en [`comun/contratos.py`](comun/contratos.py).

## Cómo correrlo

Requiere Python 3.12 o superior.

Con [uv](https://docs.astral.sh/uv/):

```bash
uv sync
cp .env.example .env                      # llenar GOOGLE_API_KEY y MODELO
uv run python -m scripts.construir_base   # crea data/base.sqlite
uv run adk web agentes
```

Con pip (Windows):

```powershell
py -3.12 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env                    # llenar GOOGLE_API_KEY y MODELO
python -m scripts.construir_base
adk web agentes
```

## Estructura

```
agentes/      un paquete por agente (agent.py define root_agent)
comun/        contratos entre agentes, reglas fijas y utilidades (teléfonos)
mcp_casos/    servidor MCP de la tabla de casos
data/         esquema de la base y datos crudos por fuente
scripts/      construcción y validación de la base
evals/        los 15 casos de punta a punta y pruebas por agente
tests/        pruebas de la base y utilidades
```

## Evals

Pendiente: los 15 casos, las dos corridas y la tabla antes/después.

## Cambios

Ver [CHANGELOG.md](CHANGELOG.md).
