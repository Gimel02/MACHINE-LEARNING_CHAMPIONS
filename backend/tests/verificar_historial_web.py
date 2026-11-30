"""Controles sintéticos de proyección, sin modelos ni API."""
import sys
from pathlib import Path
from copy import deepcopy
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.services.historial_web import recuperar_historial_web

sesion = {'session_id': 'prueba', 'mensajes': [
    {'role': 'user', 'content': 'consulta'},
    {'role': 'assistant', 'content': 'resumen'}],
    'evidencias_auditadas_09': [{'pregunta': 'consulta', 'indice_mensaje': 1,
      'resultado': {'respuesta': 'texto ' * 1000, 'estado': 'respuesta_generada',
        'consulta_resuelta': 'consulta completa', 'traza_langgraph': ['memoria', 'persistir'],
        'resultados_predictivos': [{'consolidado_predictivo': {'predicciones': []}}]}}]}
original = deepcopy(sesion)
m = recuperar_historial_web(sesion)['mensajes'][1]
assert m['content'] == 'texto ' * 1000
assert m['traza'] == ['memoria', 'persistir']
assert m['consultaResuelta'] == 'consulta completa'
assert m['consolidadosPredictivos'] == [{'predicciones': []}]
assert sesion == original
legado = deepcopy(sesion)
e = legado['evidencias_auditadas_09'][0]
e.pop('indice_mensaje'); e['resultado'].pop('traza_langgraph')
m = recuperar_historial_web(legado)['mensajes'][1]
assert m['content'] == 'texto ' * 1000 and m['traza'] == []
e['pregunta'] = 'otra pregunta'
assert recuperar_historial_web(legado)['mensajes'][1]['content'] == 'resumen'
print('[OK] 7/7 controles de historial web')
