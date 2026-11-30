import sys
from pathlib import Path
from copy import deepcopy
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.services.consultas_jugadores import ConsultasJugadores, METRICAS
from app.services.auditor_jugadores import auditar_jugador, auditar_ranking, auditar_goles_por_90

def sintetico():
    j=pd.DataFrame({'player_id':[1,2,3],'display_name':['Ana Uno','Luis Dos','Luis Tres']})
    a=pd.DataFrame({'player_id':[1,2,3],'alias_busqueda':['ana','luis','luis']})
    p=pd.DataFrame({'id':[10,11,12,13],'season':[2024]*4,'status_state':['final','final','final','scheduled'],'home_team_id':[1]*4,'away_team_id':[2]*4})
    e=pd.DataFrame([dict(match_id=m,player_id=i,team_id=t,participacion_consolidada_respaldada=b,**{c:None if n=='minutos' else g if n=='goles' else 0 for n,c in METRICAS.items()}) for m,i,t,b,g in [(10,1,1,True,2),(11,1,1,True,0),(12,1,1,False,99),(13,1,1,True,99),(10,99,1,True,99),(11,2,9,True,99)]])
    tablas=dict(jugadores=j,alias=a,partidos=p,estadisticas=e)
    c=ConsultasJugadores(tablas=tablas)
    r=c.consultar('Ána',2024)
    assert r['partidos']==2 and r['metricas']['goles']['valor']==2
    assert r['metricas']['minutos']['valor'] is None
    assert c.invalidos==2
    assert c.consultar('Luis',2024)['estado']=='aclarar'
    assert c.consultar('nadie',2024)['estado']=='no_encontrado'
    assert c.consultar('Ana',2023)['estado']=='sin_datos'
    assert auditar_jugador(tablas,r)['autorizado']
    falso=deepcopy(r); falso['metricas']['goles']['valor']=99
    assert not auditar_jugador(tablas,falso)['autorizado']
    print('[OK] 8 controles sinteticos')
    # Añadir dos jugadores válidos empatados y minutos disponibles.
    extra=e.iloc[[0,0]].copy(); extra['player_id']=[2,3]; extra['team_id']=2
    extra['goals']=2; extra['minutes_played_normalizado']=90
    tablas['estadisticas']=pd.concat([e,extra],ignore_index=True)
    c=ConsultasJugadores(tablas=tablas)
    r=c.ranking(2024,'goles',1)
    assert len(r['resultados'])==3 and all(x['puesto']==1 for x in r['resultados'])
    assert auditar_ranking(tablas,r)['autorizado']
    falso=deepcopy(r); falso['resultados'].pop(); assert not auditar_ranking(tablas,falso)['autorizado']
    assert c.ranking(2024,'minutos',10)['excluidos_cobertura']==1
    assert c.comparar(['Ana','Luis Dos'],2024)['estado']=='exitoso'
    assert len(c.historial('Ana')['resultados'])==1
    r=c.goles_por_90('Luis Dos',2024); assert r['goles_por_90']==2 and auditar_goles_por_90(tablas,r)['autorizado']
    assert c.goles_por_90('Ana',2024)['goles_por_90'] is None
    print('[OK] 8 controles adicionales')

if __name__=='__main__':
    sintetico()
    if '--real' in sys.argv:
        c=ConsultasJugadores(Path('../PROYECTO/datos'))
        for temporada, partidos,goles,minutos in [(2024,9,8,None),(2025,10,8,755)]:
            r=c.consultar('Erling Haaland',temporada)
            print(r)
            assert r['player_id']==388 and r['partidos']==partidos and r['metricas']['goles']['valor']==goles and r['metricas']['minutos']['valor']==minutos
            a=auditar_jugador(c.tablas,r); print(a); assert a['autorizado']
        assert c.invalidos==2
        print('[OK] Casos reales y exclusiones validados')
        r=c.ranking(2025,'goles',5); print('RANKING:',r); assert auditar_ranking(c.tablas,r)['autorizado']
        h=c.historial('Erling Haaland'); assert len(h['resultados'])==8 and all(auditar_jugador(c.tablas,x)['autorizado'] for x in h['resultados'])
        r=c.goles_por_90('Erling Haaland',2025); assert r['goles_por_90']==round(720/755,6) and auditar_goles_por_90(c.tablas,r)['autorizado']; print('GOLES POR 90:',r['goles_por_90'])
        r=c.comparar(['Erling Haaland','Kylian Mbappe'],2025); assert r['estado']=='exitoso' and all(auditar_jugador(c.tablas,x)['autorizado'] for x in r['resultados']); print('COMPARACION:',[(x['nombre'],x['metricas']['goles']['valor']) for x in r['resultados']])
        print('[OK] 4 casos reales adicionales')
