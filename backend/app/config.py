
import os
from pathlib import Path
from dotenv import load_dotenv

# ============================================================
# DIRECTORIOS DE LA APLICACIÓN
# ============================================================

RUTA_BACKEND = Path(__file__).resolve().parents[1]
RUTA_APLICACION = RUTA_BACKEND.parent

load_dotenv(RUTA_BACKEND / ".env")

# ============================================================
# PROYECTO CIENTÍFICO
# ============================================================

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

RUTA_DATOS = RUTA_PROYECTO_CIENTIFICO / "datos"
RUTA_MODELOS = RUTA_PROYECTO_CIENTIFICO / "modelos"
RUTA_SRC = RUTA_PROYECTO_CIENTIFICO / "src"

RUTA_DUCKDB = (
    RUTA_DATOS
    / "integrados"
    / "champions_league.duckdb"
)

# ============================================================
# OLLAMA
# ============================================================

OLLAMA_URL = os.getenv(
    "OLLAMA_URL",
    "http://localhost:11434"
)

# ============================================================
# BALLDONTLIE API
# ============================================================

BALLDONTLIE_BASE_URL = "https://api.balldontlie.io/ucl/v1"

BALLDONTLIE_API_KEY = os.getenv(
    "BALLDONTLIE_API_KEY",
    ""
).strip()