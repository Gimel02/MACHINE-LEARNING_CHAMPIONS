"""Interpretación de consultas históricas de jugadores, sin calcular estadísticas."""
import json
import re
from .consultas_jugadores import METRICAS, normalizar

OPERACIONES = {'individual', 'comparacion', 'ranking', 'historial', 'goles_por_90'}
METRICAS_VALIDAS = set(METRICAS) | {'partidos', 'todas'}


def interpretar_directo(q, motor):
    """Gramática acotada: no interpretar filtros que no se reconocen."""
    def aclarar(m): return {'estado':'aclarar','mensaje':m}
    temporada = None
    m = re.search(r' (?:en |de |temporada |en la temporada |de la temporada )?((?:19|20)\d{2})(?: ((?:19|20)\d{2}))?$', q)
    if m:
        temporada = int(m[1])
        if not 2015 <= temporada <= 2026 or (m[2] and int(m[2]) != temporada+1):
            return aclarar('Temporada inválida o fuera de cobertura.')
        q=q[:m.start()].strip()
    patrones = [
        ('goles_por_90', r'goles por (?:cada )?90(?: minutos)? de (.+)', 'goles'),
        ('historial', r'historial de (.+)', 'todas'),
        ('comparacion', r'compara(?: a)? (.+)', 'todas'),
        ('individual', r'(?:cuantos |cuantas )?(goles|asistencias|minutos|disparos|partidos|tarjetas amarillas|tarjetas rojas)(?: (?:anoto|marco|consiguio|dio|jugo|disputo|recibio|hizo|realizo|de))? (.+)', None),
        ('ranking', r'(?:top|ranking de) (\d+) (goleadores|asistencias|minutos|disparos|partidos)', None),
        ('ranking', r'top (goleadores)', 'goles'),
    ]
    for op, patron, metrica in patrones:
        m=re.fullmatch(patron,q)
        if not m: continue
        limite=10; ids=[]
        if op=='ranking':
            if metrica is None:
                limite=int(m[1]); metrica={'goleadores':'goles'}.get(m[2],m[2])
            if not 1<=limite<=50: return aclarar('Indica un límite entre 1 y 50.')
        else:
            nombres=m[1]

            # CORRECCION_WEB_V1

            if op == 'comparacion':

                prefijo = re.match(
                    r'^(?:(?:los|las|el|la) )?'
                    r'(goles|asistencias|minutos|disparos|partidos|'
                    r'tarjetas amarillas|tarjetas rojas)'
                    r'(?: historicos| historicas| totales)?'
                    r' de (.+)$',
                    nombres
                )

                if prefijo:

                    metrica = prefijo.group(1).replace(
                        ' ', '_'
                    )

                    nombres = prefijo.group(2)

                nombres = re.sub(
                    r'^(?:a |entre )',
                    '',
                    nombres
                )
            if op=='individual': metrica=m[1].replace(' ','_'); nombres=m[2]
            nombres=re.split(r' y | contra | vs ',nombres) if op=='comparacion' else [nombres]
            if not (2<=len(nombres)<=10 if op=='comparacion' else len(nombres)==1): return aclarar('Indica los jugadores a comparar.')
            for nombre in nombres:
                exactos=set(motor.alias.get(nombre,()))
                candidatos=exactos or {int(pid) for pid,n in motor.catalogo.items() if isinstance(n,str) and (' '+nombre+' ') in (' '+normalizar(n)+' ')}
                if len(candidatos)!=1:
                    opciones = [{'player_id': int(pid), 'nombre': motor.catalogo[pid]} for pid in sorted(candidatos)]
                    return {**aclarar(f'Identidad ausente o ambigua: {nombre}. Indica el nombre completo.'), 'candidatos': opciones}
                ids.append(next(iter(candidatos)))
            if len(set(ids))!=len(ids): return aclarar('Jugadores duplicados.')
        if op!='historial' and temporada is None: return aclarar('¿Qué temporada quieres consultar?')
        if op=='historial' and temporada is not None: return aclarar('Indica historial completo o una consulta de temporada.')
        return {'estado':'ejecutar','operacion':op,'jugadores':ids,'temporada':temporada,'metrica':metrica,'limite':limite,'origen':'gramatica'}
    return None


