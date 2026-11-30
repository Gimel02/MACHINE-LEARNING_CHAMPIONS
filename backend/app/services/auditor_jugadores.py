"""Reconstrucción independiente por filas, sin reutilizar las sumas del consultor."""
import math
from .consultas_jugadores import METRICAS

def auditar_jugador(tablas, resultado):
    if resultado.get('estado')!='exitoso': return {'autorizado':False,'motivo':'Sin resultado exitoso.'}
    pid, temporada = resultado['player_id'], resultado['temporada']
    catalogo = tablas['jugadores']; partidos = tablas['partidos']; estad = tablas['estadisticas']
    identidad = catalogo.loc[catalogo.player_id.eq(pid),'display_name'].tolist()
    mapa = {int(p.id):p for p in partidos.itertuples(index=False)}
    filas = []
    for e in estad.loc[estad.player_id.eq(pid)].itertuples(index=False):
        p = mapa.get(int(e.match_id))
        if p is not None and p.season==temporada and p.status_state=='final' and e.team_id in (p.home_team_id,p.away_team_id) and e.participacion_consolidada_respaldada==True:
            filas.append(e)
    ids = sorted(int(e.match_id) for e in filas)
    controles = {'identidad':identidad==[resultado['nombre']], 'partidos':len(ids)==len(set(ids))==resultado['partidos'] and ids==resultado['match_ids'] and bool(ids)}
    for nombre,col in METRICAS.items():
        valores=[]
        for e in filas:
            try: v=float(getattr(e,col))
            except (ValueError,TypeError): continue
            if math.isfinite(v) and v>=0 and v.is_integer(): valores.append(int(v))
        esperado={'valor':sum(valores) if valores else None,'registros_disponibles':len(valores),'registros_totales':len(filas),'cobertura_completa':len(valores)==len(filas)}
        controles[nombre]=esperado==resultado['metricas'].get(nombre)
    return {'autorizado':all(controles.values()),'controles':controles}


def auditar_ranking(tablas, resultado):
    """Reconstruye el universo completo por filas, incluyendo empates y exclusiones."""
    from collections import defaultdict
    if resultado.get('estado')!='exitoso': return {'autorizado':False}
    metrica=resultado['metrica']; temporada=resultado['temporada']; limite=resultado['limite']
    if metrica not in (*METRICAS,'partidos') or type(limite) is not int or not 1<=limite<=50: return {'autorizado':False}
    catalogo=dict(zip(tablas['jugadores'].player_id,tablas['jugadores'].display_name))
    partidos={p.id:p for p in tablas['partidos'].itertuples(index=False)}
    grupos=defaultdict(list); vistos=set()
    for e in tablas['estadisticas'].itertuples(index=False):
        p=partidos.get(e.match_id)
        if p is None or p.season!=temporada or p.status_state!='final' or e.player_id not in catalogo or e.team_id not in (p.home_team_id,p.away_team_id) or e.participacion_consolidada_respaldada!=True: continue
        clave=(e.player_id,e.match_id)
        if clave in vistos: return {'autorizado':False,'motivo':'Duplicado'}
        vistos.add(clave)
        grupos[e.player_id].append(e)
    filas=[]; excluidos=0
    for pid, grupo in grupos.items():
        valores=[]
        for e in grupo:
            try: v=1.0 if metrica=='partidos' else float(getattr(e,METRICAS[metrica]))
            except (ValueError,TypeError): continue
            if math.isfinite(v) and v>=0 and v.is_integer(): valores.append(int(v))
        if len(valores)!=len(grupo): excluidos+=1; continue
        filas.append({'player_id':int(pid),'nombre':catalogo[pid],'valor':sum(valores),'partidos':len(grupo)})
    filas.sort(key=lambda r:(-r['valor'],r['player_id']))
    seleccion=[]
    for i,r in enumerate(filas):
        if i>=limite and r['valor']!=filas[limite-1]['valor']: break
        r['puesto']=1+sum(x['valor']>r['valor'] for x in filas)
        seleccion.append(r)
    controles={'filas':seleccion==resultado['resultados'],'elegibles':len(filas)==resultado['elegibles'],'excluidos':excluidos==resultado['excluidos_cobertura']}
    return {'autorizado':all(controles.values()) and bool(seleccion),'controles':controles}


def auditar_goles_por_90(tablas, resultado):
    a=auditar_jugador(tablas,resultado)
    if not a['autorizado']: return a
    g,m=resultado['metricas']['goles'],resultado['metricas']['minutos']
    esperado=round(90*g['valor']/m['valor'],6) if g['cobertura_completa'] and m['cobertura_completa'] and m['valor']>0 else None
    a['controles']['goles_por_90']='goles_por_90' in resultado and resultado['goles_por_90']==esperado
    a['autorizado']=all(a['controles'].values())
    return a
