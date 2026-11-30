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
        m['consultaResuelta'] = r.get('consulta_resuelta')
        m['traza'] = deepcopy(r.get('traza_langgraph', []))
        ramas = r.get('resultados_predictivos')
        if not isinstance(ramas, list):
            rama = r.get('resultado_predictivo')
            ramas = [rama] if isinstance(rama, dict) else []
        m['consolidadosPredictivos'] = [deepcopy(rama['consolidado_predictivo'])
            for rama in ramas if isinstance(rama, dict)
            and isinstance(rama.get('consolidado_predictivo'), dict)]
    return {'session_id': sesion['session_id'], 'mensajes': mensajes}
