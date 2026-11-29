from contextlib import contextmanager

import duckdb

from app.config import RUTA_DUCKDB


@contextmanager
def obtener_conexion():

    if not RUTA_DUCKDB.is_file():
        raise FileNotFoundError(
            "No se encontró la base de datos científica."
        )

    conexion = duckdb.connect(
        database=str(RUTA_DUCKDB),
        read_only=True
    )

    try:
        yield conexion

    finally:
        conexion.close()


def verificar_base_datos():

    with obtener_conexion() as conexion:

        resultado = conexion.execute(
            "SELECT 1"
        ).fetchone()

        esquemas = conexion.execute("""
            SELECT schema_name
            FROM information_schema.schemata
            WHERE schema_name IN (
                'deportivo',
                'auxiliar',
                'control',
                'analitico'
            )
            ORDER BY schema_name
        """).fetchall()

        return {
            "estado": "ok",
            "motor": "DuckDB",
            "version": duckdb.__version__,
            "modo": "solo_lectura",
            "conexion_verificada": resultado[0] == 1,
            "tamano_mb": round(
                RUTA_DUCKDB.stat().st_size / 1024**2,
                2
            ),
            "esquemas": [
                esquema[0] for esquema in esquemas
            ]
        }