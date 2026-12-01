"""Calendario operativo BALLDONTLIE, separado del historico congelado."""
import hashlib
import json
import os
import re
import tempfile
from pathlib import Path

import pandas as pd

from app.services.consultas_api import consultar_api
from app.services.balldontlie import ErrorBallDontLie

ORIGEN = "balldontlie_operativo"
FUENTE = "https://api.balldontlie.io/ucl/v1/matches"


def _utc(valor):
    fecha = pd.Timestamp(valor)
    if pd.isna(fecha) or fecha.tzinfo is None:
        raise ValueError("Fecha invalida o sin zona horaria.")
    return fecha.tz_convert("UTC")


def _id(valor):
    if type(valor) is not int or valor <= 0:
        raise ValueError("Identificador invalido en calendario.")
    return valor


def _bloqueado(motivo):
    return {"estado": "bloqueado", "calendario_verificado": False,
            "motivo": motivo}


def _directorio(raiz):
    return Path(raiz) / "datos/control/calendario_operativo"


def _ruta(raiz, sha):
    if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{64}", sha):
        raise ValueError("Huella SHA-256 invalida.")
    return _directorio(raiz) / (sha + ".json")


def _bytes(documento):
    return json.dumps(documento, ensure_ascii=False, sort_keys=True,
                      allow_nan=False, separators=(",", ":")).encode("utf-8")


def _guardar(raiz, documento):
    contenido = _bytes(documento)
    sha = hashlib.sha256(contenido).hexdigest()
    ruta = _ruta(raiz, sha)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    if ruta.exists():
        if hashlib.sha256(ruta.read_bytes()).hexdigest() != sha:
            raise ValueError("Evidencia de calendario alterada.")
        return sha
    temporal = None
    try:
        with tempfile.NamedTemporaryFile(dir=ruta.parent, delete=False) as f:
            temporal = Path(f.name)
            f.write(contenido)
        os.replace(temporal, ruta)
    finally:
        if temporal is not None:
            temporal.unlink(missing_ok=True)
    return sha


def _leer(raiz, sha):
    contenido = _ruta(raiz, sha).read_bytes()
    if hashlib.sha256(contenido).hexdigest() != sha:
        raise ValueError("Evidencia de calendario alterada.")
    return json.loads(contenido)


def _verificar_documento(doc, local_id, visitante_id, fecha, match_id, ahora):
    if doc.get("origen") != ORIGEN or doc.get("fuente") != FUENTE:
        raise ValueError("Fuente de calendario no autorizada.")
    if doc.get("consulta_completa") is not True:
        raise ValueError("Calendario API incompleto.")
    if doc.get("fecha_solicitada") != fecha.date().isoformat():
        raise ValueError("La evidencia no corresponde a la fecha solicitada.")
    descarga = _utc(doc["fecha_consulta"])
    if not pd.Timedelta(0) <= ahora - descarga <= pd.Timedelta(hours=24):
        raise ValueError("La evidencia de calendario no esta vigente.")
    if fecha <= ahora:
        raise ValueError("El encuentro ya no es futuro; modelo prepartido no aplicable.")
    filas = doc["registros"]
    if not isinstance(filas, list) or doc["cantidad"] != len(filas):
        raise ValueError("Cantidad de registros incoherente.")
    candidatos = []
    ids = set()
    for fila in filas:
        if not isinstance(fila, dict):
            raise ValueError("Registro de calendario invalido.")
        pid = _id(fila["id"])
        if pid in ids:
            raise ValueError("Identificador de partido duplicado.")
        ids.add(pid)
        if match_id is not None and pid != match_id:
            continue
        if _id(fila["home_team_id"]) != local_id or _id(fila["away_team_id"]) != visitante_id:
            continue
        if _utc(fila["date"]) != fecha:
            continue
        if str(fila["status_state"]).strip().lower() != "scheduled":
            continue
        candidatos.append(fila)
    if len(candidatos) != 1:
        raise ValueError("No existe una coincidencia futura unica y verificable en la API.")
    return candidatos[0]


def verificar_calendario_operativo(raiz, local_id, visitante_id,
                                   fecha_objetivo, match_id=None,
                                   evidencia_sha256=None, consultar=None,
                                   ahora=None):
    """Descarga o reconstruye la evidencia de un encuentro exacto."""
    try:
        local_id = _id(local_id)
        visitante_id = _id(visitante_id)
        if local_id == visitante_id:
            raise ValueError("Equipos identicos.")
        if match_id is not None:
            match_id = _id(match_id)
        fecha = _utc(fecha_objetivo)
        reloj = lambda: _utc(ahora) if ahora is not None else pd.Timestamp.now(tz="UTC")
        if fecha <= reloj():
            raise ValueError("El encuentro ya no es futuro.")
        if evidencia_sha256 is None:
            cliente = consultar or consultar_api
            respuesta = cliente("matches", {"dates[]": [fecha.date().isoformat()]}, max_paginas=2)
            if respuesta.get("fuente") != "BALLDONTLIE API":
                raise ValueError("Origen API no reconocido.")
            doc = {
                "origen": ORIGEN,
                "fuente": FUENTE,
                "fecha_solicitada": fecha.date().isoformat(),
                "fecha_consulta": _utc(respuesta["consulta_utc"]).isoformat(),
                "consulta_completa": respuesta["consulta_completa"],
                "cantidad": respuesta["registros"],
                "registros": respuesta["data"]
            }
        else:
            doc = _leer(raiz, evidencia_sha256)
        fila = _verificar_documento(doc, local_id, visitante_id, fecha, match_id, reloj())
        season = _id(fila["season"])
        sha = evidencia_sha256 if evidencia_sha256 is not None else _guardar(raiz, doc)
        return {
            "estado": "exitoso", "calendario_verificado": True,
            "match_id": _id(fila["id"]), "season": season,
            "local_id": local_id, "visitante_id": visitante_id,
            "fecha_objetivo": fecha.isoformat(), "status_state": "scheduled",
            "fuente": FUENTE, "fecha_consulta": doc["fecha_consulta"],
            "sha256_calendario": sha, "origen_calendario": ORIGEN
        }
    except (ErrorBallDontLie, ValueError, TypeError, KeyError, OSError) as error:
        # No se divulgan credenciales ni respuestas HTTP crudas.
        if isinstance(error, ErrorBallDontLie):
            return _bloqueado("No fue posible verificar el calendario mediante BALLDONTLIE.")
        return _bloqueado(str(error))
