"""Adaptación web del grafo autónomo 09.
Reutiliza los contratos y auditores del 08.
Las rutas experimentales no autorizan resultados de producción.
"""

from copy import deepcopy
from typing import TypedDict, Any
from pathlib import Path
import json
import re
import hashlib
from langgraph.graph import StateGraph, START, END

from app.services.interprete_multiple import InterpreteMultiple
from app.services.storyteller import Storyteller
from app.services.investigador_api import detectar_api, ejecutar_api
from app.services.ruta_jugadores import ConsultasJugadores, detectar, ejecutar, interpretar_jugadores, METRICA, normalizar
from app.services.ruta_jugadores import FUTURO
from app.services.predictor_jugadores import PredictorJugadores
from app.services.memoria_jugadores import resolver_memoria_jugadores
from app.services.memoria_partidos import (
    resolver_memoria_partidos, responder_goles, responder_jugadores
)
from app.services.interprete_predictivo_jugadores import (
    detectar_predictivo_jugadores,
    interpretar_predictivo_jugadores,
    ejecutar_predictivo_jugadores
)
from app.services.resolvedor_multiple import ResolvedorMultiple
from app.services.ejecutor_multiple import EjecutorMultiple
from app.services.consolidador_predictivo import ConsolidadorPredictivo


class Estado(TypedDict, total=False):
    pregunta: str
    sesion: dict
    consulta: Any
    trabajos: list
    actual: dict
    terminados: list
    salida: dict
    destino: str
    traza: list
    resolucion_multiple: dict
    ejecucion_multiple: dict
    consolidado_multiple: dict
    ruta_jugadores: bool
    ruta_predictiva_jugadores: bool
    ruta_api: bool
    contexto_partido: dict


