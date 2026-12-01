import sys
import json
import traceback

from contextlib import redirect_stdout
from pathlib import Path
from uuid import UUID


# ============================================================
# 1. CONFIGURACIÓN DEL PROCESO
# ============================================================

RUTA_BACKEND = Path(__file__).resolve().parents[2]

sys.path.insert(0, str(RUTA_BACKEND))

CANAL_RESPUESTAS = sys.stdout

sys.stdin.reconfigure(encoding="utf-8")
sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")


# ============================================================
# 2. IMPORTACIÓN DEL MOTOR
# ============================================================

with redirect_stdout(sys.stderr):

    from app.services.agente_runtime import agente_runtime
    from app.services.historial_web import recuperar_historial_web

    from app.services.runtime_dinamico import (
        RuntimeDinamico,
        serializar
    )


# INTEGRACION_WEB_DINAMICA_V1

MOTOR_DINAMICO = None


def obtener_motor_dinamico():

    global MOTOR_DINAMICO

    if MOTOR_DINAMICO is None:

        MOTOR_DINAMICO = RuntimeDinamico(
            agente_runtime
        )

    return MOTOR_DINAMICO


def respuesta_publica(resultado):

    if not isinstance(resultado, dict):

        raise TypeError(
            "Respuesta interna incompatible."
        )

    if not isinstance(
        resultado.get("respuesta"), str
    ):

        raise ValueError(
            "Respuesta textual inexistente."
        )

    dashboard = resultado.get("dashboard")

    if (
        not isinstance(dashboard, dict)
        or dashboard.get("version") != 1
    ):

        raise ValueError(
            "Dashboard dinamico incompatible."
        )

    # No enviar rutas privadas, objetos internos,
    # estados completos del orquestador ni archivos.

    campos = [
        "estado",
        "respuesta",
        "sesion_id",
        "consulta_resuelta",
        "traza_langgraph",
        "dashboard",
        "motor_dinamico",
        "memoria_reutilizada",
        "referencia_memoria_dinamica",
        "segundos_totales"
    ]

    publico = {
        campo: resultado[campo]
        for campo in campos
        if campo in resultado
    }

    planificacion = resultado.get(
        "planificacion_dinamica", {}
    )

    publico["supervision"] = {
        "proveedor": planificacion.get(
            "proveedor"
        ),
        "modelo": planificacion.get(
            "modelo"
        ),
        "segundos": planificacion.get(
            "segundos"
        )
    }

    publico = serializar(publico)

    json.dumps(
        publico,
        allow_nan=False
    )

    return publico



# ============================================================
# 3. PROTOCOLO DE RESPUESTAS JSON
# ============================================================

def responder(datos):

    mensaje = json.dumps(
        datos,
        ensure_ascii=False,
        default=str,
        allow_nan=False
    )

    CANAL_RESPUESTAS.write(mensaje + "\n")
    CANAL_RESPUESTAS.flush()


# ============================================================
# 4. OPERACIONES AUTORIZADAS
# ============================================================

def procesar(solicitud):

    if not isinstance(solicitud, dict):
        raise ValueError("Solicitud inválida.")

    accion = solicitud.get("accion")

    if accion == "health":

        obtener_motor_dinamico()

        estado = dict(
            agente_runtime.estado()
        )

        estado["motor"] = "LangGraph dinamico V2"

        return estado

    if accion == "chat":

        resultado = obtener_motor_dinamico().consultar(
            pregunta=solicitud.get("pregunta"),
            sesion_id=solicitud.get("sesion_id")
        )

        return respuesta_publica(resultado)

    if accion == "recuperar_sesion":

        sesion_id = str(
            UUID(str(solicitud.get("sesion_id")))
        )

        return recuperar_historial_web(
            agente_runtime.recuperar_sesion(sesion_id)
        )

    if accion == "cerrar":

        return {"estado": "cerrando"}

    raise ValueError(
        f"Acción no autorizada: {accion}"
    )


# ============================================================
# 5. PROCESO PERSISTENTE
# ============================================================

def main():

    for linea in sys.stdin:

        solicitud = {}

        try:

            solicitud = json.loads(linea)

            # Separar los logs científicos del protocolo JSON.

            with redirect_stdout(sys.stderr):

                resultado = procesar(solicitud)

            responder({
                "ok": True,
                "resultado": resultado
            })

            if solicitud.get("accion") == "cerrar":
                break

        except Exception as error:

            traceback.print_exc(
                file=sys.stderr
            )

            responder({
                "ok": False,
                "error": type(error).__name__,
                "mensaje": str(error)
            })


if __name__ == "__main__":

    main()
