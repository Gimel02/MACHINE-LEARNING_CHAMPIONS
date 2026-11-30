
import sys
import json
import time

from pathlib import Path


RUTA_BACKEND = Path(__file__).resolve().parents[1]

RUTA_PROYECTO = (
    RUTA_BACKEND.parent.parent
    / "PROYECTO"
)

sys.path.insert(0, str(RUTA_BACKEND))
sys.path.insert(0, str(RUTA_PROYECTO / "src"))

from app.services.agente_runtime import (
    agente_runtime
)

from app.services.planificador_predictivo import (
    PlanificadorPredictivo
)

from app.services.interprete_multiple import (
    InterpreteMultiple
)

from app.services.resolvedor_multiple import (
    ResolvedorMultiple
)


# ============================================================
# 1. INICIALIZACIÓN DEL RUNTIME ORIGINAL
# ============================================================

estado = agente_runtime.inicializar()

if not estado["inicializado"]:

    raise RuntimeError(
        "No se pudo inicializar el runtime."
    )

print("[OK] Runtime científico inicializado")
print("[OK] Modelo:", estado["modelo_llm"])

planificador = PlanificadorPredictivo(
    agente_runtime.orquestador,
    RUTA_PROYECTO
)

planificador.inicializar()

interprete = InterpreteMultiple(
    planificador
)

resolver = ResolvedorMultiple(
    planificador
)

AHORA = "2026-11-29T00:00:00Z"


# ============================================================
# 2. CONSULTAS DE PRUEBA
# ============================================================

casos = [
    {
        "id": "M01",
        "nombre": "Encuentro individual",
        "pregunta": (
            "Pronostica el partido programado entre "
            "Barcelona como local y Manchester City "
            "como visitante el 8 de diciembre de 2026."
        ),
        "alcance": "individual",
        "decision": "ejecutar",
        "estado": "exitoso",
        "ids": {5091428},
        "cantidad": 1
    },
    {
        "id": "M02",
        "nombre": "Dos encuentros futuros",
        "pregunta": (
            "Genera los pronósticos de Barcelona "
            "como local contra Manchester City "
            "el 8 de diciembre de 2026, y Arsenal "
            "como local contra Real Madrid "
            "el 9 de diciembre de 2026. "
            "Presenta una comparación 1X2."
        ),
        "alcance": "multiple",
        "decision": "ejecutar",
        "estado": "exitoso",
        "ids": {5091428, 5159278},
        "cantidad": 2
    },
    {
        "id": "M03",
        "nombre": "Intervalo completo",
        "pregunta": (
            "Pronostica todos los partidos programados "
            "de Champions League del 8 al 9 "
            "de diciembre de 2026."
        ),
        "alcance": "intervalo",
        "decision": "ejecutar",
        "estado": "exitoso",
        "ids": None,
        "cantidad": 18,
        "intervalo": {
            "fecha_inicio": "2026-12-08",
            "fecha_fin": "2026-12-09"
        }
    },
    {
        "id": "M04",
        "nombre": "Resolución parcial",
        "pregunta": (
            "Pronostica Barcelona como local contra "
            "Manchester City el 8 de diciembre de 2026 "
            "y Real Madrid como local contra "
            "Manchester City el 25 de diciembre de 2026. "
            "Ambos como encuentros programados, "
            "sin convertirlos en simulaciones."
        ),
        "alcance": "multiple",
        "decision": "ejecutar",
        "estado": "parcial",
        "ids": {5091428},
        "cantidad": 1
    },
    {
        "id": "M05",
        "nombre": "Modalidades combinadas",
        "pregunta": (
            "Recupera la predicción histórica congelada "
            "de Athletic Club como local contra Arsenal "
            "del 16 de septiembre de 2025. "
            "También pronostica el partido futuro "
            "de Barcelona como local contra Manchester City "
            "del 8 de diciembre de 2026."
        ),
        "alcance": "multiple",
        "decision": "ejecutar",
        "estado": "exitoso",
        "ids": {2938, 5091428},
        "cantidad": 2
    },
    {
        "id": "M06",
        "nombre": "Predicción de goleadores",
        "pregunta": (
            "¿Qué jugadores tienen mayor probabilidad "
            "de marcar un gol en el encuentro "
            "Barcelona contra Manchester City "
            "del 8 de diciembre de 2026?"
        ),
        "alcance": None,
        "decision": "capacidad_no_disponible",
        "estado": "capacidad_no_disponible",
        "ids": set(),
        "cantidad": 0
    },
    {
        "id": "M07",
        "nombre": "Intervalo sin encuentros",
        "pregunta": (
            "Pronostica todos los partidos programados "
            "de Champions League del 25 de diciembre "
            "de 2026."
        ),
        "alcance": "intervalo",
        "decision": "ejecutar",
        "estado": "bloqueado",
        "ids": set(),
        "cantidad": 0,
        "intervalo": {
            "fecha_inicio": "2026-12-25",
            "fecha_fin": "2026-12-25"
        }
    }
]


