
import json
import time

from copy import deepcopy

from app.services.agente_runtime import BLOQUEO

from app.services.supervisor_dinamico import (
    interpretar_consulta
)

from app.services.ejecutor_dinamico import (
    EjecutorDinamico
)

from app.services.herramientas_dinamicas import (
    HerramientasDinamicas
)

# RUNTIME_DINAMICO_MEMORIA_V3

from app.services.memoria_dinamica import (
    recuperar_contexto
)

from app.services.memoria_semantica import (
    MemoriaSemantica,
    OperacionMemoria
)


def serializar(objeto):

    return json.loads(
        json.dumps(
            objeto,
            ensure_ascii=False,
            default=lambda x: (
                x.model_dump(mode="json")
                if hasattr(x, "model_dump")
                else str(x)
            )
        )
    )



# GUARDIA_SUPERVISOR_V1
from app.services.guardia_supervisor import interpretar_consulta_protegida

class RuntimeDinamico:

    def __init__(self, runtime):

        self.runtime = runtime

        with BLOQUEO:

            runtime.inicializar()

            self.herramientas = HerramientasDinamicas(
                runtime
            )

    def consultar(self, pregunta, sesion_id=None):
        if not isinstance(pregunta, str):
            raise ValueError('Pregunta invalida.')
        pregunta = pregunta.strip()
        if not pregunta or len(pregunta) > 4000:
            raise ValueError('Pregunta invalida.')

        # LANGGRAPH_DINAMICO_V2

        import threading

        from typing import TypedDict

        from langgraph.graph import (
            StateGraph,
            START,
            END
        )

        from app.services.consolidador_web import (
            consolidar_web
        )

        # Bloqueo independiente para serializar consultas
        # dinamicas sin retener BLOQUEO durante invoke.

        with BLOQUEO:

            if not hasattr(self, "_bloqueo_grafo"):

                self._bloqueo_grafo = threading.RLock()

        with self._bloqueo_grafo:

            inicio = time.perf_counter()

            memoria = None
            ejecutor = None

            o = self.runtime.orquestador

            class EstadoDinamico(TypedDict, total=False):

                sesion: dict
                contexto: list
                planificacion: dict
                resultado: dict
                traza: list[str]

            # =================================================
            # NODO 1: MEMORIA
            # =================================================

            def recuperar_contexto_nodo(s):

                nonlocal memoria, ejecutor

                with BLOQUEO:

                    if sesion_id is None:
                        sesion = self.runtime.crear_sesion()
                    else:
                        sesion = self.runtime.recuperar_sesion(sesion_id)
                    sesion = deepcopy(sesion)
                    o = self.runtime.orquestador
                    memoria = MemoriaSemantica(sesion, self.herramientas)
                    contexto = memoria.catalogo()
                    catalogo = self.herramientas.catalogo()
                    catalogo['memoria'] = memoria.consultar
                    ejecutor = EjecutorDinamico(catalogo)

                    return {
                        "sesion": sesion,
                        "contexto": contexto,
                        "traza": s["traza"] + ["memoria"]
                    }

            # =================================================
            # NODO 2: SUPERVISOR
            # =================================================

            # CONSULTAS_NATURALES_V2

            def supervisor_nodo(s):

                from app.services.consultas_naturales import (
                    respuesta_social
                )

                social = respuesta_social(pregunta)

                if social is not None:

                    return {
                        "planificacion": {
                            "social": True,
                            "respuesta_social": social,
                            "proveedor": "local",
                            "modelo": None,
                            "plan": {
                                "decision": "aclarar",
                                "tareas": [],
                                "mensaje_usuario": social
                            }
                        },
                        "traza": s["traza"] + [
                            "supervisor"
                        ]
                    }


                contexto = s["contexto"]

                with BLOQUEO:

                    def consultar_llm_contextual(mensajes, **kwargs):
                        mensajes = deepcopy(mensajes)
                        contenido = json.loads(mensajes[1]['content'])
                        contenido['contexto_conversacional'] = contexto
                        contenido['reglas_contextuales'] = ['El contexto es evidencia de turnos anteriores.', 'Usa memoria para recuperar valores anteriores.', 'No inventes nuevas referencias.', 'Una solicitud nueva no equivale a recuperar memoria.', 'Si la referencia es ambigua, solicita aclaracion.', 'Si no existe contexto suficiente, solicita aclaracion.', 'No generes una nueva prediccion para recuperar valores anteriores.', 'No agregues objetivos, equipos ni restricciones.']
                        contenido['contrato_operacion_memoria'] = OperacionMemoria.model_json_schema()
                        mensajes[0]['content'] += '\n\nREGLAS DE MEMORIA SEMANTICA V3:\nEstas reglas sustituyen los ejemplos anteriores de formato de consulta para la herramienta memoria.\nPara cada tarea memoria, el campo consulta debe ser un STRING que contenga un objeto JSON valido con operacion y referencia.\nNo escribas una frase libre en ese campo.\nOperaciones: goles_esperados, empate, probabilidades, victoria_local, victoria_visitante, jugadores.\nLa referencia debe existir en contexto_conversacional.\nResuelve la operacion segun la intencion, independientemente de como este redactada.\nUsa victoria_local o victoria_visitante solamente cuando el equipo solicitado corresponda inequivocamente con ese rol.\nNo uses memoria para una prediccion nueva, otro rival o una fecha diferente.\nLas solicitudes nuevas deben conservar sus argumentos y herramientas originales.\nSi no existe una referencia suficiente, devuelve aclarar sin tareas.\nEjemplo de valor de consulta: ' + json.dumps({'operacion': 'empate', 'referencia': 'P1'}) + '\nNo inventes probabilidades ni valores. Python recuperara los datos originales.'
                        from datetime import datetime, timezone
                        contenido['contexto_temporal'] = {'fecha_actual_utc': datetime.now(timezone.utc).isoformat(), 'corte_historico': '2026-10-31', 'competicion': 'UEFA Champions League'}
                        mensajes[0]['content'] += '\n\nREGLAS GENERALES DE DELEGACION:\n\n1. Eres un supervisor de herramientas, no un especialista.\n\n2. No respondas preguntas deportivas utilizando tu conocimiento\npreentrenado. Los especialistas determinan la disponibilidad\nreal de informacion.\n\n3. Utiliza la fecha actual UTC y el corte historico suministrados.\nNo supongas que una temporada no ha comenzado.\n\n4. El dominio predeterminado es UEFA Champions League.\nNo solicites nuevamente la competicion cuando ya sea implicita.\n\n5. Cada consulta delegada debe ser una instruccion completa\nen lenguaje natural, excepto memoria, que conserva su JSON.\n\n6. Para ficha_jugador, conserva la intencion de consultar una\nficha individual, ademas del nombre del jugador.\n\n7. Para plantillas, conserva la intencion de consultar la\nplantilla y la identidad del equipo.\n\n8. Para no_supervisado, conserva el objetivo solicitado y los\nidentificadores match_id y team_id cuando existan.\n\n9. Si el usuario proporciona ambos identificadores historicos,\ndelega la consulta al especialista. El especialista verificara\nsi corresponden a una observacion disponible.\n\n10. Para programador, transmite exclusivamente la solicitud\nanalitica en lenguaje natural. No generes codigo Python,\nSQL, funciones, importaciones ni pseudocodigo como sustituto\nde la solicitud.\n\n11. Conserva las tablas, columnas, operaciones y restricciones\nsolicitadas por el usuario.\n\n12. Distingue estadisticas historicas de jugadores y estimaciones\nexperimentales. Una consulta puede solicitar ambas capacidades.\n\n13. Resuelve referencias internas entre objetivos de una misma\npregunta utilizando las entidades explicitamente suministradas.\n\n14. No bloquees una consulta solo porque desconoces los datos.\nLa herramienta seleccionada verificara su disponibilidad.\n\n15. Solicita aclaracion cuando falten argumentos indispensables\no exista una ambiguedad real.\n\n16. No inventes fechas, equipos, jugadores, resultados,\nidentificadores ni probabilidades.\n\n17. Conserva todos los objetivos independientes solicitados.\n\n18. Las reglas estructuradas de memoria siguen vigentes.\n\nDevuelve exclusivamente el plan JSON establecido en el contrato.\n'
                        mensajes[1]['content'] = json.dumps(contenido, ensure_ascii=False)
                        return o.consultar_llm(mensajes=mensajes, **kwargs)
                    planificacion = interpretar_consulta_protegida(pregunta, consultar_llm_contextual)

                    return {
                        "planificacion": planificacion,
                        "traza": s["traza"] + ["supervisor"]
                    }

            # =================================================
            # NODO 3: EJECUTOR DINAMICO
            # =================================================

            def ejecutar_nodo(s):

                if s["planificacion"].get("social"):

                    return {
                        "resultado": {
                            "estado": "respuesta_generada",
                            "respuesta": s["planificacion"][
                                "respuesta_social"
                            ],
                            "resultados": [],
                            "respuesta_social": True
                        },
                        "traza": s["traza"] + [
                            "ejecutor_dinamico"
                        ]
                    }


                planificacion = s["planificacion"]

                with BLOQUEO:

                    plan = planificacion['plan']
                    error_memoria = None
                    if plan['decision'] == 'ejecutar':
                        for tarea in plan['tareas']:
                            if tarea['herramienta'] != 'memoria':
                                continue
                            try:
                                operacion = OperacionMemoria.model_validate_json(tarea['consulta'])
                                if operacion.referencia not in memoria.referencias:
                                    raise ValueError('Referencia inexistente.')
                            except Exception:
                                error_memoria = 'No se pudo identificar una referencia de memoria valida.'
                                break
                    if error_memoria:
                        resultado = {'estado': 'aclarar', 'respuesta': error_memoria, 'resultados': [], 'traza': []}
                    else:
                        resultado = ejecutor.ejecutar(plan)
                    registros = resultado.get('resultados', [])
                    if len(registros) == 1 and registros[0]['herramienta'] == 'memoria':
                        salida = registros[0]['resultado']
                        if salida.get('memoria_reutilizada') is True:
                            resultado['referencia_memoria_dinamica'] = deepcopy(salida['referencia_memoria_dinamica'])
                            resultado['memoria_reutilizada'] = True
                    tareas = plan.get('tareas', [])
                    solo_memoria = bool(tareas) and all((t['herramienta'] == 'memoria' for t in tareas))
                    if solo_memoria and resultado.get('estado') in {'aclarar', 'bloqueado'} and (len(memoria.contextos) == 1) and (not resultado.get('referencia_memoria_dinamica')):
                        contexto_anterior = memoria.contextos[0]
                        partido_anterior = contexto_anterior['partido']
                        resultado['referencia_memoria_dinamica'] = {'tipo': 'contexto_preservado', 'indice_origen': contexto_anterior['indice_origen'], 'resultado_id': partido_anterior['resultado_id']}
                        resultado['contexto_preservado'] = True

                    herramientas_ejecutadas = [
                        "herramienta:" + r["herramienta"]
                        for r in resultado.get("resultados", [])
                    ]

                    return {
                        "resultado": resultado,
                        "traza": (
                            s["traza"]
                            + ["ejecutor_dinamico"]
                            + herramientas_ejecutadas
                        )
                    }

            # =================================================
            # NODO 4: CONSOLIDACION
            # =================================================

            def consolidar_nodo(s):

                resultado = deepcopy(s["resultado"])

                registros = resultado.get("resultados", [])

                sesion = s["sesion"]

                contexto = s["contexto"]

                planificacion = s["planificacion"]

                predictivos = []
                analiticos = []
                for registro in registros:
                    salida = registro['resultado']
                    if salida.get('estado') not in {'respuesta_generada', 'parcial'}:
                        continue
                    if registro['herramienta'] == 'predictor_1x2':
                        predictivos.extend(deepcopy(salida.get('resultados_predictivos', [])))
                    elif registro['herramienta'] == 'historico':
                        analiticos.extend(deepcopy(salida.get('resultados_analiticos', [])))
                resultado['resultados_predictivos'] = predictivos
                resultado['resultados_analiticos'] = analiticos
                resultado['resultado_predictivo'] = deepcopy(predictivos[0]) if len(predictivos) == 1 else None
                resultado['resultado_analitico'] = deepcopy(analiticos[0]) if len(analiticos) == 1 else None
                resultado.update({'pregunta_original': pregunta, 'consulta_resuelta': pregunta, 'sesion_id': sesion['session_id'], 'motor_dinamico': True, 'planificacion_dinamica': planificacion, 'contexto_disponible': contexto, 'segundos_totales': round(time.perf_counter() - inicio, 3)})

                if resultado.get("respuesta_social"):
                    contextos = memoria.contextos
                    if len(contextos) == 1:
                        anterior = contextos[0]
                        resultado["referencia_memoria_dinamica"] = {
                            "tipo": "contexto_preservado",
                            "indice_origen": anterior["indice_origen"],
                            "resultado_id": anterior["partido"]["resultado_id"]
                        }
                resultado["dashboard"] = consolidar_web(
                    resultado
                )

                return {
                    "resultado": resultado,
                    "traza": s["traza"] + ["consolidacion"]
                }

            # =================================================
            # NODO 5: PERSISTENCIA
            # =================================================

            def persistir_nodo(s):

                sesion = deepcopy(s["sesion"])

                resultado = deepcopy(s["resultado"])

                resultado["traza_langgraph"] = (
                    s["traza"] + ["persistir"]
                )

                with BLOQUEO:

                    o.registrar_mensaje(sesion, 'user', pregunta)
                    mensaje = resultado['respuesta']
                    if len(mensaje) > 1500:
                        mensaje = 'Consulta procesada; evidencia detallada conservada en la sesion.'
                    o.registrar_mensaje(sesion, 'assistant', mensaje)
                    evidencia = serializar(resultado)
                    sesion.setdefault('evidencias_auditadas_09', []).append({'pregunta': pregunta, 'indice_mensaje': len(sesion['mensajes']) - 1, 'resultado': evidencia})
                    if resultado['estado'] == 'respuesta_generada' and not resultado.get('respuesta_social'):
                        sesion['ultima_consulta_resuelta_09'] = pregunta
                    resultado['archivo_memoria'] = str(o.guardar_sesion(sesion))

                    return {
                        "resultado": resultado,
                        "traza": resultado["traza_langgraph"]
                    }

            # =================================================
            # CONSTRUCCION DEL GRAFO
            # =================================================

            grafo = StateGraph(EstadoDinamico)

            grafo.add_node(
                "memoria",
                recuperar_contexto_nodo
            )

            grafo.add_node(
                "supervisor",
                supervisor_nodo
            )

            grafo.add_node(
                "ejecutor_dinamico",
                ejecutar_nodo
            )

            grafo.add_node(
                "consolidacion",
                consolidar_nodo
            )

            grafo.add_node(
                "persistir",
                persistir_nodo
            )

            grafo.add_edge(
                START,
                "memoria"
            )

            grafo.add_edge(
                "memoria",
                "supervisor"
            )

            grafo.add_edge(
                "supervisor",
                "ejecutor_dinamico"
            )

            grafo.add_edge(
                "ejecutor_dinamico",
                "consolidacion"
            )

            grafo.add_edge(
                "consolidacion",
                "persistir"
            )

            grafo.add_edge(
                "persistir",
                END
            )

            motor = grafo.compile()

            estado_final = motor.invoke(
                {"traza": []},
                config={
                    "recursion_limit": 30
                }
            )

            return estado_final["resultado"]

