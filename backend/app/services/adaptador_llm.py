"""Adaptador de texto Gemini con respaldo Ollama. No ejecuta herramientas."""
import json
import os
import re
import time
import logging
import threading
import requests

logger = logging.getLogger(__name__)
_lock = threading.Lock()
_cooldown = {}

class ErrorGemini(Exception):
    def __init__(self, motivo, enfriar=False):
        super().__init__(motivo)
        self.enfriar = enfriar


def _payload(mensajes, temperatura, max_tokens):
    system = []
    contents = []
    for m in mensajes:
        if not isinstance(m, dict) or not isinstance(m.get('content'), str):
            raise ErrorGemini('formato_no_compatible')
        if m.get('tool_calls') or m.get('images') or m.get('role') not in ('system','user','assistant'):
            raise ErrorGemini('formato_no_compatible')
        if m['role'] == 'system':
            if contents:
                raise ErrorGemini('system_intercalado')
            system.append(m['content'])
        else:
            role = 'model' if m['role'] == 'assistant' else 'user'
            if contents and contents[-1]['role'] == role:
                contents[-1]['parts'].append({'text': m['content']})
            else:
                contents.append({'role': role, 'parts': [{'text': m['content']}]})
    if not contents or contents[0]['role'] != 'user':
        raise ErrorGemini('historial_no_compatible')
    config = {'temperature': temperatura, 'maxOutputTokens': max_tokens,
              'thinkingConfig': {'thinkingLevel': os.getenv('GEMINI_THINKING_LEVEL','minimal')}}
    # Only use JSON mode when system instructions explicitly require JSON.
    espera_json = any(re.search(r'\bjson\b', s, re.I) for s in system)
    if espera_json:
        config['responseMimeType'] = 'application/json'
    payload = {'contents': contents, 'generationConfig': config}
    if system:
        payload['systemInstruction'] = {'parts': [{'text': s} for s in system]}
    return payload, espera_json


def _gemini(modelo, clave, payload, espera_json, timeout):
    if not re.fullmatch(r'gemini-[a-zA-Z0-9.\-]+', modelo):
        raise ErrorGemini('modelo_no_valido')
    try:
        r = requests.post('https://generativelanguage.googleapis.com/v1beta/models/' + modelo + ':generateContent',
                          headers={'x-goog-api-key': clave}, json=payload,
                          timeout=(min(3, timeout), timeout), allow_redirects=False)
    except requests.RequestException as e:
        raise ErrorGemini(type(e).__name__, True) from None
    if r.status_code != 200:
        raise ErrorGemini('HTTP_' + str(r.status_code), r.status_code in (401,403,404,408,429) or r.status_code >= 500)
    try:
        d = r.json()
        c = d['candidates'][0]
        if c.get('finishReason') != 'STOP':
            raise ErrorGemini('generacion_incompleta')
        partes = c['content']['parts']
        if any(p.get('functionCall') for p in partes):
            raise ErrorGemini('llamada_herramienta_no_compatible')
        texto = ''.join(p.get('text','') for p in partes if not p.get('thought',False)).strip()
        if not texto:
            raise ErrorGemini('contenido_vacio')
        if espera_json:
            json.loads(texto)
    except (ValueError, KeyError, IndexError, TypeError, AttributeError):
        raise ErrorGemini('respuesta_no_valida') from None
    uso = d.get('usageMetadata', {})
    return {'model': modelo, 'message': {'role': 'assistant', 'content': texto}, 'done': True,
            'done_reason': 'stop', 'prompt_eval_count': uso.get('promptTokenCount',0),
            'eval_count': uso.get('candidatesTokenCount',0), 'usageMetadata': uso}


def consultar(mensajes, herramientas, temperatura, max_tokens, ollama):
    inicio = time.perf_counter()
    intentos = []
    proveedor = os.getenv('LLM_PROVIDER','ollama').strip().lower()
    fallback = os.getenv('LLM_FALLBACK','ollama').strip().lower()
    clave = os.getenv('GEMINI_API_KEY','').strip()
    def terminar(r, proveedor):
        r = dict(r)
        r['proveedor_llm'] = proveedor
        r['intentos_llm'] = intentos.copy()
        r['tiempo_respuesta_segundos'] = round(time.perf_counter()-inicio,3)
        logger.info('LLM proveedor=%s modelo=%s segundos=%.3f intentos=%s', proveedor, r.get('model'), r['tiempo_respuesta_segundos'], intentos)
        return r
    def local(motivo):
        if motivo:
            intentos.append({'proveedor':'ollama','motivo':motivo})
        if proveedor == 'gemini' and fallback != 'ollama' and not herramientas:
            raise RuntimeError('Gemini no disponible; respaldo local desactivado.')
        return terminar(ollama(mensajes, herramientas, temperatura, max_tokens), 'ollama')
    if proveedor != 'gemini' or herramientas:
        return local('herramientas_nativas' if herramientas else 'configuracion_local')
    if not clave:
        return local('clave_no_configurada')
    try:
        payload, espera_json = _payload(mensajes, temperatura, max_tokens)
    except ErrorGemini as e:
        return local(str(e))
    timeout = float(os.getenv('GEMINI_TIMEOUT_SECONDS','8'))
    cooldown = float(os.getenv('GEMINI_COOLDOWN_SECONDS','60'))
    if not 0 < timeout <= 60 or not 0 < cooldown <= 3600:
        raise ValueError('Configuracion de tiempos Gemini invalida.')
    modelos = dict.fromkeys([os.getenv('GEMINI_MODEL','gemini-3.5-flash-lite').strip(),
                            os.getenv('GEMINI_FALLBACK_MODEL','gemini-3.1-flash-lite').strip()])
    for modelo in modelos:
        if not modelo:
            continue
        with _lock:
            bloqueado = _cooldown.get(modelo,0) > time.monotonic()
        if bloqueado:
            intentos.append({'modelo':modelo,'estado':'enfriamiento'})
            continue
        try:
            r = _gemini(modelo, clave, payload, espera_json, timeout)
            intentos.append({'modelo':modelo,'estado':'ok'})
            return terminar(r,'gemini')
        except ErrorGemini as e:
            intentos.append({'modelo':modelo,'estado':str(e)})
            logger.warning('Gemini modelo=%s motivo=%s', modelo, str(e))
            if e.enfriar:
                with _lock:
                    _cooldown[modelo] = time.monotonic()+cooldown
            if str(e) in ('HTTP_401','HTTP_403'):
                break
    return local('gemini_no_disponible')