def interpretar_jugadores(pregunta, motor, consultar_llm):
    """consultar_llm usa el mismo contrato de Ollama del orquestador."""
    def salida(estado, mensaje):
        return {'estado': estado, 'mensaje': mensaje}
    if not isinstance(pregunta, str) or not pregunta.strip() or len(pregunta)>2000:
        return salida('aclarar','Indica una consulta breve de jugadores.')
    q = normalizar(pregunta)
    if re.search(r'\b(pronostic\w*|predec\w*|predic\w*|marcara|anotara|proximo\w*)\b', q):
        return salida('fuera_alcance','Este módulo solo consulta estadísticas históricas.')
    directo = interpretar_directo(q, motor)
    if directo is not None: return directo
    # Los nombres se recuperan del catálogo, nunca se aceptan IDs inventados por el LLM.
    # Se incluyen apellidos y nombres de una palabra; coincidencia por tokens completos.
    candidatos = {}
    coincidencias = []
    for alias, ids in motor.alias.items():
        if not alias: continue
        for m in re.finditer(r'(?<!\w)'+re.escape(alias)+r'(?!\w)', q):
            coincidencias.append((m.start(),m.end(),ids))
    for pid,nombre in motor.catalogo.items():
        if not isinstance(nombre,str): continue
        partes=normalizar(nombre).split()
        if len(partes)>1 and len(partes[-1])>=3:
            for m in re.finditer(r'(?<!\w)'+re.escape(partes[-1])+r'(?!\w)',q):
                coincidencias.append((m.start(),m.end(),{int(pid)}))
    # Preferir el nombre más específico y conservar ambigüedades en el mismo tramo.
    tramos={}
    for ini,fin,ids in coincidencias: tramos.setdefault((ini,fin),set()).update(ids)
    elegidos=[]
    for (ini,fin),ids in sorted(tramos.items(),key=lambda x:-(x[0][1]-x[0][0])):
        if any(ini<b and fin>a for a,b,_ in elegidos): continue
        elegidos.append((ini,fin,ids))
    for ini,fin,ids in elegidos:
        for pid in ids: candidatos[pid]=motor.catalogo[pid]
    if len(candidatos)>30: return salida('aclarar','Especifica los nombres completos de los jugadores.')
    anios=[int(x) for x in re.findall(r'\b(?:19|20)\d{2}\b',q)]
    temporadas=[]
    for x in anios:
        if not temporadas or x!=temporadas[-1]+1: temporadas.append(x)
    if len(temporadas)>1: return salida('aclarar','Indica una sola temporada o solicita el historial completo.')
    temporada=temporadas[0] if temporadas else None
    if temporada is not None and not 2015<=temporada<=2026: return salida('aclarar','El histórico disponible comprende temporadas 2015 a 2026.')
    instrucciones=('Interpreta estadísticas históricas UEFA Champions League. Devuelve solo JSON con claves '
      'operacion, jugadores, metrica, limite. operacion: individual, comparacion, ranking, historial, goles_por_90, aclarar. '
      'jugadores: lista de IDs exclusivamente del catálogo suministrado, vacía para ranking. '
      'metrica: goles, asistencias, minutos, disparos, tarjetas_amarillas, tarjetas_rojas, partidos, todas. '
      'limite: entero 1 a 50 (10 por defecto). No respondas cifras deportivas. '
      'Si no hay identidad inequívoca o se pide una métrica no disponible, usa aclarar. '
      'No interpretes consultas de equipos como jugadores. No inventes filtros ni omitas restricciones solicitadas.')
    mensajes=[{'role':'system','content':instrucciones},{'role':'user','content':json.dumps({'pregunta':pregunta,'candidatos':[{'id':i,'nombre':n} for i,n in candidatos.items()],'temporada':temporada},ensure_ascii=False)}]
    try:
        raw=consultar_llm(mensajes=mensajes,temperatura=0.0,max_tokens=512)
        if isinstance(raw,dict) and 'message' in raw: raw=raw['message']['content']
        if isinstance(raw,str):
            raw=re.sub(r'^\s*<think>.*?</think>\s*','',raw,flags=re.S)
            raw=json.loads(re.sub(r'^\s*```(?:json)?\s*|\s*```\s*$','',raw.strip(),flags=re.I))
        if not isinstance(raw,dict) or set(raw)!={'operacion','jugadores','metrica','limite'}: raise ValueError('Contrato inválido')
        op,ids,metrica,limite=(raw[k] for k in ('operacion','jugadores','metrica','limite'))
        if op=='aclarar': return salida('aclarar','Especifica jugador, temporada y métrica histórica.')
        if op not in OPERACIONES or metrica not in METRICAS_VALIDAS or type(limite) is not int or not 1<=limite<=50: raise ValueError('Parámetros inválidos')
        if not isinstance(ids,list) or any(type(i) is not int or i not in candidatos for i in ids) or len(set(ids))!=len(ids): raise ValueError('Identidad inválida')
        if op=='ranking':
            if ids or metrica=='todas' or candidatos: raise ValueError('Ranking ambiguo')
        else:
            if any(len(c)>1 for _,_,c in elegidos) or set(ids)!=set(candidatos): return salida('aclarar','Identidad ambigua: indica nombres completos.')
            if not (2<=len(ids)<=10 if op=='comparacion' else len(ids)==1): raise ValueError('Cantidad de jugadores inválida')
        if op!='historial' and temporada is None: return salida('aclarar','¿Qué temporada quieres consultar?')
        if op=='historial' and temporada is not None: return salida('aclarar','¿Quieres una temporada específica o el historial completo?')
        return {'estado':'ejecutar','operacion':op,'jugadores':ids,'temporada':temporada,'metrica':metrica,'limite':limite}
    except Exception as error:
        import logging
        logging.getLogger(__name__).warning('Interpretación LLM rechazada: %s: %s', type(error).__name__, str(error)[:300])
        return salida('aclarar',f'No se pudo validar la interpretación ({type(error).__name__}).')
