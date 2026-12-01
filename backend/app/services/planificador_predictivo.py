
import json

from datetime import datetime, timezone, date
from typing import Literal

import pandas as pd
import duckdb

from app.services.buscador_encuentros_api import buscar_encuentro
from app.services.balldontlie import ErrorBallDontLie
import re

from pydantic import (
    BaseModel,
    ConfigDict,
    PositiveInt,
    model_validator
)

from app.services.resolvedor_encuentros import (
    ResolvedorEncuentros
)


# ============================================================
# 1. CONTRATO INTERMEDIO DE INTENCIÓN
# ============================================================

class IntencionPredictiva(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        strict=True
    )

    modalidad: Literal[
        "historica",
        "futura",
        "hipotetica"
    ]

    match_id: PositiveInt | None = None
    local_id: PositiveInt | None = None
    visitante_id: PositiveInt | None = None

    fecha_objetivo: str | None = None

    precision_temporal: Literal[
        "dia",
        "exacta"
    ] = "dia"

    @model_validator(mode="after")
    def validar_intencion(self):

        if (
            self.local_id is not None
            and self.local_id == self.visitante_id
        ):
            raise ValueError(
                "Los equipos deben ser diferentes."
            )

        if self.modalidad == "hipotetica":

            if self.match_id is not None:
                raise ValueError(
                    "Una simulación no admite match_id."
                )

        if self.fecha_objetivo is not None:

            if self.precision_temporal == "dia":

                date.fromisoformat(
                    self.fecha_objetivo
                )

            else:

                fecha = pd.Timestamp(
                    self.fecha_objetivo
                )

                if pd.isna(fecha) or fecha.tzinfo is None:

                    raise ValueError(
                        "La hora exacta requiere zona horaria."
                    )

        return self


class PlanIntencionPredictiva(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        strict=True
    )

    decision: Literal[
        "ejecutar",
        "aclarar",
        "fuera_alcance"
    ]

    argumentos: IntencionPredictiva | None = None

    justificacion: str

    mensaje_usuario: str | None = None

    @model_validator(mode="after")
    def validar_decision(self):

        if self.decision == "ejecutar":

            if self.argumentos is None:

                raise ValueError(
                    "Falta identificar la intención predictiva."
                )

        elif self.argumentos is not None:

            raise ValueError(
                "No deben delegarse argumentos."
            )

        return self


# ============================================================
# 2. INSTRUCCIONES DEL PLANIFICADOR
# ============================================================


PROMPT_PLANIFICADOR = """
Eres un extractor de argumentos para CHAMPIONS AI.

Tu única función es convertir la solicitud del usuario
en un objeto JSON conforme al contrato proporcionado.

NO eres un investigador.
NO tienes acceso al historial de partidos.
NO tienes acceso al calendario.
NO determinas si un encuentro existe.

MODALIDADES:

- historica: recuperar una predicción histórica.
- futura: pronosticar un encuentro programado.
- hipotetica: simular un encuentro explícitamente.

REGLAS OBLIGATORIAS:

1. Si la modalidad está identificada y el usuario
   proporciona ambos equipos y una fecha,
   devuelve decision="ejecutar".

2. También devuelve decision="ejecutar" cuando
   proporciona un match_id y una modalidad válida.

3. Nunca rechaces una solicitud porque creas
   que el partido no existe.

4. No compares fechas para decidir si existe
   una predicción histórica o futura.
   Esa comprobación corresponde al código externo.

5. Identifica equipos mediante el catálogo.
   No inventes identificadores.

6. Si el usuario proporciona únicamente un día:

   fecha_objetivo="YYYY-MM-DD"
   precision_temporal="dia"

7. Si proporciona una hora UTC:

   fecha_objetivo="YYYY-MM-DDTHH:MM:SS+00:00"
   precision_temporal="exacta"

8. UTC y GMT+00:00 representan desplazamiento +00:00.

9. Conserva cualquier zona horaria explícita.
   Si falta una zona horaria necesaria, solicita
   aclaración.

10. No cambies una hora explícita ni agregues
    una hora cuando solamente se proporciona un día.

11. No inventes match_id.

12. No intercambies local y visitante.

13. No conviertas encuentros programados en
    simulaciones hipotéticas.

14. Las probabilidades individuales de jugadores
    requieren otro módulo. No las sustituyas
    por probabilidades 1X2.

15. Si se solicitan varios encuentros, solicita
    separarlos por ahora.

16. Usa "aclarar" únicamente si falta información
    indispensable, existe ambigüedad real o la
    capacidad solicitada todavía no está disponible.

17. Usa "fuera_alcance" únicamente para solicitudes
    ajenas al dominio del sistema.

18. Escribe una justificación de máximo 15 palabras.

19. Si decision="ejecutar", mensaje_usuario=null.

EJEMPLO DE FECHA HISTÓRICA:

Si el usuario solicita recuperar una predicción
de un partido pasado e identifica equipos y fecha,
devuelve modalidad="historica", los IDs de los
equipos y la fecha solicitada.

No necesitas conocer el match_id.

El resolvedor externo comprobará la existencia
del encuentro y recuperará su identificador.

Devuelve exclusivamente JSON válido.

REGLAS DE RESOLUCION AUTOMATICA:

- No exijas una fecha cuando ambos equipos sean identificables.
- No exijas al usuario la palabra simulacion.
- Cuando se solicite un pronostico sin fecha, utiliza modalidad futura
  y fecha_objetivo=null para delegar la busqueda al resolvedor.
- El resolvedor verificara si existe un encuentro programado.
- Si no encuentra un encuentro, podra utilizar el modelo entrenado
  para calcular una estimacion hipotetica.
- No inventes identificadores, fechas ni probabilidades.
- Conserva todas las restricciones explicitas del usuario.
- Estas reglas prevalecen sobre requisitos anteriores de fecha
  obligatoria para pronosticos entre dos equipos identificados.

"""



