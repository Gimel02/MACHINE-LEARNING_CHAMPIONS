"""Resolucion automatica de proximos encuentros."""

from datetime import timedelta
import pandas as pd

from app.services.consultas_api import consultar_api


def resolver_proximo_partido(
    equipo_id,
    ahora=None,
    dias=31,
    rol=None,
    consultar=None
):

    consultar = consultar or consultar_api

    ahora = pd.Timestamp(
        ahora if ahora is not None
        else pd.Timestamp.now(tz="UTC")
    )

    if ahora.tzinfo is None:
        raise ValueError("Referencia temporal sin zona horaria.")

    ahora = ahora.tz_convert("UTC")

    if not 1 <= dias <= 31:
        raise ValueError("Intervalo fuera del rango permitido.")

    fechas = [
        (ahora.date() + timedelta(days=i)).isoformat()
        for i in range(dias)
    ]

    respuesta = consultar(
        "matches",
        {
            "dates[]": fechas,
            "team_ids[]": [equipo_id]
        },
        max_paginas=2
    )

    if not respuesta["consulta_completa"]:

        return {
            "estado": "incompleto",
            "motivo": "No se recuperaron todas las paginas."
        }

    candidatos = {}

    for partido in respuesta["data"]:

        local = partido["home_team_id"]
        visitante = partido["away_team_id"]

        if equipo_id not in (local, visitante):
            continue

        if rol == "local" and local != equipo_id:
            continue

        if rol == "visitante" and visitante != equipo_id:
            continue

        fecha = pd.Timestamp(partido["date"])

        if pd.isna(fecha) or fecha.tzinfo is None:
            raise ValueError("Fecha de partido invalida.")

        fecha = fecha.tz_convert("UTC")

        if fecha <= ahora:
            continue

        if fecha.date().isoformat() not in fechas:
            continue

        if partido["status_state"] != "scheduled":
            continue

        registro = {
            "modalidad": "futura",
            "match_id": int(partido["id"]),
            "local_id": int(local),
            "visitante_id": int(visitante),
            "fecha_objetivo": fecha.isoformat(),
            "precision_temporal": "exacta"
        }

        anterior = candidatos.get(registro["match_id"])

        if anterior is not None and anterior != registro:
            raise ValueError("Registros de calendario contradictorios.")

        candidatos[registro["match_id"]] = registro

    if not candidatos:

        return {
            "estado": "no_encontrado",
            "motivo": (
                f"No se encontraron partidos programados "
                f"en los proximos {dias} dias."
            )
        }

    ordenados = sorted(
        candidatos.values(),
        key=lambda x: pd.Timestamp(x["fecha_objetivo"])
    )

    if (
        len(ordenados) > 1
        and ordenados[0]["fecha_objetivo"]
        == ordenados[1]["fecha_objetivo"]
    ):
        return {
            "estado": "ambiguo",
            "motivo": "Hay varios encuentros en la primera fecha."
        }

    return {
        "estado": "exitoso",
        "encuentro": ordenados[0],
        "fuente": "BALLDONTLIE API",
        "consulta_utc": respuesta["consulta_utc"]
    }