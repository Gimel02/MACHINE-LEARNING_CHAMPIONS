
import time

from copy import deepcopy
from collections import Counter

from app.services.supervisor_dinamico import PlanDinamico
from app.services.memoria_partidos import _prediccion


ESTADOS_UTILIZABLES = {
    "respuesta_generada",
    "experimental",
    "parcial"
}


def recuperar_prediccion(resultado):

    if not isinstance(resultado, dict):
        return None

    if resultado.get("estado") != "respuesta_generada":
        return None

    if "resultados_predictivos" in resultado:
        return _prediccion(resultado)

    if "consolidado_predictivo" in resultado:

        estructura = {
            "estado": resultado["estado"],
            "resultados_predictivos": [resultado],
            "resultados_analiticos": []
        }

        return _prediccion(estructura)

    return None


class EjecutorDinamico:

    def __init__(self, herramientas):

        if not isinstance(herramientas, dict):
            raise TypeError("Catalogo invalido.")

        if not all(callable(f) for f in herramientas.values()):
            raise TypeError("Herramienta no ejecutable.")

        self.herramientas = dict(herramientas)

    @staticmethod
    def bloqueado(mensaje):

        return {
            "estado": "bloqueado",
            "respuesta": mensaje,
            "autorizado_para_respuesta": False
        }

    def ejecutar(self, plan):

        inicio = time.perf_counter()

        if isinstance(plan, PlanDinamico):
            plan = plan.model_dump()

        plan = PlanDinamico.model_validate(plan)

        if plan.decision != "ejecutar":

            return {
                "estado": plan.decision,
                "respuesta": plan.mensaje_usuario,
                "resultados": [],
                "traza": []
            }

        resultados = {}
        traza = []

        for tarea in plan.tareas:

            inicio_tarea = time.perf_counter()

            contexto = {}

            salida = None

            for dependencia in tarea.dependencias:

                anterior = resultados[dependencia]["resultado"]

                partido = recuperar_prediccion(anterior)

                if partido is None:

                    salida = self.bloqueado(
                        "La dependencia no contiene una "
                        "prediccion individual autorizada."
                    )

                    break

                contexto[dependencia] = partido

            if salida is None:

                herramienta = self.herramientas.get(
                    tarea.herramienta
                )

                if herramienta is None:

                    salida = self.bloqueado(
                        "Capacidad no conectada al ejecutor."
                    )

                else:

                    try:

                        salida = herramienta(
                            tarea.consulta,
                            deepcopy(contexto)
                        )

                        if not isinstance(salida, dict):
                            raise TypeError("Salida invalida.")

                        if not isinstance(salida.get("estado"), str):
                            raise ValueError("Estado inexistente.")

                        if not isinstance(salida.get("respuesta"), str):
                            raise ValueError("Respuesta inexistente.")

                    except Exception as error:

                        salida = self.bloqueado(
                            "No se pudo completar la herramienta: "
                            + type(error).__name__
                        )

            registro = {
                "id": tarea.id,
                "herramienta": tarea.herramienta,
                "consulta": tarea.consulta,
                "dependencias": list(tarea.dependencias),
                "resultado": deepcopy(salida),
                "segundos": round(
                    time.perf_counter() - inicio_tarea, 3
                )
            }

            resultados[tarea.id] = registro

            traza.append({
                "tarea": tarea.id,
                "herramienta": tarea.herramienta,
                "estado": salida["estado"],
                "segundos": registro["segundos"]
            })

        registros = list(resultados.values())

        estados = Counter(
            r["resultado"]["estado"]
            for r in registros
        )

        total = len(registros)

        utilizables = sum(
            estados[e] for e in ESTADOS_UTILIZABLES
        )

        if estados["respuesta_generada"] == total:
            estado = "respuesta_generada"

        elif estados["experimental"] == total:
            estado = "experimental"

        elif utilizables:
            estado = "parcial"

        # ESTADOS_INDIVIDUALES_V2

        elif total == 1 and registros[0]["resultado"]["estado"] in {
            "aclarar",
            "fuera_alcance",
            "capacidad_no_disponible",
            "sin_datos",
            "pendiente_auditoria"
        }:

            estado = registros[0]["resultado"]["estado"]

        else:
            estado = "bloqueado"

        partes = []

        for r in registros:

            salida = r["resultado"]

            partes.append(
                "## " + r["herramienta"]
                + "\n\n"
                + "Estado: " + salida["estado"]
                + "\n\n"
                + salida["respuesta"]
            )

        return {
            "estado": estado,
            "respuesta": "\n\n".join(partes),
            "plan_dinamico": plan.model_dump(),
            "resultados": registros,
            "traza": traza,
            "resumen": {
                "tareas": total,
                "utilizables": utilizables,
                "estados": dict(estados)
            },
            "segundos": round(
                time.perf_counter() - inicio, 3
            )
        }
