"""Prueba exclusivamente narrativa con Qwen3 y una evidencia de prueba."""
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.services.agente_runtime import agente_runtime
from app.services.storyteller import Storyteller

agente_runtime.inicializar()
fila = {'local': 'Barcelona', 'visitante': 'Manchester City', 'modalidad': 'futura',
        'dictamen': 'aprobado_con_observaciones', 'autorizado_para_respuesta': True,
        'probabilidades': {'local': .4813, 'empate': .211, 'visitante': .3077},
        'goles_esperados': {'local': 2.07, 'visitante': 1.64}}
resultado = {'estado': 'respuesta_generada', 'respuesta': 'Evidencia de prueba reproducida; no es una inferencia nueva.',
             'resultados_predictivos': [{'estado': 'respuesta_generada', 'consolidado_predictivo': {'predicciones': [fila]}}]}
print('PRUEBA REAL DE QWEN3 CON EVIDENCIA DE PRUEBA (SIN INFERENCIA DEPORTIVA)')
historia = Storyteller(agente_runtime.orquestador).generar('Explica las probabilidades, goles esperados e incertidumbre.', resultado)
print(json.dumps(historia, ensure_ascii=False, indent=2))
if historia['estado'] != 'validado':
    raise SystemExit(1)
print('[OK] Narrativa real validada')
