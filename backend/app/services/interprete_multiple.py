
import json
import re

from datetime import datetime, timezone

import pandas as pd

from app.services.resolvedor_proximo_partido import (
    resolver_proximo_partido
)

from app.services.balldontlie import ErrorBallDontLie

from app.services.planificador_multiple import (
    PlanPredictivoMultiple
)

from app.services.resolvedor_contextual import (
    ResolvedorContextual
)


# ============================================================
# 1. PROMPT DEL INTÉRPRETE MÚLTIPLE
# ============================================================

PROMPT_MULTIPLE = """
Eres un extractor de argumentos de CHAMPIONS AI,
especializado en UEFA Champions League.

Tu función es interpretar solicitudes predictivas.

No calcules probabilidades.
No inventes encuentros.
No consultes tu conocimiento interno para determinar
si un partido existe.

El calendario y los datos históricos serán verificados
posteriormente por componentes externos.

OBJETIVOS:

resultado_1x2:
Probabilidades de victoria local, empate y visitante.

goleadores:
Probabilidades individuales de que un jugador marque.

ALCANCES:

individual:
El usuario solicita un encuentro.

multiple:
El usuario solicita dos o más encuentros específicos.

intervalo:
El usuario solicita todos los encuentros comprendidos
entre determinadas fechas.

REGLAS:

1. Conserva todos los encuentros solicitados.

2. No selecciones únicamente el primer encuentro.

3. Para encuentros específicos, utiliza la lista
   encuentros y deja intervalo=null.

4. Para jornadas completas o intervalos, utiliza
   intervalo y deja encuentros=[].

5. No inventes una lista de partidos para un intervalo.
   El calendario externo los recuperará.

6. Utiliza el catálogo de equipos para recuperar IDs.

7. No inventes match_id.

8. Si el usuario proporciona match_id, consérvalo.

9. Respeta la modalidad de cada encuentro:

   historica: predicción congelada de evaluación.
   futura: pronóstico de encuentro programado.
   hipotetica: simulación explícita.

10. No conviertas encuentros programados en simulaciones.

11. Si solo se proporciona un día:

    fecha_objetivo="YYYY-MM-DD"
    precision_temporal="dia"

12. Si se proporciona una hora UTC:

    fecha_objetivo="YYYY-MM-DDTHH:MM:SS+00:00"
    precision_temporal="exacta"

13. Conserva las condiciones de local y visitante.

14. Para solicitudes sobre probabilidades individuales
    de marcar gol, devuelve:

    decision="capacidad_no_disponible"
    objetivo="goleadores"
    alcance=null
    encuentros=[]
    intervalo=null

    Explica que no hay un predictor individual autorizado.

15. No sustituyas una predicción de jugadores por una
    predicción del resultado del partido.

16. Si falta información indispensable, usa "aclarar".

17. Para consultas ajenas a UEFA Champions League,
    usa "fuera_alcance".

18. No determines si los encuentros existen.

19. La justificación debe tener máximo 15 palabras.
    No expliques reglas que no sean relevantes
    para la solicitud.

20. Si decision="ejecutar", mensaje_usuario=null.

21. Si decision no es "ejecutar", no delegues encuentros.

22. Si el usuario solicita un intervalo con fechas
    explícitas, conserva exactamente sus límites.

23. Para la próxima semana, interpreta lunes a domingo
    de la semana siguiente según la fecha de referencia.

24. Si el usuario pide la próxima jornada sin fechas
    suficientes, solicita aclaración. No supongas que
    una jornada equivale a una semana calendario.

25. No elimines restricciones del usuario. Si el plan
    no puede representarlas, solicita aclaración.

REGLAS ADICIONALES OBLIGATORIAS:

26. Las fechas de los intervalos deben tener
    exclusivamente el formato YYYY-MM-DD.

27. Nunca agregues horas, minutos o segundos
    a fecha_inicio ni fecha_fin.

28. Si el usuario solicita todos los encuentros
    de un solo día, devuelve alcance="intervalo"
    y utiliza la misma fecha para fecha_inicio
    y fecha_fin.

29. Cuando las fechas solicitadas sean suficientes,
    devuelve decision="ejecutar", aunque desconozcas
    si existen encuentros en el calendario.

30. No decidas si hay o no partidos en una fecha.
    Esa verificación corresponde al resolvedor.

31. Si decision es diferente de "ejecutar",
    mensaje_usuario debe contener una explicación
    breve y nunca puede ser null.

32. Para goleadores, utiliza el mensaje:
    "Actualmente no hay un modelo predictivo
    individual de goleadores autorizado."

CONTEXTO DE CONSULTAS MIXTAS:

Puedes recibir dos campos:

- pregunta: solicitud predictiva específica.
- contexto_original: consulta completa de la que
  procede la solicitud predictiva.

Interpreta exclusivamente el objetivo predictivo
de pregunta.

Utiliza contexto_original para resolver referencias
como su, sus, este equipo, dicho equipo, el mismo
equipo o pronombres equivalentes.

Conserva las identidades, fechas, condiciones de
local y visitante y modalidades solicitadas.

No conviertas los datos históricos del contexto
en encuentros predictivos adicionales.

Si una referencia sigue siendo ambigua después
de consultar el contexto, solicita aclaración.

No inventes equipos para completar referencias.

No determines la disponibilidad de datos ni la
existencia de encuentros.

Devuelve exclusivamente un objeto JSON válido.

REGLAS DE RESOLUCION AUTOMATICA:

- UEFA Champions League es la competicion predeterminada.
- Una prediccion 1X2 no requiere conocer la ronda.
- Los equipos pueden mencionarse por nombres o abreviaturas.
- Resuelve sus identificadores mediante el catalogo.
- No inventes fechas cuando el usuario no las proporciona.
- El contrato intermedio admite fecha_objetivo=null.
- Conserva las restricciones explicitas del usuario.
- La disponibilidad de encuentros se verifica externamente.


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
# 2. INTÉRPRETE MÚLTIPLE
# ============================================================

class InterpreteMultiple:

    def __init__(self, planificador):

        self.planificador = planificador
        self.o = planificador.o

    # ========================================================
    # 3. RECUPERAR JSON
    # ========================================================

    @staticmethod
    def extraer_json(contenido):

        if isinstance(contenido, dict):

            return contenido

        if not isinstance(contenido, str):

            raise ValueError(
                "El LLM no devolvió un objeto JSON."
            )

        contenido = contenido.strip()

        if contenido.startswith("```"):

            contenido = contenido.split(
                "\n", 1
            )[1]

            contenido = contenido.rsplit(
                "```", 1
            )[0]

        resultado = json.loads(contenido)

        if not isinstance(resultado, dict):

            raise ValueError(
                "El plan debe ser un objeto JSON."
            )

        return resultado

    # ========================================================
    # 4. NORMALIZACIÓN CONSERVADORA
    # ========================================================

    
    @staticmethod
    def normalizar_fechas(contenido, pregunta):

        # ====================================================
        # 1. DETECTAR HORAS EXPLÍCITAS
        # ====================================================

        contiene_hora = bool(re.search(
            r"\b\d{1,2}:\d{2}\b"
            r"|\b\d{1,2}\s*(?:am|pm|a\.m\.|p\.m\.)(?!\w)"
            r"|\b(?:medianoche|mediodía|mediodia)\b"
            r"|\ba\s+las?\s+\d{1,2}\b"
            r"|\b\d{1,2}\s*(?:h|horas)\b"
            r"|\d{4}-\d{2}-\d{2}T\d{2}",
            pregunta,
            flags=re.IGNORECASE
        ))

        # ====================================================
        # 2. NORMALIZIZAR INTERVALOS DIARIOS
        # ====================================================

        intervalo = contenido.get("intervalo")

        if isinstance(intervalo, dict):

            if contiene_hora:

                raise ValueError(
                    "Los intervalos horarios requieren "
                    "una planificación temporal específica."
                )

            for campo in [
                "fecha_inicio",
                "fecha_fin"
            ]:

                valor = intervalo.get(campo)

                if not isinstance(valor, str):
                    continue

                fecha = pd.Timestamp(valor)

                if pd.isna(fecha):

                    raise ValueError(
                        "Fecha de intervalo inválida."
                    )

                if (
                    fecha.tzinfo is not None
                    and fecha.utcoffset().total_seconds() != 0
                ):

                    raise ValueError(
                        "Zona horaria incompatible "
                        "con el intervalo UTC."
                    )

                hora = (
                    fecha.hour,
                    fecha.minute,
                    fecha.second
                )

                medianoche = (
                    hora == (0, 0, 0)
                    and fecha.microsecond == 0
                    and fecha.nanosecond == 0
                )

                cierre_dia = (
                    campo == "fecha_fin"
                    and hora == (23, 59, 59)
                )

                if not (medianoche or cierre_dia):

                    raise ValueError(
                        "El intervalo contiene una hora "
                        "que no puede descartarse."
                    )

                intervalo[campo] = (
                    fecha.date().isoformat()
                )

        # ====================================================
        # 3. NORMALIZAR ENCUENTROS ESPECÍFICOS
        # ====================================================

        encuentros = contenido.get(
            "encuentros", []
        )

        if not isinstance(encuentros, list):

            return contenido

        for encuentro in encuentros:

            if not isinstance(encuentro, dict):

                continue

            fecha_texto = encuentro.get(
                "fecha_objetivo"
            )

            precision = encuentro.get(
                "precision_temporal"
            )

            if not isinstance(fecha_texto, str):

                continue

            fecha = pd.Timestamp(fecha_texto)

            if pd.isna(fecha):

                raise ValueError(
                    "Fecha predictiva inválida."
                )

            if precision == "dia":

                if contiene_hora:

                    # Mientras no exista asociación de horas
                    # por encuentro, no descartar horarios.

                    raise ValueError(
                        "No se puede descartar una hora "
                        "explícita de la solicitud."
                    )

                if (
                    fecha.hour == 0
                    and fecha.minute == 0
                    and fecha.second == 0
                    and fecha.microsecond == 0
                    and fecha.nanosecond == 0
                    and (
                        fecha.tzinfo is None
                        or fecha.utcoffset().total_seconds() == 0
                    )
                ):

                    encuentro["fecha_objetivo"] = (
                        fecha.date().isoformat()
                    )

            elif precision == "exacta":

                if not contiene_hora:

                    raise ValueError(
                        "El LLM agregó una hora "
                        "que no fue solicitada."
                    )

                if fecha.tzinfo is None:

                    raise ValueError(
                        "La hora exacta requiere zona horaria."
                    )

        return contenido


        encuentros = contenido.get(
            "encuentros", []
        )

        if not isinstance(encuentros, list):

            return contenido

        # No atribuir una hora global a un partido concreto
        # cuando existen varios encuentros.

        for encuentro in encuentros:

            if not isinstance(encuentro, dict):

                continue

            fecha_texto = encuentro.get(
                "fecha_objetivo"
            )

            precision = encuentro.get(
                "precision_temporal"
            )

            if not isinstance(fecha_texto, str):

                continue

            if precision != "dia":

                continue

            if contiene_hora:

                # La asociación de horas con encuentros
                # requiere una validación específica.

                continue

            fecha = pd.Timestamp(fecha_texto)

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

                encuentro["fecha_objetivo"] = (
                    fecha.date().isoformat()
                )

        return contenido

    
    @staticmethod
    def normalizar_decision(contenido):

        decision = contenido.get("decision")
        objetivo = contenido.get("objetivo")

        if decision == "ejecutar":

            return contenido

        mensaje = contenido.get("mensaje_usuario")

        if (
            isinstance(mensaje, str)
            and mensaje.strip()
        ):

            return contenido

        # Mensajes controlados por el sistema.
        # No dependen de hechos inventados por el LLM.

        if (
            decision == "capacidad_no_disponible"
            and objetivo == "goleadores"
        ):

            contenido["mensaje_usuario"] = (
                "Actualmente no hay un modelo "
                "predictivo individual de "
                "goleadores autorizado."
            )

        elif decision == "aclarar":

            contenido["mensaje_usuario"] = (
                "No fue posible interpretar todos "
                "los argumentos de la solicitud."
            )

        elif decision == "fuera_alcance":

            contenido["mensaje_usuario"] = (
                "El sistema está especializado "
                "en UEFA Champions League."
            )

        elif decision == "capacidad_no_disponible":

            contenido["mensaje_usuario"] = (
                "La capacidad solicitada todavía "
                "no está autorizada."
            )

        return contenido


    # ========================================================
    # 5. INTERPRETAR CONSULTA
    # ========================================================

    def interpretar(
        self,
        pregunta,
        ahora=None,
        contexto_original=None
    ):

        self.planificador.inicializar()

        if (
            not isinstance(pregunta, str)
            or not pregunta.strip()
        ):

            raise ValueError(
                "Se requiere una consulta válida."
            )

        if contexto_original is not None:

            if (
                not isinstance(contexto_original, str)
                or not contexto_original.strip()
            ):

                raise ValueError(
                    "El contexto original debe ser "
                    "una consulta válida."
                )

            contexto_original = (
                contexto_original.strip()
            )
        
        if ahora is None:

            ahora = datetime.now(
                timezone.utc
            )

        ahora = pd.Timestamp(ahora)

        if ahora.tzinfo is None:

            raise ValueError(
                "La fecha de referencia requiere zona horaria."
            )

        ahora = ahora.tz_convert("UTC")


        resolvedor_contextual = ResolvedorContextual(
            self.planificador.equipos
        )

        plan_contextual = resolvedor_contextual.resolver(
            pregunta=pregunta,
            contexto_original=contexto_original
        )

        if plan_contextual is not None:

            return plan_contextual

        texto = resolvedor_contextual.normalizar(pregunta)

        equipos = resolvedor_contextual.identificar_equipos(
            pregunta
        )

        proximo = bool(re.search(
            r"\b(?:proximo|siguiente)\s+"
            r"(?:partido|encuentro)\b",
            texto
        ))

        predictivo = bool(re.search(
            r"\b(?:ganara|ganaria|ganar|"
            r"pronostic\w*|predic\w*|"
            r"probabilidad\w*|favorito\w*)\b",
            texto
        ))

        restricciones = bool(re.search(
            r"\d|\b(?:manana|hoy|semana|mes|"
            r"contra|versus|vs|goleador\w*|"
            r"jugador\w*|marcara|anotara|"
            r"lesion\w*|alineacion\w*|"
            r"tarjeta\w*|neutral|liga|copa|"
            r"final|semifinal|cuartos|octavos)\b",
            texto
        ))

        if (
            proximo
            and predictivo
            and len(equipos) == 1
            and not restricciones
            and contexto_original is None
        ):

            equipo_id = next(iter(equipos))

            rol = None

            if "como local" in texto:
                rol = "local"

            elif "como visitante" in texto:
                rol = "visitante"

            try:

                resultado = resolver_proximo_partido(
                    equipo_id,
                    ahora=ahora,
                    rol=rol
                )

            except (
                ErrorBallDontLie,
                ValueError,
                TypeError,
                KeyError
            ):

                return resolvedor_contextual.aclarar(
                    "No se pudo verificar el calendario API."
                )

            if resultado["estado"] != "exitoso":

                return resolvedor_contextual.aclarar(
                    resultado["motivo"]
                )

            encuentro = resultado["encuentro"]

            if not all(
                identificador in self.planificador.equipos
                for identificador in [
                    encuentro["local_id"],
                    encuentro["visitante_id"]
                ]
            ):

                return resolvedor_contextual.aclarar(
                    "Uno de los equipos no esta disponible "
                    "en el catalogo cientifico."
                )

            return PlanPredictivoMultiple.model_validate({
                "decision": "ejecutar",
                "objetivo": "resultado_1x2",
                "alcance": "individual",
                "encuentros": [encuentro],
                "intervalo": None,
                "justificacion": (
                    "Proximo encuentro recuperado "
                    "automaticamente de BALLDONTLIE."
                ),
                "mensaje_usuario": None
            })

        mensajes = [
            {
                "role": "system",
                "content": PROMPT_MULTIPLE
            },
            {
                "role": "user",
                "content": json.dumps({
                    "pregunta": pregunta,

                    "contexto_original": contexto_original,

                    "fecha_actual_utc": ahora.isoformat(),

                    "catalogo_equipos": (
                        self.planificador.equipos
                    ),
                    "contrato": (
                        PlanPredictivoMultiple
                        .model_json_schema()
                    )
                }, ensure_ascii=False)
            }
        ]

        respuesta = self.o.consultar_llm(
            mensajes=mensajes,
            temperatura=0.0,
            max_tokens=2048
        )

        contenido = (
            self.o.extraer_contenido_supervisor(
                respuesta
            )
        )

        contenido = self.extraer_json(
            contenido
        )

        contenido = self.normalizar_fechas(
            contenido,
            pregunta
        )

        contenido = self.normalizar_decision(
            contenido
        )

        plan = PlanPredictivoMultiple.model_validate(
            contenido
        )

        return plan