# ============================================================
# 3. EJECUTAR LAS CONSULTAS
# ============================================================

resultados = []

for caso in casos:

    print("\n" + "=" * 65)

    print(
        caso["id"],
        "-",
        caso["nombre"]
    )

    print("=" * 65)

    print("Pregunta:", caso["pregunta"])

    inicio = time.perf_counter()

    tiempo_llm = None
    tiempo_resolucion = None

    try:

        plan = interprete.interpretar(
            caso["pregunta"],
            ahora=AHORA
        )

        tiempo_llm = (
            time.perf_counter() - inicio
        )

        inicio_resolucion = time.perf_counter()

        resultado = resolver.resolver_plan(
            plan,
            ahora=AHORA
        )

        tiempo_resolucion = (
            time.perf_counter()
            - inicio_resolucion
        )

        ids = {
            registro["plan"]["argumentos"]["match_id"]
            for registro in resultado["planes"]
        }

        correcto = (
            plan.decision == caso["decision"]
            and plan.alcance == caso["alcance"]
            and resultado["estado"] == caso["estado"]
            and resultado["resueltos"] == caso["cantidad"]
        )

        if caso["ids"] is not None:

            correcto = (
                correcto
                and ids == caso["ids"]
            )

        if "intervalo" in caso:

            correcto = (
                correcto
                and plan.intervalo is not None
                and plan.intervalo.model_dump()
                == caso["intervalo"]
            )

        if caso["id"] == "M04":

            correcto = (
                correcto
                and resultado["solicitados"] == 2
                and resultado["bloqueados"] == 1
            )

        if caso["id"] == "M05":

            modalidades = {
                registro["plan"]["argumentos"]["modalidad"]
                for registro in resultado["planes"]
            }

            correcto = (
                correcto
                and modalidades == {
                    "historica", "futura"
                }
            )

        if caso["id"] == "M06":

            correcto = (
                correcto
                and plan.objetivo == "goleadores"
                and not resultado["planes"]
            )

        print("\nPLAN INTERPRETADO")

        print(json.dumps(
            plan.model_dump(mode="json"),
            indent=2,
            ensure_ascii=False
        ))

        print("\nRESULTADO DE RESOLUCIÓN")

        resumen = {
            "estado": resultado["estado"],
            "solicitados": resultado["solicitados"],
            "resueltos": resultado["resueltos"],
            "bloqueados": resultado["bloqueados"],
            "duplicados": resultado["duplicados"],
            "match_ids": sorted(
                identificador
                for identificador in ids
                if identificador is not None
            ),
            "mensaje": resultado["mensaje"]
        }

        print(json.dumps(
            resumen,
            indent=2,
            ensure_ascii=False
        ))

        error = None

    except Exception as e:

        correcto = False

        error = (
            f"{type(e).__name__}: {e}"
        )

        print("[ERROR]", error)

    tiempo_total = (
        time.perf_counter() - inicio
    )

    print("\nTiempo total:",
          round(tiempo_total, 3), "s")

    if tiempo_llm is not None:

        print("Tiempo LLM:",
              round(tiempo_llm, 3), "s")

    if tiempo_resolucion is not None:

        print("Tiempo resolvedor:",
              round(tiempo_resolucion, 4), "s")

    resultados.append({
        "id": caso["id"],
        "correcto": correcto,
        "tiempo_llm": tiempo_llm,
        "tiempo_resolucion": tiempo_resolucion,
        "tiempo_total": tiempo_total,
        "error": error
    })


# ============================================================
# 4. RESULTADOS ACUMULADOS
# ============================================================

print("\n" + "=" * 65)

print("CONTROLES DEL INTÉRPRETE MÚLTIPLE")

print("=" * 65)

for resultado in resultados:

    print(
        "[OK]" if resultado["correcto"] else "[FALLO]",
        resultado["id"]
    )

aprobados = sum(
    resultado["correcto"]
    for resultado in resultados
)

print(
    "\nControles superados:",
    aprobados,
    "/",
    len(casos)
)


# ============================================================
# 5. RENDIMIENTO
# ============================================================

print("\n" + "=" * 65)
print("RENDIMIENTO POR CONSULTA")
print("=" * 65)

for resultado in resultados:

    print(
        resultado["id"],
        "| Total:",
        round(resultado["tiempo_total"], 3),
        "s"
    )

if aprobados != len(casos):

    print("\n[ATENCIÓN] Existen controles pendientes.")

    sys.exit(1)

print("\n[OK] Intérprete múltiple validado.")
