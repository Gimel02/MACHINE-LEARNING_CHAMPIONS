from fastapi import APIRouter, HTTPException

import duckdb

from app.services.database import (
    verificar_base_datos,
    obtener_conexion
)

router = APIRouter(
    prefix="/api/database",
    tags=["Base de datos"]
)


@router.get("/health")
def estado_base_datos():

    try:
        return verificar_base_datos()

    except (FileNotFoundError, duckdb.Error):
        raise HTTPException(
            status_code=503,
            detail="Base de datos no disponible."
        )


@router.get("/resumen")
def resumen_base_datos():

    try:

        with obtener_conexion() as conexion:

            resultado = conexion.execute("""
                SELECT
                    COUNT(*) AS partidos,
                    COUNT(DISTINCT season) AS temporadas,
                    MIN(fecha_partido) AS primera_fecha,
                    MAX(fecha_partido) AS ultima_fecha
                FROM analitico.partidos_historicos
            """).fetchone()

            return {
                "fuente": "DuckDB local",
                "partidos": resultado[0],
                "temporadas": resultado[1],
                "primera_fecha": resultado[2],
                "ultima_fecha": resultado[3]
            }

    except (FileNotFoundError, duckdb.Error):
        raise HTTPException(
            status_code=503,
            detail="No fue posible consultar el histórico."
        )