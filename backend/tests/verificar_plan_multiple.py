
import sys

from pathlib import Path

from pydantic import ValidationError


RUTA_BACKEND = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(RUTA_BACKEND))

from app.services.planificador_multiple import (
    PlanPredictivoMultiple
)


# ============================================================
# 1. ENCUENTROS CONTROLADOS
# ============================================================

PARTIDO_1 = {
    "modalidad": "futura",
    "local_id": 42,
    "visitante_id": 13,
    "fecha_objetivo": "2026-12-08",
    "precision_temporal": "dia"
}

PARTIDO_2 = {
    "modalidad": "futura",
    "local_id": 2,
    "visitante_id": 53,
    "fecha_objetivo": "2026-12-09",
    "precision_temporal": "dia"
}

INTERVALO = {
    "fecha_inicio": "2026-12-08",
    "fecha_fin": "2026-12-09"
}


# ============================================================
# 2. FUNCIÓN AUXILIAR
# ============================================================

def construir_plan(**cambios):

    datos = {
        "decision": "ejecutar",
        "objetivo": "resultado_1x2",
        "alcance": "individual",
        "encuentros": [PARTIDO_1],
        "intervalo": None,
        "justificacion": "Prueba controlada.",
        "mensaje_usuario": None
    }

    datos.update(cambios)

    return PlanPredictivoMultiple.model_validate(
        datos
    )


# ============================================================
# 3. CASOS DE PRUEBA
# ============================================================

casos = [

    (
        "Plan individual",
        {},
        True
    ),

    (
        "Plan con dos encuentros",
        {
            "alcance": "multiple",
            "encuentros": [
                PARTIDO_1,
                PARTIDO_2
            ]
        },
        True
    ),

    (
        "Plan por intervalo",
        {
            "alcance": "intervalo",
            "encuentros": [],
            "intervalo": INTERVALO
        },
        True
    ),

    (
        "Plan por identificador",
        {
            "encuentros": [{
                "modalidad": "futura",
                "match_id": 5091428
            }]
        },
        True
    ),

    (
        "Abstención para goleadores",
        {
            "decision": "capacidad_no_disponible",
            "objetivo": "goleadores",
            "alcance": None,
            "encuentros": [],
            "mensaje_usuario": (
                "No existe un modelo individual "
                "autorizado para esta consulta."
            )
        },
        True
    ),

    (
        "Rechazo de encuentros duplicados",
        {
            "alcance": "multiple",
            "encuentros": [
                PARTIDO_1,
                PARTIDO_1
            ]
        },
        False
    ),

    (
        "Rechazo de identificadores duplicados",
        {
            "alcance": "multiple",
            "encuentros": [
                {
                    "modalidad": "futura",
                    "match_id": 5091428
                },
                {
                    "modalidad": "futura",
                    "match_id": 5091428,
                    "local_id": 42
                }
            ]
        },
        False
    ),

    (
        "Rechazo de intervalo invertido",
        {
            "alcance": "intervalo",
            "encuentros": [],
            "intervalo": {
                "fecha_inicio": "2026-12-09",
                "fecha_fin": "2026-12-08"
            }
        },
        False
    ),

    (
        "Rechazo de intervalo excesivo",
        {
            "alcance": "intervalo",
            "encuentros": [],
            "intervalo": {
                "fecha_inicio": "2026-12-01",
                "fecha_fin": "2027-02-01"
            }
        },
        False
    ),

    (
        "Rechazo de alcance múltiple incompleto",
        {
            "alcance": "multiple",
            "encuentros": [PARTIDO_1]
        },
        False
    ),

    (
        "Rechazo de lista vacía",
        {
            "alcance": "multiple",
            "encuentros": []
        },
        False
    ),

    (
        "Rechazo de intervalo sin fechas",
        {
            "alcance": "intervalo",
            "encuentros": [],
            "intervalo": None
        },
        False
    ),

    (
        "Rechazo de ejecución de goleadores con 1X2",
        {
            "objetivo": "goleadores"
        },
        False
    ),

    (
        "Rechazo de tareas en plan bloqueado",
        {
            "decision": "aclarar",
            "mensaje_usuario": "Información incompleta."
        },
        False
    ),

    (
        "Rechazo de encuentro incompleto",
        {
            "encuentros": [{
                "modalidad": "futura",
                "local_id": 42
            }]
        },
        False
    ),

    (
        "Rechazo de mezcla entre lista e intervalo",
        {
            "alcance": "intervalo",
            "encuentros": [PARTIDO_1],
            "intervalo": INTERVALO
        },
        False
    )
]


# ============================================================
# 4. EJECUTAR CONTROLES
# ============================================================

print("=" * 65)
print("VALIDACIÓN DEL CONTRATO PREDICTIVO MÚLTIPLE")
print("=" * 65)

controles = {}

for nombre, cambios, esperado in casos:

    try:

        plan = construir_plan(**cambios)

        aceptado = True
        error = None

    except ValidationError as e:

        aceptado = False
        error = str(e)

    correcto = aceptado == esperado

    controles[nombre] = correcto

    print(
        "[OK]" if correcto else "[FALLO]",
        nombre
    )

    if not correcto:

        print("  Esperado:", esperado)
        print("  Obtenido:", aceptado)
        print("  Error:", error)


# ============================================================
# 5. RESULTADO FINAL
# ============================================================

print("\n" + "=" * 65)
print("RESULTADO DE VALIDACIÓN")
print("=" * 65)

print(
    "Controles superados:",
    sum(controles.values()),
    "/",
    len(controles)
)

if not all(controles.values()):

    raise RuntimeError(
        "Existen controles pendientes."
    )

print("\n[OK] Contrato predictivo múltiple validado.")
