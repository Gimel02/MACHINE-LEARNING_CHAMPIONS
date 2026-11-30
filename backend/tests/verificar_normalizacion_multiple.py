
import sys

from pathlib import Path


RUTA_BACKEND = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(RUTA_BACKEND))

from app.services.interprete_multiple import (
    InterpreteMultiple
)


normalizar = InterpreteMultiple.normalizar_fechas
normalizar_decision = InterpreteMultiple.normalizar_decision


# ============================================================
# 1. CONTROLES DE FECHAS
# ============================================================

casos = [
    (
        "Normalización de intervalo",
        "Pronostica todos los partidos del 8 al 9 de diciembre.",
        {
            "intervalo": {
                "fecha_inicio": "2026-12-08T00:00:00+00:00",
                "fecha_fin": "2026-12-09T23:59:59+00:00"
            },
            "encuentros": []
        },
        {
            "intervalo": {
                "fecha_inicio": "2026-12-08",
                "fecha_fin": "2026-12-09"
            },
            "encuentros": []
        }
    ),
    (
        "La palabra Ambos no representa una hora",
        "Ambos como encuentros programados.",
        {
            "encuentros": [{
                "fecha_objetivo": "2026-12-08T00:00:00+00:00",
                "precision_temporal": "dia"
            }]
        },
        {
            "encuentros": [{
                "fecha_objetivo": "2026-12-08",
                "precision_temporal": "dia"
            }]
        }
    ),
    (
        "Normalización de dos encuentros",
        "Pronostica ambos partidos.",
        {
            "encuentros": [
                {
                    "fecha_objetivo": "2026-12-08T00:00:00Z",
                    "precision_temporal": "dia"
                },
                {
                    "fecha_objetivo": "2026-12-09T00:00:00Z",
                    "precision_temporal": "dia"
                }
            ]
        },
        {
            "encuentros": [
                {
                    "fecha_objetivo": "2026-12-08",
                    "precision_temporal": "dia"
                },
                {
                    "fecha_objetivo": "2026-12-09",
                    "precision_temporal": "dia"
                }
            ]
        }
    ),
    (
        "Rechazo de pérdida de horario explícito",
        "Pronostica el partido a las 8 pm.",
        {
            "encuentros": [{
                "fecha_objetivo": "2026-12-08",
                "precision_temporal": "dia"
            }]
        },
        None
    ),
    (
        "Rechazo de hora inventada",
        "Pronostica el partido del 8 de diciembre.",
        {
            "encuentros": [{
                "fecha_objetivo": "2026-12-08T20:00:00Z",
                "precision_temporal": "exacta"
            }]
        },
        None
    ),
    (
        "Rechazo de intervalo con hora arbitraria",
        "Pronostica los partidos del 8 al 9 de diciembre.",
        {
            "intervalo": {
                "fecha_inicio": "2026-12-08T15:00:00Z",
                "fecha_fin": "2026-12-09"
            }
        },
        None
    )
]


# ============================================================
# 2. EJECUTAR CONTROLES
# ============================================================

controles = {}

print("=" * 65)
print("VALIDACIÓN DE NORMALIZACIÓN MÚLTIPLE")
print("=" * 65)

for nombre, pregunta, contenido, esperado in casos:

    try:

        obtenido = normalizar(
            contenido,
            pregunta
        )

        correcto = (
            esperado is not None
            and obtenido == esperado
        )

    except (ValueError, TypeError):

        correcto = esperado is None

    controles[nombre] = correcto


# ============================================================
# 3. NORMALIZACIÓN DE MENSAJES
# ============================================================

goleadores = normalizar_decision({
    "decision": "capacidad_no_disponible",
    "objetivo": "goleadores",
    "mensaje_usuario": None
})

controles["Mensaje de goleadores recuperado"] = (
    goleadores["decision"] == "capacidad_no_disponible"
    and bool(goleadores["mensaje_usuario"])
)

aclaracion = normalizar_decision({
    "decision": "aclarar",
    "mensaje_usuario": None
})

controles["Mensaje de aclaración recuperado"] = (
    aclaracion["decision"] == "aclarar"
    and bool(aclaracion["mensaje_usuario"])
)

ejecutable = {
    "decision": "ejecutar",
    "mensaje_usuario": None
}

controles["Plan ejecutable sin alteraciones"] = (
    normalizar_decision(ejecutable.copy())
    == ejecutable
)

bloqueado = {
    "decision": "aclarar",
    "mensaje_usuario": "Especifica los equipos."
}

controles["Mensaje original conservado"] = (
    normalizar_decision(bloqueado.copy())
    == bloqueado
)


# ============================================================
# 4. RESULTADOS
# ============================================================

for nombre, correcto in controles.items():

    print(
        "[OK]" if correcto else "[FALLO]",
        nombre
    )

print(
    "\nControles superados:",
    sum(controles.values()),
    "/",
    len(controles)
)

if not all(controles.values()):

    raise RuntimeError(
        "Existen controles pendientes."
    )

print("\n[OK] Normalización múltiple validada.")
