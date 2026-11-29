import duckdb

from fastapi import APIRouter, HTTPException, Query

from app.services.deportivo import (
    obtener_resumen,
    obtener_temporadas,
    obtener_equipos,
    obtener_partidos_historicos,
    obtener_rendimiento_equipo
)


router = APIRouter(
    prefix="/api/deportivo",
    tags=["Información deportiva"]
)


# ============================================================
# CONTROL CENTRALIZADO DE ERRORES
# ============================================================

def consultar_servicio(funcion, *args, **kwargs):

    try:

        return funcion(*args, **kwargs)

    except (duckdb.Error, FileNotFoundError) as error:

        raise HTTPException(
            status_code=503,
            detail="No fue posible consultar los datos deportivos."
        ) from error


# ============================================================
# RESUMEN
# ============================================================

@router.get("/resumen")
def resumen():

    return consultar_servicio(
        obtener_resumen
    )


# ============================================================
# TEMPORADAS
# ============================================================

@router.get("/temporadas")
def temporadas():

    datos = consultar_servicio(
        obtener_temporadas
    )

    return {
        "fuente": "DuckDB local",
        "registros": len(datos),
        "data": datos
    }


# ============================================================
# EQUIPOS
# ============================================================

@router.get("/equipos")
def equipos(
    temporada: int | None = Query(
        default=None,
        ge=2015,
        le=2100
    )
):

    datos = consultar_servicio(
        obtener_equipos,
        temporada
    )

    return {
        "fuente": "DuckDB local",
        "temporada": temporada,
        "registros": len(datos),
        "data": datos
    }


# ============================================================
# PARTIDOS HISTÓRICOS
# ============================================================

@router.get("/partidos")
def partidos(
    temporada: int | None = Query(
        default=None,
        ge=2015,
        le=2100
    ),
    equipo_id: int | None = Query(
        default=None,
        gt=0
    ),
    solo_validados: bool = True,
    limite: int = Query(
        default=50,
        ge=1,
        le=200
    ),
    offset: int = Query(
        default=0,
        ge=0
    )
):

    datos = consultar_servicio(
        obtener_partidos_historicos,
        temporada,
        equipo_id,
        solo_validados,
        limite + 1,
        offset
    )

    hay_mas = len(datos) > limite
    datos = datos[:limite]

    return {
        "fuente": "DuckDB local",
        "temporada": temporada,
        "equipo_id": equipo_id,
        "solo_validados": solo_validados,
        "registros": len(datos),
        "limite": limite,
        "offset": offset,
        "hay_mas": hay_mas,
        "siguiente_offset": (
            offset + limite if hay_mas else None
        ),
        "data": datos
    }


# ============================================================
# RENDIMIENTO DE EQUIPOS
# ============================================================

@router.get("/equipos/{equipo_id}/rendimiento")
def rendimiento(equipo_id: int):

    if equipo_id <= 0:

        raise HTTPException(
            status_code=400,
            detail="Identificador de equipo inválido."
        )

    datos = consultar_servicio(
        obtener_rendimiento_equipo,
        equipo_id
    )

    if not datos:

        raise HTTPException(
            status_code=404,
            detail="No se encontró rendimiento validado para el equipo."
        )

    return {
        "fuente": "DuckDB local",
        "equipo_id": equipo_id,
        "nombre_equipo": datos[-1]["nombre_equipo"],
        "temporadas": len(datos),
        "registros": datos
    }