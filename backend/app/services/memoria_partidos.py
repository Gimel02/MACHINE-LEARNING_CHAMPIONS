"""Recupera evidencia autorizada de un encuentro de la misma sesion."""
from copy import deepcopy
import math
import re
import unicodedata


def normalizar(texto):
    texto = unicodedata.normalize('NFKD', texto.casefold())
    texto = ''.join(c for c in texto if not unicodedata.combining(c))
    return ' '.join(re.sub(r'[^\w\s]', ' ', texto).split())


def _resultado(sesion, indice):
    mensajes = sesion.get('mensajes', [])
    if type(indice) is not int or not 0 < indice < len(mensajes):
        return None
    a, u = mensajes[indice], mensajes[indice - 1]
    if a.get('role') != 'assistant' or u.get('role') != 'user':
        return None
    coincidencias = [e for e in sesion.get('evidencias_auditadas_09', [])
                    if e.get('indice_mensaje') == indice]
    if len(coincidencias) != 1 or coincidencias[0].get('pregunta') != u.get('content'):
        return None
    r = coincidencias[0].get('resultado')
    return r if isinstance(r, dict) else None


def _numero(x):
    return type(x) in (int, float) and math.isfinite(x)


def _prediccion(r):
    if not r or r.get('estado') != 'respuesta_generada':
        return None
    ramas = r.get('resultados_predictivos', [])
    if not isinstance(ramas, list) or len(ramas) != 1 or r.get('resultados_analiticos'):
        return None
    rama = ramas[0]
    if not isinstance(rama, dict) or rama.get('estado') != 'respuesta_generada':
        return None
    c = rama.get('consolidado_predictivo', {})
    if (c.get('estado') != 'exitoso' or c.get('solicitados') != 1
            or c.get('predicciones_autorizadas') != 1 or c.get('incidencias')):
        return None
    filas = c.get('predicciones', [])
    if not isinstance(filas, list) or len(filas) != 1:
        return None
    p = filas[0]
    if (p.get('autorizado_para_respuesta') is not True
            or p.get('dictamen') not in {'aprobado', 'aprobado_con_observaciones'}
            or p.get('modalidad') not in {'futura', 'hipotetica', 'historica'}):
        return None
    if any(type(p.get(k)) is not int or p[k] <= 0 for k in ('local_id','visitante_id')):
        return None
    if p['local_id'] == p['visitante_id']:
        return None
    if any(not isinstance(p.get(k), str) or not p[k].strip()
           for k in ('local','visitante','resultado_id','huella_resultado','modelo','fecha_utc')):
        return None
    g = p.get('goles_esperados', {})
    pr = p.get('probabilidades', {})
    if not all(_numero(g.get(k)) and g[k] >= 0 for k in ('local','visitante')):
        return None
    if not all(_numero(pr.get(k)) and 0 <= pr[k] <= 1 for k in ('local','empate','visitante')):
        return None
    if abs(sum(pr[k] for k in ('local','empate','visitante')) - 1) > 1e-6:
        return None
    return deepcopy(p)


def recuperar_partido(sesion):
    indice = len(sesion.get('mensajes', [])) - 1
    r = _resultado(sesion, indice)
    p = _prediccion(r)
    if p:
        return {'indice_origen': indice, 'partido': p}
    # Solo se admite un encadenamiento explicito a una respuesta de memoria.
    if not r or r.get('estado') != 'respuesta_generada':
        return None
    ref = r.get('referencia_memoria_partido')
    if not isinstance(ref, dict) or ref.get('tipo') != 'goles_esperados':
        return None
    origen = ref.get('indice_origen')
    if type(origen) is not int or origen >= indice:
        return None
    p = _prediccion(_resultado(sesion, origen))
    if not p or p['resultado_id'] != ref.get('resultado_id'):
        return None
    return {'indice_origen': origen, 'partido': p}


