
from datetime import date
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator
)

from app.services.planificador_predictivo import (
    IntencionPredictiva
)


# ============================================================
# 1. CONTRATO PARA INTERVALOS DE FECHAS
# ============================================================

class IntervaloPredictivo(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        strict=True
    )

    fecha_inicio: str
    fecha_fin: str

    @model_validator(mode="after")
    def validar_intervalo(self):

        inicio = date.fromisoformat(
            self.fecha_inicio
        )

        fin = date.fromisoformat(
            self.fecha_fin
        )

        if fin < inicio:

            raise ValueError(
                "La fecha final es anterior a la inicial."
            )

        dias = (fin - inicio).days + 1

        if dias > 31:

            raise ValueError(
                "El intervalo máximo permitido es de 31 días."
            )

        return self


# ============================================================
# 2. CONTRATO DE PLANIFICACIÓN MÚLTIPLE
# ============================================================

class PlanPredictivoMultiple(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        strict=True
    )

    decision: Literal[
        "ejecutar",
        "aclarar",
        "fuera_alcance",
        "capacidad_no_disponible"
    ]

    objetivo: Literal[
        "resultado_1x2",
        "goleadores"
    ] | None = None

    alcance: Literal[
        "individual",
        "multiple",
        "intervalo"
    ] | None = None

    encuentros: list[IntencionPredictiva] = Field(
        default_factory=list,
        max_length=18
    )

    intervalo: IntervaloPredictivo | None = None

    justificacion: str

    mensaje_usuario: str | None = None

    @model_validator(mode="after")
    def validar_plan(self):

        # ----------------------------------------------------
        # DECISIONES SIN EJECUCIÓN
        # ----------------------------------------------------

        if self.decision != "ejecutar":

            if self.encuentros or self.intervalo is not None:

                raise ValueError(
                    "Una decisión sin ejecución no admite tareas."
                )

            if not self.mensaje_usuario:

                raise ValueError(
                    "Se requiere explicar el motivo del bloqueo."
                )

            return self

        # ----------------------------------------------------
        # OBJETIVO PREDICTIVO
        # ----------------------------------------------------

        if self.objetivo != "resultado_1x2":

            raise ValueError(
                "El objetivo solicitado no está autorizado "
                "para ejecutar el predictor 1X2."
            )

        if self.mensaje_usuario is not None:

            raise ValueError(
                "Un plan ejecutable no admite mensajes de bloqueo."
            )

        # ----------------------------------------------------
        # ALCANCE INDIVIDUAL
        # ----------------------------------------------------

        if self.alcance == "individual":

            if len(self.encuentros) != 1:

                raise ValueError(
                    "El alcance individual requiere un encuentro."
                )

            if self.intervalo is not None:

                raise ValueError(
                    "El alcance individual no admite intervalos."
                )

        # ----------------------------------------------------
        # ALCANCE MÚLTIPLE
        # ----------------------------------------------------

        elif self.alcance == "multiple":

            if len(self.encuentros) < 2:

                raise ValueError(
                    "El alcance múltiple requiere dos o más encuentros."
                )

            if self.intervalo is not None:

                raise ValueError(
                    "La lista de encuentros no admite intervalos."
                )

        # ----------------------------------------------------
        # ALCANCE POR INTERVALO
        # ----------------------------------------------------

        elif self.alcance == "intervalo":

            if self.intervalo is None:

                raise ValueError(
                    "Se requiere un intervalo de fechas."
                )

            if self.encuentros:

                raise ValueError(
                    "Los encuentros del intervalo deben recuperarse "
                    "directamente del calendario."
                )

        else:

            raise ValueError(
                "No se identificó el alcance predictivo."
            )

        # ----------------------------------------------------
        # VALIDAR ENCUENTROS INDIVIDUALES
        # ----------------------------------------------------

        identificadores = set()
        firmas = set()

        for encuentro in self.encuentros:

            if encuentro.match_id is None:

                if not all([
                    encuentro.local_id,
                    encuentro.visitante_id
                ]) or (
                    encuentro.modalidad == "historica"
                    and encuentro.fecha_objetivo is None
                ):

                    raise ValueError(
                        "Cada encuentro requiere equipos y fecha "
                        "o un identificador válido."
                    )

            else:

                if encuentro.match_id in identificadores:

                    raise ValueError(
                        "Identificador de encuentro duplicado."
                    )

                identificadores.add(
                    encuentro.match_id
                )

            firma = (
                encuentro.modalidad,
                encuentro.match_id,
                encuentro.local_id,
                encuentro.visitante_id,
                encuentro.fecha_objetivo,
                encuentro.precision_temporal
            )

            if firma in firmas:

                raise ValueError(
                    "El plan contiene encuentros duplicados."
                )

            firmas.add(firma)

        return self
