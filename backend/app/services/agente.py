import os
import sys
import json
import queue
import threading
import subprocess

from pathlib import Path
from dotenv import load_dotenv


RUTA_BACKEND = Path(__file__).resolve().parents[2]

load_dotenv(RUTA_BACKEND / ".env")


class ErrorAgente(RuntimeError):
    pass


class ServicioAgente:

    def __init__(self):

        self.proceso = None
        self.respuestas = None
        self.bloqueo = threading.RLock()

    @staticmethod
    def leer_respuestas(proceso, respuestas):

        try:

            for linea in proceso.stdout:

                respuestas.put(linea)

        finally:

            respuestas.put(None)

    def iniciar(self):

        with self.bloqueo:

            if (
                self.proceso is not None
                and self.proceso.poll() is None
            ):
                return

            self.cerrar()

            python_agente = os.getenv(
                "RUTA_PYTHON_AGENTE"
            )

            if not python_agente:

                raise ErrorAgente(
                    "Falta configurar RUTA_PYTHON_AGENTE."
                )

            ruta_python = Path(
                python_agente
            ).expanduser().resolve()

            ruta_worker = (
                RUTA_BACKEND
                / "app"
                / "services"
                / "agente_worker.py"
            )

            if not ruta_python.is_file():

                raise ErrorAgente(
                    "No se encontró el intérprete del agente."
                )

            if not ruta_worker.is_file():

                raise ErrorAgente(
                    "No se encontró el worker del agente."
                )

            self.respuestas = queue.Queue()

            self.proceso = subprocess.Popen(
                [
                    str(ruta_python),
                    "-u",
                    str(ruta_worker)
                ],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=None,
                text=True,
                encoding="utf-8",
                bufsize=1,
                cwd=str(RUTA_BACKEND.parent),
                env={
                    **os.environ,
                    "PYTHONIOENCODING": "utf-8"
                }
            )

            threading.Thread(
                target=self.leer_respuestas,
                args=(
                    self.proceso,
                    self.respuestas
                ),
                daemon=True
            ).start()

    def solicitar(self, solicitud, timeout=300):

        with self.bloqueo:

            self.iniciar()

            try:

                mensaje = json.dumps(
                    solicitud,
                    ensure_ascii=False
                )

                self.proceso.stdin.write(
                    mensaje + "\n"
                )

                self.proceso.stdin.flush()

                linea = self.respuestas.get(
                    timeout=timeout
                )

                if linea is None:

                    raise ConnectionError(
                        "El worker terminó sin responder."
                    )

                respuesta = json.loads(linea)

                if not isinstance(respuesta, dict):

                    raise ValueError(
                        "Respuesta inválida del worker."
                    )

                if "ok" not in respuesta:

                    raise ValueError(
                        "Protocolo de respuesta inválido."
                    )

            except queue.Empty:

                self.cerrar()

                raise TimeoutError(
                    "El agente excedió el tiempo de respuesta."
                )

            except (
                OSError,
                ValueError,
                ConnectionError
            ) as error:

                self.cerrar()

                raise ErrorAgente(
                    "Se interrumpió la comunicación con el agente."
                ) from error

            if not respuesta["ok"]:

                raise ErrorAgente(
                    "El motor no pudo completar la operación."
                )

            return respuesta["resultado"]

    def health(self):

        return self.solicitar({
            "accion": "health"
        })

    def consultar(self, pregunta, sesion_id=None):

        return self.solicitar({
            "accion": "chat",
            "pregunta": pregunta,
            "sesion_id": sesion_id
        })

    def recuperar_sesion(self, sesion_id):

        return self.solicitar({
            "accion": "recuperar_sesion",
            "sesion_id": sesion_id
        })

    def cerrar(self):

        with self.bloqueo:

            proceso = self.proceso

            self.proceso = None
            self.respuestas = None

            if proceso is None:
                return

            if proceso.poll() is None:

                proceso.terminate()

                try:

                    proceso.wait(timeout=5)

                except subprocess.TimeoutExpired:

                    proceso.kill()
                    proceso.wait()

            for canal in [
                proceso.stdin,
                proceso.stdout
            ]:

                if canal is not None:
                    canal.close()


servicio_agente = ServicioAgente()