
import time
import math

from copy import deepcopy


# ============================================================
# 1. EJECUTOR PREDICTIVO MÚLTIPLE
# ============================================================

class EjecutorMultiple:

    def __init__(self, orquestador):

        self.o = orquestador

    # ========================================================
    # 2. VERIFICAR CORRESPONDENCIA DE LA PREDICCIÓN
    # ========================================================

    @staticmethod
    def verificar_correspondencia(
        argumentos,
        prediccion
    ):

        datos = prediccion["datos_verificados"]

        if datos.get("modalidad") != argumentos.modalidad:

            raise ValueError(
                "La modalidad auditada no coincide "
                "con la modalidad solicitada."
            )

        if argumentos.match_id is not None:

            if datos.get("match_id") != argumentos.match_id:

                raise ValueError(
                    "El identificador auditado no coincide "
                    "con el encuentro solicitado."
                )

        if argumentos.local_id is not None:

            if datos.get("local_id") != argumentos.local_id:

                raise ValueError(
                    "El equipo local auditado no coincide."
                )

        if argumentos.visitante_id is not None:

            if datos.get("visitante_id") != argumentos.visitante_id:

                raise ValueError(
                    "El equipo visitante auditado no coincide."
                )

        if not prediccion.get(
            "autorizado_para_respuesta", False
        ):

            raise ValueError(
                "La predicción no está autorizada."
            )

        if prediccion.get("dictamen") not in {
            "aprobado",
            "aprobado_con_observaciones"
        }:

            raise ValueError(
                "Dictamen predictivo no autorizado."
            )

        probabilidades = datos["probabilidades"]

        valores = [
            float(probabilidades[clave])
            for clave in [
                "local",
                "empate",
                "visitante"
            ]
        ]

        if not all(
            math.isfinite(valor)
            and 0 <= valor <= 1
            for valor in valores
        ):

            raise ValueError(
                "Probabilidades fuera del dominio válido."
            )

        if not math.isclose(
            sum(valores),
            1.0,
            abs_tol=1e-6,
            rel_tol=0
        ):

            raise ValueError(
                "Las probabilidades no suman uno."
            )

        return True

    # ========================================================
    # 3. EJECUTAR UN PLAN CIENTÍFICO
    # ========================================================

    def ejecutar_plan(
        self,
        registro,
        pregunta,
        sesion_id,
        contexto=None
    ):

        inicio = time.perf_counter()

        indice = registro["indice"]

        plan = self.o.PlanPredictivo84123.model_validate(
            registro["plan"]
        )

        resultado = {
            "indice": indice,
            "estado": "bloqueado",
            "plan": plan.model_dump(mode="json"),
            "prediccion": None,
            "calendario": None,
            "motivo": None,
            "tiempos": {}
        }

        try:

            if plan.decision != "ejecutar":

                raise ValueError(
                    "El plan no autoriza ejecución."
                )

            argumentos = plan.argumentos

            # ------------------------------------------------
            # VERIFICAR CALENDARIO MEDIANTE EL MOTOR ORIGINAL
            # ------------------------------------------------

            if argumentos.modalidad == "futura":

                inicio_calendario = time.perf_counter()

                calendario = (
                    self.o.verificar_calendario_predictivo_84125(
                        argumentos.local_id,
                        argumentos.visitante_id,
                        argumentos.fecha_objetivo,
                        argumentos.match_id
                    )
                )

                resultado["calendario"] = calendario

                resultado["tiempos"]["calendario"] = (
                    time.perf_counter()
                    - inicio_calendario
                )

                if not calendario.get(
                    "calendario_verificado", False
                ):

                    raise ValueError(
                        calendario.get("motivo")
                        or "Calendario no verificado."
                    )

            # ------------------------------------------------
            # CREAR ESTADO CIENTÍFICO INDEPENDIENTE
            # ------------------------------------------------

            estado = self.o.crear_estado_multiagente(
                pregunta=pregunta,
                sesion_id=sesion_id,
                contexto=deepcopy(contexto or {})
            )

            estado["estado"] = "ejecutando"

            self.o.delegar_plan_predictivo_84124(
                estado,
                plan
            )

            # ------------------------------------------------
            # EJECUTAR ESPECIALISTAS ORIGINALES
            # ------------------------------------------------

            inicio_especialistas = time.perf_counter()

            while True:

                tareas = self.o.obtener_tareas_disponibles(
                    estado
                )

                if not tareas:
                    break

                if (
                    estado["iteraciones"]
                    >= estado["max_iteraciones"]
                ):

                    raise RuntimeError(
                        "Límite de iteraciones alcanzado."
                    )

                tarea = tareas[0]

                agente = tarea.agente_destino

                if agente == "predictor":

                    respuesta = (
                        self.o.AGENTES_OPERATIVOS_8464[
                            "predictor"
                        ](tarea)
                    )

                elif agente == "auditor":

                    respuesta = (
                        self.o.ejecutar_agente_auditor_849933(
                            tarea,
                            estado
                        )
                    )

                else:

                    raise RuntimeError(
                        "Agente no autorizado "
                        "en el flujo predictivo."
                    )

                self.o.registrar_resultado_multiagente(
                    estado,
                    respuesta
                )

                estado["iteraciones"] += 1

            resultado["tiempos"]["especialistas"] = (
                time.perf_counter()
                - inicio_especialistas
            )

            # ------------------------------------------------
            # COMPROBAR FINALIZACIÓN DE TAREAS
            # ------------------------------------------------

            if (
                not estado["tareas"]
                or set(estado["tareas"])
                != set(estado["resultados"])
            ):

                raise RuntimeError(
                    "No finalizaron todas las tareas "
                    "científicas delegadas."
                )

            # ------------------------------------------------
            # RECUPERAR PREDICCIONES AUDITADAS
            # ------------------------------------------------

            inicio_revision = time.perf_counter()

            predicciones = (
                self.o.recuperar_predicciones_auditadas_84117(
                    estado
                )
            )

            resultado["tiempos"]["revision"] = (
                time.perf_counter()
                - inicio_revision
            )

            if len(predicciones) != 1:

                raise RuntimeError(
                    "Se esperaba exactamente una "
                    "predicción auditada."
                )

            prediccion = predicciones[0]

            self.verificar_correspondencia(
                argumentos,
                prediccion
            )

            resultado["prediccion"] = deepcopy(
                prediccion
            )

            resultado["estado"] = "exitoso"

        except Exception as error:

            resultado["motivo"] = (
                f"{type(error).__name__}: {error}"
            )

        finally:

            resultado["tiempos"]["total"] = (
                time.perf_counter()
                - inicio
            )

        return resultado

    # ========================================================
    # 4. EJECUTAR TODOS LOS PLANES RESUELTOS
    # ========================================================

    def ejecutar(
        self,
        resolucion,
        pregunta,
        sesion_id,
        contexto=None
    ):

        inicio = time.perf_counter()

        salida = {
            "estado": "bloqueado",
            "solicitados": resolucion["solicitados"],
            "resueltos": resolucion["resueltos"],
            "predicciones_autorizadas": 0,
            "fallos_ejecucion": 0,
            "bloqueados_resolucion": resolucion["bloqueados"],
            "duplicados": resolucion["duplicados"],
            "resultados": [],
            "incidencias": deepcopy(
                resolucion["incidencias"]
            ),
            "mensaje": resolucion["mensaje"],
            "tiempo_segundos": None
        }

        planes = resolucion["planes"]

        if len(planes) != resolucion["resueltos"]:

            raise RuntimeError(
                "La cantidad de planes no coincide "
                "con la resolución declarada."
            )

        # ----------------------------------------------------
        # NO EJECUTAR PLANES BLOQUEADOS
        # ----------------------------------------------------

        if not planes:

            salida["estado"] = resolucion["estado"]

            salida["tiempo_segundos"] = (
                time.perf_counter()
                - inicio
            )

            return salida

        # ----------------------------------------------------
        # EJECUCIÓN SECUENCIAL DE ENCUENTROS
        # ----------------------------------------------------

        for registro in planes:

            resultado = self.ejecutar_plan(
                registro=registro,
                pregunta=pregunta,
                sesion_id=sesion_id,
                contexto=contexto
            )

            salida["resultados"].append(
                resultado
            )

            if resultado["estado"] == "exitoso":

                salida["predicciones_autorizadas"] += 1

            else:

                salida["fallos_ejecucion"] += 1

        # ----------------------------------------------------
        # CONTROL DE COBERTURA
        # ----------------------------------------------------

        contabilizados = (
            salida["predicciones_autorizadas"]
            + salida["fallos_ejecucion"]
            + salida["bloqueados_resolucion"]
            + salida["duplicados"]
        )

        if contabilizados != salida["solicitados"]:

            raise RuntimeError(
                "Existen encuentros sin contabilizar."
            )

        if salida["predicciones_autorizadas"] == 0:

            salida["estado"] = "bloqueado"

        elif (
            salida["predicciones_autorizadas"]
            == salida["solicitados"]
        ):

            salida["estado"] = "exitoso"

        else:

            salida["estado"] = "parcial"

        salida["tiempo_segundos"] = (
            time.perf_counter()
            - inicio
        )

        return salida
