
import sys
import json
import math

from pathlib import Path
from uuid import uuid4


RUTA_BACKEND = Path(__file__).resolve().parents[1]

RUTA_PROYECTO = (
    RUTA_BACKEND.parent.parent / "PROYECTO"
)

sys.path.insert(0, str(RUTA_BACKEND))
sys.path.insert(0, str(RUTA_PROYECTO / "src"))

from app.services.agente_runtime import agente_runtime

from app.services.planificador_predictivo import (
    PlanificadorPredictivo
)

from app.services.planificador_multiple import (
    PlanPredictivoMultiple
)

from app.services.resolvedor_multiple import (
    ResolvedorMultiple
)

from app.services.ejecutor_multiple import (
    EjecutorMultiple
)


# ============================================================
# 1. INICIALIZACIÓN
# ============================================================

estado_runtime = agente_runtime.inicializar()

if not estado_runtime["inicializado"]:

    raise RuntimeError(
        "Runtime no inicializado."
    )

o = agente_runtime.orquestador

planificador = PlanificadorPredictivo(
    o,
    RUTA_PROYECTO
)

planificador.inicializar()

resolver = ResolvedorMultiple(
    planificador
)

ejecutor = EjecutorMultiple(o)

AHORA = "2026-11-29T00:00:00Z"

print("=" * 65)
print("VALIDACIÓN DEL EJECUTOR PREDICTIVO MÚLTIPLE")
print("=" * 65)


# ============================================================
# 2. ENCUENTROS CONTROLADOS
# ============================================================

BARCELONA = {
    "modalidad": "futura",
    "match_id": 5091428
}

ARSENAL = {
    "modalidad": "futura",
    "match_id": 5159278
}

HISTORICO = {
    "modalidad": "historica",
    "match_id": 2938
}

HIPOTETICO = {
    "modalidad": "hipotetica",
    "local_id": 53,
    "visitante_id": 13,
    "fecha_objetivo": "2026-12-08",
    "precision_temporal": "dia"
}

INEXISTENTE = {
    "modalidad": "futura",
    "local_id": 53,
    "visitante_id": 13,
    "fecha_objetivo": "2026-12-25",
    "precision_temporal": "dia"
}


# ============================================================
# 3. FUNCIONES AUXILIARES
# ============================================================

def construir_plan(encuentros):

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


def ejecutar(nombre, plan, pregunta):

    print("\n" + "=" * 65)
    print(nombre)
    print("=" * 65)

    resolucion = resolver.resolver_plan(
        plan,
        ahora=AHORA
    )

    resultado = ejecutor.ejecutar(
        resolucion=resolucion,
        pregunta=pregunta,
        sesion_id=str(uuid4())
    )

    print("Estado:", resultado["estado"])

    for registro in resultado["resultados"]:

        prediccion = registro["prediccion"]

        if prediccion is None:

            print(
                "[BLOQUEADO]",
                registro["motivo"]
            )

            continue

        datos = prediccion["datos_verificados"]

        resumen = {
            "modalidad": datos.get("modalidad"),
            "match_id": datos.get("match_id"),
            "local_id": datos.get("local_id"),
            "visitante_id": datos.get("visitante_id"),
            "probabilidades": datos.get("probabilidades"),
            "goles_esperados": datos.get("goles_esperados"),
            "modelo": datos.get("modelo"),
            "dictamen": prediccion["dictamen"],
            "autorizado": prediccion[
                "autorizado_para_respuesta"
            ],
            "tiempos": registro["tiempos"]
        }

        print(json.dumps(
            resumen,
            indent=2,
            ensure_ascii=False,
            default=str
        ))

    print(
        "\nPredicciones autorizadas:",
        resultado["predicciones_autorizadas"]
    )

    print(
        "Fallos de ejecución:",
        resultado["fallos_ejecucion"]
    )

    print(
        "Bloqueados en resolución:",
        resultado["bloqueados_resolucion"]
    )

    print(
        "Tiempo total:",
        round(resultado["tiempo_segundos"], 4),
        "s"
    )

    return resultado


# ============================================================
# 4. CASOS DE EJECUCIÓN CIENTÍFICA
# ============================================================

multiple = ejecutar(
    "E01 - DOS PRONÓSTICOS FUTUROS",
    construir_plan([
        BARCELONA,
        ARSENAL
    ]),
    (
        "Pronostica los encuentros futuros "
        "5091428 y 5159278."
    )
)

