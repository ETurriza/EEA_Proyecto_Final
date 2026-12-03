"""Reglas fijas que se aplican en código, no las decide un modelo.

BORRADOR: lo acuerdan los 3 junto con comun/contratos.py.

Si una regla se cumple, la acción es `revision_humana` sin preguntarle al modelo.
El Juez las revisa antes de decidir (p. ej. en un before_agent_callback).
"""

from comun.contratos import AnuncioExtraido, Contraargumento, EvaluacionRiesgo


def hay_desacuerdo(riesgo: EvaluacionRiesgo, contraargumento: Contraargumento) -> bool:
    """El Analista ve riesgo alto y el Abogado tiene una explicación legítima seria."""
    return (
        riesgo.nivel == "alto"
        and contraargumento.hay_explicacion_legitima
        and contraargumento.fuerza in ("moderada", "fuerte")
    )


def motivo_revision_humana(
    anuncio: AnuncioExtraido,
    riesgo: EvaluacionRiesgo,
    contraargumento: Contraargumento,
) -> str | None:
    """Devuelve por qué el caso va obligatoriamente a revisión humana, o None.

    Anuncio vago: va a revisión humana, salvo que el resto del sistema tenga evidencia
    fuerte (el Analista ve riesgo alto, con citas que valida su propio código, y el Abogado
    no encuentra explicación legítima). En ese caso decide el Juez con su instrucción: una
    regla pensada para casos ambiguos no debe tapar uno que no lo es.
    """
    evidencia_fuerte = riesgo.nivel == "alto" and not contraargumento.hay_explicacion_legitima
    if anuncio.informacion_insuficiente and not evidencia_fuerte:
        return "El anuncio es demasiado vago para analizarlo con confianza."
    if hay_desacuerdo(riesgo, contraargumento):
        return (
            "Desacuerdo: el Analista ve riesgo alto y el Abogado tiene una "
            f"explicación legítima de fuerza {contraargumento.fuerza}."
        )
    return None
