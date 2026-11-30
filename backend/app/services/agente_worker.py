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

        return agente_runtime.inicializar()

    if accion == "chat":

        return agente_runtime.consultar(
            pregunta=solicitud.get("pregunta"),
            sesion_id=solicitud.get("sesion_id")
        )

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
