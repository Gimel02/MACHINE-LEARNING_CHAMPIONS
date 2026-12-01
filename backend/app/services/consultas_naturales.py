
import re
import unicodedata

import pandas as pd


def normalizar(texto):

    texto = unicodedata.normalize(
        "NFKD",
        str(texto).casefold()
    )

    texto = "".join(
        c for c in texto
        if not unicodedata.combining(c)
    )

    return re.sub(
        r"\s+",
        " ",
        re.sub(r"[^a-z0-9 ]", " ", texto)
    ).strip()


# ============================================================
# 1. RESPUESTAS SOCIALES
# ============================================================

# SALUDOS_FLEXIBLES_V1

def es_saludo_completo(pregunta):

    q = normalizar(pregunta)

    expresiones = [
        "hola",
        "holaa+",
        "hey",
        "que tal",
        "que onda",
        "buen dia",
        "buenos dias",
        "buenas tardes",
        "buenas noches",
        "buenas",
        "como estas",
        "como te va",
        "como va todo",
        "como andas",
        "champions ai",
        "asistente",
        "chat"
    ]

    alternativas = "|".join(expresiones)

    patron = (
        r"(?:" + alternativas + r")"
        r"(?: (?:" + alternativas + r"))*"
    )

    return bool(re.fullmatch(patron, q))


def respuesta_social(pregunta):

    if es_saludo_completo(pregunta):

        return (
            "\u00a1Hola! Bienvenido a Champions AI.\n\n"
            "Estoy listo para ayudarte a analizar "
            "la UEFA Champions League.\n\n"
            "Puedo ayudarte con:\n\n"
            "- Pron\u00f3sticos de partidos.\n"
            "- Estad\u00edsticas de equipos y jugadores.\n"
            "- Comparaciones de rendimiento.\n"
            "- Perfiles deportivos y anomal\u00edas.\n"
            "- Calendarios, plantillas y clasificaciones.\n\n"
            "\u00bfQu\u00e9 te gustar\u00eda analizar hoy?"
        )

    q = normalizar(pregunta)

    if re.fullmatch(
        r"(?:hola|holaa+|hey|buenas|buen dia|buenos dias|"
        r"buenas tardes|buenas noches)"
        r"(?: champions ai| chat| asistente| como estas|"
        r" buenos dias| buenas tardes| buenas noches)?",
        q
    ):

        return (
            "\u00a1Hola! Bienvenido a Champions AI.\n\n"
            "Soy tu asistente inteligente especializado "
            "en la UEFA Champions League.\n\n"
            "Puedo ayudarte a:\n\n"
            "- Generar pron\u00f3sticos de partidos.\n"
            "- Consultar estad\u00edsticas hist\u00f3ricas.\n"
            "- Comparar equipos y jugadores.\n"
            "- Analizar perfiles y patrones deportivos.\n"
            "- Consultar plantillas y clasificaciones.\n\n"
            "\u00bfQu\u00e9 te gustar\u00eda analizar hoy?"
        )

    if re.fullmatch(
        r"(?:gracias|muchas gracias|mil gracias|"
        r"perfecto gracias|excelente gracias)"
        r"(?: champions ai| chat| asistente)?",
        q
    ):

        return (
            "\u00a1Con gusto! Si quieres analizar otro "
            "partido, equipo o jugador, estoy para ayudarte."
        )

    if re.fullmatch(
        r"(?:adios|hasta luego|nos vemos|hasta pronto)",
        q
    ):

        return (
            "\u00a1Hasta pronto! Gracias por utilizar Champions AI."
        )

    if re.fullmatch(
        r"(?:que puedes hacer|como puedes ayudarme|"
        r"quien eres|que eres|que es champions ai|"
        r"cuales son tus funciones)",
        q
    ):

        return (
            "Soy Champions AI, un asistente especializado "
            "en la UEFA Champions League.\n\n"
            "Integro modelos supervisados y no supervisados, "
            "estad\u00edsticas hist\u00f3ricas auditadas, "
            "BALLDONTLIE, memoria conversacional "
            "y an\u00e1lisis de datos.\n\n"
            "Mis pron\u00f3sticos son estimaciones, "
            "no garant\u00edas de resultados deportivos."
        )

    return None


