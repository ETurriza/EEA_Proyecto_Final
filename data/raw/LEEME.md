# data/raw: datos de origen

Todo lo que entra a `data/base.sqlite` sale de aquí. Para reconstruir la base:

```bash
uv run python -m scripts.construir_base
```

| Archivo | Dueño | Formato (detalle en el cargador) |
|---|---|---|
| `senales.csv` | Medina | [scripts/cargadores/senales.py](../../scripts/cargadores/senales.py) |
| `anuncios/legitimos.jsonl` | Adolfo | [scripts/cargadores/anuncios.py](../../scripts/cargadores/anuncios.py) |
| `anuncios/trampas_reales.jsonl` | Medina | igual que arriba |
| `anuncios/sinteticos.jsonl` | Turriza | igual que arriba |
| `empresas/*.csv` | Adolfo | [scripts/cargadores/empresas.py](../../scripts/cargadores/empresas.py); las columnas están en `_plantilla.csv.ejemplo` |
| `rag/documentos.csv` + `rag/textos/` | Medina | [scripts/cargadores/rag.py](../../scripts/cargadores/rag.py) |
| `casos_semilla.jsonl` | Turriza | [scripts/cargadores/casos.py](../../scripts/cargadores/casos.py) |

## Reglas

- **Todo anuncio lleva `fuente`**, y si es real también `url_fuente`. Sin fuente no entra.
- **`uso`:**
  - `referencia`: lo puede recuperar el RAG del Analista.
  - `golden`: es caso de evaluación.
  - `escala`: lote grande para medir.
- **Anti-fuga:** el mismo texto no puede estar en `referencia` y en `golden`. La construcción falla si pasa. Si dos anuncios salen de la misma nota (misma `url_fuente`) y uno está en referencia y otro en golden, sale un aviso para revisarlo a mano.
- **Archivos pesados:** las descargas originales van en una carpeta `fuente/` dentro de su área (`empresas/fuente/`, `anuncios/fuente/`, `rag/fuente/`), que no se versiona. Al repo solo suben los CSV y JSONL ya procesados. Fuentes y URLs: [docs/fuentes_fase1.md](../../docs/fuentes_fase1.md).
- **Datos personales:** no guardar nombres de personas reales ni de víctimas. Los teléfonos de anuncios trampa citados en prensa sí se guardan, porque son evidencia pública del anuncio.
- **Teléfonos ficticios:** los teléfonos de casos y anuncios sintéticos empiezan con `00`, que no existe en México, para no usar números de personas reales.
