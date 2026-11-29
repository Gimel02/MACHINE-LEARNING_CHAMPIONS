import os
from pathlib import Path
from dotenv import load_dotenv

# Directorios de la aplicación.
RUTA_BACKEND = Path(__file__).resolve().parents[1]
RUTA_APLICACION = RUTA_BACKEND.parent

# Cargar variables de entorno.
load_dotenv(RUTA_BACKEND / ".env")

# Localizar proyecto científico.
ruta_configurada = Path(
    os.getenv(
        "RUTA_PROYECTO_CIENTIFICO",
        "../PROYECTO"
    )
).expanduser()

if ruta_configurada.is_absolute():
    RUTA_PROYECTO_CIENTIFICO = ruta_configurada.resolve()
else:
    RUTA_PROYECTO_CIENTIFICO = (
        RUTA_APLICACION / ruta_configurada
    ).resolve()

# Recursos científicos.
RUTA_DATOS = RUTA_PROYECTO_CIENTIFICO / "datos"
RUTA_MODELOS = RUTA_PROYECTO_CIENTIFICO / "modelos"
RUTA_SRC = RUTA_PROYECTO_CIENTIFICO / "src"

RUTA_DUCKDB = (
    RUTA_DATOS
    / "integrados"
    / "champions_league.duckdb"
)

# Servicios externos.
OLLAMA_URL = os.getenv(
    "OLLAMA_URL",
    "http://localhost:11434"
)

BALLDONTLIE_API_KEY = os.getenv(
    "BALLDONTLIE_API_KEY",
    ""
)