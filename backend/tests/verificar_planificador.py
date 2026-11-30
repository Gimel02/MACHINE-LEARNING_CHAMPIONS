
import sys
import json

from pathlib import Path


RUTA_BACKEND = Path(__file__).resolve().parents[1]

RUTA_PROYECTO = (
    RUTA_BACKEND.parent.parent
    / "PROYECTO"
)

sys.path.insert(0, str(RUTA_BACKEND))

sys.path.insert(
    0,
    str(RUTA_PROYECTO / "src")
)

import agentes_champions_orquestador as o

from app.services.planificador_predictivo import (
    PlanificadorPredictivo
)


planificador = PlanificadorPredictivo(
    o,
    RUTA_PROYECTO
)

planificador.inicializar()

AHORA = "2026-11-29T00:00:00Z"

print("=" * 65)
print("VALIDACIÓN DEL ADAPTADOR PREDICTIVO")
print("=" * 65)

print("Equipos disponibles:", len(planificador.equipos))


# ============================================================
# 1. CREAR INTENCIONES CONTROLADAS
# ============================================================

def resolver(**argumentos):

    return planificador.resolver_intencion(
        {
            "decision": "ejecutar",
            "argumentos": argumentos,
            "justificacion": "Prueba controlada.",
            "mensaje_usuario": None
        },
        ahora=AHORA
    )


historico = resolver(
    modalidad="historica",
    local_id=40,
    visitante_id=2,
    fecha_objetivo="2025-09-16"
)

historico_id = resolver(
    modalidad="historica",
    match_id=2938
)

futuro = resolver(
    modalidad="futura",
    local_id=42,
    visitante_id=13,
    fecha_objetivo="2026-12-08"
)

futuro_id = resolver(
    modalidad="futura",
    match_id=5091428
)

hipotetico = resolver(
    modalidad="hipotetica",
    local_id=53,
    visitante_id=13,
    fecha_objetivo="2026-12-08"
)

inexistente = resolver(
    modalidad="futura",
    local_id=53,
    visitante_id=13,
    fecha_objetivo="2026-12-25"
)

hora_incorrecta = resolver(
    modalidad="futura",
    local_id=42,
    visitante_id=13,
    fecha_objetivo="2026-12-08T00:00:00Z",
    precision_temporal="exacta"
)

equipo_desconocido = resolver(
    modalidad="futura",
    local_id=999999999,
    visitante_id=13,
    fecha_objetivo="2026-12-08"
)


# ============================================================
# 2. MOSTRAR RESULTADOS
# ============================================================

resultados = {
    "Histórico por equipos": historico,
    "Histórico por ID": historico_id,
    "Futuro por día": futuro,
    "Futuro por ID": futuro_id,
    "Hipotético": hipotetico,
    "Inexistente": inexistente,
    "Hora incorrecta": hora_incorrecta,
    "Equipo desconocido": equipo_desconocido
}

for nombre, resultado in resultados.items():

    print("\n" + "=" * 65)
    print(nombre.upper())
    print("=" * 65)

    print(json.dumps(
        resultado.model_dump(mode="json"),
        indent=2,
        ensure_ascii=False
    ))


# ============================================================
# 3. CONTROLES
# ============================================================

def argumentos(plan):

    if plan.argumentos is None:
        return {}

    return plan.argumentos.model_dump()


controles = {

    "Contrato original conservado":
        all(
            isinstance(p, o.PlanPredictivo84123)
            for p in resultados.values()
        ),

    "Histórico por equipos":
        argumentos(historico).get("match_id") == 2938,

    "Histórico sin argumentos incompatibles":
        all(
            argumentos(historico).get(campo) is None
            for campo in [
                "local_id",
                "visitante_id",
                "fecha_objetivo"
            ]
        ),

    "Histórico por ID consistente":
        argumentos(historico) == argumentos(historico_id),

    "Futuro por día":
        argumentos(futuro).get("match_id") == 5091428,

    "Hora recuperada del calendario":
        argumentos(futuro).get("fecha_objetivo")
        == "2026-12-08T20:00:00+00:00",

    "Futuro por ID consistente":
        argumentos(futuro) == argumentos(futuro_id),

    "Modalidad hipotética conservada":
        argumentos(hipotetico).get("modalidad")
        == "hipotetica",

    "Simulación sin match_id":
        hipotetico.decision == "ejecutar"
        and argumentos(hipotetico).get("match_id") is None,

    "Encuentro inexistente bloqueado":
        inexistente.decision == "aclarar"
        and inexistente.argumentos is None,

    "Hora incorrecta rechazada":
        hora_incorrecta.decision == "aclarar",

    "Equipo desconocido rechazado":
        equipo_desconocido.decision == "aclarar"
}

print("\n" + "=" * 65)
print("CONTROLES DEL PLANIFICADOR")
print("=" * 65)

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

print("\n[OK] Adaptador predictivo validado.")
