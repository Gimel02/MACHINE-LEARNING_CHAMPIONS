from app.services.database import obtener_conexion


# ============================================================
# EJECUCIÓN CENTRALIZADA DE CONSULTAS
# ============================================================

def ejecutar_consulta(sql, parametros=None):

    with obtener_conexion() as conexion:

        conexion.execute("SET TimeZone = 'UTC'")

        resultado = conexion.execute(
            sql,
            parametros or []
        )

        columnas = [
            columna[0]
            for columna in resultado.description
        ]

        return [
            dict(zip(columnas, fila))
            for fila in resultado.fetchall()
        ]


# ============================================================
# RESUMEN GENERAL
# ============================================================

def obtener_resumen():

    sql = """
        SELECT
            COUNT(*) AS partidos_historicos,

            COUNT(DISTINCT season) AS temporadas,

            COUNT(*) FILTER (
                WHERE elegible_objetivo_1x2
            ) AS partidos_validados,

            COUNT(*) FILTER (
                WHERE NOT COALESCE(
                    elegible_objetivo_1x2, FALSE
                )
            ) AS partidos_pendientes,

            COUNT(*) FILTER (
                WHERE elegible_objetivo_1x2
                AND home_score_90 > away_score_90
            ) AS victorias_local,

            COUNT(*) FILTER (
                WHERE elegible_objetivo_1x2
                AND home_score_90 = away_score_90
            ) AS empates,

            COUNT(*) FILTER (
                WHERE elegible_objetivo_1x2
                AND home_score_90 < away_score_90
            ) AS victorias_visitante,

            SUM(
                home_score_90 + away_score_90
            ) FILTER (
                WHERE elegible_objetivo_1x2
            ) AS goles_reglamentarios,

            ROUND(
                AVG(home_score_90 + away_score_90)
                FILTER (
                    WHERE elegible_objetivo_1x2
                ),
                4
            ) AS promedio_goles,

            MIN(fecha_partido) AS primera_fecha,
            MAX(fecha_partido) AS ultima_fecha

        FROM analitico.partidos_historicos
    """

    resumen = ejecutar_consulta(sql)[0]

    resumen["fuente"] = "DuckDB local"

    return resumen


# ============================================================
# TEMPORADAS DISPONIBLES
# ============================================================

def obtener_temporadas():

    sql = """
        SELECT
            season AS temporada,

            COUNT(*) AS partidos,

            COUNT(*) FILTER (
                WHERE elegible_objetivo_1x2
            ) AS partidos_validados,

            SUM(
                home_score_90 + away_score_90
            ) FILTER (
                WHERE elegible_objetivo_1x2
            ) AS goles,

            MIN(fecha_partido) AS primera_fecha,
            MAX(fecha_partido) AS ultima_fecha

        FROM analitico.partidos_historicos

        GROUP BY season

        ORDER BY season DESC
    """

    return ejecutar_consulta(sql)


# ============================================================
# CATÁLOGO DE EQUIPOS
# ============================================================

def obtener_equipos(temporada=None):

    condiciones = [
        "team_id IS NOT NULL"
    ]

    parametros = []

    if temporada is not None:

        condiciones.append("season = ?")
        parametros.append(temporada)

    where = " AND ".join(condiciones)

    sql = f"""
        SELECT
            team_id,

            ARG_MAX(
                nombre_equipo,
                fecha_partido
            ) AS nombre_equipo,

            COUNT(DISTINCT match_id) AS partidos,

            COUNT(DISTINCT season) AS temporadas,

            MAX(fecha_partido) AS ultimo_partido

        FROM analitico.equipos_por_partido

        WHERE {where}

        GROUP BY team_id

        ORDER BY nombre_equipo, team_id
    """

    return ejecutar_consulta(sql, parametros)


# ============================================================
# PARTIDOS HISTÓRICOS
# ============================================================

def obtener_partidos_historicos(
    temporada=None,
    equipo_id=None,
    solo_validados=True,
    limite=50,
    offset=0
):

    condiciones = ["1 = 1"]
    parametros = []

    if temporada is not None:

        condiciones.append("season = ?")
        parametros.append(temporada)

    if equipo_id is not None:

        condiciones.append(
            "(home_team_id = ? OR away_team_id = ?)"
        )

        parametros.extend([
            equipo_id,
            equipo_id
        ])

    if solo_validados:

        condiciones.append(
            "elegible_objetivo_1x2 = TRUE"
        )

    where = " AND ".join(condiciones)

    sql = f"""
        SELECT
            match_id,
            season AS temporada,
            fecha_partido,
            nombre_partido,

            home_team_id,
            nombre_local,

            away_team_id,
            nombre_visitante,

            home_score_90,
            away_score_90,

            marcador_final_local,
            marcador_final_visitante,

            resultado_1x2,
            marcador_90_validado,
            elegible_objetivo_1x2,

            venue_name,
            venue_city,
            status_detail

        FROM analitico.partidos_historicos

        WHERE {where}

        ORDER BY fecha_partido DESC, match_id DESC

        LIMIT ? OFFSET ?
    """

    parametros.extend([limite, offset])

    return ejecutar_consulta(sql, parametros)


# ============================================================
# RENDIMIENTO POR EQUIPO Y TEMPORADA
# ============================================================

def obtener_rendimiento_equipo(equipo_id):

    sql = """
        SELECT
            e.season AS temporada,
            e.team_id,

            ARG_MAX(
                e.nombre_equipo,
                e.fecha_partido
            ) AS nombre_equipo,

            COUNT(*) AS partidos,

            COUNT(*) FILTER (
                WHERE e.goles_favor_90 > e.goles_contra_90
            ) AS victorias,

            COUNT(*) FILTER (
                WHERE e.goles_favor_90 = e.goles_contra_90
            ) AS empates,

            COUNT(*) FILTER (
                WHERE e.goles_favor_90 < e.goles_contra_90
            ) AS derrotas,

            SUM(e.goles_favor_90) AS goles_favor,

            SUM(e.goles_contra_90) AS goles_contra,

            SUM(
                e.goles_favor_90 - e.goles_contra_90
            ) AS diferencia_goles,

            ROUND(
                100.0 * COUNT(*) FILTER (
                    WHERE
                    e.goles_favor_90 > e.goles_contra_90
                ) / NULLIF(COUNT(*), 0),
                2
            ) AS porcentaje_victorias,

            ROUND(
                AVG(e.goles_favor_90),
                4
            ) AS promedio_goles_favor,

            ROUND(
                AVG(e.goles_contra_90),
                4
            ) AS promedio_goles_contra,

            ROUND(
                AVG(e.estad_possession_pct_analitico),
                4
            ) AS posesion_promedio,

            COUNT(
                e.estad_possession_pct_analitico
            ) AS partidos_con_posesion,

            ROUND(
                AVG(e.tiros_xg_total_validado),
                4
            ) AS xg_promedio,

            COUNT(
                e.tiros_xg_total_validado
            ) AS partidos_con_xg

        FROM analitico.equipos_por_partido e

        INNER JOIN analitico.partidos_objetivo_1x2 p
            ON e.match_id = p.match_id

        WHERE e.team_id = ?

            AND e.goles_favor_90 IS NOT NULL
            AND e.goles_contra_90 IS NOT NULL

        GROUP BY e.season, e.team_id

        ORDER BY e.season
    """

    return ejecutar_consulta(sql, [equipo_id])