# ============================================================
# 2. CATALOGO LOCAL DE EQUIPOS
# ============================================================

def cargar_catalogo():

    from app.services import callbacks_motor as cb

    ruta = (
        cb.RUTA_DATOS
        / "limpios"
        / "parquet"
        / "equipos.parquet"
    )

    equipos = pd.read_parquet(ruta)

    if not {"id", "name"}.issubset(equipos.columns):

        raise ValueError(
            "Catalogo de equipos incompatible."
        )

    catalogo = {}

    for _, fila in equipos.iterrows():

        if pd.isna(fila["id"]) or pd.isna(fila["name"]):
            continue

        identificador = int(fila["id"])

        nombre = str(fila["name"])

        aliases = {normalizar(nombre)}

        for columna in (
            "short_name",
            "abbreviation",
            "display_name",
            "nombre_busqueda",
            "nombre_corto_busqueda"
        ):

            if columna in equipos.columns:

                valor = fila[columna]

                if pd.notna(valor):

                    aliases.add(normalizar(valor))

        if identificador not in catalogo:

            catalogo[identificador] = {
                "nombre": nombre,
                "aliases": set()
            }

        catalogo[identificador]["aliases"].update(
            a for a in aliases if len(a) >= 3
        )

    return catalogo


def resolver_equipo(pregunta, catalogo):

    q = normalizar(pregunta)

    coincidencias = []

    for identificador, equipo in catalogo.items():

        for alias in equipo["aliases"]:

            # RESOLUCION_ALIAS_V3

            palabras_comunes = {
                "las", "los", "del", "una", "uno",
                "por", "con", "sin", "que", "cual",
                "como", "mas", "sus", "son", "hay",
                "este", "esta", "ese", "esa", "para",
                "entre", "sobre", "tiene", "perfil",
                "consulta", "equipo", "partido",
                "deportivo", "anomalias"
            }

            # Una abreviatura comun no identifica por si
            # sola a un equipo dentro de una oracion.

            if alias in palabras_comunes and q != alias:

                continue

            patron = (
                r"(?<!\w)"
                + re.escape(alias)
                + r"(?!\w)"
            )

            for m in re.finditer(patron, q):

                coincidencias.append({
                    "id": identificador,
                    "inicio": m.start(),
                    "fin": m.end(),
                    "alias": alias
                })

    definitivas = [

        a for a in coincidencias

        if not any(

            b["inicio"] <= a["inicio"]
            and b["fin"] >= a["fin"]
            and len(b["alias"]) > len(a["alias"])

            for b in coincidencias
        )
    ]

    ids = {a["id"] for a in definitivas}

    if not ids:

        raise ValueError(
            "Indica el nombre del equipo "
            "que deseas analizar."
        )

    if len(ids) != 1:

        raise ValueError(
            "Identifique varios equipos posibles. "
            "Indica un solo equipo para este analisis."
        )

    identificador = next(iter(ids))

    return identificador, catalogo[identificador]["nombre"]


# ============================================================
# 3. OBSERVACIONES HISTORICAS TEST
# ============================================================

