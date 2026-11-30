import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pandas as pd
from app.services.ruta_jugadores import detectar, ejecutar, interpretar_jugadores
from app.services.consultas_jugadores import ConsultasJugadores, METRICAS

def sin_llm(**kw): raise AssertionError('Consulta explícita no requiere LLM')
def pruebas(motor, temporada, real=False):
    casos=[f'Cuantos goles anoto Haaland en {temporada}-{temporada+1}',f'Compara Erling Haaland y Kylian Mbappé en {temporada}-{temporada+1}',f'Top 5 goleadores de {temporada}-{temporada+1}','Historial de Haaland',f'Goles por 90 minutos de Haaland en {temporada}-{temporada+1}']
    for q in casos:
        assert detectar(q,motor),q
        p=interpretar_jugadores(q,motor,sin_llm); r=ejecutar(p,motor)
        assert r['estado']=='respuesta_generada' and r['autorizado'] and all(a['autorizado'] for a in r['auditorias_jugadores']),r
        if real and p['operacion']=='individual': assert r['resultados_jugadores'][0]['metricas']['goles']['valor']==8
        print('[OK]',q)
    q=f'Compara Haaland y Mbappé en {temporada}-{temporada+1}'
    assert detectar(q,motor)
    r=ejecutar(interpretar_jugadores(q,motor,sin_llm),motor)
    assert r['estado']=='aclarar' and not r['autorizado'] and 'Ethan' in r['respuesta']
    for q in ['Pronostica Barcelona contra Manchester City','Cuantos goles anoto Barcelona en 2025-2026','Consulta lesiones de Haaland','Genera codigo Python de jugadores']:
        assert not detectar(q,motor),q
    print('[OK] Ambigüedad y 4 rutas ajenas preservadas')

if __name__=='__main__':
    j=pd.DataFrame({'player_id':[388,1675,2076],'display_name':['Erling Haaland','Kylian Mbappé','Ethan Mbappé']})
    a=pd.DataFrame({'player_id':[388,1675,2076],'alias_busqueda':['haaland','mbappe','mbappe']})
    p=pd.DataFrame({'id':[10],'season':[2025],'status_state':['final'],'home_team_id':[1],'away_team_id':[2]})
    e=pd.DataFrame([dict(match_id=10,player_id=i,team_id=1,participacion_consolidada_respaldada=True,**{c:90 if n=='minutos' else 2 if n=='goles' else 0 for n,c in METRICAS.items()}) for i in [388,1675]])
    pruebas(ConsultasJugadores(tablas=dict(jugadores=j,alias=a,partidos=p,estadisticas=e)),2025)
    if '--real' in sys.argv: pruebas(ConsultasJugadores(Path('../PROYECTO/datos')),2025,True)
