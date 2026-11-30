
import sys
import json
import time

from pathlib import Path


RUTA_BACKEND = Path(__file__).resolve().parents[1]

RUTA_PROYECTO = (
    RUTA_BACKEND.parent.parent / "PROYECTO"
)

sys.path.insert(0, str(RUTA_BACKEND))
sys.path.insert(0, str(RUTA_PROYECTO / "src"))

import agentes_champions_orquestador as o

from app.services.planificador_predictivo import (
    PlanificadorPredictivo
)

from app.services.planificador_multiple import (
    PlanPredictivoMultiple
)

from app.services.resolvedor_multiple import (
    ResolvedorMultiple
)


# ============================================================
# 1. INICIALIZAR COMPONENTES
# ============================================================

planificador = PlanificadorPredictivo(
    o,
    RUTA_PROYECTO
)

planificador.inicializar()

resolver = ResolvedorMultiple(
    planificador,
    max_encuentros=18
)

AHORA = "2026-11-29T00:00:00Z"

print("=" * 65)
print("VALIDACIÓN DEL RESOLVEDOR MÚLTIPLE")
print("=" * 65)

print("Equipos:", len(planificador.equipos))

print(
    "Calendario:",
    len(planificador.resolvedor.calendario)
)


# ============================================================
# 2. DEFINIR ENCUENTROS
# ============================================================

BARCELONA = {
    "modalidad": "futura",
    "local_id": 42,
    "visitante_id": 13,
    "fecha_objetivo": "2026-12-08",
    "precision_temporal": "dia"
}

ARSENAL = {
    "modalidad": "futura",
    "local_id": 2,
    "visitante_id": 53,
    "fecha_objetivo": "2026-12-09",
    "precision_temporal": "dia"
}

BARCELONA_ID = {
    "modalidad": "futura",
    "match_id": 5091428
}

INEXISTENTE = {
    "modalidad": "futura",
    "local_id": 53,
    "visitante_id": 13,
    "fecha_objetivo": "2026-12-25",
    "precision_temporal": "dia"
}

HISTORICO = {
    "modalidad": "historica",
    "local_id": 40,
    "visitante_id": 2,
    "fecha_objetivo": "2025-09-16",
    "precision_temporal": "dia"
}


# ============================================================
# 3. CONSTRUIR PLANES
# ============================================================

def plan_lista(encuentros):

    return PlanPredictivoMultiple.model_validate({
        "decision": "ejecutar",
        "objetivo": "resultado_1x2",
        "alcance": (
            "individual"
            if len(encuentros) == 1
            else "multiple"
        ),
        "encuentros": encuentros,
        "justificacion": "Prueba controlada."
    })


def plan_intervalo(inicio, fin):

    return PlanPredictivoMultiple.model_validate({
        "decision": "ejecutar",
        "objetivo": "resultado_1x2",
        "alcance": "intervalo",
        "encuentros": [],
        "intervalo": {
            "fecha_inicio": inicio,
            "fecha_fin": fin
        },
        "justificacion": "Prueba controlada."
    })


def ejecutar(plan, motor=resolver):

    inicio = time.perf_counter()

    resultado = motor.resolver_plan(
        plan,
        ahora=AHORA
    )

    resultado["tiempo_segundos"] = (
        time.perf_counter() - inicio
    )

    return resultado


def ids(resultado):

    return {
        registro["plan"]["argumentos"]["match_id"]
        for registro in resultado["planes"]
    }


# ============================================================
# 4. CASOS DE PRUEBA
# ============================================================

multiple = ejecutar(
    plan_lista([BARCELONA, ARSENAL])
)

parcial = ejecutar(
    plan_lista([BARCELONA, INEXISTENTE])
)

duplicado = ejecutar(
    plan_lista([BARCELONA, BARCELONA_ID])
)

modalidades = ejecutar(
    plan_lista([HISTORICO, BARCELONA])
)

intervalo = ejecutar(
    plan_intervalo(
        "2026-12-08",
        "2026-12-09"
    )
)

vacio = ejecutar(
    plan_intervalo(
        "2026-12-25",
        "2026-12-25"
    )
)

pasado = ejecutar(
    plan_intervalo(
        "2025-09-16",
        "2025-09-16"
    )
)

