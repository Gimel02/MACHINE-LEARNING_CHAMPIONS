
import sys

from pathlib import Path
from types import SimpleNamespace


RUTA_BACKEND = Path(__file__).resolve().parents[1]
RUTA_PROYECTO = RUTA_BACKEND.parent.parent / "PROYECTO"

sys.path.insert(0, str(RUTA_BACKEND))

from app.services.planificador_predictivo import (
    PlanificadorPredictivo
)


# ============================================================
# 1. SIMULAR RESPUESTAS DEL LLM
# ============================================================

orquestador_prueba = SimpleNamespace()

orquestador_prueba.extraer_contenido_supervisor = (
    lambda respuesta: respuesta
)

planificador = PlanificadorPredictivo(
    orquestador_prueba,
    RUTA_PROYECTO
)

planificador.inicializar()


def interpretar(pregunta, fecha, precision):

    contenido = {
        "decision": "ejecutar",
        "argumentos": {
            "modalidad": "futura",
            "match_id": None,
            "local_id": 42,
            "visitante_id": 13,
            "fecha_objetivo": fecha,
            "precision_temporal": precision
        },
        "justificacion": "Prueba controlada.",
        "mensaje_usuario": None
    }

    orquestador_prueba.consultar_llm = (
        lambda **kwargs: contenido
    )

    return planificador.interpretar(pregunta)


# ============================================================
# 2. DEFINIR CASOS CONTROLADOS
# ============================================================

casos = [
    (
        "Fecha diaria válida",
        "Pronostica el partido del 8 de diciembre de 2026.",
        "2026-12-08",
        "dia",
        "2026-12-08"
    ),
    (
        "Medianoche artificial",
        "Pronostica el partido del 8 de diciembre de 2026.",
        "2026-12-08T00:00:00+00:00",
        "dia",
        "2026-12-08"
    ),
    (
        "Recuperación de UTC explícito",
        "Pronostica el partido del 8 de diciembre de 2026 a las 00:00 UTC.",
        "2026-12-08T00:00:00",
        "exacta",
        "2026-12-08T00:00:00+00:00"
    ),
    (
        "Hora explícita conservada",
        "Pronostica el partido del 8 de diciembre de 2026 a las 20:00 UTC.",
        "2026-12-08T20:00:00+00:00",
        "exacta",
        "2026-12-08T20:00:00+00:00"
    ),
    (
        "Rechazo de hora contradictoria",
        "Pronostica el partido del 8 de diciembre de 2026 a las 00:00 UTC.",
        "2026-12-08T20:00:00+00:00",
        "exacta",
        None
    ),
    (
        "Rechazo de pérdida de precisión",
        "Pronostica el partido del 8 de diciembre de 2026 a las 00:00 UTC.",
        "2026-12-08",
        "dia",
        None
    ),
    (
        "Rechazo de zona horaria inventada",
        "Pronostica el partido del 8 de diciembre de 2026 a las 20:00 UTC.",
        "2026-12-08T20:00:00-06:00",
        "exacta",
        None
    ),
    (
        "Rechazo de hora sin zona",
        "Pronostica el partido del 8 de diciembre de 2026 a las 20:00.",
        "2026-12-08T20:00:00",
        "exacta",
        None
    ),
    (
        "Rechazo de fecha inválida",
        "Pronostica el partido del 31 de febrero de 2026.",
        "2026-02-31",
        "dia",
        None
    ),
    (
        "Rechazo de hora artificial distinta de medianoche",
        "Pronostica el partido del 8 de diciembre de 2026.",
        "2026-12-08T18:00:00+00:00",
        "dia",
        None
    )
]


# ============================================================
# 3. EJECUTAR CONTROLES
# ============================================================

print("=" * 65)
print("VALIDACIÓN DE NORMALIZACIÓN TEMPORAL")
print("=" * 65)

controles = {}

for nombre, pregunta, fecha, precision, esperado in casos:

    try:

        resultado = interpretar(
            pregunta,
            fecha,
            precision
        )

        obtenido = resultado.argumentos.fecha_objetivo

        correcto = (
            esperado is not None
            and obtenido == esperado
        )

    except (ValueError, TypeError) as error:

        obtenido = str(error)

        correcto = esperado is None

    controles[nombre] = correcto

    print(
        "[OK]" if correcto else "[FALLO]",
        nombre
    )

    if not correcto:
        print("  Esperado:", esperado)
        print("  Obtenido:", obtenido)


print("\nControles superados:",
      sum(controles.values()),
      "/",
      len(controles))

if not all(controles.values()):

    raise RuntimeError(
        "Existen controles temporales pendientes."
    )

print("\n[OK] Normalización temporal validada.")
