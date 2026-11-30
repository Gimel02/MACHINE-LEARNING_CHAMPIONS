import os
import sys
import json
import subprocess

from pathlib import Path
from dotenv import load_dotenv


# ============================================================
# 1. CONFIGURACIÓN
# ============================================================

RUTA_BACKEND = Path(__file__).resolve().parents[1]

load_dotenv(RUTA_BACKEND / ".env")

python_configurado = os.getenv(
    "RUTA_PYTHON_AGENTE"
)

if not python_configurado:
    raise RuntimeError(
        "Falta RUTA_PYTHON_AGENTE."
    )

RUTA_PYTHON = Path(
    python_configurado
).expanduser().resolve()

RUTA_WORKER = (
    RUTA_BACKEND
    / "app"
    / "services"
    / "agente_worker.py"
)

assert RUTA_PYTHON.is_file()
assert RUTA_WORKER.is_file()


print("=" * 65)
print("VALIDACIÓN DE COMUNICACIÓN ENTRE PROCESOS")
print("=" * 65)

print("Python web:", sys.executable)
print("Python agente:", RUTA_PYTHON)


# ============================================================
# 2. INICIAR PROCESO CIENTÍFICO
# ============================================================

proceso = subprocess.Popen(
    [
        str(RUTA_PYTHON),
        "-u",
        str(RUTA_WORKER)
    ],
    stdin=subprocess.PIPE,
    stdout=subprocess.PIPE,
    stderr=None,
    text=True,
    encoding="utf-8",
    bufsize=1,
    env={
        **os.environ,
        "PYTHONIOENCODING": "utf-8"
    }
)

pid_original = proceso.pid

print("\n[OK] Proceso iniciado")
print("PID:", pid_original)


# ============================================================
# 3. COMUNICACIÓN JSON
# ============================================================

def consultar(solicitud):

    proceso.stdin.write(
        json.dumps(
            solicitud,
            ensure_ascii=False
        ) + "\n"
    )

    proceso.stdin.flush()

    linea = proceso.stdout.readline()

    if not linea:
        raise RuntimeError(
            "El proceso terminó sin responder."
        )

    respuesta = json.loads(linea)

    if not respuesta.get("ok"):
        raise RuntimeError(respuesta)

    return respuesta["resultado"]


try:

    # ========================================================
    # 4. ESTADO DEL MOTOR
    # ========================================================

    estado = consultar({
        "accion": "health"
    })

    print("\n[OK] Estado del agente:")
    print(estado["estado"])


    # ========================================================
    # 5. PRIMERA CONSULTA
    # ========================================================

    resultado_1 = consultar({
        "accion": "chat",
        "pregunta": (
            "¿Cuántos partidos ganó Barcelona "
            "en la temporada 2025-2026?"
        )
    })

    print("\nPRIMERA RESPUESTA")
    print(resultado_1["respuesta"])

    sesion_id = resultado_1["sesion_id"]


    # ========================================================
    # 6. SEGUNDA CONSULTA
    # ========================================================

    resultado_2 = consultar({
        "accion": "chat",
        "pregunta": (
            "¿Y cuántos partidos empató "
            "en esa misma temporada?"
        ),
        "sesion_id": sesion_id
    })

    print("\nSEGUNDA RESPUESTA")
    print(resultado_2["respuesta"])


    # ========================================================
    # 7. RECUPERAR MEMORIA
    # ========================================================

    sesion = consultar({
        "accion": "recuperar_sesion",
        "sesion_id": sesion_id
    })


    # ========================================================
    # 8. CONTROLES
    # ========================================================

    controles = {

        "Intérpretes independientes":
            Path(sys.executable).resolve()
            != RUTA_PYTHON,

        "Motor disponible":
            estado["inicializado"],

        "Primera respuesta generada":
            resultado_1["estado"]
            == "respuesta_generada",

        "Segunda respuesta generada":
            resultado_2["estado"]
            == "respuesta_generada",

        "Sesión conservada":
            resultado_1["sesion_id"]
            == resultado_2["sesion_id"],

        "Memoria recuperada":
            len(sesion["mensajes"]) >= 4,

        "Proceso persistente":
            proceso.pid == pid_original
            and proceso.poll() is None,

        "Traza LangGraph disponible":
            all(
                bool(r.get("traza_langgraph"))
                for r in [
                    resultado_1,
                    resultado_2
                ]
            )
    }

    print("\n" + "=" * 65)
    print("CONTROLES DE COMUNICACIÓN")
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

    print("\n[OK] Comunicación validada.")

finally:

    # ========================================================
    # 9. CIERRE DEL PROCESO DE PRUEBA
    # ========================================================

    if proceso.poll() is None:

        try:
            consultar({"accion": "cerrar"})
            proceso.wait(timeout=10)

        except Exception:

            proceso.kill()
            proceso.wait()

    print("\n[OK] Proceso de prueba finalizado.")