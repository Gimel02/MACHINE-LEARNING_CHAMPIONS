import json
import hashlib
from pathlib import Path

import pandas as pd


RUTA_PROYECTO = (
    Path(__file__).resolve().parents[2].parent
    / "PROYECTO"
)

RUTA_CALENDARIO = (
    RUTA_PROYECTO
    / "datos"
    / "control"
    / "calendario_oficial_actualizado.json"
)

print("=" * 65)
print("AUDITORÍA DEL CALENDARIO PREDICTIVO")
print("=" * 65)

with open(RUTA_CALENDARIO, encoding="utf-8") as archivo:
    calendario = json.load(archivo)

print("Tipo de estructura:", type(calendario).__name__)

if isinstance(calendario, dict):

    print("Claves principales:", list(calendario.keys()))

    for clave, valor in calendario.items():

        if isinstance(valor, list):

            print(
                f"Lista encontrada: {clave} "
                f"({len(valor)} registros)"
            )

else:

    print("Registros:", len(calendario))


# ============================================================
# BUSCAR PARTIDOS DENTRO DE LA ESTRUCTURA JSON
# ============================================================

def recuperar_partidos(objeto):

    encontrados = []

    if isinstance(objeto, dict):

        if {
            "id",
            "date",
            "home_team_id",
            "away_team_id"
        }.issubset(objeto):

            encontrados.append(objeto)

        else:

            for valor in objeto.values():
                encontrados.extend(
                    recuperar_partidos(valor)
                )

    elif isinstance(objeto, list):

        for elemento in objeto:
            encontrados.extend(
                recuperar_partidos(elemento)
            )

    return encontrados


df = pd.DataFrame(
    recuperar_partidos(calendario)
)

if df.empty:
    raise RuntimeError(
        "No se localizaron registros de partidos."
    )

df["date"] = pd.to_datetime(
    df["date"],
    utc=True,
    errors="raise"
)

print("\nRegistros recuperados:", len(df))
print("Partidos únicos:", df["id"].nunique())

print("Primera fecha:", df["date"].min())
print("Última fecha:", df["date"].max())

print("\nSHA-256:")
print(
    hashlib.sha256(
        RUTA_CALENDARIO.read_bytes()
    ).hexdigest()
)


# ============================================================
# LOCALIZAR EL PARTIDO OBJETIVO
# ============================================================

columnas = [
    "id",
    "name",
    "date",
    "home_team_id",
    "away_team_id",
    "status_state"
]

columnas = [
    c for c in columnas
    if c in df.columns
]

por_id = df.loc[
    df["id"].eq(5091428)
]

por_equipos = df.loc[
    df["home_team_id"].eq(42)
    & df["away_team_id"].eq(13)
]

print("\nPARTIDO POR MATCH_ID")
print(
    por_id[columnas].to_string(index=False)
)

print("\nPARTIDOS BARCELONA VS MANCHESTER CITY")
print(
    por_equipos[columnas].to_string(index=False)
)


# ============================================================
# COMPARAR FECHA EXACTA CONTRA DÍA CALENDARIO
# ============================================================

fecha_usuario = pd.Timestamp(
    "2026-12-08T00:00:00Z"
)

coincidencia_exacta = por_equipos.loc[
    por_equipos["date"].eq(fecha_usuario)
]

coincidencia_dia = por_equipos.loc[
    por_equipos["date"].dt.normalize().eq(
        fecha_usuario.normalize()
    )
]

print("\nCONTROLES DE RESOLUCIÓN")

print("Coincidencias por ID:", len(por_id))
print("Coincidencias exactas:", len(coincidencia_exacta))
print("Coincidencias por día:", len(coincidencia_dia))

print("\nCOINCIDENCIAS POR DÍA")

print(
    coincidencia_dia[columnas].to_string(
        index=False
    )
)

print("\n[OK] Auditoría finalizada.")