limitado = ejecutar(
    plan_intervalo(
        "2026-12-08",
        "2026-12-09"
    ),
    motor=ResolvedorMultiple(
        planificador,
        max_encuentros=1
    )
)

goleadores = ejecutar(
    PlanPredictivoMultiple.model_validate({
        "decision": "capacidad_no_disponible",
        "objetivo": "goleadores",
        "justificacion": "Capacidad no autorizada.",
        "mensaje_usuario": (
            "No hay un modelo individual autorizado."
        )
    })
)


# ============================================================
# 5. RESUMIR RESULTADOS
# ============================================================

resultados = {
    "Dos encuentros": multiple,
    "Resolución parcial": parcial,
    "Duplicado indirecto": duplicado,
    "Modalidades combinadas": modalidades,
    "Intervalo completo": intervalo,
    "Intervalo vacío": vacio,
    "Intervalo pasado": pasado,
    "Límite de encuentros": limitado,
    "Goleadores": goleadores
}

for nombre, resultado in resultados.items():

    print("\n" + "=" * 65)
    print(nombre.upper())
    print("=" * 65)

    resumen = {
        "estado": resultado["estado"],
        "solicitados": resultado["solicitados"],
        "resueltos": resultado["resueltos"],
        "bloqueados": resultado["bloqueados"],
        "duplicados": resultado["duplicados"],
        "match_ids": sorted(
            i for i in ids(resultado)
            if i is not None
        ),
        "mensaje": resultado["mensaje"],
        "tiempo_segundos": round(
            resultado["tiempo_segundos"],
            4
        )
    }

    print(json.dumps(
        resumen,
        indent=2,
        ensure_ascii=False
    ))


# ============================================================
# 6. VALIDAR CONTROLES
# ============================================================

controles = {

    "Resolución de dos encuentros":
        multiple["estado"] == "exitoso"
        and multiple["resueltos"] == 2,

    "Identificadores múltiples correctos":
        ids(multiple) == {5091428, 5159278},

    "Conservación de resultados parciales":
        parcial["estado"] == "parcial"
        and parcial["resueltos"] == 1
        and parcial["bloqueados"] == 1,

    "Incidencia del encuentro bloqueado":
        len(parcial["incidencias"]) == 1,

    "Detección de duplicado indirecto":
        duplicado["resueltos"] == 1
        and duplicado["duplicados"] == 1,

    "Conservación de modalidades combinadas":
        modalidades["resueltos"] == 2
        and ids(modalidades) == {2938, 5091428},

    "Intervalo con encuentros":
        intervalo["solicitados"] > 0,

    "Intervalo conserva todos los encuentros":
        intervalo["estado"] == "exitoso"
        and intervalo["resueltos"]
        == intervalo["solicitados"],

    "Intervalo incluye ambos encuentros conocidos":
        {5091428, 5159278}.issubset(
            ids(intervalo)
        ),

    "Intervalo sin encuentros bloqueado":
        vacio["estado"] == "bloqueado"
        and vacio["solicitados"] == 0,

    "Exclusión de encuentros pasados":
        pasado["estado"] == "bloqueado"
        and pasado["resueltos"] == 0,

    "Límite sin truncamiento silencioso":
        limitado["estado"] == "bloqueado"
        and limitado["solicitados"] > 1
        and not limitado["planes"],

    "Abstención para goleadores":
        goleadores["estado"]
        == "capacidad_no_disponible"
        and not goleadores["planes"],

    "Cobertura completa de solicitudes":
        all(
            r["solicitados"] == (
                r["resueltos"]
                + r["bloqueados"]
                + r["duplicados"]
            )
            for r in resultados.values()
        ),

    "Conservación del contrato científico":
        all(
            isinstance(
                o.PlanPredictivo84123.model_validate(
                    registro["plan"]
                ),
                o.PlanPredictivo84123
            )
            for r in resultados.values()
            for registro in r["planes"]
        )
}


# ============================================================
# 7. RESULTADOS FINALES
# ============================================================

print("\n" + "=" * 65)
print("CONTROLES DEL RESOLVEDOR MÚLTIPLE")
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

print("\n[OK] Resolvedor múltiple validado.")
