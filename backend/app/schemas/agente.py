from uuid import UUID
from typing import Any

from pydantic import (
    BaseModel,
    Field,
    field_validator
)


class SolicitudChat(BaseModel):

    pregunta: str = Field(
        min_length=1,
        max_length=4000
    )

    sesion_id: UUID | None = None

    @field_validator("pregunta")
    @classmethod
    def validar_pregunta(cls, valor):

        valor = valor.strip()

        if not valor:

            raise ValueError(
                "La pregunta no puede estar vacía."
            )

        return valor


class RespuestaChat(BaseModel):

    estado: str

    respuesta: str | None = None

    sesion_id: UUID

    consulta_resuelta: str | None = None

    traza_langgraph: list[str] = Field(
        default_factory=list
    )


    # INTEGRACION_WEB_DINAMICA_V1

    dashboard: dict[str, Any] | None = None

    motor_dinamico: bool = False

    memoria_reutilizada: bool = False

    referencia_memoria_dinamica: dict[str, Any] | None = None

    segundos_totales: float | None = None

    supervision: dict[str, Any] | None = None


class RespuestaSesion(BaseModel):

    session_id: UUID

    mensajes: list[dict[str, Any]] = Field(
        default_factory=list
    )