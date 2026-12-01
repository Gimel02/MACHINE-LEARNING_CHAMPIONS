
from copy import deepcopy

from app.services.investigador_api import ejecutar_api


class HerramientasDinamicas:

    def __init__(self, runtime):

        self.runtime = runtime

    @staticmethod
    def bloquear(mensaje):

        return {
            "estado": "bloqueado",
            "respuesta": mensaje,
            "autorizado_para_respuesta": False
        }


    # HERRAMIENTAS_DINAMICAS_V3

    def obtener_predictor_directo(self):

        from app.services.agente_runtime import BLOQUEO

        with BLOQUEO:

            if not hasattr(self, "_predictor_directo"):

                from app.services.predictor_directo import (
                    PredictorDirecto
                )

                self._predictor_directo = PredictorDirecto(
                    self.runtime
                )

            return self._predictor_directo

    def predictor_1x2(self, consulta, contexto):

        if contexto:
            return self.bloquear(
                "Dependencias no admitidas para el predictor."
            )

        resultado = self.obtener_predictor_directo().consultar(consulta)

        if resultado.get('estado') in {
            'aclarar', 'fuera_alcance',
            'capacidad_no_disponible', 'bloqueado'
        }:
            return deepcopy(resultado)

        ramas = resultado.get("resultados_predictivos", [])

        if not ramas:

            return self.bloquear(
                "El motor no produjo resultados predictivos auditados."
            )

        if resultado.get("resultados_analiticos"):

            return self.bloquear(
                "La herramienta produjo una consulta mixta inesperada."
            )

        if resultado.get("estado") not in {
            "respuesta_generada", "parcial"
        }:

            return self.bloquear(
                "No se obtuvo una prediccion utilizable."
            )

        autorizadas = 0

        for rama in ramas:

            consolidado = rama.get(
                "consolidado_predictivo", {}
            )

            predicciones = consolidado.get(
                "predicciones", []
            )

            for p in predicciones:

                if (
                    p.get("autorizado_para_respuesta") is not True
                    or p.get("dictamen") not in {
                        "aprobado",
                        "aprobado_con_observaciones"
                    }
                ):

                    return self.bloquear(
                        "Se detectaron predicciones no autorizadas."
                    )

                autorizadas += 1

        if autorizadas == 0:

            return self.bloquear(
                "No existen predicciones autorizadas."
            )

        return deepcopy(resultado)

    def historico(self, consulta, contexto):

        if contexto:

            return self.bloquear(
                "Dependencias historicas no admitidas."
            )

        # CIERRE_HISTORICO_V1

        from app.services.consultas_naturales import (
            detectar_ultimo_partido,
            consultar_ultimo_partido
        )

        if detectar_ultimo_partido(consulta):

            return consultar_ultimo_partido(consulta)

        resultado = self.runtime.consultar(consulta)

        ramas = resultado.get(
            "resultados_analiticos", []
        )

        if not ramas:

            return self.bloquear(
                "El motor no produjo resultados historicos auditados."
            )

        if resultado.get("resultados_predictivos"):

            return self.bloquear(
                "La herramienta produjo predicciones inesperadas."
            )

        if resultado.get("estado") not in {
            "respuesta_generada", "parcial"
        }:

            return self.bloquear(
                "No se obtuvo un resultado historico utilizable."
            )

        afirmaciones = []

        for rama in ramas:

            info = rama.get(
                "informacion_auditada", {}
            )

            afirmaciones.extend(
                info.get("afirmaciones_verificadas", [])
            )

        if not afirmaciones:

            return self.bloquear(
                "No existen afirmaciones historicas verificadas."
            )

        texto = resultado.get("respuesta", "").strip()

        if texto.startswith(("[{", '{"')):

            return {
                "estado": "bloqueado",
                "respuesta": (
                    "Se recuperaron evidencias historicas, "
                    "pero no fue posible construir una "
                    "respuesta deportiva verificable "
                    "para esta pregunta."
                ),
                "autorizado": False,
                "diagnostico_historico": {
                    "motivo": "Evidencia sin respuesta narrativa",
                    "resultados_analiticos": deepcopy(ramas)
                }
            }

        return deepcopy(resultado)

    def consultar_api(self, consulta, endpoint):

        resultado = ejecutar_api(consulta)

        if resultado.get("estado") not in {
            "respuesta_generada", "parcial"
        }:
            return resultado

        datos = resultado.get("resultado_api", {})

        if (
            datos.get("endpoint") != f"ucl/v1/{endpoint}"
            or datos.get("fuente") != "BALLDONTLIE API"
        ):

            return self.bloquear(
                "El endpoint obtenido no corresponde al solicitado."
            )

        return deepcopy(resultado)

    def clasificacion(self, consulta, contexto):

        return self.consultar_api(
            consulta,
            "standings"
        )

    def calendario(self, consulta, contexto):

        return self.consultar_api(
            consulta,
            "matches"
        )


    # HERRAMIENTAS_DINAMICAS_V2

    def obtener_predictor_jugadores(self):

        if not hasattr(self, "_predictor_jugadores"):

            from app.services.predictor_jugadores import (
                PredictorJugadores
            )

            from app.services.consultas_jugadores import (
                ConsultasJugadores
            )

            from pathlib import Path

            raiz = (
                Path(__file__).resolve().parents[4]
                / "PROYECTO"
            )

            motor = ConsultasJugadores(
                raiz / "datos"
            )

            self._predictor_jugadores = PredictorJugadores(
                raiz,
                motor
            )

        return self._predictor_jugadores

    def predictor_jugadores(self, consulta, contexto):

        from app.services.memoria_partidos import (
            responder_jugadores
        )

        if contexto:

            if len(contexto) != 1:

                return self.bloquear(
                    "Referencia predictiva ambigua."
                )

            partido = next(iter(contexto.values()))

            if (
                partido.get("autorizado_para_respuesta") is not True
                or partido.get("dictamen") not in {
                    "aprobado",
                    "aprobado_con_observaciones"
                }
            ):

                return self.bloquear(
                    "El encuentro no posee autorizacion cientifica."
                )

            predictor = self.obtener_predictor_jugadores()

            resultado = responder_jugadores(
                {"partido": deepcopy(partido)},
                predictor
            )

        else:

            resultado = self.runtime.consultar(
                consulta
            )

        if resultado.get("estado") in {
            "aclarar",
            "sin_datos",
            "bloqueado"
        }:

            return resultado

        if (
            resultado.get("estado") != "experimental"
            or resultado.get("autorizado") is not False
            or resultado.get("produccion_autorizada") is not False
            or resultado.get("modifica_probabilidades_1x2") is not False
        ):

            return self.bloquear(
                "Resultado experimental incompatible."
            )

        datos = resultado.get(
            "resultado_predictivo_jugadores", {}
        )

        filas = datos.get("resultados", [])

        if not isinstance(filas, list) or not filas:

            return self.bloquear(
                "No existen estimaciones individuales disponibles."
            )

        if contexto:

            equipos = {
                partido["local_id"],
                partido["visitante_id"]
            }

            if any(
                fila.get("team") not in equipos
                for fila in filas
            ):

                return self.bloquear(
                    "Jugadores fuera de los equipos autorizados."
                )

            referencia = resultado.get(
                "contexto_partido", {}
            )

            if (
                referencia.get("resultado_id")
                != partido["resultado_id"]
                or referencia.get("local_id")
                != partido["local_id"]
                or referencia.get("visitante_id")
                != partido["visitante_id"]
            ):

                return self.bloquear(
                    "La referencia predictiva no coincide."
                )

        return deepcopy(resultado)


    # HERRAMIENTAS_DINAMICAS_V4

    def obtener_motor_historico_jugadores(self):

        from app.services.agente_runtime import (
            BLOQUEO,
            RUTA_PROYECTO
        )

        from app.services.consultas_jugadores import (
            ConsultasJugadores
        )

        with BLOQUEO:

            if not hasattr(self, "_motor_historico_jugadores"):

                self._motor_historico_jugadores = (
                    ConsultasJugadores(
                        RUTA_PROYECTO / "datos"
                    )
                )

            return self._motor_historico_jugadores

    def historico_jugadores(self, consulta, contexto):

        from app.services.agente_runtime import BLOQUEO

        from app.services.interprete_jugadores import (
            interpretar_jugadores
        )

        from app.services.ruta_jugadores import (
            ejecutar
        )

        if contexto:

            return self.bloquear(
                "Dependencias historicas no admitidas."
            )

        with BLOQUEO:

            motor = self.obtener_motor_historico_jugadores()

            plan = interpretar_jugadores(
                consulta,
                motor,
                self.runtime.orquestador.consultar_llm
            )

            resultado = ejecutar(plan, motor)

            if resultado.get("estado") != "respuesta_generada":

                return deepcopy(resultado)

            filas = resultado.get(
                "resultados_jugadores", []
            )

            auditorias = resultado.get(
                "auditorias_jugadores", []
            )

            if (
                resultado.get("autorizado") is not True
                or not filas
                or len(filas) != len(auditorias)
                or not all(
                    a.get("autorizado") is True
                    for a in auditorias
                )
            ):

                return self.bloquear(
                    "Resultado historico individual no autorizado."
                )

            return deepcopy(resultado)

    def plantillas(self, consulta, contexto):

        if contexto:

            return self.bloquear(
                "Dependencias API no admitidas."
            )

        return self.consultar_api(
            "Consulta la plantilla: " + consulta,
            "rosters"
        )

    def ficha_jugador(self, consulta, contexto):

        if contexto:

            return self.bloquear(
                "Dependencias API no admitidas."
            )

        return self.consultar_api(
            consulta,
            "players"
        )

    def no_supervisado(self, consulta, contexto):

        import re
        import json

        from app.services.agente_runtime import BLOQUEO

        from app.services.callbacks_motor import (
            consultar_no_supervisado_autonomo_09
        )

        if contexto:

            return self.bloquear(
                "Dependencias no supervisadas no admitidas."
            )

        # CONSULTAS_NATURALES_V2

        from app.services.consultas_naturales import (
            resolver_observacion
        )

        with BLOQUEO:

            try:

                observacion = resolver_observacion(
                    consulta
                )

                consulta = observacion["consulta_motor"]

            except ValueError as error:

                return {
                    "estado": "aclarar",
                    "respuesta": str(error),
                    "autorizado": False
                }

        with BLOQUEO:

            try:

                resultado = (
                    consultar_no_supervisado_autonomo_09(
                        consulta
                    )
                )

            except ValueError as error:

                return {
                    "estado": "aclarar",
                    "respuesta": str(error),
                    "autorizado": False
                }

        if not isinstance(resultado, dict):

            return self.bloquear(
                "Resultado no supervisado invalido."
            )

        if (
            resultado.get("produccion_autorizada") is not False
            or resultado.get("modifica_probabilidades_1x2") is not False
        ):

            return self.bloquear(
                "Restricciones no supervisadas incumplidas."
            )

        if resultado.get("estado") != "EVALUADO":

            return {
                "estado": "sin_datos",
                "respuesta": (
                    "El motor no supervisado no produjo "
                    "una evaluacion utilizable."
                ),
                "autorizado": False,
                "resultado_no_supervisado": deepcopy(resultado)
            }

        resultado["observacion_historica"] = {
            k: v for k, v in observacion.items()
            if k != "consulta_motor"
        }

        texto = (
            "## Analisis no supervisado experimental\n\n"
            f"**Equipo:** {observacion['equipo']}\n\n"
            f"**Fecha de observacion UTC:** {observacion['fecha_utc']}\n\n"
            "Evaluacion de una observacion historica Test. "
            "No representa necesariamente el rendimiento actual.\n\n"
            "```json\n"
            + json.dumps(
                resultado,
                indent=2,
                ensure_ascii=False,
                default=str
            )
            + "\n```\n\n"
            "No autorizado para produccion. "
            "No modifica probabilidades 1X2."
        )

        return {
            "estado": "experimental",
            "respuesta": texto,
            "autorizado": False,
            "produccion_autorizada": False,
            "modifica_probabilidades_1x2": False,
            "resultado_no_supervisado": deepcopy(resultado)
        }


    def programador(self, consulta, contexto):

        import json

        from app.services.agente_runtime import BLOQUEO

        from app.services.callbacks_motor import (
            generar_codigo_analitico_09,
            ejecutar_codigo_controlado_09
        )

        if contexto:

            return self.bloquear(
                "Dependencias del programador no admitidas."
            )

        with BLOQUEO:

            propuesta = generar_codigo_analitico_09(
                consulta
            )

            if propuesta.get("estado") != "plan_generado":

                return {
                    "estado": "bloqueado",
                    "respuesta": (
                        "No se genero una propuesta "
                        "analitica compatible."
                    ),
                    "autorizado": False,
                    "diagnostico_programador": {
                        "errores": propuesta.get(
                            "errores", []
                        ),
                        "consultas_llm": propuesta.get(
                            "consultas_llm"
                        )
                    }
                }

            plan = propuesta["plan"]

            if plan["decision"] != "generar":

                return {
                    "estado": plan["decision"],
                    "respuesta": (
                        "La solicitud requiere aclaracion "
                        "o esta fuera del alcance analitico."
                    ),
                    "autorizado": False
                }

            resultado = ejecutar_codigo_controlado_09(
                propuesta
            )

        if resultado.get("estado") != "ejecutado":

            return {
                "estado": "bloqueado",
                "respuesta": (
                    "La propuesta no supero la "
                    "ejecucion controlada."
                ),
                "autorizado": False,
                "diagnostico_programador": {
                    "error": resultado.get("error")
                }
            }

        if (
            resultado.get("codigo_ejecutado") is not True
            or resultado.get("exactitud_auditada") is not False
            or resultado.get("autorizado") is not False
            or resultado.get("codigo_sha256")
            != propuesta.get("codigo_sha256")
        ):

            return self.bloquear(
                "Contrato experimental del programador incumplido."
            )

        contenido = resultado.get("resultado")

        muestra = (
            contenido[:20]
            if isinstance(contenido, list)
            else contenido
        )

        texto = (
            "## Analisis mediante codigo controlado\n\n"
            "```python\n"
            + plan["codigo"]
            + "\n```\n\n"
            "### Resultado experimental\n\n"
            "```json\n"
            + json.dumps(
                muestra,
                indent=2,
                ensure_ascii=False,
                default=str
            )
            + "\n```\n\n"
            "Se muestran hasta 20 registros cuando "
            "el resultado es una tabla. "
            "La exactitud cientifica no ha sido auditada."
        )

        return {
            "estado": "experimental",
            "respuesta": texto,
            "autorizado": False,
            "produccion_autorizada": False,
            "modifica_probabilidades_1x2": False,
            "resultado_programador": deepcopy(resultado),
            "plan_programador": deepcopy(plan),
            "metadatos_programador": {
                "modelo_llm": propuesta.get("modelo_llm"),
                "consultas_llm": propuesta.get(
                    "consultas_llm"
                ),
                "tokens_entrada": propuesta.get(
                    "tokens_entrada"
                ),
                "tokens_salida": propuesta.get(
                    "tokens_salida"
                ),
                "tiempo_generacion": propuesta.get(
                    "tiempo_segundos"
                )
            }
        }

    def catalogo(self):

        return {
            "predictor_1x2": self.predictor_1x2,
            "historico": self.historico,
            "clasificacion": self.clasificacion,
            "calendario": self.calendario,
            "predictor_jugadores": self.predictor_jugadores,
            "historico_jugadores": self.historico_jugadores,
            "plantillas": self.plantillas,
            "ficha_jugador": self.ficha_jugador,
            "no_supervisado": self.no_supervisado,
            "programador": self.programador
        }
