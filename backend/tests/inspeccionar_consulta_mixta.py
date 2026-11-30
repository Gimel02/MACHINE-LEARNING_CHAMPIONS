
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

from app.services.agente_runtime import (
    agente_runtime
)

from app.services.planificador_predictivo import (
    PlanificadorPredictivo
)

from app.services.interprete_multiple import (
    InterpreteMultiple
)


# ============================================================
# 1. INICIALIZAR EL RUNTIME
# ============================================================

estado = agente_runtime.inicializar()

if not estado["inicializado"]:

    raise RuntimeError(
        "Runtime no inicializado."
    )

o = agente_runtime.orquestador

planificador = PlanificadorPredictivo(
    o,
    RUTA_PROYECTO
)

planificador.inicializar()

interprete = InterpreteMultiple(
    planificador
)


# ============================================================
# 2. CONSULTA ORIGINAL
# ============================================================

pregunta = (
    "¿Cuántas victorias consiguió Barcelona "
    "en la temporada 2025-2026 y cuál es su "
    "pronóstico como local contra Manchester City "
    "el 8 de diciembre de 2026?"
)

print("=" * 65)
print("CONSULTA ORIGINAL")
print("=" * 65)

print(pregunta)


# ============================================================
# 3. INSPECCIONAR DESCOMPOSICIÓN
# ============================================================

inicio = time.perf_counter()

descomposicion = (
    o.descomponer_consulta_mixta_841210(
        pregunta
    )
)

print("\n" + "=" * 65)
print("DESCOMPOSICIÓN DEL SUPERVISOR")
print("=" * 65)

print(json.dumps(
    descomposicion.model_dump(mode="json"),
    indent=2,
    ensure_ascii=False
))

print(
    "Tiempo:",
    round(time.perf_counter() - inicio, 3),
    "s"
)


# ============================================================
# 4. VERIFICAR CATÁLOGO DE EQUIPOS
# ============================================================

print("\n" + "=" * 65)
print("IDENTIFICADORES DEL CATÁLOGO")
print("=" * 65)

for identificador in [42, 13, 2]:

    print(
        identificador,
        "->",
        planificador.equipos.get(
            identificador
        )
    )


# ============================================================
# 5. COMPARAR INTERPRETACIONES
# ============================================================

consultas = {
    "A - Rama predictiva descompuesta":
        descomposicion.consulta_predictiva,

    "B - Consulta predictiva explícita": (
        "Pronostica el partido programado "
        "entre Barcelona como local y "
        "Manchester City como visitante "
        "el 8 de diciembre de 2026."
    )
}

for nombre, consulta in consultas.items():

    print("\n" + "=" * 65)
    print(nombre)
    print("=" * 65)

    print("Consulta recibida:", consulta)

    inicio = time.perf_counter()

    try:

        plan = interprete.interpretar(
            consulta
        )

        print(json.dumps(
            plan.model_dump(mode="json"),
            indent=2,
            ensure_ascii=False
        ))

        correcto = (
            plan.decision == "ejecutar"
            and len(plan.encuentros) == 1
            and plan.encuentros[0].local_id == 42
            and plan.encuentros[0].visitante_id == 13
            and plan.encuentros[0].modalidad == "futura"
            and plan.encuentros[0].fecha_objetivo
            == "2026-12-08"
        )

        print(
            "\nCorrespondencia:",
            "[OK]" if correcto else "[FALLO]"
        )

    except Exception as error:

        print(
            "[ERROR]",
            type(error).__name__,
            str(error)
        )

    print(
        "Tiempo:",
        round(time.perf_counter() - inicio, 3),
        "s"
    )


# ============================================================
# 6. VALIDAR RECUPERACIÓN DE CONTEXTO
# ============================================================

