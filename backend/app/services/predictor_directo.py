
import time
import logging

from copy import deepcopy
from uuid import uuid4

from app.services.agente_runtime import (
    BLOQUEO,
    RUTA_PROYECTO
)

from app.services.adaptador_orquestador import (
    AdaptadorOrquestador
)

from app.services.interprete_multiple import (
    InterpreteMultiple
)

from app.services.resolvedor_multiple import (
    ResolvedorMultiple
)

from app.services.ejecutor_multiple import (
    EjecutorMultiple
)

from app.services.consolidador_predictivo import (
    ConsolidadorPredictivo
)

from app.services.storyteller import Storyteller


logger = logging.getLogger(__name__)


class PredictorDirecto:

    def __init__(self, runtime):

        self.runtime = runtime

        with BLOQUEO:

            self.runtime.inicializar()

            self.o = AdaptadorOrquestador(
                self.runtime.orquestador,
                RUTA_PROYECTO
            )

            self.interprete = InterpreteMultiple(
                self.o.planificador
            )

            self.resolvedor = ResolvedorMultiple(
                self.o.planificador
            )

            self.ejecutor = EjecutorMultiple(
                self.o
            )

            self.consolidador = ConsolidadorPredictivo(
                self.o.planificador
            )

            self.narrador = Storyteller(
                self.o
            )

    @staticmethod
    def bloquear(mensaje, tiempos, etapa):

        return {
            "estado": "bloqueado",
            "respuesta": mensaje,
            "resultados_predictivos": [],
            "resultados_analiticos": [],
            "resultado_predictivo": None,
            "resultado_analitico": None,
            "autorizado_para_respuesta": False,
            "ejecucion_directa": True,
            "etapa_fallo": etapa,
            "tiempos_ejecucion_directa": tiempos
        }

    def consultar(self, pregunta):

        if not isinstance(pregunta, str):
            raise ValueError("La consulta debe ser texto.")

        pregunta = pregunta.strip()

        if not pregunta or len(pregunta) > 4000:
            raise ValueError("Consulta predictiva invalida.")

        with BLOQUEO:

            return self._consultar(pregunta)

    def _consultar(self, pregunta):

        inicio_total = time.perf_counter()

        tiempos = {}
        traza = []
        etapa = "interpretacion"

        try:

            # ============================================
            # 1. INTERPRETAR ARGUMENTOS PREDICTIVOS
            # ============================================

            inicio = time.perf_counter()

            plan = self.interprete.interpretar(
                pregunta,
                contexto_original=None
            )

            tiempos["interpretacion"] = round(
                time.perf_counter() - inicio,
                4
            )

            traza.append("planificar_multiple")

            if plan.decision != "ejecutar":

                tiempos["total"] = round(
                    time.perf_counter() - inicio_total,
                    4
                )

                return {
                    "estado": plan.decision,
                    "respuesta": (
                        plan.mensaje_usuario
                        or "Solicitud predictiva no ejecutable."
                    ),
                    "plan_interpretado": plan.model_dump(
                        mode="json"
                    ),
                    "resultados_predictivos": [],
                    "resultados_analiticos": [],
                    "ejecucion_directa": True,
                    "tiempos_ejecucion_directa": tiempos,
                    "traza_ejecucion_directa": traza
                }

            if plan.objetivo != "resultado_1x2":

                return self.bloquear(
                    "Objetivo no autorizado para el predictor 1X2.",
                    tiempos,
                    etapa
                )

            # ============================================
            # 2. RESOLVER ENCUENTROS
            # ============================================

            etapa = "resolucion"

            inicio = time.perf_counter()

            resolucion = self.resolvedor.resolver_plan(
                plan
            )

            resolucion["consulta_predictiva"] = pregunta

            resolucion["contexto_original"] = None

            resolucion["plan_interpretado"] = (
                plan.model_dump(mode="json")
            )

            tiempos["resolucion"] = round(
                time.perf_counter() - inicio,
                4
            )

            traza.append("resolver_multiple")

            # ============================================
            # 3. EJECUTAR MODELO Y AUDITOR
            # ============================================

            etapa = "ejecucion_cientifica"

            inicio = time.perf_counter()

            ejecucion = self.ejecutor.ejecutar(
                resolucion=resolucion,
                pregunta=pregunta,
                sesion_id=str(uuid4()),
                contexto={}
            )

            tiempos["ejecucion_cientifica"] = round(
                time.perf_counter() - inicio,
                4
            )

            traza.append("ejecutar_multiple")

            # ============================================
            # 4. CONSOLIDAR EVIDENCIAS
            # ============================================

            etapa = "consolidacion"

            inicio = time.perf_counter()

            consolidado = self.consolidador.consolidar(
                ejecucion
            )

            estado = consolidado["estado"]

            if estado == "exitoso":
                estado = "respuesta_generada"

            rama = {
                "estado": estado,
                "respuesta": (
                    self.consolidador.tabla_markdown(
                        consolidado
                    )
                ),
                "predicciones_comunicadas": (
                    consolidado["predicciones_autorizadas"]
                ),
                "consolidado_predictivo": consolidado
            }

            resultado = {
                "estado": estado,
                "respuesta": rama["respuesta"],
                "resultados_predictivos": [rama],
                "resultados_analiticos": [],
                "resultado_predictivo": deepcopy(rama),
                "resultado_analitico": None,
                "pregunta_original": pregunta,
                "consulta_resuelta": pregunta,
                "ejecucion_directa": True,
                "plan_interpretado": (
                    plan.model_dump(mode="json")
                ),
                "diagnostico_ejecucion": {
                    "resolucion": {
                        "solicitados": resolucion["solicitados"],
                        "resueltos": resolucion["resueltos"],
                        "bloqueados": resolucion["bloqueados"],
                        "duplicados": resolucion["duplicados"]
                    },
                    "tiempos_encuentros": [
                        {
                            "indice": r["indice"],
                            "estado": r["estado"],
                            "tiempos": r["tiempos"]
                        }
                        for r in ejecucion["resultados"]
                    ]
                }
            }

            tiempos["consolidacion"] = round(
                time.perf_counter() - inicio,
                4
            )

            traza.append("consolidar_multiple")

            # ============================================
            # 5. STORYTELLING CON EVIDENCIA ORIGINAL
            # ============================================

            etapa = "storytelling"

            inicio = time.perf_counter()

            original = deepcopy(resultado)

            try:

                narrado = self.narrador.complementar(
                    pregunta,
                    deepcopy(resultado)
                )

                if (
                    isinstance(narrado, dict)
                    and narrado.get("estado") == original["estado"]
                    and narrado.get("resultados_predictivos")
                    == original["resultados_predictivos"]
                    and narrado.get("resultados_analiticos")
                    == original["resultados_analiticos"]
                    and isinstance(narrado.get("respuesta"), str)
                ):

                    resultado = narrado

                else:

                    resultado = original

                    resultado["storytelling"] = {
                        "estado": "respaldo",
                        "motivo": "Se conserva la evidencia original."
                    }

            except Exception:

                logger.exception(
                    "Storytelling directo no disponible"
                )

                resultado = original

                resultado["storytelling"] = {
                    "estado": "respaldo",
                    "motivo": "Se conserva la evidencia original."
                }

            tiempos["storytelling"] = round(
                time.perf_counter() - inicio,
                4
            )

            traza.append("storytelling")

            tiempos["total"] = round(
                time.perf_counter() - inicio_total,
                4
            )

            resultado["tiempos_ejecucion_directa"] = tiempos

            resultado["traza_ejecucion_directa"] = traza

            resultado["ejecucion_directa"] = True

            return resultado

        except Exception as error:

            logger.exception(
                "Fallo en predictor directo, etapa=%s",
                etapa
            )

            tiempos["total"] = round(
                time.perf_counter() - inicio_total,
                4
            )

            return self.bloquear(
                "No se pudo completar la prediccion auditada: "
                + type(error).__name__,
                tiempos,
                etapa
            )
