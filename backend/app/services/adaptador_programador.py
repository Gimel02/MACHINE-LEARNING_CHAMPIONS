
import json

from types import SimpleNamespace

from pydantic import BaseModel, ConfigDict, Field


class RespuestaCodigo(BaseModel):

    model_config = ConfigDict(
        strict=True,
        extra="forbid"
    )

    codigo: str = Field(
        min_length=1,
        max_length=12000
    )


def generar_codigo_central(mensajes):

    from app.services.agente_runtime import (
        agente_runtime,
        BLOQUEO
    )

    with BLOQUEO:

        agente_runtime.inicializar()

        mensajes_centrales = []

        for mensaje in mensajes:

            tipo = getattr(mensaje, "type", None)

            roles = {
                "system": "system",
                "human": "user",
                "ai": "assistant"
            }

            if tipo not in roles:

                raise ValueError(
                    "Tipo de mensaje incompatible."
                )

            contenido = mensaje.content

            if not isinstance(contenido, str):

                raise ValueError(
                    "Contenido no textual."
                )

            if tipo == "system":

                contenido = contenido.replace(
                    "No devuelvas JSON ni explicaciones.",
                    "Devuelve exclusivamente un objeto JSON."
                )

                contenido = contenido.replace(
                    "Responde exclusivamente con codigo Python valido.",
                    "Genera codigo Python valido dentro del objeto JSON."
                )

                contenido += (
                    "\n\nCONTRATO FINAL OBLIGATORIO:\n"
                    "Las reglas analiticas anteriores siguen vigentes.\n"
                    "La respuesta completa debe ser un objeto JSON "
                    "con exactamente una propiedad llamada codigo.\n"
                    "El valor de codigo contiene el codigo Python.\n"
                    "Si corresponde abstenerse, utiliza ACLARAR "
                    "o FUERA_ALCANCE como valor de codigo.\n"
                    "No incluyas propiedades adicionales.\n"
                    "No incluyas Markdown ni explicaciones.\n"
                    "No inventes tablas ni columnas.\n"
                    "Respeta las operaciones permitidas.\n"
                    "Ejemplo de formato: "
                    + json.dumps({
                        "codigo": "ACLARAR"
                    })
                )

            # CORRECCION_WEB_V1

            if tipo == "system":

                contenido += (
                    "\n\nRESTRICCIONES DEL INTERPRETE REAL:\n"
                    "Los DataFrames autorizados ya estan cargados "
                    "en el diccionario datos.\n"
                    "No uses pd.DataFrame, pd.Series, pl.DataFrame, "
                    "pl.col, len, sum como funcion independiente, "
                    "importaciones ni constructores.\n"
                    "Solo se permiten asignaciones simples, "
                    "acceso a tablas y columnas mediante corchetes "
                    "y metodos analiticos autorizados.\n"
                    "Metodos disponibles: copy, dropna, groupby, "
                    "agg, round, sort_values, head, tail, "
                    "reset_index, mean, sum, count, min, max.\n"
                    "No uses filtros booleanos, operadores "
                    "aritmeticos, ciclos, funciones, lambdas, "
                    "comprensiones ni atributos privados.\n"
                    "Para contar valores no nulos de una columna "
                    "utiliza el metodo count de la columna.\n"
                    "Ejemplo de sintaxis para una tabla autorizada "
                    "y una columna que existan en el catalogo:\n"
                    "df = datos['TABLA_AUTORIZADA']\n"
                    "resultado = df['COLUMNA_EXISTENTE'].count()\n"
                    "Los nombres del ejemplo son marcadores; "
                    "sustituyelos por nombres literales del catalogo.\n"
                    "Si recibes un error en correccion, modifica "
                    "el codigo para resolverlo sin cambiar "
                    "el objetivo original del usuario.\n"
                    "No inventes resultados numericos."
                )

            mensajes_centrales.append({
                "role": roles[tipo],
                "content": contenido
            })

        bruto = (
            agente_runtime.orquestador.consultar_llm(
                mensajes=mensajes_centrales,
                temperatura=0.0,
                max_tokens=2048
            )
        )

        if not isinstance(bruto, dict):

            raise ValueError(
                "Respuesta central incompatible."
            )

        mensaje = bruto.get("message", {})

        contenido = mensaje.get("content")

        if not isinstance(contenido, str):

            raise ValueError(
                "El proveedor no devolvio texto."
            )

        contenido = contenido.strip()

        if contenido.startswith("```"):

            lineas = contenido.splitlines()

            if (
                len(lineas) >= 3
                and lineas[-1].strip() == "```"
            ):

                contenido = "\n".join(
                    lineas[1:-1]
                ).strip()

        respuesta = RespuestaCodigo.model_validate_json(
            contenido
        )

        uso = bruto.get("usageMetadata") or {}

        metadatos = {
            "input_tokens": uso.get(
                "promptTokenCount",
                bruto.get("prompt_eval_count")
            ),
            "output_tokens": uso.get(
                "candidatesTokenCount",
                bruto.get("eval_count")
            )
        }

        modelo = bruto.get("model")

        if not isinstance(modelo, str) or not modelo.strip():

            modelo = "proveedor_central_no_identificado"

        return SimpleNamespace(
            content=respuesta.codigo.strip(),
            usage_metadata=metadatos,
            modelo_llm=modelo,
            proveedor=bruto.get("proveedor"),
            intentos_proveedor=bruto.get("intentos")
        )