parcial = ejecutar(
    "E02 - ENCUENTRO VÁLIDO Y NO LOCALIZADO",
    construir_plan([
        BARCELONA,
        INEXISTENTE
    ]),
    (
        "Pronostica Barcelona contra Manchester City "
        "el 8 de diciembre de 2026 y Real Madrid "
        "contra Manchester City el 25 de diciembre "
        "de 2026, como encuentros programados."
    )
)

combinadas = ejecutar(
    "E03 - MODALIDADES COMBINADAS",
    construir_plan([
        HISTORICO,
        BARCELONA,
        HIPOTETICO
    ]),
    (
        "Recupera la predicción histórica 2938, "
        "pronostica el encuentro futuro 5091428 "
        "y simula Real Madrid contra Manchester City "
        "el 8 de diciembre de 2026."
    )
)

bloqueado = ejecutar(
    "E04 - ABSTENCIÓN PARA GOLEADORES",
    PlanPredictivoMultiple.model_validate({
        "decision": "capacidad_no_disponible",
        "objetivo": "goleadores",
        "justificacion": "Capacidad no autorizada.",
        "mensaje_usuario": (
            "No hay un predictor individual autorizado."
        )
    }),
    "¿Qué jugador tiene mayor probabilidad de marcar?"
)


# ============================================================
# 5. RECUPERAR RESULTADOS AUTORIZADOS
# ============================================================

def predicciones(resultado):

    return [
        registro["prediccion"]
        for registro in resultado["resultados"]
        if registro["estado"] == "exitoso"
        and registro["prediccion"] is not None
    ]


def ids(resultado):

    return {
        p["datos_verificados"].get("match_id")
        for p in predicciones(resultado)
    }


todas = (
    predicciones(multiple)
    + predicciones(parcial)
    + predicciones(combinadas)
)


# ============================================================
# 6. CONTROLES CIENTÍFICOS Y FUNCIONALES
# ============================================================

controles = {

    "Dos pronósticos futuros autorizados":
        multiple["estado"] == "exitoso"
        and multiple["predicciones_autorizadas"] == 2,

    "Identificadores conservados":
        ids(multiple) == {5091428, 5159278},

    "Resultado parcial conservado":
        parcial["estado"] == "parcial"
        and parcial["predicciones_autorizadas"] == 1,

    "Encuentro no localizado contabilizado":
        parcial["bloqueados_resolucion"] == 1,

    "Tres modalidades ejecutadas":
        combinadas["predicciones_autorizadas"] == 3,

    "Modalidades conservadas":
        {
            p["datos_verificados"]["modalidad"]
            for p in predicciones(combinadas)
        } == {
            "historica",
            "futura",
            "hipotetica"
        },

    "Abstención sin ejecutar modelos":
        bloqueado["estado"] == "capacidad_no_disponible"
        and not bloqueado["resultados"],

    "Cantidad total de inferencias autorizadas":
        len(todas) == 6,

    "Dictámenes favorables":
        bool(todas)
        and all(
            p["dictamen"] in {
                "aprobado",
                "aprobado_con_observaciones"
            }
            for p in todas
        ),

    "Autorización explícita del auditor":
        bool(todas)
        and all(
            p["autorizado_para_respuesta"] is True
            for p in todas
        ),

    "Probabilidades normalizadas":
        bool(todas)
        and all(
            math.isclose(
                sum(
                    p["datos_verificados"]["probabilidades"][c]
                    for c in [
                        "local",
                        "empate",
                        "visitante"
                    ]
                ),
                1.0,
                rel_tol=0,
                abs_tol=1e-6
            )
            for p in todas
        ),

    "Cobertura completa de encuentros":
        all(
            r["solicitados"] == (
                r["predicciones_autorizadas"]
                + r["fallos_ejecucion"]
                + r["bloqueados_resolucion"]
                + r["duplicados"]
            )
            for r in [
                multiple,
                parcial,
                combinadas,
                bloqueado
            ]
        )
}


# ============================================================
# 7. RESULTADOS FINALES
# ============================================================

print("\n" + "=" * 65)
print("CONTROLES DEL EJECUTOR MÚLTIPLE")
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

print("\n[OK] Ejecutor predictivo múltiple validado.")



