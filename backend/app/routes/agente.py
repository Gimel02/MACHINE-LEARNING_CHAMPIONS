import logging

from uuid import UUID

from fastapi import APIRouter, HTTPException

from app.schemas.agente import (
    SolicitudChat,
    RespuestaChat,
    RespuestaSesion
)

from app.services.agente import (
    servicio_agente,
    ErrorAgente
)


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/agente",
    tags=["Asistente IA"]
)


@router.get("/health")
def health_agente():

    try:

        estado = servicio_agente.health()

        return {
            "estado": estado["estado"],
            "motor": estado["motor"],
            "modelo_llm": estado["modelo_llm"],
            "inicializado": estado["inicializado"]
        }

    except TimeoutError:

        raise HTTPException(
            status_code=504,
            detail="El motor excedió el tiempo de espera."
        )

    except (ErrorAgente, OSError):

        logger.exception(
            "Error de inicialización del agente"
        )

        raise HTTPException(
            status_code=503,
            detail="El motor conversacional no está disponible."
        )


@router.post(
    "/chat",
    response_model=RespuestaChat
)
def conversar(solicitud: SolicitudChat):

    try:

        resultado = servicio_agente.consultar(
            pregunta=solicitud.pregunta,
            sesion_id=(
                str(solicitud.sesion_id)
                if solicitud.sesion_id
                else None
            )
        )

        return resultado

    except TimeoutError:

        raise HTTPException(
            status_code=504,
            detail="El agente excedió el tiempo de respuesta."
        )

    except (ErrorAgente, OSError):

        logger.exception(
            "Error durante la consulta conversacional"
        )

        raise HTTPException(
            status_code=503,
            detail="No fue posible completar la consulta."
        )


@router.get(
    "/sesiones/{sesion_id}",
    response_model=RespuestaSesion
)
def recuperar_sesion(sesion_id: UUID):

    try:

        return servicio_agente.recuperar_sesion(
            str(sesion_id)
        )

    except TimeoutError:

        raise HTTPException(
            status_code=504,
            detail="El motor excedió el tiempo de espera."
        )

    except (ErrorAgente, OSError):

        logger.exception(
            "Error al recuperar la sesión"
        )

        raise HTTPException(
            status_code=503,
            detail="No fue posible recuperar la sesión."
        )