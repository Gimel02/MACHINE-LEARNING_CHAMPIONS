import sys
import json

from pathlib import Path


RUTA_BACKEND = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(RUTA_BACKEND))

from app.services.agente_runtime import agente_runtime


print("=" * 65)
print("VALIDACIÓN DEL RUNTIME CONVERSACIONAL")
print("=" * 65)


# 1. Inicializar motor.

estado = agente_runtime.inicializar()

print("\n[OK] Runtime inicializado")

print(
    json.dumps(
        estado,
        indent=2,
        ensure_ascii=False,
        default=str
    )
)


# 2. Primera consulta.

resultado_1 = agente_runtime.consultar(
    "¿Cuántos partidos ganó Barcelona en la temporada 2025-2026?"
)

print("\nPRIMERA RESPUESTA")
print(resultado_1.get("respuesta"))

sesion_id = resultado_1["sesion_id"]

print("Sesión:", sesion_id)


# 3. Segunda consulta utilizando la misma sesión.

resultado_2 = agente_runtime.consultar(
    "¿Y cuántos partidos empató en esa misma temporada?",
    sesion_id=sesion_id
)

print("\nSEGUNDA RESPUESTA")
print(resultado_2.get("respuesta"))


# 4. Comprobar reutilización del motor.

motor_original = agente_runtime.motor

agente_runtime.inicializar()

sesion = agente_runtime.recuperar_sesion(
    sesion_id
)


# 5. Controles.

controles = {
    "Runtime inicializado":
        agente_runtime.inicializado,

    "Motor reutilizado":
        agente_runtime.motor is motor_original,

    "Primera respuesta generada":
        resultado_1.get("estado")
        == "respuesta_generada",

    "Segunda respuesta generada":
        resultado_2.get("estado")
        == "respuesta_generada",

    "Sesión conservada":
        resultado_1["sesion_id"]
        == resultado_2["sesion_id"],

    "Memoria recuperada":
        len(sesion["mensajes"]) >= 4,

    "Traza LangGraph disponible":
        all(
            bool(r.get("traza_langgraph"))
            for r in [resultado_1, resultado_2]
        )
}

print("\n" + "=" * 65)
print("CONTROLES DEL RUNTIME")
print("=" * 65)

for nombre, estado in controles.items():

    print(
        "[OK]" if estado else "[FALLO]",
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

print("\n[OK] Runtime conversacional validado.")