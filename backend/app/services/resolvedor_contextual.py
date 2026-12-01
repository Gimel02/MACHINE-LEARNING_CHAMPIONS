
import re
import unicodedata

from datetime import date

from app.services.planificador_multiple import (
    PlanPredictivoMultiple
)


class ResolvedorContextual:

    MESES = {
        "enero": 1,
        "febrero": 2,
        "marzo": 3,
        "abril": 4,
        "mayo": 5,
        "junio": 6,
        "julio": 7,
        "agosto": 8,
        "septiembre": 9,
        "setiembre": 9,
        "octubre": 10,
        "noviembre": 11,
        "diciembre": 12
    }

    REFERENCIA = (
        r"\b(?:su|sus|este equipo|"
        r"dicho equipo|el mismo equipo)\b"
    )

    def __init__(self, equipos):

        self.equipos = equipos

    # ========================================================
    # 1. NORMALIZAR TEXTO
    # ========================================================

    @staticmethod
    def normalizar(texto):

        texto = unicodedata.normalize(
            "NFKD",
            texto
        )

        texto = "".join(
            caracter
            for caracter in texto
            if not unicodedata.combining(caracter)
        )

        texto = texto.lower()

        texto = re.sub(
            r"[¿?¡!.,;:]",
            " ",
            texto
        )

        return " ".join(texto.split())

    # ========================================================
    # 2. IDENTIFICAR EQUIPOS DEL CATÁLOGO
    # ========================================================

    def identificar_equipos(self, texto):

        texto = self.normalizar(texto)

        coincidencias = []

        nombres = list(self.equipos.items())

        alias_conocidos = {
            "paris saint germain": ["psg", "paris sg"],
            "bayern munich": ["bayern", "bayern munchen"],
            "barcelona": ["barca", "fc barcelona"],
            "psv eindhoven": ["psv"],
            "manchester city": ["man city", "mancity"],
            "manchester united": ["man united", "man utd"],
            "internazionale": ["inter", "inter milan"],
            "real madrid": ["real madrid cf"],
            "borussia dortmund": ["bvb", "dortmund"],
            "atletico madrid": ["atletico", "atleti"]
        }

        for identificador, nombre in self.equipos.items():

            canonico = self.normalizar(nombre).replace("-", " ")
            canonico = " ".join(canonico.split())

            for alias in alias_conocidos.get(canonico, []):

                nombres.append((identificador, alias))

        for identificador, nombre in nombres:

            nombre_normalizado = self.normalizar(
                nombre
            )

            if not nombre_normalizado:
                continue

            patron = (
                r"(?<!\w)"
                + re.escape(nombre_normalizado)
                + r"(?!\w)"
            )

            for coincidencia in re.finditer(
                patron,
                texto
            ):

                coincidencias.append({
                    "id": identificador,
                    "inicio": coincidencia.start(),
                    "fin": coincidencia.end()
                })

        # Priorizar nombres completos sobre nombres
        # contenidos dentro de otros nombres.

        coincidencias.sort(
            key=lambda c: (
                -(c["fin"] - c["inicio"]),
                c["inicio"]
            )
        )

        seleccionadas = []

        for candidato in coincidencias:

            superpuesto = any(
                candidato["inicio"] < previo["fin"]
                and candidato["fin"] > previo["inicio"]
                for previo in seleccionadas
            )

            if not superpuesto:

                seleccionadas.append(candidato)

            elif any(
                candidato["inicio"] == previo["inicio"]
                and candidato["fin"] == previo["fin"]
                and candidato["id"] != previo["id"]
                for previo in seleccionadas
            ):

                seleccionadas.append(candidato)

        return {
            coincidencia["id"]
            for coincidencia in seleccionadas
        }

    # ========================================================
    # 3. GENERAR SOLICITUD DE ACLARACIÓN
    # ========================================================

    @staticmethod
    def aclarar(mensaje):

        return PlanPredictivoMultiple.model_validate({
            "decision": "aclarar",
            "objetivo": "resultado_1x2",
            "alcance": None,
            "encuentros": [],
            "intervalo": None,
            "justificacion": (
                "Referencia contextual no determinada."
            ),
            "mensaje_usuario": mensaje
        })

    # ========================================================
    # 4. RESOLVER REFERENCIAS CONTEXTUALES
    # ========================================================

    def resolver(
        self,
        pregunta,
        contexto_original=None
    ):

        if not contexto_original:
            return None

        rama = self.normalizar(pregunta)

        original = self.normalizar(
            contexto_original
        )

        if not re.search(self.REFERENCIA, rama):

            return None

        # Solo se autorizan patrones explícitamente
        # soportados por este resolvedor.

        patron = (
            r"(?:cual es su pronostico|"
            r"pronostica su (?:partido|encuentro)|"
            r"pronostica el (?:partido|encuentro) "
            r"de (?:este equipo|dicho equipo|"
            r"el mismo equipo)) "
            r"como (?P<rol>local|visitante) "
            r"contra (?P<rival>.+?) "
            r"el (?P<dia>\d{1,2}) "
            r"de (?P<mes>[a-z]+) "
            r"de (?P<anio>\d{4})"
        )

        coincidencia = re.fullmatch(
            patron,
            rama
        )

        if coincidencia is None:

            return self.aclarar(
                "Especifica los equipos, sus condiciones "
                "de local y visitante y la fecha "
                "del encuentro."
            )

        # Verificar que la rama procede de la
        # consulta original, sin perder argumentos.

        if original.count(rama) != 1:

            return self.aclarar(
                "No se pudo asociar de forma inequívoca "
                "la solicitud predictiva con su contexto."
            )

        posicion = original.index(rama)

        antecedente = original[:posicion]

        candidatos = self.identificar_equipos(
            antecedente
        )

        if len(candidatos) != 1:

            return self.aclarar(
                "¿A qué equipo te refieres? "
                "Especifica su nombre."
            )

        equipo_referido = next(iter(candidatos))

        # ====================================================
        # 5. IDENTIFICAR AL RIVAL
        # ====================================================

        rival_texto = coincidencia.group("rival")

        rivales = {
            identificador
            for identificador, nombre
            in self.equipos.items()
            if self.normalizar(nombre) == rival_texto
        }

        if len(rivales) != 1:

            return self.aclarar(
                "No fue posible identificar "
                "inequívocamente al equipo rival."
            )

        rival = next(iter(rivales))

        if equipo_referido == rival:

            return self.aclarar(
                "El local y el visitante "
                "deben ser equipos diferentes."
            )

        # ====================================================
        # 6. ASIGNAR LOCAL Y VISITANTE
        # ====================================================

        if coincidencia.group("rol") == "local":

            local_id = equipo_referido
            visitante_id = rival

        else:

            local_id = rival
            visitante_id = equipo_referido

        # ====================================================
        # 7. VALIDAR FECHA
        # ====================================================

        try:

            fecha = date(
                int(coincidencia.group("anio")),
                self.MESES[coincidencia.group("mes")],
                int(coincidencia.group("dia"))
            )

        except (ValueError, KeyError):

            return self.aclarar(
                "La fecha del encuentro no es válida."
            )

        # ====================================================
        # 8. CONSTRUIR PLAN VALIDADO
        # ====================================================

        return PlanPredictivoMultiple.model_validate({
            "decision": "ejecutar",
            "objetivo": "resultado_1x2",
            "alcance": "individual",
            "encuentros": [
                {
                    "modalidad": "futura",
                    "match_id": None,
                    "local_id": local_id,
                    "visitante_id": visitante_id,
                    "fecha_objetivo": fecha.isoformat(),
                    "precision_temporal": "dia"
                }
            ],
            "intervalo": None,
            "justificacion": (
                "Identidades y localía resueltas "
                "mediante el catálogo."
            ),
            "mensaje_usuario": None
        })