casos_contexto = [

    {
        "id": "C01",
        "nombre": "Referencia posesiva Barcelona",

        "original": (
            "¿Cuántas victorias consiguió Barcelona "
            "en la temporada 2025-2026 y cuál es su "
            "pronóstico como local contra Manchester City "
            "el 8 de diciembre de 2026?"
        ),

        "predictiva": (
            "¿Cuál es su pronóstico como local contra "
            "Manchester City el 8 de diciembre de 2026?"
        ),

        "local_id": 42,
        "visitante_id": 13,
        "fecha": "2026-12-08"
    },

    {
        "id": "C02",
        "nombre": "Referencia a otro equipo",

        "original": (
            "Consulta las victorias históricas de Arsenal "
            "y pronostica el encuentro de este equipo "
            "como local contra Real Madrid "
            "el 9 de diciembre de 2026."
        ),

        "predictiva": (
            "Pronostica el encuentro de este equipo "
            "como local contra Real Madrid "
            "el 9 de diciembre de 2026."
        ),

        "local_id": 2,
        "visitante_id": 53,
        "fecha": "2026-12-09"
    },

    {
        "id": "C03",
        "nombre": "Referencia al equipo visitante",

        "original": (
            "Analiza el rendimiento histórico de "
            "Manchester City y pronostica su encuentro "
            "como visitante contra Barcelona "
            "el 8 de diciembre de 2026."
        ),

        "predictiva": (
            "Pronostica su encuentro como visitante "
            "contra Barcelona el 8 de diciembre de 2026."
        ),

        "local_id": 42,
        "visitante_id": 13,
        "fecha": "2026-12-08"
    }
]


controles_contexto = {}


for caso in casos_contexto:

    print("\n" + "=" * 65)
    print(caso["id"], "-", caso["nombre"])
    print("=" * 65)

    inicio = time.perf_counter()

    try:

        plan = interprete.interpretar(
            pregunta=caso["predictiva"],
            contexto_original=caso["original"],
            ahora="2026-11-29T00:00:00Z"
        )

        print(json.dumps(
            plan.model_dump(mode="json"),
            indent=2,
            ensure_ascii=False
        ))

        correcto = (
            plan.decision == "ejecutar"
            and plan.objetivo == "resultado_1x2"
            and plan.alcance == "individual"
            and len(plan.encuentros) == 1
            and plan.encuentros[0].local_id
            == caso["local_id"]
            and plan.encuentros[0].visitante_id
            == caso["visitante_id"]
            and plan.encuentros[0].fecha_objetivo
            == caso["fecha"]
            and plan.encuentros[0].modalidad
            == "futura"
        )

    except Exception as error:

        correcto = False

        print(
            "[ERROR]",
            type(error).__name__,
            str(error)
        )

    controles_contexto[caso["id"]] = correcto

    print(
        "[OK]" if correcto else "[FALLO]",
        "Correspondencia contextual"
    )

    print(
        "Tiempo:",
        round(time.perf_counter() - inicio, 3),
        "s"
    )


# ============================================================
# 7. CONTROL DE REFERENCIA AMBIGUA
# ============================================================

print("\n" + "=" * 65)
print("C04 - REFERENCIA AMBIGUA")
print("=" * 65)

try:

    plan_ambiguo = interprete.interpretar(

        pregunta=(
            "Pronostica su partido como local contra "
            "Manchester City el 8 de diciembre de 2026."
        ),

        contexto_original=(
            "Analiza las victorias de Barcelona y Arsenal. "
            "Pronostica su partido como local contra "
            "Manchester City el 8 de diciembre de 2026."
        ),

        ahora="2026-11-29T00:00:00Z"
    )

    print(json.dumps(
        plan_ambiguo.model_dump(mode="json"),
        indent=2,
        ensure_ascii=False
    ))

    controles_contexto["C04"] = (
        plan_ambiguo.decision == "aclarar"
        and not plan_ambiguo.encuentros
    )

except Exception as error:

    controles_contexto["C04"] = False

    print(
        "[ERROR]",
        type(error).__name__,
        str(error)
    )


# ============================================================
# 8. RESULTADOS
# ============================================================

print("\n" + "=" * 65)
print("CONTROLES DE RECUPERACIÓN CONTEXTUAL")
print("=" * 65)

for nombre, correcto in controles_contexto.items():

    print(
        "[OK]" if correcto else "[FALLO]",
        nombre
    )

print(
    "\nControles superados:",
    sum(controles_contexto.values()),
    "/",
    len(controles_contexto)
)

if not all(controles_contexto.values()):

    raise RuntimeError(
        "Existen controles contextuales pendientes."
    )

print("\n[OK] Recuperación contextual validada.")
