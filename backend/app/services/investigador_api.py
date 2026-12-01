"""Especialista de consultas directas a BALLDONTLIE."""

import re

from datetime import datetime, timedelta, timezone

from app.services.consultas_api import consultar_api
from app.services.consultas_jugadores import normalizar
from app.services.balldontlie import ErrorBallDontLie


def detectar_api(pregunta):

    q = normalizar(pregunta)

    # No sustituir las rutas de Machine Learning.
    if re.search(
        r"\b(probabilidad|prediccion|pronostico|predecir)\b",
        q
    ):
        return False

    return bool(re.search(
        r"\b(api|balldontlie|clasificacion actual|"
        r"tabla de posiciones|plantilla actual|"
        r"proximos partidos|equipos participantes)\b",
        q
    ))


def temporada_actual():

    hoy = datetime.now(timezone.utc)

    return hoy.year if hoy.month >= 7 else hoy.year - 1


def resolver_temporada(pregunta):

    temporadas = re.findall(
        r"\b(20\d{2})\b",
        pregunta
    )

    return (
        int(temporadas[0])
        if temporadas
        else temporada_actual()
    )


def identificar_equipo(pregunta, temporada):

    q = normalizar(pregunta)

    resultado = consultar_api(
        "teams",
        {"season": temporada},
        max_paginas=1
    )

    candidatos = []

    for equipo in resultado["data"]:

        nombres = [
            equipo.get("name"),
            equipo.get("short_name"),
            equipo.get("abbreviation")
        ]

        for nombre in nombres:

            if not nombre:
                continue

            alias = normalizar(nombre)

            if len(alias) < 3:
                continue

            if re.search(
                r"(?<!\w)" + re.escape(alias) + r"(?!\w)",
                q
            ):
                candidatos.append(
                    (len(alias), equipo)
                )

    if not candidatos:
        return None

    longitud = max(x[0] for x in candidatos)

    mejores = {
        equipo["id"]: equipo
        for n, equipo in candidatos
        if n == longitud
    }

    if len(mejores) != 1:
        return None

    return next(iter(mejores.values()))


def respuesta_api(titulo, resultado, columnas, filas):

    texto = (
        f"## {titulo}\n\n"
        f"Fuente: BALLDONTLIE API.\n\n"
        f"Registros disponibles: **{len(filas)}**.\n\n"
    )

    if resultado.get("desde_cache"):
        texto += (
            "Consulta recuperada de la caché temporal.\n\n"
        )
    else:
        texto += (
            "Información recuperada directamente de la API.\n\n"
        )

    if not resultado.get("consulta_completa"):
        texto += (
            "Advertencia: existen páginas adicionales "
            "pendientes de consultar.\n\n"
        )

    if not filas:
        texto += (
            "La API no devolvió registros para estos filtros."
        )

    return {
        "estado": (
            "respuesta_generada"
            if resultado.get("consulta_completa")
            else "parcial"
        ),
        "respuesta": texto,
        "resultado_api": {
            "titulo": titulo,
            "fuente": resultado["fuente"],
            "endpoint": resultado["endpoint"],
            "consulta_utc": resultado["consulta_utc"],
            "desde_cache": resultado.get(
                "desde_cache", False
            ),
            "consulta_completa": resultado[
                "consulta_completa"
            ],
            "filtros": resultado["filtros"],
            "columnas": columnas,
            "filas": filas,
            "registros": len(filas),
            "advertencias": resultado.get(
                "advertencias", []
            )
        }
    }