def resolver_observacion(pregunta):

    from app.services import callbacks_motor as cb

    q = normalizar(pregunta)

    catalogo = cargar_catalogo()

    ruta = (
        cb.RUTA_DATOS
        / "caracteristicas"
        / "no_supervisado"
        / "test_no_supervisado.parquet"
    )

    sha = cb.manifiesto_no_supervisado_09[
        "test_sha256"
    ]

    if cb.calcular_sha256_09(ruta) != sha:

        raise RuntimeError(
            "Integridad del conjunto Test incorrecta."
        )

    df = pd.read_parquet(ruta)

    if not {"match_id", "team_id", "fecha_partido"}.issubset(
        df.columns
    ):

        raise ValueError(
            "Columnas requeridas no disponibles en Test."
        )

    partidos = re.findall(
        r"\bmatch[_ ]id\s*[:=]?\s*(\d+)\b",
        pregunta,
        re.I
    )

    equipos = re.findall(
        r"\bteam[_ ]id\s*[:=]?\s*(\d+)\b",
        pregunta,
        re.I
    )

    modo = "identificadores_explicitos"

    if partidos or equipos:

        if len(partidos) != 1 or len(equipos) != 1:

            raise ValueError(
                "La observacion historica no esta "
                "identificada de manera unica."
            )

        team_id = int(equipos[0])

        seleccion = df[
            (df["match_id"] == int(partidos[0]))
            & (df["team_id"] == team_id)
        ].copy()

        if team_id not in catalogo:

            raise ValueError(
                "Equipo no identificado en el catalogo."
            )

        nombre = catalogo[team_id]["nombre"]

    else:

        if re.search(
            r"\b(temporada|manana|proximo|proxima|"
            r"futuro|ayer|contra|versus|vs|"
            r"todos|todas|cuantas|cuantos|"
            r"alguna vez|a lo largo)\b",
            q
        ) or re.search(r"\b20\d{2}\b", q):

            raise ValueError(
                "Esta herramienta analiza la ultima "
                "observacion historica disponible de un equipo. "
                "No admite periodos completos ni fechas "
                "especificas mediante nombres de equipos."
            )

        team_id, nombre = resolver_equipo(
            pregunta,
            catalogo
        )

        seleccion = df[
            df["team_id"] == team_id
        ].copy()

        modo = "ultima_observacion_test"

    seleccion["_fecha_utc"] = pd.to_datetime(
        seleccion["fecha_partido"],
        errors="coerce",
        utc=True
    )

    seleccion = seleccion.dropna(
        subset=["_fecha_utc"]
    )

    if seleccion.empty:

        raise ValueError(
            "No existe una observacion historica Test "
            "disponible para este equipo."
        )

    if modo == "identificadores_explicitos" and len(seleccion) != 1:

        raise ValueError(
            "La observacion solicitada no es unica."
        )

    ultima_fecha = seleccion["_fecha_utc"].max()

    seleccion = seleccion[
        seleccion["_fecha_utc"] == ultima_fecha
    ]

    if len(seleccion) != 1:

        raise ValueError(
            "No existe una observacion historica unica."
        )

    fila = seleccion.iloc[0]

    match_id = int(fila["match_id"])

    if len(df[
        (df["team_id"] == team_id)
        & (df["match_id"] == match_id)
    ]) != 1:

        raise ValueError(
            "Observacion duplicada en Test."
        )

    es_anomalia = bool(re.search(
        r"\b(anomalia|anomalias|atipicidad|"
        r"atipico|atipicos|atipica|atipicas)\b",
        q
    ))

    operacion = (
        "anomalias"
        if es_anomalia
        else "perfil deportivo"
    )

    return {

        "equipo": nombre,

        "team_id": team_id,

        "match_id": match_id,

        "fecha_utc": ultima_fecha.isoformat(),

        "modo_seleccion": modo,

        "consulta_motor": (
            f"Consulta {operacion} "
            f"match_id {match_id} team_id {team_id}"
        )
    }


# CIERRE_HISTORICO_V1

def detectar_ultimo_partido(pregunta):

    q = normalizar(pregunta)

    if not re.search(
        r"\b(ultimo partido|ultimo encuentro|"
        r"ultimo juego|partido mas reciente|"
        r"encuentro mas reciente)\b",
        q
    ):

        return False

    if re.search(
        r"\b(pronostic\w*|predic\w*|"
        r"probabilidad\w*|esperados|"
        r"proximo|futuro|ganaria)\b",
        q
    ):

        return False

    return bool(re.search(
        r"\b(goles|gol|marcador|resultado|"
        r"como quedo|como le fue|"
        r"gano|perdio|empato|rival)\b",
        q
    ))


