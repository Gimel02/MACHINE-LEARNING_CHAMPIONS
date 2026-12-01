"""Busqueda de encuentros mediante BALLDONTLIE."""

from datetime import timedelta
import pandas as pd

from app.services.consultas_api import consultar_api


def buscar_encuentro(
    local_id,
    visitante_id,
    fecha_objetivo=None,
    precision="dia",
    ahora=None
):

    ahora = pd.Timestamp(
        ahora if ahora is not None
        else pd.Timestamp.now(tz="UTC")
    )

    if ahora.tzinfo is None:
        raise ValueError("Referencia temporal sin zona horaria.")

    ahora = ahora.tz_convert("UTC")

    fecha_exacta = None

    if fecha_objetivo is not None:

        fecha = pd.Timestamp(fecha_objetivo)

        if precision == "exacta":

            if fecha.tzinfo is None:
                raise ValueError("Fecha exacta sin zona horaria.")

            fecha_exacta = fecha.tz_convert("UTC")
            fecha = fecha_exacta

        fechas = [fecha.date().isoformat()]

    else:

        fechas = [
            (ahora.date() + timedelta(days=i)).isoformat()
            for i in range(31)
        ]

    respuesta = consultar_api(
        "matches",
        {"dates[]": fechas},
        max_paginas=2
    )

    candidatos = []

    for partido in respuesta["data"]:

        if not all(
            campo in partido
            for campo in [
                "id",
                "home_team_id",
                "away_team_id",
                "date",
                "status_state"
            ]
        ):
            raise ValueError(
                "La API devolvio un encuentro incompleto."
            )

        if partido["home_team_id"] != local_id:
            continue

        if partido["away_team_id"] != visitante_id:
            continue

        fecha = pd.Timestamp(partido["date"])

        if pd.isna(fecha) or fecha.tzinfo is None:
            raise ValueError("Fecha de encuentro invalida.")

        fecha = fecha.tz_convert("UTC")

        if fecha.date().isoformat() not in fechas:
            continue

        if fecha_exacta is not None and fecha != fecha_exacta:
            continue

        candidatos.append({
            "match_id": int(partido["id"]),
            "local_id": local_id,
            "visitante_id": visitante_id,
            "fecha_objetivo": fecha.isoformat(),
            "status_state": str(
                partido["status_state"]
            ).strip().lower()
        })

    if not respuesta["consulta_completa"]:

        return {
            "estado": "incompleto",
            "motivo": "La consulta API no recupero todas las paginas."
        }

    if not candidatos:

        return {
            "estado": "no_encontrado",
            "fecha_inicio": fechas[0],
            "fecha_fin": fechas[-1],
            "fuente": "BALLDONTLIE API",
            "consulta_utc": respuesta["consulta_utc"]
        }

    if len(candidatos) > 1:

        return {
            "estado": "ambiguo",
            "encuentros": candidatos
        }

    partido = candidatos[0]

    if (
        partido["status_state"] == "scheduled"
        and pd.Timestamp(partido["fecha_objetivo"]) > ahora
    ):
        return {
            "estado": "futuro",
            "encuentro": partido
        }

    return {
        "estado": "otro_estado",
        "encuentro": partido
    }