def ejecutar_api(pregunta):

    q = normalizar(pregunta)
    temporada = resolver_temporada(q)

    try:

        # CLASIFICACION

        if re.search(
            r"\b(clasificacion|posiciones|standings)\b",
            q
        ):

            r = consultar_api(
                "standings",
                {"season": temporada},
                max_paginas=1
            )

            filas = []

            for x in sorted(
                r["data"],
                key=lambda x: x["rank"]
            ):

                filas.append([
                    x["rank"],
                    x["team"]["name"],
                    x.get("games_played"),
                    x.get("wins"),
                    x.get("draws"),
                    x.get("losses"),
                    x.get("goal_differential"),
                    x.get("points")
                ])

            return respuesta_api(
                f"Clasificación {temporada}-{temporada+1}",
                r,
                [
                    "Pos.", "Equipo", "PJ", "PG",
                    "PE", "PP", "DG", "PTS"
                ],
                filas
            )

        # PLANTILLAS

        if re.search(r"\b(plantilla|plantillas|roster)\b", q):

            equipo = identificar_equipo(
                q, temporada
            )

            if equipo is None:
                return {
                    "estado": "aclarar",
                    "respuesta": (
                        "Especifica un equipo disponible "
                        "en la Champions League."
                    )
                }

            r = consultar_api(
                "rosters",
                {
                    "team_id": equipo["id"],
                    "season": temporada
                },
                max_paginas=1
            )

            filas = []

            for x in r["data"]:

                jugador = x.get("player", x)

                if not isinstance(jugador, dict):
                    raise ValueError("Jugador no válido")

                nombre = jugador.get("display_name")

                if not nombre:
                    nombre = " ".join(filter(None, [
                        jugador.get("first_name"),
                        jugador.get("last_name")
                    ]))

                if not nombre:
                    raise ValueError(
                        "Nombre de jugador no disponible"
                    )

                filas.append([
                    nombre,
                    x.get("position", jugador.get("position")),
                    x.get("jersey_number"),
                    jugador.get("age"),
                    jugador.get("citizenship")
                ])

            return respuesta_api(
                f"Plantilla de {equipo['name']}",
                r,
                [
                    "Jugador", "Posición", "Dorsal",
                    "Edad", "Nacionalidad"
                ],
                filas
            )

        # CALENDARIO

        if re.search(
            r"\b(proximos partidos|calendario|partidos)\b", q
        ):

            hoy = datetime.now(timezone.utc).date()

            dias = 15
            inicio = hoy

            intervalo = re.search(
                r"proximos\s+(\d+)\s+dias", q
            )

            if intervalo:
                dias = int(intervalo.group(1))

            elif re.search(r"\bmanana\b", q):
                inicio = hoy + timedelta(days=1)
                dias = 1

            elif re.search(r"\bhoy\b", q):
                dias = 1

            elif "proxima semana" in q:
                inicio = hoy + timedelta(
                    days=7-hoy.weekday()
                )
                dias = 7

            if not 1 <= dias <= 31:
                return {
                    "estado": "aclarar",
                    "respuesta": "Solicita un intervalo de 1 a 31 dias."
                }

            fechas = [
                (inicio + timedelta(days=i)).isoformat()
                for i in range(dias)
            ]

            r = consultar_api(
                "matches",
                {"dates[]": fechas},
                max_paginas=1
            )

            filas = [
                [
                    x.get("date"),
                    x.get("name"),
                    x.get("status_state")
                ]
                for x in sorted(
                    r["data"],
                    key=lambda x: x.get("date", "")
                )
                if str(x.get("date", ""))[:10] in fechas
                and x.get("status_state") in {"pre", "scheduled"}
            ]

            return respuesta_api(
                f"Calendario: {fechas[0]} al {fechas[-1]} (UTC)",
                r,
                ["Fecha", "Partido", "Estado"],
                filas
            )

        # EQUIPOS

        if re.search(r"\b(equipos|clubes)\b", q):

            r = consultar_api(
                "teams",
                {"season": temporada},
                max_paginas=1
            )

            filas = [
                [
                    x.get("id"),
                    x.get("name"),
                    x.get("abbreviation")
                ]
                for x in r["data"]
            ]

            return respuesta_api(
                f"Equipos participantes {temporada}-{temporada+1}",
                r,
                ["ID", "Equipo", "Abreviatura"],
                filas
            )

        # INFORMACION INDIVIDUAL

        m = re.search(
            r"\b(?:informacion|datos|ficha|perfil)"
            r"\s+(?:del jugador|sobre|de)\s+(.+)",
            q
        )

        if m:

            nombre = m.group(1).strip()

            r = consultar_api(
                "players",
                {"search": nombre},
                max_paginas=1
            )

            filas = [
                [
                    x.get("display_name"),
                    x.get("age"),
                    x.get("citizenship"),
                    x.get("height"),
                    x.get("weight"),
                    x.get("preferred_foot")
                ]
                for x in r["data"]
            ]

            return respuesta_api(
                f"Búsqueda de jugador: {nombre}",
                r,
                [
                    "Jugador", "Edad", "Nacionalidad",
                    "Altura", "Peso", "Pie preferido"
                ],
                filas
            )

        return {
            "estado": "aclarar",
            "respuesta": (
                "Puedes consultar clasificación, equipos, "
                "plantillas, calendario e información "
                "individual de jugadores mediante la API."
            )
        }

    except ErrorBallDontLie as error:

        return {
            "estado": "bloqueado",
            "respuesta": (
                f"No se pudo completar la consulta API: {error}"
            )
        }

    except (ValueError, KeyError, TypeError):

        return {
            "estado": "bloqueado",
            "respuesta": (
                "Los datos recibidos no cumplen "
                "la estructura esperada."
            )
        }