def consultar_ultimo_partido(pregunta):

    from app.services import callbacks_motor as cb

    import duckdb

    q = normalizar(pregunta)

    def rechazar(mensaje, estado="aclarar"):

        return {
            "estado": estado,
            "respuesta": mensaje,
            "autorizado": False
        }

    # No responder una pregunta de otra competicion.

    if re.search(
        r"\b(liga espanola|la liga|laliga|"
        r"copa del rey|premier league|"
        r"bundesliga|ligue 1|amistoso)\b",
        q
    ):

        return rechazar(
            "Mi historico corresponde a la UEFA Champions League."
        )

    # Esta ruta atiende consultas de un partido.
    # No debe ignorar otras restricciones deportivas.

    if re.search(
        r"\b(temporada|contra|versus|vs|"
        r"jugador|jugadores|asistencias|"
        r"disparos|posesion|tarjetas|"
        r"cuantos partidos|local|visitante|"
        r"primer tiempo|segundo tiempo|"
        r"quien marco|quienes marcaron)\b",
        q
    ) or re.search(r"\b20\d{2}\b", q):

        return rechazar(
            "Esta consulta directa recupera el ultimo "
            "partido disponible sin filtros adicionales."
        )

    try:

        catalogo = cargar_catalogo()

        team_id, nombre = resolver_equipo(
            pregunta,
            catalogo
        )

    except ValueError as error:

        return rechazar(str(error))

    auditor = getattr(
        cb.orquestador_original_09,
        "_a",
        None
    )

    # Localizar el modulo que ya posee la base autorizada.

    candidatos = [
        cb.orquestador_original_09,
        auditor
    ]

    modulo = None

    for candidato in candidatos:

        if candidato is None:
            continue

        if all(
            hasattr(candidato, atributo)
            for atributo in [
                "ruta_duckdb_8491",
                "HASH_DUCKDB_AUTORIZADO_8493",
                "calcular_sha256_auditor_8491"
            ]
        ):

            modulo = candidato
            break

    if modulo is None:

        return rechazar(
            "No se localizo la fuente historica autorizada.",
            "bloqueado"
        )

    ruta = modulo.ruta_duckdb_8491

    sha = modulo.calcular_sha256_auditor_8491(ruta)

    if sha != modulo.HASH_DUCKDB_AUTORIZADO_8493:

        return rechazar(
            "La integridad de la fuente historica no coincide.",
            "bloqueado"
        )

    # Consulta parametrizada y exclusivamente de lectura.
    # Seleccionar primero el ultimo partido.
    # No sustituirlo silenciosamente por otro mas antiguo.

    with duckdb.connect(
        database=str(ruta),
        read_only=True
    ) as conexion:

        conexion.execute(
            "SET TimeZone = 'UTC'"
        )

        filas = conexion.execute(
            """
            SELECT
                id,
                season,
                date,
                home_team_id,
                away_team_id,
                home_score,
                away_score,
                home_score_90,
                away_score_90,
                marcador_90_validado,
                calidad_critica_valida,
                tipo_finalizacion,
                status_detail
            FROM deportivo.partidos
            WHERE
                (home_team_id = ? OR away_team_id = ?)
                AND status_state = 'final'
                AND date IS NOT NULL
            ORDER BY date DESC
            LIMIT 2
            """,
            [team_id, team_id]
        ).fetchdf()

        fecha_maxima = conexion.execute(
            """
            SELECT MAX(date)
            FROM deportivo.partidos
            WHERE status_state = 'final'
            """
        ).fetchone()[0]

    if modulo.calcular_sha256_auditor_8491(ruta) != sha:

        return rechazar(
            "La fuente cambio durante la consulta.",
            "bloqueado"
        )

    if filas.empty:

        return rechazar(
            "No hay partidos finalizados para este equipo "
            "en el historico disponible.",
            "sin_datos"
        )

    if (
        len(filas) > 1
        and filas.iloc[0]["date"] == filas.iloc[1]["date"]
    ):

        return rechazar(
            "No fue posible identificar un ultimo partido unico."
        )

    fila = filas.iloc[0]

    if (
        pd.isna(fila["marcador_90_validado"])
        or not bool(fila["marcador_90_validado"])
        or pd.isna(fila["calidad_critica_valida"])
        or not bool(fila["calidad_critica_valida"])
    ):

        return rechazar(
            "El ultimo partido disponible tiene "
            "restricciones de calidad en el marcador.",
            "sin_datos"
        )

    if any(
        pd.isna(fila[k])
        for k in [
            "home_score_90",
            "away_score_90"
        ]
    ):

        return rechazar(
            "El marcador reglamentario no esta disponible.",
            "sin_datos"
        )

    local_id = int(fila["home_team_id"])

    visitante_id = int(fila["away_team_id"])

    if (
        local_id not in catalogo
        or visitante_id not in catalogo
        or local_id == visitante_id
    ):

        return rechazar(
            "No fue posible verificar ambos equipos.",
            "bloqueado"
        )

    local = catalogo[local_id]["nombre"]

    visitante = catalogo[visitante_id]["nombre"]

    goles_local = int(fila["home_score_90"])

    goles_visitante = int(fila["away_score_90"])

    if min(goles_local, goles_visitante) < 0:

        return rechazar(
            "Marcador historico invalido.",
            "bloqueado"
        )

    goles = (
        goles_local
        if team_id == local_id
        else goles_visitante
    )

    goles_rival = (
        goles_visitante
        if team_id == local_id
        else goles_local
    )

    rival = (
        visitante
        if team_id == local_id
        else local
    )

    fecha = pd.Timestamp(
        fila["date"]
    ).isoformat()

    resultado = (
        "Victoria"
        if goles > goles_rival
        else "Derrota"
        if goles < goles_rival
        else "Empate"
    )

    evidencia = {
        "match_id": int(fila["id"]),
        "team_id": team_id,
        "equipo": nombre,
        "rival": rival,
        "local": local,
        "visitante": visitante,
        "goles_equipo": goles,
        "goles_rival": goles_rival,
        "goles_local_90": goles_local,
        "goles_visitante_90": goles_visitante,
        "fecha_utc": fecha,
        "temporada": int(fila["season"]),
        "resultado_90": resultado,
        "marcador_90_validado": True,
        "fuente": "DuckDB integrado",
        "tabla": "deportivo.partidos",
        "sha256": sha,
        "alcance": "ultimo_partido_disponible_historico"
    }

    texto = (
        f"**{nombre} anot\u00f3 {goles} "
        f"{'gol' if goles == 1 else 'goles'}** "
        "en su \u00faltimo encuentro disponible "
        "en nuestro hist\u00f3rico de Champions League.\n\n"
        f"### {local} {goles_local} - "
        f"{goles_visitante} {visitante}\n\n"
        f"- **Fecha:** {fecha[:10]} (UTC).\n"
        f"- **Rival:** {rival}.\n"
        f"- **Resultado a 90 minutos:** {resultado}.\n"
        "- **Marcador reglamentario:** Validado.\n\n"
        "**Fuente:** DuckDB integrado.\n\n"
        f"\u00daltima fecha de partidos finalizados "
        f"disponible en la base: {str(fecha_maxima)[:10]}.\n\n"
        "Este resultado corresponde al hist\u00f3rico local; "
        "pueden existir encuentros posteriores."
    )

    return {
        "estado": "respuesta_generada",
        "respuesta": texto,
        "resultado_ultimo_partido": evidencia,
        "resultados_predictivos": [],
        "resultados_analiticos": []
    }

