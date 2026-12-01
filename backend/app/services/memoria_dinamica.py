
import re

from copy import deepcopy

from app.services.memoria_partidos import (
    normalizar,
    _resultado,
    _prediccion,
    responder_goles
)


def extraer_partidos(resultado):

    if not isinstance(resultado, dict):
        return []

    if resultado.get("estado") not in {
        "respuesta_generada",
        "parcial",
        "experimental"
    }:
        return []

    registros = resultado.get("resultados")

    # Compatibilidad con respuestas del motor original.

    if not isinstance(registros, list):

        partido = _prediccion(resultado)

        return [partido] if partido else []

    partidos = []

    for registro in registros:

        if registro.get("herramienta") != "predictor_1x2":
            continue

        partido = _prediccion(
            registro.get("resultado", {})
        )

        # No utilizar una prediccion ambigua o incompleta.

        if partido is None:
            return []

        partidos.append(partido)

    identificadores = [
        p["resultado_id"]
        for p in partidos
    ]

    if len(identificadores) != len(set(identificadores)):
        return []

    return deepcopy(partidos)


def recuperar_contexto(sesion):

    indice = len(
        sesion.get("mensajes", [])
    ) - 1

    resultado = _resultado(sesion, indice)

    if resultado is None:
        return []

    partidos = extraer_partidos(resultado)

    if partidos:

        return [
            {
                "indice_origen": indice,
                "partido": p
            }
            for p in partidos
        ]

    # Recuperar una referencia de memoria del ultimo turno.
    # Nunca buscar arbitrariamente en conversaciones anteriores.

    referencia = resultado.get(
        "referencia_memoria_dinamica"
    )

    if not isinstance(referencia, dict):
        return []

    origen = referencia.get("indice_origen")

    if type(origen) is not int or not 0 < origen < indice:
        return []

    original = _resultado(sesion, origen)

    candidatos = extraer_partidos(original)

    if len(candidatos) != 1:
        return []

    partido = candidatos[0]

    if partido["resultado_id"] != referencia.get("resultado_id"):
        return []

    return [{
        "indice_origen": origen,
        "partido": partido
    }]


def catalogo_contextual(sesion):

    return [
        {
            "referencia": f"P{i}",
            "local": c["partido"]["local"],
            "visitante": c["partido"]["visitante"],
            "modalidad": c["partido"]["modalidad"],
            "fecha_utc": c["partido"]["fecha_utc"]
        }
        for i, c in enumerate(
            recuperar_contexto(sesion), 1
        )
    ]


class MemoriaDinamica:

    def __init__(self, sesion, herramientas):

        self.sesion = deepcopy(sesion)
        self.herramientas = herramientas

    @staticmethod
    def aclarar(mensaje):

        return {
            "estado": "aclarar",
            "respuesta": mensaje,
            "autorizado_para_respuesta": False
        }

    def consultar(self, consulta, dependencias):

        if dependencias:

            return self.aclarar(
                "La memoria no admite dependencias nuevas."
            )

        contextos = recuperar_contexto(self.sesion)

        if not contextos:

            return self.aclarar(
                "No encuentro una prediccion individual "
                "autorizada en el contexto anterior."
            )

        if len(contextos) != 1:

            nombres = "; ".join(
                c["partido"]["local"] + " vs. "
                + c["partido"]["visitante"]
                for c in contextos
            )

            return self.aclarar(
                "Hay varios encuentros anteriores: "
                + nombres
                + ". Especifica cual deseas consultar."
            )

        contexto = contextos[0]

        p = contexto["partido"]


        # MEMORIA_DINAMICA_V2

        q = normalizar(consulta)

        local = normalizar(p["local"])
        visitante = normalizar(p["visitante"])

        # Admitir nombres explicitos solamente cuando
        # coinciden con el encuentro autorizado.

        referencias_validas = {
            local + " y " + visitante,
            visitante + " y " + local,
            local + " vs " + visitante,
            visitante + " vs " + local,
            local + " contra " + visitante,
            visitante + " contra " + local
        }

        for referencia in sorted(
            referencias_validas,
            key=len,
            reverse=True
        ):

            sufijo = " entre " + referencia

            if q.endswith(sufijo):

                q = q[:-len(sufijo)].strip()

                break

        # No eliminar referencias a equipos desconocidos.
        # Si no coinciden, los validadores originales
        # rechazaran la consulta.

        goles = re.fullmatch(
            r"(?:y )?(?:cuantos goles (?:se esperan|esperas|habria)"
            r"|(?:cuales son )?(?:los )?goles esperados)"
            r"(?: (?:en total|en ese partido|en ese mismo partido"
            r"|del partido|en ese encuentro))?",
            q
        )

        empate = re.fullmatch(
            r"(?:y )?(?:(?:cual es|cual era) (?:la )?"
            r"|(?:que|cuanta) )?probabilidad "
            r"(?:hay )?de (?:empate|empatar)"
            r"(?: (?:en ese partido|en ese encuentro"
            r"|que me acabas de mostrar))?",
            q
        )

        jugadores = re.fullmatch(
            r"(?:y )?(?:que jugador|que futbolista|quien) "
            r"(?:podria (?:marcar|anotar)"
            r"|tiene (?:mas|mayor|mayores) "
            r"(?:posibilidades|posibilidad|probabilidad|probabilidades)"
            r" de (?:marcar|anotar))"
            r"(?: (?:en ese partido|en el partido"
            r"|en ese encuentro|en este partido))?",
            q
        )

        probabilidades = re.fullmatch(
            r"(?:y )?(?:cuales (?:son|eran) )?"
            r"(?:las )?probabilidades"
            r"(?: (?:del partido|de ese partido|1x2))?",
            q
        )

        if goles:

            salida = responder_goles(contexto)

            tipo = "goles_esperados"

        elif empate:

            valor = p["probabilidades"]["empate"]

            salida = {
                "estado": "respuesta_generada",
                "respuesta": (
                    f"**{p['local']} vs. {p['visitante']}**\n\n"
                    f"Probabilidad estimada de empate: "
                    f"**{valor * 100:.2f}%**.\n\n"
                    "Fuente: prediccion anterior autorizada. "
                    "No se ha recalculado el modelo."
                )
            }

            tipo = "empate"

        elif probabilidades:

            pr = p["probabilidades"]

            salida = {
                "estado": "respuesta_generada",
                "respuesta": (
                    f"**{p['local']} vs. {p['visitante']}**\n\n"
                    f"- Victoria local: {pr['local'] * 100:.2f}%\n"
                    f"- Empate: {pr['empate'] * 100:.2f}%\n"
                    f"- Victoria visitante: "
                    f"{pr['visitante'] * 100:.2f}%\n\n"
                    "Fuente: prediccion anterior autorizada. "
                    "No representa una actualizacion en vivo."
                )
            }

            tipo = "probabilidades"

        elif jugadores:

            salida = self.herramientas.predictor_jugadores(
                consulta,
                {"memoria": deepcopy(p)}
            )

            if salida.get("estado") != "experimental":
                return salida

            tipo = "jugadores"

        else:

            return self.aclarar(
                "La memoria V1 admite goles esperados, "
                "probabilidades 1X2, empate y jugadores "
                "del encuentro anterior."
            )

        salida = deepcopy(salida)

        salida["referencia_memoria_dinamica"] = {
            "tipo": tipo,
            "indice_origen": contexto["indice_origen"],
            "resultado_id": p["resultado_id"]
        }

        salida["memoria_reutilizada"] = True

        return salida
