import os
import sys
import json
import hashlib

from pathlib import Path
from dotenv import load_dotenv


# ============================================================
# 1. LOCALIZACIÓN DEL PROYECTO CIENTÍFICO
# ============================================================

RUTA_APLICACION = Path(__file__).resolve().parents[2]

load_dotenv(RUTA_APLICACION / "backend" / ".env")

ruta_configurada = Path(
    os.getenv(
        "RUTA_PROYECTO_CIENTIFICO",
        "../PROYECTO"
    )
).expanduser()

RUTA_PROYECTO = (
    RUTA_APLICACION / ruta_configurada
).resolve()

RUTA_SRC = RUTA_PROYECTO / "src"

RUTA_RESPALDO = (
    RUTA_PROYECTO
    / "respaldos"
    / "no_supervisado_20261129_115143"
)

RUTA_ARQUITECTURA = (
    RUTA_PROYECTO
    / "datos"
    / "control"
    / "arquitectura_multiagente"
)

OLLAMA_URL = os.getenv(
    "OLLAMA_URL",
    "http://localhost:11434"
)

MODELO_LLM = (
    os.getenv("OLLAMA_MODEL")
    or "qwen3:4b-instruct"
)

sys.path.insert(0, str(RUTA_SRC))


print("=" * 65)
print("INICIALIZACIÓN INDEPENDIENTE DE LOS AGENTES")
print("=" * 65)

print("Python:", sys.version)
print("Intérprete:", sys.executable)
print("Proyecto:", RUTA_PROYECTO)
print("Modelo LLM:", MODELO_LLM)

for ruta in [
    RUTA_PROYECTO,
    RUTA_SRC,
    RUTA_RESPALDO,
    RUTA_ARQUITECTURA
]:

    if not ruta.is_dir():
        raise FileNotFoundError(ruta)


# ============================================================
# 2. RECUPERACIÓN DEL MANIFIESTO ORIGINAL
# ============================================================

ruta_manifiesto = (
    RUTA_ARQUITECTURA
    / "manifiesto_arquitectura_agente.json"
)

manifiesto = json.loads(
    ruta_manifiesto.read_text(encoding="utf-8")
)

if manifiesto["estado"] != "validado_funcionalmente":
    raise RuntimeError(
        "El manifiesto no tiene el estado esperado."
    )

artefactos = manifiesto["artefactos"]

print("\n[OK] Manifiesto original recuperado")
print("Artefactos registrados:", len(artefactos))


# ============================================================
# 3. VERIFICACIÓN SHA-256
# ============================================================

def calcular_sha256(ruta):

    firma = hashlib.sha256()

    with open(ruta, "rb") as archivo:

        for bloque in iter(
            lambda: archivo.read(1024 * 1024),
            b""
        ):
            firma.update(bloque)

    return firma.hexdigest()


for nombre, registro in artefactos.items():

    ruta = (
        RUTA_PROYECTO / registro["archivo"]
    ).resolve()

    if not ruta.is_relative_to(RUTA_PROYECTO):
        raise RuntimeError(
            f"Ruta no autorizada: {nombre}"
        )

    if not ruta.is_file():
        raise FileNotFoundError(ruta)

    if calcular_sha256(ruta) != registro["sha256"]:
        raise RuntimeError(
            f"Integridad comprometida: {nombre}"
        )

    print("[OK] Artefacto verificado:", nombre)


# ============================================================
# 4. INICIALIZAR AGENTE PREDICTIVO
# ============================================================

import agentes_champions_predictivo as predictor

print("\nInicializando predictor...", flush=True)

recursos_predictivos = predictor.inicializar(
    ruta_proyecto=RUTA_PROYECTO,
    ollama_url=OLLAMA_URL,
    modelo_llm=MODELO_LLM,
    artefactos_verificados=artefactos
)

print("[OK] Predictor inicializado")

print(json.dumps(
    recursos_predictivos,
    indent=2,
    ensure_ascii=False,
    default=str
))


# ============================================================
# 5. INICIALIZAR AGENTES ANALÍTICOS
# ============================================================

import agentes_champions_analiticos as analiticos

print("\nInicializando agentes analíticos...", flush=True)

recursos_analiticos = analiticos.inicializar(
    ruta_proyecto=RUTA_PROYECTO
)

print("[OK] Agentes analíticos inicializados")

print(json.dumps(
    recursos_analiticos,
    indent=2,
    ensure_ascii=False,
    default=str
))


# ============================================================
# 6. INICIALIZAR ORQUESTADOR
# ============================================================

import agentes_champions_orquestador as orquestador

print("\nInicializando orquestador...", flush=True)

recursos_orquestador = orquestador.inicializar(
    ruta_proyecto=RUTA_PROYECTO,
    ruta_respaldo_ingenieria=RUTA_RESPALDO
)

print("[OK] Orquestador inicializado")

print(json.dumps(
    recursos_orquestador,
    indent=2,
    ensure_ascii=False,
    default=str
))