def resolver_memoria_partidos(pregunta, sesion):
    q = normalizar(pregunta)
    if re.fullmatch(r'(?:y )?(?:cuantos goles (?:se esperan|esperas|habria)|(?:cuales son )?(?:los )?goles esperados)(?: (?:en total|en ese partido|del partido))?', q):
        tipo = 'goles_esperados'
    elif re.fullmatch(r'(?:y )?(?:que jugador|quien) tiene (?:mas|mayor|mayores) (?:posibilidades|posibilidad|probabilidad|probabilidades) de (?:marcar|anotar)(?: (?:en ese partido|en el partido|en ese encuentro|en este partido))?', q):
        tipo = 'jugadores'
    else:
        return None
    contexto = recuperar_partido(sesion)
    if contexto is None:
        return None
    contexto['tipo'] = tipo
    return contexto


def responder_goles(contexto):
    p = contexto['partido']
    g = p['goles_esperados']
    return {'estado': 'respuesta_generada', 'respuesta': (
        f"**{p['local']} vs. {p['visitante']}**\n\n"
        f"- {p['local']}: **{g['local']:.2f}** goles esperados.\n"
        f"- {p['visitante']}: **{g['visitante']:.2f}** goles esperados.\n"
        f"- Total esperado: **{g['local'] + g['visitante']:.2f}** goles.\n\n"
        f"Fuente: prediccion anterior de esta conversacion, modelo `{p['modelo']}`, "
        f"modalidad {p['modalidad']}, fecha de referencia {p['fecha_utc']}. "
        "Se reutiliza la estimacion anterior, no una actualizacion en vivo ni un marcador garantizado."
    ), 'referencia_memoria_partido': {
        'tipo': 'goles_esperados', 'indice_origen': contexto['indice_origen'],
        'resultado_id': p['resultado_id']}}


def responder_jugadores(contexto, predictor):
    p = contexto['partido']
    r = predictor.ranking
    equipos = (p['local_id'], p['visitante_id'])
    grupos = [r.loc[r.team.eq(i)] for i in equipos]
    cobertura = [len(g) for g in grupos]
    filas = r.loc[r.team.isin(equipos)].sort_values(
        ['probabilidad_marcar_condicional', 'player'], ascending=[False, True]
    ).head(10).to_dict('records')
    salida = predictor.respuesta(filas)
    encabezado = (f"## Jugadores de referencia: {p['local']} vs. {p['visitante']}\n\n"
                  "No disponemos de una probabilidad individual validada para este partido concreto. "
                  "El siguiente ranking usa el ultimo equipo historico registrado y las estimaciones "
                  "generales de Random Forest, condicionadas a participar. No verifica plantilla actual, "
                  "alineacion, disponibilidad ni rival.\n\n"
                  f"Cobertura historica: {p['local']}: {cobertura[0]}; "
                  f"{p['visitante']}: {cobertura[1]} jugadores con estimacion.\n\n")
    if filas and all(cobertura):
        mejor = max(f['probabilidad_marcar_condicional'] for f in filas)
        # Include ties at displayed precision, even outside the top 10.
        universo = r.loc[r.team.isin(equipos)]
        empatados = universo.loc[universo.probabilidad_marcar_condicional.map(
            lambda x: round(x * 100, 2) == round(mejor * 100, 2))]
        nombres = ', '.join(empatados.jugador.astype(str))
        encabezado += f"Mayor estimacion general entre los registros disponibles: **{nombres} ({mejor*100:.2f}%)**.\n\n"
    elif filas:
        encabezado += 'Cobertura parcial: no es posible comparar ambos equipos.\n\n'
    salida['respuesta'] = encabezado + salida['respuesta']
    salida['contexto_partido'] = {k: p[k] for k in ('local_id','visitante_id','local','visitante','fecha_utc','modalidad','resultado_id')}
    salida['contexto_partido']['match_id'] = p.get('match_id')
    return salida
