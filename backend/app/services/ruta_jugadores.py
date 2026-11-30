"""Ruta histórica acotada: los resultados se publican solo tras auditoría."""
import re
from .consultas_jugadores import ConsultasJugadores, normalizar, FUENTES
from .interprete_jugadores import interpretar_directo, interpretar_jugadores
from .auditor_jugadores import auditar_jugador, auditar_ranking, auditar_goles_por_90

FUTURO = r'\b(pronostic\w*|predec\w*|predic\w*|marcara|anotara|proxim\w*)\b'
METRICA = r'\b(goles|goleadores|asistencias|minutos|disparos|partidos|tarjetas|historial|compara|ranking|top)\b'
EXPLICITO = r'\b(jugador(?:es)?|futbolista(?:s)?|goleadores)\b'

def detectar(pregunta, motor):
    q = normalizar(pregunta)
    if not re.search(METRICA,q) or re.search(FUTURO,q): return False
    if re.search(r'\b(lesion\w*|disponibilidad|alineacion\w*|codigo|grafica|grafico|anomalia\w*)\b',q): return False
    p = interpretar_directo(q,motor)
    if p and (p.get('estado')=='ejecutar' or p.get('candidatos')): return True
    return bool(re.search(EXPLICITO,q))

def ejecutar(plan,motor):
    def rechazo(mensaje, estado='bloqueado'):
        return {'estado':estado,'respuesta':mensaje,'autorizado':False,'plan_jugadores':plan}
    if plan.get('estado')!='ejecutar':
        nombres=', '.join(x['nombre'] for x in plan.get('candidatos',[]))
        return rechazo(plan.get('mensaje','Indica la consulta de jugadores.') + (' Candidatos: '+nombres if nombres else ''),plan.get('estado','aclarar'))
    op=plan['operacion']; ids=plan['jugadores']; t=plan['temporada']; m=plan['metrica']
    resultados=[]; auditorias=[]; lineas=[]
    if op=='ranking':
        r=motor.ranking(t,m,plan['limite']); a=auditar_ranking(motor.tablas,r)
        if not a.get('autorizado'): return rechazo('No hay ranking autorizado para esta temporada.')
        resultados=[r]; auditorias=[a]
        lineas=[f'## Ranking de {m} — {t}-{t+1}', '| Puesto | Jugador | Valor | Partidos |','|---:|---|---:|---:|']
        lineas += [f"| {x['puesto']} | {x['nombre']} | {x['valor']} | {x['partidos']} |" for x in r['resultados']]
        lineas += ['',f"Jugadores elegibles: {r['elegibles']}. Excluidos por cobertura: {r['excluidos_cobertura']}."]
    else:
        if op=='historial':
            temporadas=sorted(int(x) for x in motor.base.loc[motor.base.player_id.eq(ids[0]),'season'].unique())
            pares=[(ids[0],s) for s in temporadas]
        else: pares=[(i,t) for i in ids]
        if not pares: return rechazo('No hay registros históricos disponibles.','sin_datos')
        for i,s in pares:
            r=motor.consultar_id(i,s)
            if r['estado']!='exitoso': return rechazo('No hay datos para todos los jugadores y temporadas solicitados.','sin_datos')
            if op=='goles_por_90':
                g,v=r['metricas']['goles'],r['metricas']['minutos']
                r['goles_por_90']=round(90*g['valor']/v['valor'],6) if g['cobertura_completa'] and v['cobertura_completa'] and v['valor']>0 else None
                a=auditar_goles_por_90(motor.tablas,r)
            else: a=auditar_jugador(motor.tablas,r)
            if not a.get('autorizado'): return rechazo('La auditoría rechazó el resultado individual.')
            resultados.append(r); auditorias.append(a)
        def valor(r,k):
            if k=='partidos': return str(r['partidos'])
            if k=='goles_por_90': return 'N/D' if r[k] is None else f"{r[k]:.6f}"
            x=r['metricas'][k]
            if x['valor'] is None: return 'N/D'
            return str(x['valor']) + ('' if x['cobertura_completa'] else f" (parcial {x['registros_disponibles']}/{x['registros_totales']})")
        claves=['goles_por_90'] if op=='goles_por_90' else ['partidos',*resultados[0]['metricas']] if m=='todas' else [m]
        lineas=['## Estadísticas individuales auditadas','| Jugador | Temporada | '+' | '.join(k.replace('_',' ').capitalize() for k in claves)+' |','|---|---|'+'---:|'*len(claves)]
        lineas += [f"| {r['nombre']} | {r['temporada']}-{r['temporada']+1} | "+' | '.join(valor(r,k) for k in claves)+' |' for r in resultados]
    lineas += ['', '**Fuente:** BALLDONTLIE, archivos locales de estadísticas, partidos y catálogo de jugadores.', '**Limitaciones:** solo registros finales y participaciones respaldadas; no equivale a cobertura oficial completa. N/D indica ausencia de datos. Corte histórico documentado: 31 de octubre de 2026.']
    return {'estado':'respuesta_generada','respuesta':'\n'.join(lineas),'autorizado':True,'plan_jugadores':plan,'resultados_jugadores':resultados,'auditorias_jugadores':auditorias,'fuentes_jugadores':list(FUENTES.values())}
