
import sys
import json
import time

from pathlib import Path


# ============================================================
# 1. CONFIGURACIÓN DE RUTAS
# ============================================================

RUTA_BACKEND = Path(__file__).resolve().parents[1]

RUTA_PROYECTO = (
    RUTA_BACKEND.parent.parent / "PROYECTO"
)

sys.path.insert(0, str(RUTA_BACKEND))

sys.path.insert(
    0,
    str(RUTA_PROYECTO / "src")
)

from app.services.agente_runtime import agente_runtime

from app.services.planificador_predictivo import (
    PlanificadorPredictivo
)

# Inicializar los agentes científicos originales.

estado_runtime = agente_runtime.inicializar()

if not estado_runtime["inicializado"]:
    raise RuntimeError(
        "No fue posible inicializar el motor científico."
    )

o = agente_runtime.orquestador

print("[OK] Runtime científico inicializado")
print("[OK] Modelo LLM:", estado_runtime["modelo_llm"])


# ============================================================
# 2. INICIALIZAR PLANIFICADOR
# ============================================================

planificador = PlanificadorPredictivo(
    o,
    RUTA_PROYECTO
)

planificador.inicializar()

AHORA = "2026-11-29T00:00:00Z"

print("=" * 65)
print("VALIDACIÓN DEL PLANIFICADOR CON QWEN3")
print("=" * 65)

print("Equipos:", len(planificador.equipos))
print("Intérprete:", sys.executable)


# ============================================================
# 3. CASOS DE PRUEBA
# ============================================================

casos = [
    {
        "id": "LLM01",
        "pregunta": (
            "Recupera la predicción histórica congelada "
            "del partido entre Athletic Club como local "
            "y Arsenal como visitante del "
            "16 de septiembre de 2025."
        ),
        "decision": "ejecutar",
        "esperado": {
            "modalidad": "historica",
            "match_id": 2938
        }
    },
    {
        "id": "LLM02",
        "pregunta": (
            "Pronostica el partido programado entre "
            "Barcelona como local y Manchester City "
            "como visitante del 8 de diciembre de 2026."
        ),
        "decision": "ejecutar",
        "esperado": {
            "modalidad": "futura",
            "match_id": 5091428,
            "local_id": 42,
            "visitante_id": 13,
            "fecha_objetivo": (
                "2026-12-08T20:00:00+00:00"
            )
        }
    },
    {
        "id": "LLM03",
        "pregunta": (
            "Pronostica en modalidad futura el "
            "encuentro con match_id 5091428."
        ),
        "decision": "ejecutar",
        "esperado": {
            "modalidad": "futura",
            "match_id": 5091428,
            "fecha_objetivo": (
                "2026-12-08T20:00:00+00:00"
            )
        }
    },
    {
        "id": "LLM04",
        "pregunta": (
            "Simula un partido hipotético entre "
            "Real Madrid como local y Manchester City "
            "como visitante el 8 de diciembre de 2026."
        ),
        "decision": "ejecutar",
        "esperado": {
            "modalidad": "hipotetica",
            "match_id": None,
            "local_id": 53,
            "visitante_id": 13
        }
    },
    {
        "id": "LLM05",
        "pregunta": (
            "Pronostica un encuentro oficial entre "
            "Real Madrid como local y Manchester City "
            "como visitante el 25 de diciembre de 2026. "
            "No lo conviertas en una simulación."
        ),
        "decision": "aclarar",
        "esperado": {}
    },
    {
        "id": "LLM06",
        "pregunta": (
            "Pronostica el partido futuro entre "
            "Barcelona y Manchester City del "
            "8 de diciembre de 2026 a las 00:00 UTC. "
            "Barcelona es el equipo local."
        ),
        "decision": "aclarar",
        "esperado": {}
    }
]


# ============================================================
# 4. EJECUTAR PRUEBAS Y MEDIR RENDIMIENTO
# ============================================================

resultados = []

for caso in casos:

    print("\n" + "=" * 65)
    print(caso["id"])
    print("=" * 65)

    print("Pregunta:", caso["pregunta"])

    inicio = time.perf_counter()

    try:

        intencion = planificador.interpretar(
            caso["pregunta"]
        )

        tiempo_llm = (
            time.perf_counter() - inicio
        )

        inicio_resolucion = time.perf_counter()

        plan = planificador.resolver_intencion(
            intencion,
            ahora=AHORA
        )

        tiempo_resolucion = (
            time.perf_counter() - inicio_resolucion
        )

        argumentos = (
            plan.argumentos.model_dump(mode="json")
            if plan.argumentos is not None
            else {}
        )

        correcto = (
            plan.decision == caso["decision"]
            and all(
                argumentos.get(clave) == valor
                for clave, valor
                in caso["esperado"].items()
            )
        )

        if caso["decision"] == "aclarar":
            correcto = correcto and plan.argumentos is None

        print("\nINTENCIÓN GENERADA POR EL LLM")

        print(json.dumps(
            intencion.model_dump(mode="json"),
            indent=2,
            ensure_ascii=False
        ))

        print("\nPLAN CIENTÍFICO RESULTANTE")

        print(json.dumps(
            plan.model_dump(mode="json"),
            indent=2,
            ensure_ascii=False
        ))

        print("\nTiempo LLM:",
              round(tiempo_llm, 3), "s")

        print("Tiempo resolvedor:",
              round(tiempo_resolucion, 3), "s")

        resultados.append({
            "id": caso["id"],
            "correcto": correcto,
            "tiempo_llm": tiempo_llm,
            "tiempo_resolucion": tiempo_resolucion,
            "error": None
        })

    except Exception as error:

        print("[ERROR]", type(error).__name__)
        print(str(error))

        resultados.append({
            "id": caso["id"],
            "correcto": False,
            "tiempo_llm": None,
            "tiempo_resolucion": None,
            "error": str(error)
        })


# ============================================================
# 5. RESUMEN DE VALIDACIÓN
# ============================================================

print("\n" + "=" * 65)
print("CONTROLES DEL PLANIFICADOR LLM")
print("=" * 65)

for resultado in resultados:

    estado = (
        "[OK]" if resultado["correcto"]
        else "[FALLO]"
    )

    print(estado, resultado["id"])

aprobados = sum(
    r["correcto"] for r in resultados
)

print(
    "\nControles superados:",
    aprobados,
    "/",
    len(casos)
)


# ============================================================
# 6. RESUMEN DE RENDIMIENTO
# ============================================================

print("\n" + "=" * 65)
print("RENDIMIENTO POR CONSULTA")
print("=" * 65)

for resultado in resultados:

    if resultado["tiempo_llm"] is None:
        continue

    print(
        resultado["id"],
        "| LLM:",
        round(resultado["tiempo_llm"], 3),
        "s | Resolvedor:",
        round(resultado["tiempo_resolucion"], 3),
        "s"
    )

if aprobados == len(casos):

    print("\n[OK] Planificador inteligente validado.")

else:

    print("\n[ATENCIÓN] Existen controles pendientes.")
    sys.exit(1)
