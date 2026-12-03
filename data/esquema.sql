-- Esquema de la base fija del proyecto (data/base.sqlite).
-- BORRADOR: lo revisan los 3 junto con comun/contratos.py.
-- Los valores de las columnas con CHECK coinciden con los Literal de contratos.py.
-- Identificadores sin ñ ni acentos (senales, no señales).

PRAGMA foreign_keys = ON;

-- ---------------------------------------------------------------------------
-- Catálogo de señales (Medina). Sin pesos: no se publican para no facilitar la evasión.
-- ---------------------------------------------------------------------------
CREATE TABLE senales (
    id          TEXT PRIMARY KEY,          -- p. ej. 'cita_central_autobuses'
    nombre      TEXT NOT NULL,
    descripcion TEXT NOT NULL,
    categoria   TEXT NOT NULL,             -- contacto | empresa | oferta | lugar | lenguaje
    fuente      TEXT NOT NULL,             -- de dónde sale (Colmex, SSPC, fiscalía X)
    url_fuente  TEXT
);

-- ---------------------------------------------------------------------------
-- Anuncios: legítimos (Adolfo), trampas reales (Medina), sintéticos (Turriza).
-- ---------------------------------------------------------------------------
CREATE TABLE anuncios (
    id          TEXT PRIMARY KEY,
    texto       TEXT NOT NULL,
    formato     TEXT NOT NULL DEFAULT 'texto' CHECK (formato IN ('texto', 'imagen')),
    ruta_imagen TEXT,
    plataforma  TEXT,                      -- facebook | tiktok | volante | boletin | ...
    fecha       TEXT,                      -- ISO 8601
    etiqueta    TEXT NOT NULL CHECK (etiqueta IN ('trampa', 'legitimo', 'dudoso')),
    origen      TEXT NOT NULL CHECK (origen IN ('real', 'sintetico')),
    uso         TEXT NOT NULL CHECK (uso IN ('referencia', 'golden', 'escala')),
    fuente      TEXT NOT NULL,             -- nota de prensa, boletín o 'generador vX'
    url_fuente  TEXT,
    notas       TEXT
);

-- Señales que realmente tiene cada anuncio (verdad de referencia para evals).
CREATE TABLE anuncio_senales (
    anuncio_id  TEXT NOT NULL REFERENCES anuncios (id),
    senal_id    TEXT NOT NULL REFERENCES senales (id),
    PRIMARY KEY (anuncio_id, senal_id)
);

-- ---------------------------------------------------------------------------
-- Registro de empresas para el Verificador (Adolfo). Copia local, no API en vivo.
-- ---------------------------------------------------------------------------
CREATE TABLE empresas (
    id          TEXT PRIMARY KEY,
    nombre      TEXT NOT NULL,             -- nombre comercial o como aparece en el registro
    razon_social TEXT,
    nombre_norm TEXT NOT NULL,             -- comun.empresas.normalizar_nombre(); para buscar
    rfc         TEXT,
    domicilio   TEXT,
    municipio   TEXT,
    estado      TEXT,
    actividad   TEXT,
    telefono    TEXT,                      -- normalizado a 10 dígitos
    correo      TEXT,
    sitio_web   TEXT,
    fuente      TEXT NOT NULL CHECK (fuente IN ('denue', 'seguridad_privada', 'repse')),
    clave_fuente TEXT                      -- ID en el registro original
);
CREATE INDEX idx_empresas_nombre_norm ON empresas (nombre_norm);
CREATE INDEX idx_empresas_rfc ON empresas (rfc);
CREATE INDEX idx_empresas_telefono ON empresas (telefono);

-- ---------------------------------------------------------------------------
-- Listas públicas del SAT (Adolfo): bandera roja si el anuncio menciona una de estas
-- empresas. Solo situaciones vigentes (69-B: presunto o definitivo; no desvirtuados).
-- ---------------------------------------------------------------------------
CREATE TABLE alertas_sat (
    rfc         TEXT NOT NULL,
    nombre      TEXT NOT NULL,
    nombre_norm TEXT NOT NULL,
    lista       TEXT NOT NULL CHECK (lista IN ('69b', 'no_localizados')),
    situacion   TEXT,                      -- 69-B: Presunto | Definitivo
    entidad     TEXT,
    fecha       TEXT
);
CREATE INDEX idx_alertas_sat_rfc ON alertas_sat (rfc);
CREATE INDEX idx_alertas_sat_nombre_norm ON alertas_sat (nombre_norm);

-- ---------------------------------------------------------------------------
-- Documentos para RAG (Medina). Se buscan con el índice FTS5 `fragmentos_fts`.
-- ---------------------------------------------------------------------------
CREATE TABLE documentos_rag (
    id          TEXT PRIMARY KEY,
    titulo      TEXT NOT NULL,
    fuente      TEXT NOT NULL,
    url_fuente  TEXT,
    fecha       TEXT,
    ruta_archivo TEXT
);

CREATE TABLE fragmentos (
    id           TEXT PRIMARY KEY,
    documento_id TEXT NOT NULL REFERENCES documentos_rag (id),
    orden        INTEGER NOT NULL,
    texto        TEXT NOT NULL
);

-- Índices de texto completo (FTS5, BM25) para el RAG del Analista y del Abogado.
-- Son índices de contenido externo: guardan solo el índice, el texto sigue en su tabla.
-- construir_base.py los reconstruye después de cargar los datos.
-- `remove_diacritics 2`: "jovenes" encuentra "jóvenes".
CREATE VIRTUAL TABLE fragmentos_fts USING fts5(
    texto, content='fragmentos', tokenize='unicode61 remove_diacritics 2'
);
CREATE VIRTUAL TABLE anuncios_fts USING fts5(
    texto, content='anuncios', tokenize='unicode61 remove_diacritics 2'
);

-- ---------------------------------------------------------------------------
-- Casos (Turriza). Única tabla que el sistema escribe al operar (vía MCP).
-- construir_base.py la reinicia a la semilla antes de cada corrida de evals.
-- ---------------------------------------------------------------------------
CREATE TABLE casos (
    id            TEXT PRIMARY KEY,
    anuncio_id    TEXT REFERENCES anuncios (id),
    creado_en     TEXT NOT NULL,
    etiqueta      TEXT NOT NULL CHECK (etiqueta IN ('trampa', 'legitimo', 'dudoso')),
    accion        TEXT NOT NULL CHECK (accion IN ('baja', 'alerta', 'revision_humana', 'descartar')),
    justificacion TEXT,
    solicitud     TEXT,
    estado        TEXT NOT NULL CHECK (estado IN ('pendiente_aprobacion', 'aprobado', 'rechazado', 'sin_accion')),
    aprobado_por  TEXT,
    decidido_en   TEXT,
    es_semilla    INTEGER NOT NULL DEFAULT 0
);

-- Teléfonos vistos en anuncios y casos, para detectar el mismo número en varios anuncios.
CREATE TABLE telefonos (
    telefono    TEXT NOT NULL,             -- normalizado a 10 dígitos
    anuncio_id  TEXT REFERENCES anuncios (id),
    caso_id     TEXT REFERENCES casos (id),
    CHECK (anuncio_id IS NOT NULL OR caso_id IS NOT NULL)
);
CREATE INDEX idx_telefonos ON telefonos (telefono);
