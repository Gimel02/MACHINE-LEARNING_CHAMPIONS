import sys
from pathlib import Path
from types import SimpleNamespace
import argparse
import os
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.services.interprete_jugadores import interpretar_jugadores
from app.services.consultas_jugadores import ConsultasJugadores

motor=SimpleNamespace(catalogo={388:'Erling Haaland',1675:'Kylian Mbappé',3:'Luis Silva',4:'Joao Silva'},alias={'erling haaland':{388},'kylian mbappe':{1675},'luis silva':{3},'joao silva':{4}})
def prueba(q,op,ids,metrica,esperado,limite=10):
    r=interpretar_jugadores(q,motor,lambda **kw: {'operacion':op,'jugadores':ids,'metrica':metrica,'limite':limite})
    assert r['estado']==esperado,r
    return r

assert prueba('Goles de Haaland en 2024-2025','individual',[388],'goles','ejecutar')['temporada']==2024
prueba('Compara Haaland y Mbappé en 2025-2026','comparacion',[388,1675],'todas','ejecutar')
prueba('Top 5 goleadores de 2025-2026','ranking',[],'goles','ejecutar',5)
prueba('Historial de Haaland','historial',[388],'todas','ejecutar')
prueba('Goles por 90 de Haaland en 2025-2026','goles_por_90',[388],'goles','ejecutar')
prueba('Goles de Haaland','individual',[388],'goles','aclarar')
prueba('Goles de Silva en 2025','individual',[3],'goles','aclarar')
prueba('Quiero conocer los goles de Haaland durante 2025','individual',[999],'goles','aclarar')
prueba('Cuántos goles marcará Haaland','individual',[388],'goles','fuera_alcance')
prueba('Top 100 goleadores 2025','ranking',[],'goles','aclarar',100)
print('[OK] 10 controles sinteticos')
for q,op,ids,temporada,metrica,limite in [
    ('Cuántos goles anotó Haaland en 2024-2025','individual',[388],2024,'goles',10),
    ('Compara Haaland y Mbappé en 2025-2026','comparacion',[388,1675],2025,'todas',10),
    ('Top 5 goleadores de 2025-2026','ranking',[],2025,'goles',5),
    ('Historial de Haaland','historial',[388],None,'todas',10),
    ('Goles por 90 minutos de Haaland en 2025-2026','goles_por_90',[388],2025,'goles',10),
]:
    def sin_llm(**kw): raise AssertionError('No debe llamar LLM')
    r=interpretar_jugadores(q,motor,sin_llm)
    assert (r.get('estado'),r.get('operacion'),r.get('jugadores'),r.get('temporada'),r.get('metrica'),r.get('limite'),r.get('origen'))==('ejecutar',op,ids,temporada,metrica,limite,'gramatica'),r
print('[OK] 5 regresiones deterministas')
# Verificar que el camino LLM sigue disponible para redacción no cubierta.
r=prueba('Quiero conocer los goles de Haaland durante 2025','individual',[388],'goles','ejecutar')
assert r['jugadores']==[388]
print('[OK] Ruta LLM simulada')
# Una coincidencia de apellido no autoriza elegir entre dos futbolistas.
ambiguo=SimpleNamespace(catalogo={**motor.catalogo, 5:'Ethan Mbappé'}, alias={**motor.alias,'mbappe':{1675,5},'ethan mbappe':{5}})
r=interpretar_jugadores('Compara Haaland y Mbappé en 2025-2026',ambiguo,sin_llm)
assert r['estado']=='aclarar' and {x['player_id'] for x in r['candidatos']}=={1675,5},r
r=interpretar_jugadores('Compara Haaland y Kylian Mbappé en 2025-2026',ambiguo,sin_llm)
assert r['estado']=='ejecutar' and r['jugadores']==[388,1675],r
print('[OK] 2 controles de desambiguacion')
if '--real' in sys.argv:
    import requests
    motor=ConsultasJugadores(Path('../PROYECTO/datos'))
    def llm(**kw):
        r=requests.post(os.getenv('OLLAMA_URL','http://localhost:11434')+'/api/chat',json={'model':os.getenv('OLLAMA_MODEL','qwen3:4b-instruct'),'messages':kw['mensajes'],'stream':False,'options':{'temperature':kw['temperatura'],'num_predict':kw['max_tokens'],'num_ctx':8192}},timeout=(10,180));r.raise_for_status();return r.json()
    casos=[('Cuántos goles anotó Haaland en 2024-2025','individual'),('Compara Erling Haaland y Kylian Mbappé en 2025-2026','comparacion'),('Top 5 goleadores de 2025-2026','ranking'),('Historial de Haaland','historial'),('Goles por 90 minutos de Haaland en 2025-2026','goles_por_90')]
    ok=0
    for q,op in casos:
        r=interpretar_jugadores(q,motor,llm); print(q,r,flush=True)
        ok+=r.get('operacion')==op and r['estado']=='ejecutar' and (op!='comparacion' or r.get('jugadores')==[388,1675])
    print(f'Casos reales: {ok}/{len(casos)}');assert ok==len(casos)

    r=interpretar_jugadores('Compara Haaland y Mbappé en 2025-2026',motor,sin_llm)
    print('DIAGNOSTICO APELLIDOS:',r,flush=True)
    if r['estado']=='ejecutar':
        assert r['jugadores']==[388,1675],r
    else:
        assert r['estado']=='aclarar' and 'candidatos' in r,r
        print('La consulta por apellido requiere aclaracion; no se elige un jugador arbitrariamente.')
