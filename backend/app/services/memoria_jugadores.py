"""Resolucion contextual de predicciones experimentales de jugadores."""

import re

from .consultas_jugadores import normalizar


def recuperar_jugadores_previos(sesion):

    mensajes = sesion.get("mensajes", [])

    if not mensajes or mensajes[-1].get("role") != "assistant":
        return []

    indice = len(mensajes) - 1

    evidencias = [
        e for e in sesion.get("evidencias_auditadas_09", [])
        if e.get("indice_mensaje") == indice
        and indice > 0
        and mensajes[indice - 1].get("role") == "user"
        and e.get("pregunta") == mensajes[indice - 1].get("content")
    ]

    if len(evidencias) != 1:
        return []

    resultado = evidencias[0].get("resultado", {})

    if (
        resultado.get("estado") != "experimental"
        or resultado.get("autorizado") is not False
        or resultado.get("produccion_autorizada") is not False
        or resultado.get("modifica_probabilidades_1x2") is not False
    ):
        return []

    datos = resultado.get(
        "resultado_predictivo_jugadores", {}
    )

    filas = datos.get("resultados", [])

    return filas if isinstance(filas, list) else []


def resolver_memoria_jugadores(pregunta, sesion, motor):

    q = normalizar(pregunta)

    filas = recuperar_jugadores_previos(sesion)

    if not filas:
        return None

    nombres = []

    for fila in filas:

        pid = fila.get("player")

        if pid not in motor.catalogo:
            return None

        nombre = motor.catalogo[pid]

        if not isinstance(nombre, str) or not nombre.strip():
            return None

        nombres.append(nombre)

    # Consulta individual con referencia indirecta.

    if len(nombres) == 1:

        if re.fullmatch(
            r"(?:y )?(?:cuantos )?goles "
            r"(?:se esperan|esperados) de el", q
        ):
            return f"Goles esperados de {nombres[0]}"

        if re.fullmatch(
            r"(?:y )?(?:cual es )?(?:su )?"
            r"probabilidad de marcar", q
        ):
            return (
                f"Probabilidad de que {nombres[0]} marque"
            )

        # Comparacion con un segundo jugador.

        coincidencia = re.fullmatch(
            r"(?:y )?comparalo con (.+)", q
        )

        if coincidencia:

            candidatos = motor.resolver(
                coincidencia.group(1)
            )

            if len(candidatos) != 1:
                return None

            nuevo = candidatos[0]["nombre"]

            if candidatos[0]["player_id"] == filas[0]["player"]:
                return None

            return (
                f"Compara la probabilidad de marcar "
                f"de {nombres[0]} y {nuevo}"
            )

    # Comparaciones contextuales de jugadores.

    if len(nombres) == 2:

        unidos = " y ".join(nombres)

        if re.fullmatch(
            r"(?:y )?(?:cual de los dos|quien) "
            r"tiene mayor probabilidad de marcar", q
        ):
            return (
                f"Compara la probabilidad de marcar "
                f"de {unidos}"
            )

        if re.fullmatch(
            r"(?:y )?(?:quien|cual de los dos) "
            r"tiene (?:mas|mayores?) goles esperados", q
        ):
            return (
                f"Compara los goles esperados "
                f"de {unidos}"
            )

    return None