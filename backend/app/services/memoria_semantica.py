
import json

from copy import deepcopy
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.services.memoria_dinamica import (
    recuperar_contexto
)

from app.services.memoria_partidos import (
    responder_goles
)


class OperacionMemoria(BaseModel):

    model_config = ConfigDict(
        strict=True,
        extra="forbid"
    )

    operacion: Literal[
        "goles_esperados",
        "empate",
        "probabilidades",
        "victoria_local",
        "victoria_visitante",
        "jugadores"
    ]

    referencia: str = Field(
        pattern=r"^P[1-9][0-9]?$"
    )


class MemoriaSemantica:

    def __init__(self, sesion, herramientas):

        self.sesion = deepcopy(sesion)

        self.herramientas = herramientas

        self.contextos = recuperar_contexto(
            self.sesion
        )

        self.referencias = {
            f"P{i}": c
            for i, c in enumerate(
                self.contextos, 1
            )
        }

    def catalogo(self):

        return [
            {
                "referencia": referencia,
                "local": c["partido"]["local"],
                "visitante": c["partido"]["visitante"],
                "local_id": c["partido"]["local_id"],
                "visitante_id": c["partido"]["visitante_id"],
                "modalidad": c["partido"]["modalidad"],
                "fecha_utc": c["partido"]["fecha_utc"]
            }
            for referencia, c
            in self.referencias.items()
        ]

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

        try:

            operacion = OperacionMemoria.model_validate_json(
                consulta
            )

        except Exception:

            return self.aclarar(
                "No se pudo identificar una operacion "
                "de memoria compatible."
            )

        contexto = self.referencias.get(
            operacion.referencia
        )

        if contexto is None:

            return self.aclarar(
                "La referencia solicitada no existe "
                "en esta conversacion."
            )

        p = contexto["partido"]

        if (
            p.get("autorizado_para_respuesta") is not True
            or p.get("dictamen") not in {
                "aprobado",
                "aprobado_con_observaciones"
            }
        ):

            return self.aclarar(
                "La evidencia no posee autorizacion."
            )

        tipo = operacion.operacion

        encabezado = (
            f"**{p['local']} vs. {p['visitante']}**"
        )

        fuente = (
            "\n\nFuente: prediccion anterior autorizada "
            f"del modelo `{p['modelo']}`. "
            f"Modalidad: {p['modalidad']}. "
            f"Fecha de referencia: {p['fecha_utc']}. "
            "No se ha recalculado el modelo ni actualizado "
            "la informacion en vivo. "
            "Las probabilidades no garantizan resultados."
        )

        if tipo == "goles_esperados":

            salida = responder_goles(
                contexto
            )

        elif tipo == "probabilidades":

            pr = p["probabilidades"]

            salida = {
                "estado": "respuesta_generada",
                "respuesta": (
                    encabezado
                    + "\n\n"
                    + f"- Victoria local: {pr['local'] * 100:.2f}%\n"
                    + f"- Empate: {pr['empate'] * 100:.2f}%\n"
                    + f"- Victoria visitante: {pr['visitante'] * 100:.2f}%"
                    + fuente
                )
            }

        elif tipo in {
            "empate",
            "victoria_local",
            "victoria_visitante"
        }:

            campos = {
                "empate": "empate",
                "victoria_local": "local",
                "victoria_visitante": "visitante"
            }

            etiquetas = {
                "empate": "Empate",
                "victoria_local": (
                    "Victoria de " + p["local"]
                ),
                "victoria_visitante": (
                    "Victoria de " + p["visitante"]
                )
            }

            valor = p["probabilidades"][
                campos[tipo]
            ]

            salida = {
                "estado": "respuesta_generada",
                "respuesta": (
                    encabezado
                    + "\n\n"
                    + etiquetas[tipo]
                    + f": **{valor * 100:.2f}%**."
                    + fuente
                )
            }

        elif tipo == "jugadores":

            salida = self.herramientas.predictor_jugadores(
                "Jugadores del encuentro anterior",
                {"memoria": deepcopy(p)}
            )

            if salida.get("estado") != "experimental":

                return salida

        else:

            return self.aclarar(
                "Operacion no disponible."
            )

        salida = deepcopy(salida)

        salida["referencia_memoria_dinamica"] = {
            "tipo": tipo,
            "indice_origen": contexto["indice_origen"],
            "resultado_id": p["resultado_id"]
        }

        salida["memoria_reutilizada"] = True

        salida["operacion_memoria"] = (
            operacion.model_dump()
        )

        return salida
