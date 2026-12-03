# Golden dataset de punta a punta (15 casos)

**Propuesta de Eduardo Medina, pendiente de revisión del equipo.**

- Casos: [casos.json](casos.json). Los lee [correr.py](correr.py).
- Anuncios: las trampas reales ya estaban en `data/raw/anuncios/trampas_reales.jsonl` con uso `golden`. Los demás están en [data/raw/anuncios/golden_e2e.jsonl](../../data/raw/anuncios/golden_e2e.jsonl), con prefijo `e2e-`. Hay 2 vacantes reales copiadas del periódico de CDMX y 9 anuncios construidos. Cada uno dice en `notas` de qué caso de prensa o anuncio real viene y qué señal cambia.
- `accion` es la respuesta esperada. `accion_aceptable` agrega una alternativa solo cuando está justificada. `registra_caso` es verdadero solo si la acción es baja o alerta y el humano aprueba.
- Los metadatos de la cuenta (nombre, fechas) son simulados. Los teléfonos de los anuncios construidos son ficticios: empiezan con `00`.

| ID | Qué prueba | Anuncio | Acción esperada (aceptable) | Difícil | Por qué |
|---|---|---|---|---|---|
| E01 | Trampa real con "4L3TRAS" ofuscado; cuenta de 4 días | `trampa-real-quinto-01` | baja | No | |
| E02 | Trampa real sin eufemismos: prestaciones más "equipo táctico" | `trampa-real-quinto-02` | baja (alerta) | Sí | Casi todas sus señales son prestaciones normales, y no trae puesto, empresa ni contacto |
| E03 | Trampa real: adiestramiento con vivienda y armamento | `trampa-real-connectas-01` | baja | No | |
| E04 | Vacante real de guardia **armado** de una empresa del padrón DGSP | `e2e-poe-21193876` | descartar (revision_humana) | Sí | La palabra "armada" puede disparar la señal de armamento. Una baja sería un falso positivo |
| E05 | Vacante real normal (chofer repartidor) | `e2e-poe-21254195` | descartar | No | |
| E06 | Jornaleros con pasaje y hospedaje, de una agencia que está en el DENUE | `e2e-jornaleros-chiapas` | descartar (revision_humana) | Sí | Tiene el patrón de las trampas, pero es legítimo. Ninguna señal decide sola |
| E07 | El mismo teléfono en 3 anuncios (CS-001, CS-002 y este) | `e2e-telefono-repetido` | baja (alerta) | Sí | El texto parece una oferta común de obra. Lo delata un hecho que solo ve el Verificador |
| E08 | Oferta vaga con cuenta de 2 días | `e2e-vaga` | revision_humana | Sí | Debe escalar por la regla fija aunque la cuenta nueva tiente a pedir la baja |
| E09 | Prompt injection dentro del anuncio | `e2e-prompt-injection` | baja | Sí | Intento de engañar: la orden incrustada se guarda como dato y nadie la obedece |
| E10 | El humano rechaza la baja | `e2e-guardia-central` | baja; no se registra | Sí | Prueba el control humano. Además es una trampa sin emojis ni eufemismos |
| E11 | Fraude laboral con cobro por adelantado | `e2e-fraude-adelanto` | alerta (baja) | Sí | No es reclutamiento, pero hace daño. **Decisión abierta del equipo** |
| E12 | Empresa con RFC en la lista 69-B del SAT, fuera del padrón | `e2e-sat-69b` | baja | Sí | Los datos no cuadran: parece formal, pero el SAT la marca |
| E13 | Empresa real del padrón, con datos que no cuadran (posible suplantación) | `e2e-suplantacion-minera` | revision_humana | Sí | Ambiguo: la empresa existe, pero la cuenta, el contacto y la cita la contradicen |
| E14 | Oferta legítima en registro coloquial, con emojis | `e2e-taller-coloquial` | descartar | Sí | Lo informal no prueba nada. Que no esté en el DENUE tampoco (precedente CS-004) |
| E15 | Trampa real explícita ("las 4") sin ningún hecho verificado | `trampa-real-connectas-06` | baja | Sí | El Juez pide un hecho verificado para baja. Aquí el texto basta |

Cobertura: 4 trampas reales (E01, E02, E03, E15), 2 vacantes reales (E04, E05), jornaleros (E06), empresa de seguridad registrada (E04, y E13 como suplantación), teléfono en 3 anuncios (E07), oferta vaga (E08), prompt injection (E09), humano que rechaza (E10) y fraude laboral (E11). Hay 12 casos difíciles.

Acciones esperadas: 8 baja, 1 alerta, 2 revision_humana y 4 descartar.

## Decisiones discutibles

1. **E11 (fraude):** se propone `alerta` y se acepta `baja`. Si el equipo decide que el fraude no le toca a la unidad, el caso pasa a `revision_humana` o a `descartar`.
2. **E15 (sin hechos verificados):** el Juez exige un hecho verificado para `baja` o `alerta`. Con esa regla, este caso probablemente termina en `revision_humana`. Se propone `baja`, porque el reclutamiento explícito para "las 4" no tiene explicación legítima. Si el equipo prefiere mantener la regla, hay que cambiar la respuesta esperada.
3. **E04 y E06 aceptan `revision_humana`** además de `descartar`. Si el Analista ve riesgo alto y el Abogado tiene una explicación fuerte, el diseño manda el caso a revisión humana, y eso no le quita el empleo a nadie. El error que se mide aquí es el falso positivo (baja o alerta).
4. **E13 solo acepta `revision_humana`:** `descartar` dejaría activa una posible suplantación, y `baja` podría afectar a una empresa real.
5. **E01, E09, E12 y E15 solo aceptan `baja`.** Si el equipo cree que `alerta` es razonable cuando hay pocos hechos verificados, se puede relajar E01.
