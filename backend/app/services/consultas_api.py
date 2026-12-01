"""Herramienta de consultas directas a BALLDONTLIE."""

from datetime import datetime, timezone

import httpx
import json
import time

from collections import deque
from threading import Lock
from copy import deepcopy

_SOLICITUDES = deque()
_CACHE = {}
_LOCK = Lock()

MAX_SOLICITUDES = 5
VENTANA_SEGUNDOS = 60
CACHE_SEGUNDOS = 120


def reservar_solicitud():

    with _LOCK:

        ahora = time.monotonic()

        while (
            _SOLICITUDES
            and ahora - _SOLICITUDES[0] >= VENTANA_SEGUNDOS
        ):
            _SOLICITUDES.popleft()

        if len(_SOLICITUDES) >= MAX_SOLICITUDES:

            raise ErrorBallDontLie(
                "Limite local de cinco solicitudes por minuto.",
                429
            )

        _SOLICITUDES.append(ahora)


from app.config import (
    BALLDONTLIE_BASE_URL,
    BALLDONTLIE_API_KEY
)

from app.services.balldontlie import ErrorBallDontLie


ENDPOINTS = {
    "teams": {"season"},
    "players": {"search", "team_ids[]"},
    "rosters": {"team_id", "season"},
    "standings": {"season"},
    "matches": {"seasons[]", "team_ids[]", "dates[]", "start_date", "end_date"},
    "player_injuries": {"team_ids[]"},
    "match_events": {"match_ids[]"},
    "match_lineups": {"match_ids[]"},
    "player_match_stats": {"match_ids[]", "player_ids[]"},
    "team_match_stats": {"match_ids[]", "team_ids[]"}
}


def consultar_api(endpoint, filtros=None, max_paginas=5):

    if endpoint not in ENDPOINTS:
        raise ErrorBallDontLie(
            "Endpoint no autorizado.",
            400
        )

    if not BALLDONTLIE_API_KEY:
        raise ErrorBallDontLie(
            "API Key no configurada.",
            503
        )

    filtros = dict(filtros or {})

    if set(filtros) - ENDPOINTS[endpoint]:
        raise ErrorBallDontLie(
            "Parametros no autorizados.",
            400
        )

    if endpoint == "rosters" and not filtros.get("team_id"):
        raise ErrorBallDontLie(
            "Se requiere identificar el equipo.",
            400
        )

    if not 1 <= max_paginas <= 10:
        raise ErrorBallDontLie(
            "Limite de paginas no valido.",
            400
        )

    clave_cache = json.dumps(
        [endpoint, filtros, max_paginas],
        sort_keys=True
    )

    with _LOCK:

        ahora = time.monotonic()

        for clave in list(_CACHE):
            if ahora - _CACHE[clave][0] >= CACHE_SEGUNDOS:
                del _CACHE[clave]

        if clave_cache in _CACHE:

            resultado = deepcopy(_CACHE[clave_cache][1])
            resultado["desde_cache"] = True

            return resultado

    registros = []
    cursores = set()
    cursor = None
    paginas = 0

    try:

        with httpx.Client(
            timeout=30.0,
            follow_redirects=False
        ) as cliente:

            for _ in range(max_paginas):

                parametros = {
                    **filtros,
                    "per_page": 100
                }

                if cursor is not None:
                    parametros["cursor"] = cursor

                reservar_solicitud()

                respuesta = cliente.get(
                    f"{BALLDONTLIE_BASE_URL.rstrip('/')}/{endpoint}",
                    headers={
                        "Authorization": BALLDONTLIE_API_KEY,
                        "Accept": "application/json"
                    },
                    params=parametros
                )

                if respuesta.status_code in (401, 403):
                    raise ErrorBallDontLie(
                        "Acceso al endpoint restringido.",
                        403
                    )

                if respuesta.status_code == 429:
                    raise ErrorBallDontLie(
                        "Limite de solicitudes alcanzado.",
                        429
                    )

                respuesta.raise_for_status()

                contenido = respuesta.json()

                if not isinstance(contenido, dict):
                    raise ErrorBallDontLie(
                        "Respuesta API no valida."
                    )

                datos = contenido.get("data")

                if not isinstance(datos, list):
                    raise ErrorBallDontLie(
                        "Formato de datos no valido."
                    )

                if not all(
                    isinstance(fila, dict) for fila in datos
                ):
                    raise ErrorBallDontLie(
                        "Registros API no validos."
                    )

                registros.extend(datos)
                paginas += 1

                meta = contenido.get("meta") or {}

                if not isinstance(meta, dict):
                    raise ErrorBallDontLie(
                        "Metadatos API no validos."
                    )

                cursor = meta.get("next_cursor")

                if cursor is None:
                    break

                if type(cursor) is not int:
                    raise ErrorBallDontLie(
                        "Cursor API no valido."
                    )

                if cursor in cursores:
                    raise ErrorBallDontLie(
                        "Cursor de paginacion repetido."
                    )

                cursores.add(cursor)

    except httpx.TimeoutException:

        raise ErrorBallDontLie(
            "Tiempo de respuesta agotado.",
            504
        )

    except httpx.HTTPStatusError as error:

        codigo = error.response.status_code

        raise ErrorBallDontLie(
            f"BALLDONTLIE devolvio HTTP {codigo}. "
            f"Endpoint: {endpoint}",
            codigo
        )

    except httpx.HTTPError:

        raise ErrorBallDontLie(
            "Error de comunicacion con BALLDONTLIE.",
            502
        )

    except ValueError:

        raise ErrorBallDontLie(
            "Respuesta JSON no valida.",
            502
        )

    resultado = {
        "desde_cache": False,
        "fuente": "BALLDONTLIE API",
        "endpoint": f"ucl/v1/{endpoint}",
        "consulta_utc": datetime.now(
            timezone.utc
        ).isoformat(),
        "filtros": filtros,
        "registros": len(registros),
        "paginas": paginas,
        "consulta_completa": cursor is None,
        "next_cursor": cursor,
        "advertencias": (
            []
            if cursor is None
            else ["Existen paginas adicionales pendientes."]
        ),
        "data": registros
    }

    with _LOCK:
        if len(_CACHE) >= 128:
            _CACHE.pop(next(iter(_CACHE)))

        _CACHE[clave_cache] = (
            time.monotonic(),
            deepcopy(resultado)
        )

    return resultado
