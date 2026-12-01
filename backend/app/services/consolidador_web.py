
"""Proyeccion de evidencias estructuradas para la interfaz web."""

import math

from copy import deepcopy


APROBADOS = {
    "aprobado",
    "aprobado_con_observaciones"
}

UTILIZABLES = {
    "respuesta_generada",
    "parcial",
    "experimental"
}

ENDPOINTS = {
    "clasificacion": "ucl/v1/standings",
    "calendario": "ucl/v1/matches",
    "plantillas": "ucl/v1/rosters",
    "ficha_jugador": "ucl/v1/players"
}


def numero_finito(valor):

    return (
        type(valor) in (int, float)
        and math.isfinite(valor)
    )


def prediccion_valida(fila):

    if not isinstance(fila, dict):
        return False

    if fila.get("autorizado_para_respuesta") is not True:
        return False

    if fila.get("dictamen") not in APROBADOS:
        return False

    p = fila.get("probabilidades")
    g = fila.get("goles_esperados")

    if not isinstance(p, dict) or not isinstance(g, dict):
        return False

    valores = [
        p.get(k)
        for k in ("local", "empate", "visitante")
    ]

    goles = [
        g.get(k)
        for k in ("local", "visitante")
    ]

    return (
        all(
            numero_finito(x) and 0 <= x <= 1
            for x in valores
        )
        and abs(sum(valores) - 1) <= 1e-6
        and all(
            numero_finito(x) and x >= 0
            for x in goles
        )
    )


def experimental_valido(salida):

    return (
        salida.get("estado") == "experimental"
        and salida.get("autorizado") is False
        and salida.get("produccion_autorizada") is False
        and salida.get("modifica_probabilidades_1x2") is False
    )


def api_valida(datos, endpoint):

    if not isinstance(datos, dict):
        return False

    columnas = datos.get("columnas")
    filas = datos.get("filas")

    return (
        datos.get("fuente") == "BALLDONTLIE API"
        and datos.get("endpoint") == endpoint
        and isinstance(columnas, list)
        and bool(columnas)
        and isinstance(filas, list)
        and datos.get("registros") == len(filas)
        and all(
            isinstance(f, list)
            and len(f) == len(columnas)
            for f in filas
        )
    )


def consolidar_web(resultado):

    paneles = {
        "predictivos": [],
        "historicos": [],
        "api": [],
        "jugadores_predictivos": [],
        "jugadores_historicos": [],
        "no_supervisados": [],
        "programador": []
    }

    incidencias = []
    tareas_web = []

    for registro in resultado.get("resultados", []):

        nombre = registro.get("herramienta")

        salida = registro.get("resultado", {})

        if not isinstance(salida, dict):
            continue

        estado = salida.get("estado")

        identificador = registro.get("id")

        tareas_web.append({
            "id": identificador,
            "herramienta": nombre,
            "estado": estado,
            "segundos": registro.get("segundos"),
            "dependencias": deepcopy(
                registro.get("dependencias", [])
            )
        })

        if estado not in UTILIZABLES:
            continue

        def agregar(tipo, datos):

            paneles[tipo].append({
                "tarea_id": identificador,
                "herramienta": nombre,
                "estado": estado,
                "datos": deepcopy(datos)
            })

        if nombre == "predictor_1x2":

            for rama in salida.get(
                "resultados_predictivos", []
            ):

                datos = rama.get(
                    "consolidado_predictivo", {}
                )

                filas = datos.get("predicciones", [])

                if filas and all(
                    prediccion_valida(f)
                    for f in filas
                ):

                    agregar("predictivos", datos)

                else:

                    incidencias.append({
                        "tarea_id": identificador,
                        "motivo": "Predicciones no autorizadas o invalidas."
                    })

        elif nombre == "historico":

            for rama in salida.get(
                "resultados_analiticos", []
            ):

                datos = rama.get(
                    "informacion_auditada", {}
                )

                if datos.get("afirmaciones_verificadas"):

                    agregar("historicos", datos)

        elif nombre in ENDPOINTS:

            datos = salida.get("resultado_api")

            if api_valida(datos, ENDPOINTS[nombre]):

                agregar("api", datos)

            else:

                incidencias.append({
                    "tarea_id": identificador,
                    "motivo": "Contrato API incompatible."
                })

        elif nombre in {
            "predictor_jugadores",
            "memoria"
        }:

            datos = salida.get(
                "resultado_predictivo_jugadores"
            )

            if (
                experimental_valido(salida)
                and isinstance(datos, dict)
                and isinstance(datos.get("resultados"), list)
                and datos["resultados"]
            ):

                agregar(
                    "jugadores_predictivos",
                    datos
                )

        elif nombre == "historico_jugadores":

            filas = salida.get(
                "resultados_jugadores", []
            )

            auditorias = salida.get(
                "auditorias_jugadores", []
            )

            if (
                estado == "respuesta_generada"
                and salida.get("autorizado") is True
                and filas
                and len(filas) == len(auditorias)
                and all(
                    a.get("autorizado") is True
                    for a in auditorias
                )
            ):

                agregar(
                    "jugadores_historicos",
                    {
                        "resultados": filas,
                        "auditorias": auditorias,
                        "plan": salida.get("plan_jugadores")
                    }
                )

        elif nombre == "no_supervisado":

            datos = salida.get(
                "resultado_no_supervisado"
            )

            if (
                experimental_valido(salida)
                and isinstance(datos, dict)
                and datos.get("estado") == "EVALUADO"
                and datos.get("produccion_autorizada") is False
                and datos.get("modifica_probabilidades_1x2") is False
            ):

                agregar("no_supervisados", datos)

        elif nombre == "programador":

            datos = salida.get(
                "resultado_programador"
            )

            if (
                experimental_valido(salida)
                and isinstance(datos, dict)
                and datos.get("codigo_ejecutado") is True
                and datos.get("exactitud_auditada") is False
                and datos.get("autorizado") is False
            ):

                agregar(
                    "programador",
                    {
                        "resultado": datos,
                        "plan": salida.get("plan_programador"),
                        "metadatos": salida.get(
                            "metadatos_programador"
                        )
                    }
                )

    return {
        "version": 1,
        "paneles": paneles,
        "tareas": tareas_web,
        "incidencias": incidencias
    }
