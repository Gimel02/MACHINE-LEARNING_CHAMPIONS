from datetime import date

from fastapi import (
    APIRouter,
    HTTPException,
    Query
)

from app.services.balldontlie import (
    consultar_partidos,
    ErrorBallDontLie
)


router = APIRouter(
    prefix="/api/balldontlie",
    tags=["BALLDONTLIE API"]
)


@router.get("/health")
def verificar_api():

    try:

        resultado = consultar_partidos(
            per_page=1
        )

        return {
            "estado": "ok",
            "fuente": resultado["fuente"],
            "autenticacion": "verificada",
            "conexion": True,
            "registros_recibidos": resultado["registros"],
            "consulta_utc": resultado["consulta_utc"]
        }

    except ErrorBallDontLie as error:

        raise HTTPException(
            status_code=error.codigo,
            detail=str(error)
        )


@router.get("/partidos")
def obtener_partidos(
    fecha_inicio: date,
    fecha_fin: date,
    per_page: int = Query(
        default=100,
        ge=1,
        le=100
    ),
    cursor: int | None = Query(
        default=None,
        ge=0
    )
):

    if fecha_inicio > fecha_fin:

        raise HTTPException(
            status_code=400,
            detail="El intervalo de fechas no es válido."
        )

    try:

        return consultar_partidos(
            fecha_inicio=fecha_inicio,
            fecha_fin=fecha_fin,
            per_page=per_page,
            cursor=cursor
        )

    except ErrorBallDontLie as error:

        raise HTTPException(
            status_code=error.codigo,
            detail=str(error)
        )