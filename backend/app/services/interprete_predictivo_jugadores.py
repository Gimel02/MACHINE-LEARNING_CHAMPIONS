import re

from .consultas_jugadores import normalizar


PREDICTIVO = (
    r"\b(probabilidad(?:es)?|pronostic\w*|predic\w*|"
    r"predec\w*|marcara|anotara|(?:goles esperados|goles se esperan|goles espera|goles podria marcar)|"
    r"probable\w*|posibilidad\w*)\b"
)

INDIVIDUAL = (
    r"\b(jugador(?:es)?|futbolistas?|goleador(?:es)?|"
    r"marcar|anotar|marcara|anotara)\b"
)


def contiene_alias(q, alias):
    return bool(
        alias and re.search(
            r"(?<!\w)" + re.escape(alias) + r"(?!\w)", q
        )
    )


def identificar_jugadores(q, motor):

    coincidencias = []

    for alias, ids in motor.alias.items():

        if not alias or len(alias) < 3:
            continue

        for m in re.finditer(
            r"(?<!\w)" + re.escape(alias) + r"(?!\w)", q
        ):
            coincidencias.append(
                (m.start(), m.end(), set(ids))
            )

    elegidos = []

    for inicio, fin, ids in sorted(
        coincidencias,
        key=lambda x: -(x[1] - x[0])
    ):

        if any(
            inicio == a and fin == b
            for a, b, _ in elegidos
        ):
            for a, b, anteriores in elegidos:
                if inicio == a and fin == b:
                    anteriores.update(ids)

        elif not any(
            inicio < b and fin > a
            for a, b, _ in elegidos
        ):
            elegidos.append((inicio, fin, ids))

    return elegidos


def detectar_predictivo_jugadores(pregunta, motor):

    q = normalizar(pregunta)

    if not re.search(PREDICTIVO, q):
        return False

    # Evitar capturar predicciones 1X2 de equipos.
    if re.search(
        r"\b(victoria local|victoria visitante|"
        r"1x2|quien gana|quien ganara|"
        r"ambos equipos anotan|marcador exacto)\b", q
    ) and not re.search(
        r"\b(jugador(?:es)?|goleador(?:es)?)\b", q
    ):
        return False

    if re.search(
        r"\b(jugador(?:es)?|futbolistas?|goleador(?:es)?)\b", q
    ):
        return True

    if re.search(INDIVIDUAL, q):
        return bool(identificar_jugadores(q, motor))

    if re.search(r"\b(?:goles esperados|goles se esperan|goles espera|goles podria marcar)\b", q):
        return bool(identificar_jugadores(q, motor))

    return bool(
        re.search(r"\bmarque\b", q)
        and identificar_jugadores(q, motor)
    )


def interpretar_predictivo_jugadores(
    pregunta, motor, predictor
):

    q = normalizar(pregunta)

    def aclarar(mensaje):
        return {
            "estado": "aclarar",
            "mensaje": mensaje
        }

    # El modelo no representa condiciones específicas
    # de un encuentro, fecha futura o rival.
    if re.search(
        r"\b(contra|versus|vs|frente a|"
        r"manana|hoy|proximo|proxima|"
        r"lesion|titularidad|alineacion)\b", q
    ):
        return aclarar(
            "El modelo experimental solo estima "
            "probabilidades generales condicionadas "
            "a participar. No permite pronósticos "
            "específicos por rival, fecha o alineación."
        )

    limite = 10

    m = re.search(r"\b(?:top|ranking de)\s+(\d+)\b", q)

    if m:
        limite = int(m.group(1))

    if not 1 <= limite <= 50:
        return aclarar("Indica un límite entre 1 y 50.")

    equipos = set()

    for equipo in predictor.ranking.equipo.unique():

        if contiene_alias(q, normalizar(equipo)):
            equipos.add(equipo)

    alias_equipos = {
        "psg": "Paris Saint-Germain",
        "bayern": "Bayern Munich",
        "barca": "Barcelona",
        "man city": "Manchester City"
    }

    for alias, equipo in alias_equipos.items():

        if contiene_alias(q, alias):
            if predictor.ranking.equipo.eq(equipo).any():
                equipos.add(equipo)

    # Eliminar nombres de equipos antes de buscar jugadores.
    q_jugadores = q

    for equipo in equipos:
        q_jugadores = re.sub(
            r"(?<!\w)" + re.escape(normalizar(equipo))
            + r"(?!\w)",
            " ",
            q_jugadores
        )

    for alias, equipo in alias_equipos.items():
        if equipo in equipos:
            q_jugadores = re.sub(
                r"(?<!\w)" + re.escape(alias) + r"(?!\w)",
                " ",
                q_jugadores
            )

    coincidencias = identificar_jugadores(
        q_jugadores, motor
    )

    if any(len(ids) > 1 for _, _, ids in coincidencias):

        return aclarar(
            "Hay nombres de jugadores ambiguos. "
            "Indica sus nombres completos."
        )

    jugadores = sorted({
        pid
        for _, _, ids in coincidencias
        for pid in ids
    })

    if jugadores and equipos:
        return aclarar(
            "Solicita el jugador por nombre o el "
            "ranking por equipo en consultas separadas."
        )

    if jugadores:

        return {
            "estado": "ejecutar",
            "operacion": "individual" if len(jugadores) == 1
            else "comparacion",
            "jugadores": jugadores,
            "equipos": [],
            "limite": limite
        }

    if equipos:

        return {
            "estado": "ejecutar",
            "operacion": "ranking_equipos",
            "jugadores": [],
            "equipos": sorted(equipos),
            "limite": limite
        }

    if re.search(
        r"\b(top|ranking|goleadores|jugadores)\b", q
    ):

        return {
            "estado": "ejecutar",
            "operacion": "ranking_general",
            "jugadores": [],
            "equipos": [],
            "limite": limite
        }

    return aclarar(
        "Indica el nombre del jugador o equipo."
    )


def ejecutar_predictivo_jugadores(plan, predictor):

    if plan.get("estado") != "ejecutar":

        return {
            "estado": plan["estado"],
            "respuesta": plan["mensaje"],
            "autorizado": False
        }

    operacion = plan["operacion"]
    filas = []

    if operacion in {"individual", "comparacion"}:

        for pid in plan["jugadores"]:

            resultado = predictor.consultar_id(pid)

            if not resultado:
                return {
                    "estado": "sin_datos",
                    "respuesta": (
                        "No existen predicciones para todos "
                        "los jugadores solicitados."
                    ),
                    "autorizado": False
                }

            filas.extend(resultado)

    elif operacion == "ranking_equipos":

        for equipo in plan["equipos"]:
            filas.extend(
                predictor.ranking_equipo(
                    equipo, plan["limite"]
                )
            )

    elif operacion == "ranking_general":

        filas = predictor.ranking_general(
            plan["limite"]
        )

    else:
        raise ValueError("Operacion desconocida.")

    resultado = predictor.respuesta(filas)
    resultado["plan_predictivo_jugadores"] = plan

    return resultado