# ============================================================
# 7. CREAR SESIÓN CONVERSACIONAL
# ============================================================

sesion = orquestador.crear_sesion()

print("\n[OK] Sesión creada")
print("ID:", sesion["session_id"])
print("Claves:", list(sesion.keys()))


# ============================================================
# 8. CONTROLES FINALES
# ============================================================

controles = {
    "Cinco artefactos recuperados":
        len(artefactos) == 5,

    "Historial predictivo":
        recursos_predictivos["historial"] == 2918,

    "Partidos históricos":
        recursos_predictivos["partidos"] == 1459,

    "Conjunto Test":
        recursos_predictivos["test"] == 243,

    "Características predictivas":
        recursos_predictivos["columnas"] == 15,

    "Manifiestos del auditor":
        recursos_orquestador["manifiestos"] == 4,

    "Referencias documentales":
        recursos_orquestador[
            "referencias_documentales"
        ] == 438,

    "Sesión conversacional":
        bool(sesion.get("session_id"))
}

print("\n" + "=" * 65)
print("CONTROLES DE INICIALIZACIÓN")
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
        "Existen controles pendientes de superar."
    )

print("\n[OK] Inicialización independiente completada.")

# ============================================================
# 9. INICIALIZACIÓN DE CALLBACKS DEL NOTEBOOK 09
# ============================================================

sys.path.insert(
    0,
    str(RUTA_APLICACION / "backend")
)

from app.services import callbacks_motor

print("\n" + "=" * 65)
print("INICIALIZACIÓN DE CALLBACKS")
print("=" * 65)

recursos_callbacks = callbacks_motor.inicializar_callbacks(
    ruta_proyecto=RUTA_PROYECTO,
    orquestador=orquestador,
    ollama_url=OLLAMA_URL,
    modelo_llm=MODELO_LLM
)

print(json.dumps(
    recursos_callbacks,
    indent=2,
    ensure_ascii=False
))

print("[OK] Callbacks inicializados")


# ============================================================
# 10. COMPILAR EL MOTOR LANGGRAPH ORIGINAL
# ============================================================

import motor_integracion as modulo_motor

motor = modulo_motor.crear_motor(
    o=orquestador,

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

assert callable(motor.invoke)

print("\n[OK] Motor LangGraph compilado")


# ============================================================
# 11. CONSULTA CONVERSACIONAL MEDIANTE LANGGRAPH
# ============================================================

print("\n" + "=" * 65)
print("CONVERSACIÓN MEDIANTE MOTOR COMPLETO")
print("=" * 65)

preguntas = [
    "¿Cuántos partidos ganó Barcelona en la temporada 2025-2026?",

    "¿Y cuántos partidos empató en esa misma temporada?"
]

sesion = orquestador.crear_sesion()

resultados_motor = []

for pregunta in preguntas:

    print("\nUsuario:", pregunta, flush=True)

    resultado = modulo_motor.consultar(
        motor,
        pregunta,
        sesion
    )

    resultados_motor.append(resultado)

    print("\nAgente:")
    print(resultado.get("respuesta"))

    print("\nEstado:", resultado.get("estado"))

    print("Sesión:", resultado.get("sesion_id"))

    print(
        "Traza LangGraph:",
        resultado.get("traza_langgraph")
    )

    sesion = orquestador.cargar_sesion(
        resultado["sesion_id"]
    )


# ============================================================
# 12. CONTROLES DEL MOTOR INDEPENDIENTE
# ============================================================

controles_motor = {

    "Grafo compilado":
        callable(motor.invoke),

    "Seis modelos de agrupamiento":
        recursos_callbacks["modelos_clustering"] == 6,

    "Cuatro detectores de anomalías":
        recursos_callbacks["detectores"] == 4,

    "Cuatro herramientas no supervisadas":
        recursos_callbacks["herramientas_ns"] == 4,

    "Primera respuesta generada":
        resultados_motor[0].get("estado")
        == "respuesta_generada",

    "Segunda respuesta generada":
        resultados_motor[1].get("estado")
        == "respuesta_generada",

    "Sesión conservada":
        resultados_motor[0].get("sesion_id")
        == resultados_motor[1].get("sesion_id"),

    "Traza LangGraph disponible":
        all(
            bool(r.get("traza_langgraph"))
            for r in resultados_motor
        ),

    "Memoria conversacional":
        len(sesion["mensajes"]) >= 4
}

print("\n" + "=" * 65)
print("CONTROLES DEL MOTOR COMPLETO")
print("=" * 65)

for nombre, estado in controles_motor.items():

    print(
        "[OK]" if estado else "[FALLO]",
        nombre
    )

print(
    "\nControles superados:",
    sum(controles_motor.values()),
    "/",
    len(controles_motor)
)

if not all(controles_motor.values()):
    raise RuntimeError(
        "Existen controles pendientes."
    )

print("\n[OK] Motor completo independiente de Jupyter.")