def crear_motor(o, generar_codigo, ejecutar_codigo, consultar_ns):
    """o: módulo original inicializado; callbacks del 7, 8 y 4.1."""

    interprete_multiple = InterpreteMultiple(
        o.planificador
    )

    resolvedor_multiple = ResolvedorMultiple(
        o.planificador
    )

    ejecutor_multiple = EjecutorMultiple(o)

    consolidador_multiple = ConsolidadorPredictivo(
        o.planificador
    )

    narrador = Storyteller(o)
    motor_jugadores = None
    predictor_jugadores = None

    def obtener_jugadores():
        nonlocal motor_jugadores
        if motor_jugadores is None:
            motor_jugadores = ConsultasJugadores(Path(o.RUTA_PROYECTO_8491) / "datos")
        return motor_jugadores

    def obtener_predictor_jugadores():
        nonlocal predictor_jugadores
        if predictor_jugadores is None:
            predictor_jugadores = PredictorJugadores(
                Path(o.RUTA_PROYECTO_8491),
                obtener_jugadores()
            )
        return predictor_jugadores

    def evento(s, nombre, **cambios):
        return {**cambios, 'traza': s.get('traza', []) + [nombre]}

    def memoria(s):
        sesion = deepcopy(s['sesion'])

        contexto = resolver_memoria_partidos(s['pregunta'], sesion)
        if contexto is not None:
            p = contexto['partido']
            consulta = o.ConsultaContextual841212(
                consulta_resuelta=s['pregunta'] + ' — ' + p['local'] + ' vs. ' + p['visitante'],
                requiere_aclaracion=False,
                justificacion='Referencia recuperada de evidencia predictiva anterior.'
            )
            o.registrar_mensaje(sesion, 'user', s['pregunta'])
            return evento(s, 'memoria', sesion=sesion, consulta=consulta,
                          trabajos=[], terminados=[], contexto_partido=contexto,
                          ruta_api=False, ruta_jugadores=contexto['tipo']=='jugadores',
                          ruta_predictiva_jugadores=contexto['tipo']=='jugadores')

        if detectar_api(s['pregunta']):

            consulta = o.ConsultaContextual841212(
                consulta_resuelta=s['pregunta'],
                requiere_aclaracion=False,
                justificacion='Consulta directa a BALLDONTLIE.'
            )

            o.registrar_mensaje(
                sesion, 'user', s['pregunta']
            )

            return evento(
                s, 'memoria',
                sesion=sesion,
                consulta=consulta,
                trabajos=[],
                terminados=[],
                ruta_api=True,
                ruta_jugadores=False,
                ruta_predictiva_jugadores=False
            )

        ruta_jugadores = False
        ruta_predictiva_jugadores = False
        pregunta_jugadores = s['pregunta']

        try:
            contextual = resolver_memoria_jugadores(
                pregunta_jugadores,
                sesion,
                obtener_jugadores()
            )

            if contextual:
                pregunta_jugadores = contextual

        except Exception:
            import logging
            logging.getLogger(__name__).exception(
                'Memoria especializada de jugadores no disponible'
            )

        q = normalizar(pregunta_jugadores)

        try:
            ruta_predictiva_jugadores = detectar_predictivo_jugadores(
                pregunta_jugadores, obtener_jugadores()
            )
        except Exception:
            import logging
            logging.getLogger(__name__).exception(
                'Deteccion predictiva individual no disponible'
            )
        if re.search(METRICA, q) and not re.search(FUTURO, q):
            try:
                ruta_jugadores = detectar(s['pregunta'], obtener_jugadores())
            except Exception:
                # No interrumpir las rutas existentes por un problema de fuentes de jugadores.
                import logging
                logging.getLogger(__name__).exception('Fuentes de jugadores no disponibles')
        if ruta_jugadores or ruta_predictiva_jugadores:
            consulta = o.ConsultaContextual841212(consulta_resuelta=pregunta_jugadores, requiere_aclaracion=False, justificacion='Consulta explícita de jugadores.')
        else:
            consulta = o.resolver_contexto_conversacional_841212(s['pregunta'], sesion)
        o.registrar_mensaje(sesion, 'user', s['pregunta'])
        return evento(s, 'memoria', sesion=sesion, consulta=consulta, trabajos=[], terminados=[], ruta_jugadores=ruta_jugadores or ruta_predictiva_jugadores,
                      ruta_predictiva_jugadores=ruta_predictiva_jugadores)

    def supervisor(s):
        c = s['consulta']
        contexto = s.get('contexto_partido')
        if contexto and contexto['tipo'] == 'goles_esperados':
            return evento(s, 'supervisor', destino='respuesta', salida=responder_goles(contexto))

        if s.get('ruta_api'):
            return evento(
                s, 'supervisor',
                destino='investigador_api'
            )
        if s.get('ruta_jugadores'):
            return evento(s, 'supervisor', destino='jugadores')
        if c.requiere_aclaracion:

            original = s['pregunta']
            texto = normalizar(original)

            indicio_predictivo = bool(re.search(
                r"\b(pronostic\w*|predic\w*|predec\w*|"
                r"ganaria|ganara|ganare|ganar|ganarle|"
                r"probabilidad\w*|favorito\w*|simula\w*)\b",
                texto
            ))

            if indicio_predictivo:

                try:
                    tipo = o.clasificar_consulta_84127(
                        original
                    ).tipo_consulta

                    if tipo == 'predictiva':

                        consulta = o.ConsultaContextual841212(
                            consulta_resuelta=original,
                            requiere_aclaracion=False,
                            justificacion=(
                                'Resolucion delegada al planificador.'
                            )
                        )

                        return evento(
                            s, 'supervisor',
                            consulta=consulta,
                            trabajos=[('predictiva', original)],
                            destino='planificar'
                        )

                except Exception:
                    import logging
                    logging.getLogger(__name__).exception(
                        'Error al recuperar intencion predictiva'
                    )

            return evento(s, 'supervisor', destino='respuesta', salida={'estado':'aclarar','respuesta':c.mensaje_aclaracion})
        q = c.consulta_resuelta
        normal = o._a.normalizar_referencia_equipo_842(q)
        # Nuevas capacidades: selección léxica explícita y verificable;
        # la planificación de los especialistas originales sigue siendo LLM.
        ns = bool(re.search(r'\b(perfil deportivo|anomalia|anomalias|atipicidad)\b', normal))
        prog = bool(re.search(r'\b(genera codigo|codigo python|grafica|grafico|programa en python)\b', normal))
        if ns and prog:
            return evento(s, 'supervisor', destino='respuesta', salida={'estado':'aclarar','respuesta':'Separa el análisis de perfiles y la generación de código.'})
        if ns or prog:
            return evento(s, 'supervisor', destino='no_supervisado' if ns else 'programador')
        try:
            ruta = o.clasificar_consulta_84127(q).tipo_consulta
            if ruta == 'mixta':
                p = o.descomponer_consulta_mixta_841210(q)
                trabajos = [('analitica',p.consulta_analitica),('predictiva',p.consulta_predictiva)]
            elif ruta in {'analitica','predictiva'}:
                trabajos = [(ruta,q)]
            else:
                return evento(s,'supervisor',destino='respuesta',salida={'estado':'aclarar' if ruta=='ambigua' else 'fuera_alcance','respuesta':'Especifica una consulta de UEFA Champions League.'})
            return evento(s,'supervisor',trabajos=trabajos,destino='planificar')
        except Exception as e:
            return evento(s,'supervisor',destino='respuesta',salida={'estado':'bloqueado','respuesta':f'No se pudo clasificar la consulta: {type(e).__name__}.'})

    def investigador_api(s):

        salida = ejecutar_api(
            s['consulta'].consulta_resuelta
        )

        return evento(
            s, 'investigador_api',
            salida=salida
        )

    def jugadores(s):
        try:
            contexto = s.get('contexto_partido')
            if contexto and contexto['tipo'] == 'jugadores':
                salida = responder_jugadores(contexto, obtener_predictor_jugadores())
                return evento(s, 'jugadores', salida=salida)
            motor = obtener_jugadores()
            if s.get('ruta_predictiva_jugadores'):
                predictor = obtener_predictor_jugadores()
                plan = interpretar_predictivo_jugadores(
                    s['consulta'].consulta_resuelta,
                    motor,
                    predictor
                )
                salida = ejecutar_predictivo_jugadores(
                    plan, predictor
                )
            else:
                plan = interpretar_jugadores(
                    s['consulta'].consulta_resuelta,
                    motor,
                    o.consultar_llm
                )
                salida = ejecutar(plan, motor)
        except Exception:
            import logging
            logging.getLogger(__name__).exception('Consulta de jugadores bloqueada')
            salida = {'estado':'bloqueado','respuesta':'No fue posible completar la consulta auditada de jugadores.','autorizado':False}
        return evento(s, 'jugadores', salida=salida)

    def planificar(s):
        tipo,q = s['trabajos'][0]
        if tipo == "predictiva":

            return evento(
                s,
                "planificar",
                destino="planificar_multiple"
            )
        a = o.crear_estado_multiagente(q,s['sesion']['session_id'],o._contexto_compacto_09(s['sesion']))
        actual = {'tipo':tipo,'estado':a,'mensaje':None}
        try:
            if tipo == 'analitica':
                a,p = o.ejecutar_supervisor(a)
                actual['estado']=a
                if p is None or p.decision != 'ejecutar':
                    actual['mensaje'] = getattr(p,'mensaje_usuario',None) or 'No se obtuvo un plan válido.'
                elif any(t.agente_destino=='predictor' for t in a['tareas'].values()):
                    actual['mensaje']='El plan analítico no puede ejecutar predicciones.'
            else:
                p = o.planificar_consulta_predictiva_84123(q)
                actual['plan']=p.model_dump(mode='json')
                if p.decision != 'ejecutar':
                    actual['mensaje']=p.mensaje_usuario or 'Faltan argumentos predictivos.'
                else:
                    if p.argumentos.modalidad=='futura':
                        args=p.argumentos
                        cal=o.verificar_calendario_predictivo_84125(args.local_id,args.visitante_id,args.fecha_objetivo,args.match_id)
                        actual['calendario']=cal
                        if not cal.get('calendario_verificado'):
                            actual['mensaje']=cal.get('motivo','Calendario no verificado.')
                    if actual['mensaje'] is None:
                        a['estado']='ejecutando'
                        o.delegar_plan_predictivo_84124(a,p)
        except Exception as e:
            actual['mensaje']=f'Plan bloqueado: {type(e).__name__}: {e}'
        return evento(
            s,
            "planificar",
            actual=actual,
            trabajos=s["trabajos"][1:],
            destino="especialistas"
        )


    # ========================================================
    # PLANIFICACIÓN PREDICTIVA MÚLTIPLE
    # ========================================================

    def planificar_multiple(s):

        tipo, pregunta = s["trabajos"][0]

        trabajos_restantes = s["trabajos"][1:]

        try:

            consulta_completa = (
                s["consulta"].consulta_resuelta
            )

            contexto_original = (
                consulta_completa
                if consulta_completa != pregunta
                else None
            )

            plan = interprete_multiple.interpretar(
                pregunta,
                contexto_original=contexto_original
            )

            resolucion = resolvedor_multiple.resolver_plan(
                plan
            )

            resolucion["consulta_predictiva"] = pregunta

            resolucion["contexto_original"] = (
                contexto_original
            )

            resolucion["plan_interpretado"] = (
                plan.model_dump(mode="json")
            )

            return evento(
                s,
                "planificar_multiple",
                resolucion_multiple=resolucion,
                trabajos=trabajos_restantes,
                destino="ejecutar_multiple"
            )

        except Exception as error:

            import logging
            logging.getLogger(__name__).exception(
                "Fallo en planificar_multiple"
            )

            resultado = {
                "estado": "bloqueado",
                "respuesta": (
                    "No fue posible interpretar "
                    "la solicitud predictiva."
                ),
                "error": (
                    f"{type(error).__name__}: {error}"
                )
            }

            return evento(
                s,
                "planificar_multiple",
                trabajos=trabajos_restantes,
                terminados=(
                    s["terminados"]
                    + [("predictiva", resultado)]
                ),
                destino=(
                    "planificar"
                    if trabajos_restantes
                    else "respuesta"
                )
            )


    # ========================================================
    # EJECUCIÓN PREDICTIVA MÚLTIPLE
    # ========================================================

    def ejecutar_multiple(s):

        try:

            ejecucion = ejecutor_multiple.ejecutar(
                resolucion=s["resolucion_multiple"],
                pregunta=s["consulta"].consulta_resuelta,
                sesion_id=s["sesion"]["session_id"],
                contexto=o._contexto_compacto_09(
                    s["sesion"]
                )
            )

            return evento(
                s,
                "ejecutar_multiple",
                ejecucion_multiple=ejecucion,
                destino="consolidar_multiple"
            )

        except Exception as error:

            resultado = {
                "estado": "bloqueado",
                "respuesta": (
                    "No fue posible completar "
                    "la ejecución predictiva."
                ),
                "error": (
                    f"{type(error).__name__}: {error}"
                )
            }

            return evento(
                s,
                "ejecutar_multiple",
                terminados=(
                    s["terminados"]
                    + [("predictiva", resultado)]
                ),
                destino=(
                    "planificar"
                    if s["trabajos"]
                    else "respuesta"
                )
            )


    # ========================================================
    # CONSOLIDACIÓN PREDICTIVA MÚLTIPLE
    # ========================================================

    def consolidar_multiple(s):

        try:

            consolidado = (
                consolidador_multiple.consolidar(
                    s["ejecucion_multiple"]
                )
            )

            estado = consolidado["estado"]

            if estado == "exitoso":

                estado = "respuesta_generada"

            resultado = {
                "estado": estado,
                "respuesta": (
                    consolidador_multiple.tabla_markdown(
                        consolidado
                    )
                ),
                "predicciones_comunicadas": (
                    consolidado[
                        "predicciones_autorizadas"
                    ]
                ),
                "consolidado_predictivo": consolidado
            }

        except Exception as error:

            consolidado = {}

            resultado = {
                "estado": "bloqueado",
                "respuesta": (
                    "No fue posible consolidar "
                    "las predicciones auditadas."
                ),
                "error": (
                    f"{type(error).__name__}: {error}"
                )
            }

        return evento(
            s,
            "consolidar_multiple",
            consolidado_multiple=consolidado,
            terminados=(
                s["terminados"]
                + [("predictiva", resultado)]
            ),
            destino=(
                "planificar"
                if s["trabajos"]
                else "respuesta"
            )
        )


    def siguiente(s):
        if s.get("destino") == "planificar_multiple":

            return "planificar_multiple"
        a=s['actual']['estado']
        if s['actual']['mensaje'] or a['iteraciones']>=a['max_iteraciones']:
            return 'consolidar'
        tareas=o.obtener_tareas_disponibles(a)
        if not tareas:
            return 'consolidar'
        return tareas[0].agente_destino if tareas[0].agente_destino in {'analista','estadistico','investigador','predictor','auditor'} else 'consolidar'

    def especialista(nombre):
        def nodo(s):
            actual=deepcopy(s['actual']); a=actual['estado']
            try:
                t=next(t for t in o.obtener_tareas_disponibles(a) if t.agente_destino==nombre)
                r=(o.ejecutar_agente_auditor_849933(t,a) if nombre=='auditor' else o.AGENTES_OPERATIVOS_8464[nombre](t))
                o.registrar_resultado_multiagente(a,r)
                a['iteraciones']+=1
            except Exception as e:
                actual['mensaje']=f'{nombre}: {type(e).__name__}: {e}'
            return evento(s,nombre,actual=actual)
        return nodo

    def consolidar(s):
        actual=s['actual']; a=actual['estado']; tipo=actual['tipo']
        r={'estado':'bloqueado','respuesta':actual['mensaje'] or 'No hay resultados auditados.','estado_multiagente':a}
        if 'calendario' in actual: r['calendario']=actual['calendario']
        if 'plan' in actual: r['plan']=actual['plan']
        if not actual['mensaje'] and a['tareas'] and set(a['tareas'])==set(a['resultados']):
            if tipo=='analitica':
                info=o.preparar_respuesta_integral_84118(a)
                r['informacion_auditada']=info
                datos=info['afirmaciones_verificadas']
                if datos:
                    r.update(estado='respuesta_generada',respuesta=json.dumps(datos,ensure_ascii=False,default=str))
                    intencion=o._intencion_historica_09(a['pregunta'])
                    if intencion:
                        ver=o._afirmaciones_intencion_09({'resultado_analitico':r},intencion)
                        if not ver or len({d['valor_calculado'] for d in ver})!=1:
                            r.update(estado='bloqueado',respuesta='La evidencia no corresponde a la intención solicitada.')
                        else:
                            r['respuesta']=f"{intencion['equipo']} — temporada {intencion['temporada']}-{intencion['temporada']+1}: {ver[0]['valor_calculado']} {intencion['metrica']} en registros históricos evaluables."
            else:
                pred=o.generar_respuesta_inteligente_84122(a)
                if pred.get('predicciones_comunicadas',0)>0:
                    r.update(estado='respuesta_generada',respuesta=pred['respuesta'],predicciones_comunicadas=pred['predicciones_comunicadas'])
        return evento(s,'consolidar',terminados=s['terminados']+[(tipo,r)],destino='planificar' if s['trabajos'] else 'respuesta')

    def programador(s):
        try:
            p=generar_codigo(s['consulta'].consulta_resuelta)
            r=ejecutar_codigo(p) if p.get('plan',{}).get('decision')=='generar' else {'estado':'bloqueado'}
            salida={'estado':'pendiente_auditoria' if r['estado']=='ejecutado' else 'bloqueado','respuesta':'Propuesta analítica experimental; no se autorizan afirmaciones sin auditoría independiente.','propuesta':p,'ejecucion':r,'autorizado':False}
        except Exception as e:
            salida={'estado':'bloqueado','respuesta':str(e),'autorizado':False}
        return evento(s,'programador',salida=salida)

    def no_supervisado(s):
        try:
            r=consultar_ns(s['consulta'].consulta_resuelta)
            salida={'estado':'experimental' if r.get('estado')=='EVALUADO' and r.get('produccion_autorizada') is False and r.get('modifica_probabilidades_1x2') is False else 'bloqueado','respuesta':'Perfil/anomalía descriptivo histórico; no modifica probabilidades 1X2.','resultado_no_supervisado':r,'autorizado':False}
        except Exception as e:
            salida={'estado':'aclarar','respuesta':str(e),'autorizado':False}
        return evento(s,'no_supervisado',salida=salida)

    def auditor_experimental(s):
        r=deepcopy(s['salida']); r['autorizado']=False
        return evento(s,'auditor_experimental',salida=r)


    def respuesta(s):

        r = deepcopy(
            s.get("salida", {})
        )

        terminados = s["terminados"]

        if terminados:

            analiticos = [
                resultado
                for tipo, resultado in terminados
                if tipo == "analitica"
            ]

            predictivos = [
                resultado
                for tipo, resultado in terminados
                if tipo == "predictiva"
            ]

            estados = [
                resultado["estado"]
                for _, resultado in terminados
            ]

            if all(
                estado == "respuesta_generada"
                for estado in estados
            ):

                estado_final = "respuesta_generada"

            elif any(
                estado in {
                    "respuesta_generada",
                    "parcial"
                }
                for estado in estados
            ):

                estado_final = "parcial"

            elif len(estados) == 1:

                estado_final = estados[0]

            else:

                estado_final = "bloqueado"

            r = {
                "estado": estado_final,
                "respuesta": "\n\n".join(
                    resultado["respuesta"]
                    for _, resultado in terminados
                ),
                "resultados_analiticos": analiticos,
                "resultados_predictivos": predictivos,

                # Compatibilidad con componentes anteriores.

                "resultado_analitico": (
                    analiticos[0]
                    if len(analiticos) == 1
                    else None
                ),

                "resultado_predictivo": (
                    predictivos[0]
                    if len(predictivos) == 1
                    else None
                )
            }

        return evento(
            s,
            "respuesta",
            salida=r
        )


    def storytelling(s):
        if s.get('contexto_partido'):
            r = deepcopy(s['salida'])
            r['storytelling'] = {'estado': 'no_aplica', 'motivo': 'Respuesta fundamentada en memoria estructurada.'}
        elif s.get("ruta_api"):
            r = deepcopy(s["salida"])
            r["storytelling"] = {
                "estado": "no_aplica",
                "motivo": "Datos directos de API."
            }
        elif s.get("ruta_predictiva_jugadores"):
            r = narrador.complementar(
                s["consulta"].consulta_resuelta,
                s["salida"]
            )
        elif s.get("ruta_jugadores"):
            r = deepcopy(s["salida"])
            r["storytelling"] = {"estado":"no_aplica", "motivo":"Narrativa de jugadores aún no integrada."}
        else:
            r = narrador.complementar(s["consulta"].consulta_resuelta, s["salida"])
        return evento(s, "storytelling", salida=r)

    def persistir(s):
        sesion = deepcopy(s['sesion'])
        r = deepcopy(s['salida'])
        c = s['consulta']
        r.update(
            pregunta_original=s['pregunta'],
            consulta_resuelta=c.consulta_resuelta,
            sesion_id=sesion['session_id'],
            traza_langgraph=s['traza'] + ['persistir']
        )
        # La memoria del LLM conserva su tamaño original.
        mensaje = r['respuesta']
        if len(mensaje) > 1500:
            mensaje = 'Consulta procesada; evidencia detallada conservada en la sesión.'
        o.registrar_mensaje(sesion, 'assistant', mensaje)
        evidencia = json.loads(json.dumps(
            r, default=lambda x: x.model_dump(mode='json')
            if hasattr(x, 'model_dump') else str(x), ensure_ascii=False
        ))
        sesion.setdefault('evidencias_auditadas_09', []).append({
            'pregunta': s['pregunta'],
            'indice_mensaje': len(sesion['mensajes']) - 1,
            'resultado': evidencia
        })
        if r['estado'] == 'respuesta_generada':
            sesion['ultima_consulta_resuelta_09'] = c.consulta_resuelta
        r['archivo_memoria'] = str(o.guardar_sesion(sesion))
        return evento(s, 'persistir', sesion=sesion, salida=r)


    # ========================================================
    # CONSTRUCCIÓN DEL GRAFO
    # ========================================================

    g = StateGraph(Estado)

    nodos = {
        "memoria": memoria,
        "investigador_api": investigador_api,
        "jugadores": jugadores,
        "supervisor": supervisor,
        "planificar": planificar,
        "consolidar": consolidar,
        "programador": programador,
        "no_supervisado": no_supervisado,
        "auditor_experimental": auditor_experimental,
        "planificar_multiple": planificar_multiple,
        "ejecutar_multiple": ejecutar_multiple,
        "consolidar_multiple": consolidar_multiple,
        "respuesta": respuesta,
        "storytelling": storytelling,
        "persistir": persistir
    }

    especialistas = [
        "analista",
        "estadistico",
        "investigador",
        "predictor",
        "auditor"
    ]

    nodos.update({
        nombre: especialista(nombre)
        for nombre in especialistas
    })

    for nombre, funcion in nodos.items():

        g.add_node(
            nombre,
            funcion
        )

    g.add_edge(START, "memoria")
    g.add_edge("memoria", "supervisor")
    g.add_edge("jugadores", "respuesta")
    g.add_edge("investigador_api", "respuesta")

    g.add_conditional_edges(
        "supervisor",
        lambda s: s["destino"],
        {
            nombre: nombre
            for nombre in [
                "planificar",
                "programador",
                "jugadores",
                "investigador_api",
                "no_supervisado",
                "respuesta"
            ]
        }
    )

    for nombre in [
        "planificar",
        *especialistas
    ]:

        g.add_conditional_edges(
            nombre,
            siguiente,
            {
                destino: destino
                for destino in [
                    *especialistas,
                    "consolidar",
                    "planificar_multiple"
                ]
            }
        )

    g.add_conditional_edges(
        "planificar_multiple",
        lambda s: s["destino"],
        {
            "ejecutar_multiple": "ejecutar_multiple",
            "planificar": "planificar",
            "respuesta": "respuesta"
        }
    )

    g.add_conditional_edges(
        "ejecutar_multiple",
        lambda s: s["destino"],
        {
            "consolidar_multiple": "consolidar_multiple",
            "planificar": "planificar",
            "respuesta": "respuesta"
        }
    )

    for nombre in [
        "consolidar",
        "consolidar_multiple"
    ]:

        g.add_conditional_edges(
            nombre,
            lambda s: s["destino"],
            {
                "planificar": "planificar",
                "respuesta": "respuesta"
            }
        )

    for nombre in [
        "programador",
        "no_supervisado"
    ]:

        g.add_edge(
            nombre,
            "auditor_experimental"
        )

    g.add_edge(
        "auditor_experimental",
        "respuesta"
    )

    g.add_edge(
        "respuesta",
        "storytelling"
    )

    g.add_edge(
        "storytelling",
        "persistir"
    )

    g.add_edge(
        "persistir",
        END
    )


    return g.compile()


def consultar(motor, pregunta, sesion):
    if not isinstance(pregunta, str) or not pregunta.strip():
        raise ValueError("Pregunta vacía.")
    return motor.invoke(
        {"pregunta": pregunta, "sesion": deepcopy(sesion), "traza": []},
        config={"recursion_limit": 80}
    )["salida"]
