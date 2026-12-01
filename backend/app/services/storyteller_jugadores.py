"""Evidencias narrativas para predicciones experimentales de jugadores."""

import math


def es_experimental_jugadores(resultado):

    return (
        resultado.get("estado") == "experimental"
        and resultado.get("autorizado") is False
        and resultado.get("produccion_autorizada") is False
        and resultado.get("modifica_probabilidades_1x2") is False
        and isinstance(
            resultado.get("resultado_predictivo_jugadores"),
            dict
        )
    )


def construir_evidencias_jugadores(resultado):

    if not es_experimental_jugadores(resultado):
        return {}

    datos = resultado["resultado_predictivo_jugadores"]

    filas = datos.get("resultados")

    if not isinstance(filas, list) or not filas:
        return {}

    hechos = {}

    def agregar(texto):
        hechos[f"E{len(hechos) + 1}"] = texto

    def numero_valido(valor):
        return (
            type(valor) in (int, float)
            and math.isfinite(valor)
        )

    jugadores = []
    ids = set()

    for fila in filas:

        if not isinstance(fila, dict):
            return {}

        pid = fila.get("player")
        nombre = fila.get("jugador")
        equipo = fila.get("equipo")
        p = fila.get("probabilidad_marcar_condicional")
        g = fila.get("goles_esperados_condicional")
        partidos = fila.get("prev_matches")

        if (
            type(pid) is not int
            or pid in ids
            or not isinstance(nombre, str)
            or not nombre.strip()
            or not isinstance(equipo, str)
            or not equipo.strip()
            or not numero_valido(p)
            or not 0 <= p <= 1
            or not numero_valido(g)
            or g < 0
            or type(partidos) is not int
            or partidos < 0
        ):
            return {}

        ids.add(pid)

        jugadores.append({
            "nombre": nombre,
            "equipo": equipo,
            "probabilidad": round(p * 100, 2),
            "goles": round(g, 3),
            "partidos": partidos
        })

    # Evidencias individuales.

    for j in jugadores:

        agregar(
            f"Para {j['nombre']}, la estimacion experimental "
            f"condicionada a participar es de "
            f"{j['probabilidad']:.2f}% de probabilidad de marcar "
            f"y {j['goles']:.3f} goles esperados."
        )

        agregar(
            f"{j['nombre']} cuenta con {j['partidos']} partidos "
            f"previos registrados y su ultimo equipo observado "
            f"es {j['equipo']}."
        )

    # Comparaciones entre los jugadores solicitados.

    if len(jugadores) > 1:

        max_p = max(
            j["probabilidad"] for j in jugadores
        )

        max_g = max(
            j["goles"] for j in jugadores
        )

        mejores_p = [
            j for j in jugadores
            if j["probabilidad"] == max_p
        ]

        mejores_g = [
            j for j in jugadores
            if j["goles"] == max_g
        ]

        if len(mejores_p) == 1:

            j = mejores_p[0]

            agregar(
                f"Entre los jugadores consultados, "
                f"{j['nombre']} presenta la mayor probabilidad "
                f"experimental de marcar: {max_p:.2f}%."
            )

        else:

            nombres = ", ".join(
                j["nombre"] for j in mejores_p
            )

            agregar(
                f"Existe un empate en la mayor probabilidad "
                f"mostrada de marcar ({max_p:.2f}%) "
                f"entre {nombres}."
            )

        if len(mejores_g) == 1:

            j = mejores_g[0]

            agregar(
                f"Entre los jugadores consultados, "
                f"{j['nombre']} presenta la mayor cantidad "
                f"experimental de goles esperados: "
                f"{max_g:.3f}."
            )

        else:

            nombres = ", ".join(
                j["nombre"] for j in mejores_g
            )

            agregar(
                f"Existe un empate en la mayor cantidad "
                f"mostrada de goles esperados ({max_g:.3f}) "
                f"entre {nombres}."
            )

        # Comparaciones dentro de cada equipo observado.

        equipos = sorted({
            j["equipo"] for j in jugadores
        })

        if len(equipos) > 1:

            for equipo in equipos:

                grupo = [
                    j for j in jugadores
                    if j["equipo"] == equipo
                ]

                maximo = max(
                    j["probabilidad"] for j in grupo
                )

                mejores = [
                    j for j in grupo
                    if j["probabilidad"] == maximo
                ]

                nombres = ", ".join(
                    j["nombre"] for j in mejores
                )

                agregar(
                    f"Entre los jugadores consultados cuyo "
                    f"ultimo equipo registrado es {equipo}, "
                    f"la mayor probabilidad experimental "
                    f"de marcar es {maximo:.2f}%, "
                    f"correspondiente a {nombres}."
                )

    agregar(
        "Las estimaciones son experimentales y condicionales "
        "a participar. No consideran rival, lesiones, "
        "titularidad ni alineaciones confirmadas."
    )

    agregar(
        "Los goles esperados representan una estimacion media "
        "del modelo, no una cantidad garantizada de goles."
    )

    agregar(
        "Los resultados individuales no estan autorizados "
        "para produccion y no modifican las probabilidades 1X2."
    )

    return hechos