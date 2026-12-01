
import re

from copy import deepcopy

from app.services.supervisor_dinamico import (
    interpretar_consulta,
    PlanDinamico
)


REGLAS_COMPLEMENTARIAS = """

REGLAS COMPLEMENTARIAS DE DELEGACION:

- Una comparacion historica debe conservar todos los
  participantes dentro de la misma tarea.

- No generes comparaciones de una sola entidad.

- Las estimaciones predictivas independientes pueden
  delegarse por separado.

- El supervisor no debe decidir si existen registros
  historicos. Esa responsabilidad es del especialista.

- No confundas el corte historico con el inicio
  de una temporada.

- Las instrucciones sobre no generar codigo se aplican
  al supervisor, no al especialista programador.

- Conserva las solicitudes originales siempre que
  no necesites resolver referencias contextuales.

"""


def interpretar_consulta_protegida(
    pregunta,
    consultar_llm
):

    def consultar_reforzado(mensajes, **kwargs):

        mensajes = deepcopy(mensajes)

        mensajes[0]["content"] += (
            REGLAS_COMPLEMENTARIAS
        )

        # CONSULTAS_NATURALES_V2

        mensajes[0]["content"] += """

NUEVAS CAPACIDADES DE LOS ESPECIALISTAS:

El especialista no_supervisado puede resolver nombres
de equipos mediante el catalogo historico local.

No exijas match_id ni team_id cuando el usuario
proporcione el nombre de un equipo.

Las preguntas sobre perfiles deportivos, clustering,
patrones de rendimiento y anomalias deben delegarse
al especialista no_supervisado.

Conserva el nombre del equipo y la operacion solicitada.

El especialista verificara las observaciones historicas.

Cuando el usuario pregunte que jugadores pertenecen,
integran o juegan en un equipo durante una temporada,
utiliza la herramienta plantillas.

Conserva el equipo y la temporada solicitada.

No confundas una consulta de plantilla con una
prediccion de alineacion para un partido.

No inventes identificadores ni resultados.
"""

        return consultar_llm(
            mensajes,
            **kwargs
        )

    resultado = deepcopy(
        interpretar_consulta(
            pregunta,
            consultar_reforzado
        )
    )

    plan = resultado.get("plan")

    if not isinstance(plan, dict):
        return resultado

    ajustes = []

    decision = plan.get("decision")

    tareas = plan.get("tareas", [])

    if decision == "ejecutar":

        if (
            len(tareas) == 1
            and tareas[0]["herramienta"] == "programador"
            and not tareas[0]["dependencias"]
            and re.search(
                r"\b(genera|generar|escribe|escribir|crea|crear)\b",
                pregunta,
                re.I
            )
            and re.search(
                r"\b(codigo|c?digo|python)\b",
                pregunta,
                re.I
            )
        ):

            if tareas[0]["consulta"] != pregunta:

                tareas[0]["consulta"] = pregunta

                ajustes.append(
                    "solicitud_original_programador"
                )

        if (
            len(tareas) == 1
            and tareas[0]["herramienta"] == "ficha_jugador"
            and not tareas[0]["dependencias"]
        ):

            consulta = tareas[0]["consulta"]

            if re.search(
                r"\b(ficha|perfil|informacion|informaci?n|datos)\b",
                pregunta,
                re.I
            ) and not re.search(
                r"\b(ficha|perfil|informacion|informaci?n|datos)\b",
                consulta,
                re.I
            ):

                tareas[0]["consulta"] = pregunta

                ajustes.append(
                    "intencion_ficha_conservada"
                )

    elif decision == "aclarar":

        plan["mensaje_usuario"] = (
            "No pude construir un plan suficientemente "
            "claro para esta solicitud. Puedes precisar "
            "el equipo, jugador, encuentro u operacion "
            "que deseas consultar."
        )

        ajustes.append(
            "aclaracion_controlada"
        )

    elif decision == "fuera_alcance":

        plan["mensaje_usuario"] = (
            "No pude establecer una ruta de consulta "
            "compatible. El sistema esta especializado "
            "en la UEFA Champions League."
        )

        ajustes.append(
            "abstencion_controlada"
        )

    resultado["plan"] = (
        PlanDinamico.model_validate(
            plan
        ).model_dump(mode="json")
    )

    resultado["guardia_supervisor"] = {
        "version": 1,
        "ajustes": ajustes
    }

    return resultado
