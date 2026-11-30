
from app.services.planificador_predictivo import (
    PlanificadorPredictivo
)


class AdaptadorOrquestador:

    def __init__(self, orquestador, ruta_proyecto):

        self._original = orquestador

        self.planificador = PlanificadorPredictivo(
            orquestador,
            ruta_proyecto
        )

        self.planificador.inicializar()

    def planificar_consulta_predictiva_84123(
        self,
        pregunta
    ):

        return self.planificador.planificar(
            pregunta
        )

    def __getattr__(self, nombre):

        return getattr(
            self._original,
            nombre
        )
