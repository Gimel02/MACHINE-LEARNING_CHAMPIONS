import os
import sys
import json
import hashlib
import threading

from pathlib import Path
from uuid import UUID
from dotenv import load_dotenv
from app.services.adaptador_orquestador import (
    AdaptadorOrquestador
)


# ============================================================
# 1. CONFIGURACIÓN
# ============================================================

RUTA_APLICACION = Path(__file__).resolve().parents[3]

load_dotenv(RUTA_APLICACION / "backend" / ".env")

RUTA_PROYECTO = (
    RUTA_APLICACION
    / os.getenv(
        "RUTA_PROYECTO_CIENTIFICO",
        "../PROYECTO"
    )
).resolve()

RUTA_SRC = RUTA_PROYECTO / "src"

OLLAMA_URL = os.getenv(
    "OLLAMA_URL",
    "http://localhost:11434"
)

MODELO_LLM = os.getenv(
    "OLLAMA_MODEL",
    "qwen3:4b-instruct"
)

BLOQUEO = threading.RLock()


# ============================================================
# 2. MOTOR CONVERSACIONAL
# ============================================================

class AgenteRuntime:

    def __init__(self):

        self.motor = None
        self.orquestador = None
        self.modulo_motor = None
        self.recursos = {}
        self.inicializado = False

    @staticmethod
    def calcular_sha256(ruta):

        firma = hashlib.sha256()

        with open(ruta, "rb") as archivo:

            for bloque in iter(
                lambda: archivo.read(1024 * 1024),
                b""
            ):
                firma.update(bloque)

        return firma.hexdigest()

    def inicializar(self):

        with BLOQUEO:

            if self.inicializado:
                return self.estado()

            respaldo_configurado = os.getenv(
                "RUTA_RESPALDO_INGENIERIA"
            )

            if not respaldo_configurado:
                raise RuntimeError(
                    "Falta RUTA_RESPALDO_INGENIERIA."
                )

            ruta_respaldo = (
                RUTA_PROYECTO / respaldo_configurado
            ).resolve()

            for ruta in [
                RUTA_PROYECTO,
                RUTA_SRC,
                ruta_respaldo
            ]:

                if not ruta.is_dir():
                    raise FileNotFoundError(ruta)

            sys.path.insert(0, str(RUTA_SRC))

            ruta_manifiesto = (
                RUTA_PROYECTO
                / "datos"
                / "control"
                / "arquitectura_multiagente"
                / "manifiesto_arquitectura_agente.json"
            )

            manifiesto = json.loads(
                ruta_manifiesto.read_text(
                    encoding="utf-8"
                )
            )

            if (
                manifiesto["estado"]
                != "validado_funcionalmente"
            ):
                raise RuntimeError(
                    "Manifiesto científico no validado."
                )

            artefactos = manifiesto["artefactos"]

            if len(artefactos) != 5:
                raise RuntimeError(
                    "Cantidad inesperada de artefactos."
                )

            for nombre, registro in artefactos.items():

                ruta = (
                    RUTA_PROYECTO / registro["archivo"]
                ).resolve()

                if not ruta.is_relative_to(
                    RUTA_PROYECTO
                ):
                    raise RuntimeError(
                        f"Ruta no autorizada: {nombre}"
                    )

                if not ruta.is_file():
                    raise FileNotFoundError(ruta)

                if (
                    self.calcular_sha256(ruta)
                    != registro["sha256"]
                ):
                    raise RuntimeError(
                        f"Integridad comprometida: {nombre}"
                    )

            # Importaciones científicas.

            import agentes_champions_predictivo as predictor
            import agentes_champions_analiticos as analiticos
            import agentes_champions_orquestador as orquestador
            from app.services import (
                motor_integracion_web as motor_integracion
            )

            from app.services import callbacks_motor

            # Inicialización en el orden validado.

            recursos_predictivos = predictor.inicializar(
                ruta_proyecto=RUTA_PROYECTO,
                ollama_url=OLLAMA_URL,
                modelo_llm=MODELO_LLM,
                artefactos_verificados=artefactos
            )

            recursos_analiticos = analiticos.inicializar(
                ruta_proyecto=RUTA_PROYECTO
            )

            recursos_orquestador = orquestador.inicializar(
                ruta_proyecto=RUTA_PROYECTO,
                ruta_respaldo_ingenieria=ruta_respaldo
            )

            recursos_callbacks = (
                callbacks_motor.inicializar_callbacks(
                    ruta_proyecto=RUTA_PROYECTO,
                    orquestador=orquestador,
                    ollama_url=OLLAMA_URL,
                    modelo_llm=MODELO_LLM
                )
            )

            adaptador = AdaptadorOrquestador(
                orquestador,
                RUTA_PROYECTO
            )

            motor = motor_integracion.crear_motor(
                o=adaptador,
                generar_codigo=(
                    callbacks_motor.generar_codigo_analitico_09
                ),
                ejecutar_codigo=(
                    callbacks_motor.ejecutar_codigo_controlado_09
                ),
                consultar_ns=(
                    callbacks_motor.consultar_no_supervisado_autonomo_09
                )
            )

            if not callable(getattr(motor, "invoke", None)):
                raise RuntimeError(
                    "No se pudo compilar LangGraph."
                )

            self.motor = motor
            self.orquestador = orquestador
            self.modulo_motor = motor_integracion

            self.recursos = {
                "artefactos_verificados": len(artefactos),
                "predictor": recursos_predictivos,
                "analiticos": recursos_analiticos,
                "orquestador": recursos_orquestador,
                "callbacks": recursos_callbacks
            }

            self.inicializado = True

            return self.estado()

    # ========================================================
    # 3. ESTADO DEL MOTOR
    # ========================================================

    def estado(self):

        return {
            "estado": (
                "ok"
                if self.inicializado
                else "no_inicializado"
            ),
            "motor": "LangGraph",
            "modelo_llm": MODELO_LLM,
            "inicializado": self.inicializado,
            "recursos": self.recursos
        }

    # ========================================================
    # 4. SESIONES CONVERSACIONALES
    # ========================================================

    def crear_sesion(self):

        with BLOQUEO:

            self.inicializar()


            # PERSISTENCIA_SESION_V2

            sesion = self.orquestador.crear_sesion()

            if not isinstance(sesion, dict):
                raise RuntimeError(
                    "Contrato de sesion invalido."
                )

            if not sesion.get("session_id"):
                raise RuntimeError(
                    "Sesion sin identificador."
                )

            self.orquestador.guardar_sesion(sesion)

            return sesion

    def recuperar_sesion(self, sesion_id):

        with BLOQUEO:

            sesion_id = str(UUID(str(sesion_id)))

            self.inicializar()

            sesion = self.orquestador.cargar_sesion(
                sesion_id
            )

            if not isinstance(sesion, dict):
                raise LookupError(
                    "Sesión no encontrada."
                )

            if sesion.get("session_id") != sesion_id:
                raise LookupError(
                    "Identificador de sesión incorrecto."
                )

            return sesion

    # ========================================================
    # 5. CONSULTA CONVERSACIONAL
    # ========================================================

    def consultar(self, pregunta, sesion_id=None):

        if not isinstance(pregunta, str):
            raise ValueError(
                "La pregunta debe ser texto."
            )

        pregunta = pregunta.strip()

        if not pregunta:
            raise ValueError(
                "La pregunta no puede estar vacía."
            )

        if len(pregunta) > 4000:
            raise ValueError(
                "La pregunta excede el límite permitido."
            )

        with BLOQUEO:

            self.inicializar()

            if sesion_id is None:

                sesion = self.crear_sesion()

            else:

                sesion = self.recuperar_sesion(
                    sesion_id
                )

            resultado = self.modulo_motor.consultar(
                self.motor,
                pregunta,
                sesion
            )

            if not isinstance(resultado, dict):
                raise RuntimeError(
                    "Respuesta inesperada del motor."
                )

            return resultado


# ============================================================
# 6. INSTANCIA ÚNICA POR PROCESO
# ============================================================

agente_runtime = AgenteRuntime()