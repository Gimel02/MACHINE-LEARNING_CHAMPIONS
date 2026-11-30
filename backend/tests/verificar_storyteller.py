import sys
from pathlib import Path
from copy import deepcopy
import json
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.services.storyteller import Storyteller, construir_evidencias

class LLM:
    def __init__(self, plan): self.plan = plan; self.llamadas = 0
    def consultar_llm(self, **kwargs): self.llamadas += 1; return json.dumps(self.plan)
    def extraer_contenido_supervisor(self, r): return r

fila = {'local':'Barcelona','visitante':'Manchester City','modalidad':'futura','dictamen':'aprobado_con_observaciones','autorizado_para_respuesta':True,'probabilidades':{'local':.4813,'empate':.211,'visitante':.3077},'goles_esperados':{'local':2.07,'visitante':1.64}}
r = {'estado':'respuesta_generada','respuesta':'Tabla y limitaciones originales','resultados_predictivos':[{'estado':'respuesta_generada','consolidado_predictivo':{'predicciones':[fila]}}]}
plan = {'secuencia':[{'evidencia':'E1','conector':'inicio'},{'evidencia':'E3','conector':'ademas'}]}
llm=LLM(plan); salida=Storyteller(llm).complementar('Pronostica el encuentro',r)
assert salida['storytelling']['estado']=='validado'; print('[OK] Generación narrativa')
assert '48.13%' in salida['respuesta'] and '50%' in salida['respuesta']; print('[OK] Valores y dificultad de certeza')
assert salida['respuesta'].endswith(r['respuesta']) and salida['resultados_predictivos']==r['resultados_predictivos']; print('[OK] Evidencia original intacta')
for invalido in [{'secuencia':[{'evidencia':'E99','conector':'inicio'}]}, {'secuencia':[{'evidencia':'E1','conector':'inicio','texto':'99%'}]}, {'secuencia':[{'evidencia':'E1','conector':'inicio'}]*2}]:
    s=Storyteller(LLM(invalido)).complementar('consulta',r)
    assert s['storytelling']['estado']=='respaldo' and s['respuesta']==r['respuesta']
print('[OK] Rechazo de evidencia inventada, texto libre y duplicados')
b=deepcopy(r); b['resultados_predictivos'][0]['consolidado_predictivo']['predicciones'][0]['autorizado_para_respuesta']=False
assert not construir_evidencias(b); print('[OK] Exclusión de predicciones no autorizadas')
b=deepcopy(r); b['resultados_predictivos'][0]['consolidado_predictivo']['predicciones'][0]['probabilidades']['local']=.9
assert not construir_evidencias(b); print('[OK] Exclusión de probabilidades inválidas')
llm=LLM(plan); s=Storyteller(llm).complementar('consulta',{'estado':'bloqueado','respuesta':'No disponible'})
assert llm.llamadas==0 and s['respuesta']=='No disponible'; print('[OK] Abstención sin llamar al LLM')
a={'estado':'respuesta_generada','respuesta':'Barcelona — temporada 2025-2026: 7 victorias en registros históricos evaluables.','informacion_auditada':{'afirmaciones_verificadas':[{'dato':'sintético'}]}}
s=Storyteller(LLM({'secuencia':[{'evidencia':'E1','conector':'inicio'}]})).complementar('victorias',{'estado':'respuesta_generada','respuesta':a['respuesta'],'resultados_analiticos':[a]})
assert s['storytelling']['estado']=='validado' and '7 victorias' in s['respuesta']; print('[OK] Narrativa histórica')
print('[OK] 8/8 controles sintéticos')

class LLMFormato(LLM):
    def consultar_llm(self, **kwargs):
        self.llamadas += 1
        return self.plan

for formato in [plan, {'message': {'content': plan}}, {'message': {'content': '```JSON\n'+json.dumps(plan)+'\n```'}}, {'message': {'content': '<think>razonamiento</think>'+json.dumps(plan)}}]:
    salida=Storyteller(LLMFormato(formato)).complementar('consulta',r)
    assert salida['storytelling']['estado']=='validado', salida['storytelling']
print('[OK] Cuatro formatos de salida compatibles')
salida=Storyteller(LLMFormato({'message': {'content': ''}})).complementar('consulta',r)
assert salida['storytelling']['etapa']=='decodificacion' and salida['respuesta']==r['respuesta']
print('[OK] Diagnóstico de respuesta vacía y respaldo intacto')

# Regresión del fallo real: los conectores no pueden invalidar evidencia válida.
for conectores in [('ademas', 'inicio'), ('Introducción', 'Finalmente'), (' INICIO ', ' ADEMAS '), ('inicio', 'texto inventado 99%')]:
    propuesta = {'secuencia': [{'evidencia': 'E1', 'conector': conectores[0]}, {'evidencia': 'E4', 'conector': conectores[1]}]}
    salida = Storyteller(LLM(propuesta)).complementar('consulta', r)
    historia = salida['storytelling']
    assert historia['estado'] == 'validado', historia
    assert historia['plan']['secuencia'][0]['conector'] == 'inicio'
    assert historia['plan']['secuencia'][1]['conector'] == 'ademas'
    assert '99%' not in historia['narrativa']
    assert '48.13%' in historia['narrativa'] and '2.07' in historia['narrativa']
    assert salida['respuesta'].endswith(r['respuesta'])
print('[OK] 4/4 regresiones de conectores')
propuesta = {'secuencia': [{'evidencia': 'E1', 'conector': {'texto': 'inventado'}}]}
salida = Storyteller(LLM(propuesta)).complementar('consulta', r)
assert salida['storytelling']['estado'] == 'respaldo' and salida['respuesta'] == r['respuesta']
print('[OK] Rechazo de conector no textual')
