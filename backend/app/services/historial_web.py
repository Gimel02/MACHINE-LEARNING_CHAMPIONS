"""Proyección de memoria científica a historial de interfaz, sin modificar disco."""
from copy import deepcopy


def recuperar_historial_web(sesion):
    mensajes = deepcopy(sesion['mensajes'])
    evidencias = sesion.get('evidencias_auditadas_09', [])
    pares = [i for i in range(1, len(mensajes))
             if mensajes[i].get('role') == 'assistant'
             and mensajes[i-1].get('role') == 'user']

    def corresponde(i, evidencia):
        return (type(i) is int and i in pares
                and mensajes[i-1].get('content') == evidencia.get('pregunta')
                and isinstance(evidencia.get('resultado'), dict))

    # Legado: únicamente asociar por orden si la secuencia completa coincide.
    legado_seguro = (len(pares) == len(evidencias) and all(
        corresponde(i, e) and e.get('indice_mensaje', i) == i
        for i, e in zip(pares, evidencias)))
    asignaciones = {}
    for posicion, evidencia in enumerate(evidencias):
        i = evidencia.get('indice_mensaje')
        if i is None and legado_seguro:
            i = pares[posicion]
        if corresponde(i, evidencia):
            asignaciones.setdefault(i, []).append(evidencia['resultado'])
    for i, resultados in asignaciones.items():
        if len(resultados) != 1:
            continue
        r = resultados[0]
        m = mensajes[i]
        if isinstance(r.get('respuesta'), str):
            m['content'] = r['respuesta']
        m['estado'] = r.get('estado')

        # INTEGRACION_WEB_DINAMICA_V1

        dashboard = r.get("dashboard")

        if (
            r.get("motor_dinamico") is True
            and isinstance(dashboard, dict)
            and dashboard.get("version") == 1
            and isinstance(
                dashboard.get("paneles"), dict
            )
        ):

            m["dashboard"] = deepcopy(
                dashboard
            )

            m["motorDinamico"] = True

            m["memoriaReutilizada"] = (
                r.get("memoria_reutilizada")
                is True
            )

            referencia = r.get(
                "referencia_memoria_dinamica"
            )

            if isinstance(referencia, dict):

                m["referenciaMemoria"] = deepcopy(
                    referencia
                )

            planificacion = r.get(
                "planificacion_dinamica", {}
            )

            m["supervision"] = {
                "proveedor": planificacion.get(
                    "proveedor"
                ),
                "modelo": planificacion.get(
                    "modelo"
                ),
                "segundos": planificacion.get(
                    "segundos"
                )
            }

        m['consultaResuelta'] = r.get('consulta_resuelta')
        m['traza'] = deepcopy(r.get('traza_langgraph', []))
        # Resultados experimentales de jugadores.
        resultado_jugadores = r.get('resultado_predictivo_jugadores')

        if (
            r.get('estado') == 'experimental'
            and r.get('autorizado') is False
            and r.get('produccion_autorizada') is False
            and r.get('modifica_probabilidades_1x2') is False
            and isinstance(resultado_jugadores, dict)
            and isinstance(resultado_jugadores.get('resultados'), list)
        ):
            m['resultadoPredictivoJugadores'] = deepcopy(
                resultado_jugadores
            )

        resultado_api = r.get('resultado_api')

        if (
            r.get('estado') in {'respuesta_generada', 'parcial'}
            and isinstance(resultado_api, dict)
            and resultado_api.get('fuente') == 'BALLDONTLIE API'
            and isinstance(resultado_api.get('filas'), list)
            and isinstance(resultado_api.get('columnas'), list)
        ):
            m['resultadoApi'] = deepcopy(resultado_api)

        ramas = r.get('resultados_predictivos')
        if not isinstance(ramas, list):
            rama = r.get('resultado_predictivo')
            ramas = [rama] if isinstance(rama, dict) else []
        m['consolidadosPredictivos'] = [deepcopy(rama['consolidado_predictivo'])
            for rama in ramas if isinstance(rama, dict)
            and isinstance(rama.get('consolidado_predictivo'), dict)]
    return {'session_id': sesion['session_id'], 'mensajes': mensajes}