# ============================================================
# 8. VALIDAR CONSOLIDACIÓN ESTRUCTURADA
# ============================================================

from app.services.consolidador_predictivo import (
    ConsolidadorPredictivo
)

consolidador = ConsolidadorPredictivo(
    planificador
)

c_multiple = consolidador.consolidar(multiple)
c_parcial = consolidador.consolidar(parcial)
c_combinadas = consolidador.consolidar(combinadas)
c_bloqueado = consolidador.consolidar(bloqueado)

tabla_multiple = consolidador.tabla_markdown(
    c_multiple
)

tabla_parcial = consolidador.tabla_markdown(
    c_parcial
)

tabla_combinadas = consolidador.tabla_markdown(
    c_combinadas
)

print("\n" + "=" * 65)
print("TABLA COMPARATIVA DE ENCUENTROS FUTUROS")
print("=" * 65)

print(tabla_multiple)

print("\n" + "=" * 65)
print("TABLA DE MODALIDADES COMBINADAS")
print("=" * 65)

print(tabla_combinadas)

print("\n" + "=" * 65)
print("RESPUESTA PARCIAL")
print("=" * 65)

print(tabla_parcial)


# ============================================================
# 9. COMPROBAR CONSERVACIÓN DE DATOS
# ============================================================

pares = [
    (multiple, c_multiple),
    (parcial, c_parcial),
    (combinadas, c_combinadas)
]

probabilidades_intactas = True
limitaciones_intactas = True
huellas_intactas = True

for original, consolidado in pares:

    registros = {
        r["indice"]: r["prediccion"]
        for r in original["resultados"]
        if r["estado"] == "exitoso"
    }

    for fila in consolidado["predicciones"]:

        fuente = registros[fila["indice"]]

        probabilidades_intactas &= (
            fila["probabilidades"]
            == fuente["datos_verificados"][
                "probabilidades"
            ]
        )

        limitaciones_intactas &= (
            fila["limitaciones"]
            == fuente["limitaciones"]
        )

        huellas_intactas &= (
            fila["huella_resultado"]
            == fuente["huella_resultado"]
        )


controles_consolidacion = {

    "Dos predicciones futuras conservadas":
        len(c_multiple["predicciones"]) == 2,

    "Resultado parcial conservado":
        len(c_parcial["predicciones"]) == 1
        and c_parcial["bloqueados_resolucion"] == 1,

    "Incidencia parcial conservada":
        len(c_parcial["incidencias"]) == 1,

    "Tres modalidades conservadas":
        {
            fila["modalidad"]
            for fila in c_combinadas["predicciones"]
        } == {
            "historica",
            "futura",
            "hipotetica"
        },

    "Identidad histórica recuperada":
        any(
            fila["match_id"] == 2938
            and fila["local_id"] == 40
            and fila["visitante_id"] == 2
            for fila in c_combinadas["predicciones"]
        ),

    "Probabilidades originales intactas":
        probabilidades_intactas,

    "Limitaciones originales intactas":
        limitaciones_intactas,

    "Huellas de auditoría conservadas":
        huellas_intactas,

    "Tabla comparativa generada":
        "48.13%" in tabla_multiple
        and "41.38%" in tabla_multiple
        and "36.66%" in tabla_multiple,

    "Abstención sin probabilidades inventadas":
        not c_bloqueado["predicciones"]
        and c_bloqueado["estado"]
        == "capacidad_no_disponible",

    "Cobertura conservada":
        all(
            c["solicitados"] == (
                c["predicciones_autorizadas"]
                + c["bloqueados_resolucion"]
                + c["fallos_ejecucion"]
                + c["duplicados"]
            )
            for c in [
                c_multiple,
                c_parcial,
                c_combinadas,
                c_bloqueado
            ]
        )
}

print("\n" + "=" * 65)
print("CONTROLES DEL CONSOLIDADOR PREDICTIVO")
print("=" * 65)

for nombre, correcto in controles_consolidacion.items():

    print(
        "[OK]" if correcto else "[FALLO]",
        nombre
    )

print(
    "\nControles superados:",
    sum(controles_consolidacion.values()),
    "/",
    len(controles_consolidacion)
)

if not all(controles_consolidacion.values()):

    raise RuntimeError(
        "Existen controles pendientes."
    )

print("\n[OK] Consolidador predictivo validado.")