# ============================================================
# 3. PLANIFICADOR ADAPTADO
# ============================================================

class PlanificadorPredictivo:

    def __init__(self, orquestador, ruta_proyecto):

        self.o = orquestador

        self.resolvedor = ResolvedorEncuentros(
            ruta_proyecto
        )

        self.equipos = None

    def inicializar(self):

        self.resolvedor.inicializar()

        if self.equipos is not None:
            return

        ruta_duckdb = (
            self.resolvedor.ruta_proyecto
            / "datos"
            / "integrados"
            / "champions_league.duckdb"
        )

        with duckdb.connect(
            str(ruta_duckdb),
            read_only=True
        ) as conexion:

            registros = conexion.execute("""
                SELECT
                    team_id,
                    nombre_referencia
                FROM auxiliar.catalogo_maestro_equipos
                ORDER BY nombre_referencia
            """).fetchall()

        self.equipos = {
            int(team_id): nombre
            for team_id, nombre in registros
        }

    # ========================================================
    # 4. INTERPRETAR LA CONSULTA CON EL LLM ORIGINAL
    # ========================================================

    def interpretar(self, pregunta):

        self.inicializar()

        if not isinstance(pregunta, str) or not pregunta.strip():

            raise ValueError(
                "Se requiere una pregunta válida."
            )

        mensajes = [
            {
                "role": "system",
                "content": PROMPT_PLANIFICADOR
            },
            {
                "role": "user",
                "content": json.dumps({
                    "pregunta": pregunta,
                    "fecha_actual_utc": datetime.now(
                        timezone.utc
                    ).isoformat(),
                    "catalogo_equipos": self.equipos,
                    "contrato": (
                        PlanIntencionPredictiva.model_json_schema()
                    )
                }, ensure_ascii=False)
            }
        ]

        respuesta = self.o.consultar_llm(
            mensajes=mensajes,
            temperatura=0.0,
            max_tokens=512
        )

        contenido = self.o.extraer_contenido_supervisor(
            respuesta
        )

        if isinstance(contenido, str):

            contenido = contenido.strip()

            if contenido.startswith("```"):

                contenido = contenido.split("\n", 1)[1]
                contenido = contenido.rsplit("```", 1)[0]

            contenido = json.loads(contenido)

        

        # ====================================================
        # NORMALIZACIÓN CONTROLADA DE FECHAS Y HORARIOS
        # ====================================================

        if isinstance(contenido, dict):

            argumentos = contenido.get("argumentos")

            if isinstance(argumentos, dict):

                fecha_texto = argumentos.get("fecha_objetivo")
                precision = argumentos.get("precision_temporal")

                # Detectar referencias explícitas a horarios.
                contiene_hora = bool(re.search(
                    r"\b\d{1,2}:\d{2}\b"
                    r"|\b(?:am|pm|a\.m\.|p\.m\.)"
                    r"|\b(?:medianoche|mediodía|mediodia)\b"
                    r"|\ba\s+las?\s+\d{1,2}\b"
                    r"|\b\d{1,2}\s*(?:h|horas)\b"
                    r"|T\d{2}",
                    pregunta,
                    flags=re.IGNORECASE
                ))

                if isinstance(fecha_texto, str):

                    try:

                        fecha = pd.Timestamp(fecha_texto)

                        # ------------------------------------
                        # CASO 1: PRECISIÓN POR DÍA
                        # ------------------------------------

                        if precision == "dia":

                            if contiene_hora:

                                raise ValueError(
                                    "La consulta contiene una hora "
                                    "explícita que debe conservarse."
                                )

                            if (
                                not pd.isna(fecha)
                                and fecha.hour == 0
                                and fecha.minute == 0
                                and fecha.second == 0
                                and fecha.microsecond == 0
                                and fecha.nanosecond == 0
                                and (
                                    fecha.tzinfo is None
                                    or fecha.utcoffset().total_seconds() == 0
                                )
                            ):

                                argumentos["fecha_objetivo"] = (
                                    fecha.date().isoformat()
                                )

                        # ------------------------------------
                        # CASO 2: PRECISIÓN EXACTA
                        # ------------------------------------

                        elif precision == "exacta":

                            horas_utc = re.findall(
                                r"\b(\d{1,2}):(\d{2})"
                                r"(?::(\d{2}))?"
                                r"\s*(?:UTC|GMT\+00:00)\b",
                                pregunta,
                                flags=re.IGNORECASE
                            )

                            if (
                                not pd.isna(fecha)
                                and len(horas_utc) == 1
                            ):

                                hora, minuto, segundo = horas_utc[0]

                                if (
                                    fecha.hour != int(hora)
                                    or fecha.minute != int(minuto)
                                    or fecha.second != int(segundo or 0)
                                ):

                                    raise ValueError(
                                        "La hora interpretada no "
                                        "corresponde a la solicitada."
                                    )

                                if fecha.tzinfo is None:

                                    fecha = fecha.tz_localize("UTC")

                                elif fecha.utcoffset().total_seconds() != 0:

                                    raise ValueError(
                                        "La zona horaria interpretada "
                                        "no corresponde a UTC."
                                    )

                                argumentos["fecha_objetivo"] = (
                                    fecha.isoformat()
                                )

                    except (ValueError, TypeError) as error:

                        raise ValueError(
                            f"Fecha predictiva incompatible: {error}"
                        ) from error

        return PlanIntencionPredictiva.model_validate(
            contenido
        )



    # ========================================================
    # 5. CONSTRUIR EL PLAN ORIGINAL SIN EJECUTAR EL MODELO
    # ========================================================

    def aclarar(self, mensaje):

        return self.o.PlanPredictivo84123.model_validate({
            "decision": "aclarar",
            "argumentos": None,
            "justificacion": mensaje,
            "mensaje_usuario": mensaje
        })

    def resolver_intencion(
        self,
        intencion,
        ahora=None
    ):

        self.inicializar()

        intencion = PlanIntencionPredictiva.model_validate(
            intencion
        )

        if intencion.decision != "ejecutar":

            return self.o.PlanPredictivo84123.model_validate(
                intencion.model_dump()
            )

        args = intencion.argumentos

        for equipo_id in [
            args.local_id,
            args.visitante_id
        ]:

            if (
                equipo_id is not None
                and equipo_id not in self.equipos
            ):

                return self.aclarar(
                    "No se pudo identificar uno de los equipos."
                )

        referencia = pd.Timestamp(
            ahora if ahora is not None
            else datetime.now(timezone.utc)
        )

        if referencia.tzinfo is None:
            raise ValueError("Referencia sin zona horaria.")

        referencia = referencia.tz_convert("UTC")

        if (
            args.modalidad == "futura"
            and args.local_id is not None
            and args.visitante_id is not None
            and args.match_id is None
            and (
                args.fecha_objetivo is None
                or pd.Timestamp(args.fecha_objetivo).date()
                   >= referencia.date()
            )
        ):

            try:

                busqueda = buscar_encuentro(
                    args.local_id,
                    args.visitante_id,
                    args.fecha_objetivo,
                    args.precision_temporal,
                    referencia
                )

            except (ErrorBallDontLie, ValueError, TypeError) as error:

                return self.aclarar(
                    "No se pudo verificar el calendario API: "
                    + str(error)
                )

            if busqueda["estado"] == "no_encontrado":

                if args.fecha_objetivo is not None:
                    return self.aclarar(
                        "No se encontro un encuentro programado "
                        "con los equipos y la fecha solicitados."
                    )

                args = IntencionPredictiva.model_validate({
                    "modalidad": "hipotetica",
                    "local_id": args.local_id,
                    "visitante_id": args.visitante_id,
                    "match_id": None,
                    "fecha_objetivo": (
                        args.fecha_objetivo
                        or referencia.isoformat()
                    ),
                    "precision_temporal": (
                        args.precision_temporal
                        if args.fecha_objetivo
                        else "exacta"
                    )
                })

            elif busqueda["estado"] == "futuro":

                partido = busqueda["encuentro"]

                args = IntencionPredictiva.model_validate({
                    "modalidad": "futura",
                    "match_id": partido["match_id"],
                    "local_id": partido["local_id"],
                    "visitante_id": partido["visitante_id"],
                    "fecha_objetivo": partido["fecha_objetivo"],
                    "precision_temporal": "exacta"
                })

            elif busqueda["estado"] == "ambiguo":

                return self.aclarar(
                    "Hay varios encuentros compatibles. "
                    "Indica cual deseas pronosticar."
                )

            elif busqueda["estado"] == "otro_estado":

                return self.aclarar(
                    "Se encontro el partido, pero su estado es "
                    + busqueda["encuentro"]["status_state"]
                    + ". El modelo actual es prepartido."
                )

            else:

                return self.aclarar(
                    "El calendario consultado esta incompleto."
                )

        if (
            args.modalidad == "hipotetica"
            and args.fecha_objetivo is None
            and args.local_id is not None
            and args.visitante_id is not None
        ):

            args = IntencionPredictiva.model_validate({
                **args.model_dump(),
                "fecha_objetivo": referencia.isoformat(),
                "precision_temporal": "exacta"
            })

        parametros = {
            "local_id": args.local_id,
            "visitante_id": args.visitante_id,
            "fecha_objetivo": args.fecha_objetivo,
            "match_id": args.match_id,
            "precision": args.precision_temporal
        }

        # ----------------------------------------------------
        # HISTÓRICA
        # ----------------------------------------------------

        if args.modalidad == "historica":

            resultado = self.resolvedor.resolver_historico(
                **parametros
            )

        # ----------------------------------------------------
        # FUTURA
        # ----------------------------------------------------

        elif args.modalidad == "futura":

            resultado = self.resolvedor.resolver_futuro(
                **parametros,
                ahora=ahora
            )

        # ----------------------------------------------------
        # HIPOTÉTICA
        # ----------------------------------------------------

        else:

            if not all([
                args.local_id,
                args.visitante_id,
                args.fecha_objetivo
            ]):

                return self.aclarar(
                    "Indica ambos equipos y la fecha de simulación."
                )

            fecha = pd.Timestamp(args.fecha_objetivo)

            if args.precision_temporal == "dia":

                fecha = fecha.tz_localize("UTC")

            else:

                fecha = fecha.tz_convert("UTC")

            resultado = {
                "estado": "exitoso",
                "argumentos": {
                    "modalidad": "hipotetica",
                    "local_id": args.local_id,
                    "visitante_id": args.visitante_id,
                    "fecha_objetivo": fecha.isoformat()
                }
            }

        if resultado["estado"] != "exitoso":

            return self.aclarar(
                resultado["motivo"]
            )

        argumentos = resultado["argumentos"]

        if argumentos["modalidad"] != "historica":

            fecha = pd.Timestamp(
                argumentos["fecha_objetivo"]
            )

            corte = pd.Timestamp(
                self.o._p.CORTE_PRODUCCION
            )

            if corte.tzinfo is None:

                corte = corte.tz_localize("UTC")

            else:

                corte = corte.tz_convert("UTC")

            if fecha < corte:

                return self.aclarar(
                    "La fecha solicitada es anterior "
                    "al corte del modelo de producción."
                )

        # Aplicar el contrato científico ORIGINAL.

        return self.o.PlanPredictivo84123.model_validate({
            "decision": "ejecutar",
            "argumentos": argumentos,
            "justificacion": (
                "Argumentos resueltos mediante fuentes "
                "del proyecto científico."
            ),
            "mensaje_usuario": None
        })

    # ========================================================
    # 6. PLANIFICACIÓN COMPLETA
    # ========================================================

    def planificar(self, pregunta):

        intencion = self.interpretar(pregunta)

        return self.resolver_intencion(
            intencion
        )
