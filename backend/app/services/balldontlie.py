from datetime import date, datetime, timedelta, timezone

import httpx

from pydantic import ValidationError

from app.config import (
    BALLDONTLIE_BASE_URL,
    BALLDONTLIE_API_KEY
)

from app.schemas.balldontlie import (
    RespuestaPartidosAPI
)


# ============================================================
# CONFIGURACIÓN DEL SERVICIO
# ============================================================

MAX_DIAS_CONSULTA = 31


class ErrorBallDontLie(Exception):

    def __init__(self, mensaje, codigo=502):
        super().__init__(mensaje)
        self.codigo = codigo


# ============================================================
# CONSTRUCCIÓN DE FILTROS TEMPORALES
# ============================================================

def construir_fechas(fecha_inicio, fecha_fin):

    if fecha_inicio is None and fecha_fin is None:
        return []

    if fecha_inicio is None or fecha_fin is None:
        raise ErrorBallDontLie(
            "Se requieren ambas fechas.",
            400
        )

    if fecha_inicio > fecha_fin:
        raise ErrorBallDontLie(
            "El intervalo de fechas no es válido.",
            400
        )

    total_dias = (fecha_fin - fecha_inicio).days + 1

    if total_dias > MAX_DIAS_CONSULTA:
        raise ErrorBallDontLie(
            f"El intervalo máximo es de "
            f"{MAX_DIAS_CONSULTA} días.",
            400
        )

    return [
        (fecha_inicio + timedelta(days=i)).isoformat()
        for i in range(total_dias)
    ]


# ============================================================
# CONSULTA DE PARTIDOS
# ============================================================

def consultar_partidos(
    fecha_inicio: date | None = None,
    fecha_fin: date | None = None,
    per_page: int = 100,
    cursor: int | None = None
):

    if not BALLDONTLIE_API_KEY:
        raise ErrorBallDontLie(
            "API Key no configurada.",
            503
        )

    fechas = construir_fechas(
        fecha_inicio,
        fecha_fin
    )

    fechas_solicitadas = set(fechas)

    parametros = [
        ("per_page", per_page)
    ]

    parametros.extend(
        ("dates[]", fecha)
        for fecha in fechas
    )

    if cursor is not None:
        parametros.append(("cursor", cursor))

    try:

        with httpx.Client(
            timeout=30.0,
            follow_redirects=False
        ) as cliente:

            respuesta = cliente.get(
                f"{BALLDONTLIE_BASE_URL}/matches",
                headers={
                    "Authorization": BALLDONTLIE_API_KEY,
                    "Accept": "application/json"
                },
                params=parametros
            )

        if respuesta.status_code in (401, 403):
            raise ErrorBallDontLie(
                "Credenciales inválidas o acceso restringido.",
                503
            )

        if respuesta.status_code == 429:
            raise ErrorBallDontLie(
                "Límite de solicitudes alcanzado.",
                429
            )

        respuesta.raise_for_status()

        datos = RespuestaPartidosAPI.model_validate(
            respuesta.json()
        )

        # ====================================================
        # VALIDACIÓN TEMPORAL Y DE IDENTIFICADORES
        # ====================================================

        partidos_validos = []
        partidos_descartados = []
        ids_recuperados = set()

        for partido in datos.data:

            if partido.date.utcoffset() is None:
                raise ErrorBallDontLie(
                    "Se recibió una fecha sin zona horaria.",
                    502
                )

            fecha_partido = partido.date.astimezone(
                timezone.utc
            ).date().isoformat()

            if (
                fechas_solicitadas
                and fecha_partido not in fechas_solicitadas
            ):

                partidos_descartados.append({
                    "id": partido.id,
                    "nombre": partido.name,
                    "fecha": fecha_partido,
                    "motivo": "Fuera del intervalo"
                })

                continue

            if partido.id in ids_recuperados:

                partidos_descartados.append({
                    "id": partido.id,
                    "nombre": partido.name,
                    "fecha": fecha_partido,
                    "motivo": "Identificador duplicado"
                })

                continue

            ids_recuperados.add(partido.id)
            partidos_validos.append(partido)

        # Orden cronológico.
        partidos_validos.sort(
            key=lambda partido: (
                partido.date,
                partido.id
            )
        )

        # ====================================================
        # ADVERTENCIAS Y TRAZABILIDAD
        # ====================================================

        advertencias = []

        if partidos_descartados:
            advertencias.append(
                "Se descartaron registros que no "
                "cumplen los controles de integridad."
            )

        if datos.meta.next_cursor is not None:
            advertencias.append(
                "Existen páginas adicionales pendientes."
            )

        advertencias.append(
            "La pertenencia de los encuentros a la "
            "competición no ha sido verificada "
            "independientemente."
        )

        filtro_respetado = not any(
            registro["motivo"] == "Fuera del intervalo"
            for registro in partidos_descartados
        )

        # ====================================================
        # CONSTRUCCIÓN DE LA RESPUESTA
        # ====================================================

        return {
            "fuente": "BALLDONTLIE API",
            "endpoint": "ucl/v1/matches",

            "consulta_utc": datetime.now(
                timezone.utc
            ).isoformat(),

            "metodo_consulta": (
                "dates[]" if fechas else "sin_filtro_temporal"
            ),

            "intervalo_solicitado": {
                "inicio": (
                    fecha_inicio.isoformat()
                    if fecha_inicio else None
                ),
                "fin": (
                    fecha_fin.isoformat()
                    if fecha_fin else None
                ),
                "zona_horaria": "UTC",
                "dias_consultados": len(fechas)
            },

            "registros_recibidos": len(datos.data),
            "registros": len(partidos_validos),
            "registros_descartados": len(
                partidos_descartados
            ),

            "filtro_proveedor_respetado": filtro_respetado,

            "consulta_completa": (
                cursor is None
                and datos.meta.next_cursor is None
                and not partidos_descartados
            ),

            "validacion_temporal": bool(fechas),

            "competicion_verificada_independientemente": False,

            "advertencias": advertencias,
            "descartados": partidos_descartados,

            "data": [
                partido.model_dump(mode="json")
                for partido in partidos_validos
            ],

            "meta": datos.meta.model_dump(mode="json")
        }

    # ========================================================
    # MANEJO DE ERRORES
    # ========================================================

    except httpx.TimeoutException:

        raise ErrorBallDontLie(
            "Tiempo de respuesta agotado.",
            504
        )

    except httpx.HTTPError:

        raise ErrorBallDontLie(
            "No fue posible consultar BALLDONTLIE.",
            502
        )

    except (ValidationError, ValueError):

        raise ErrorBallDontLie(
            "La respuesta de BALLDONTLIE no cumple "
            "el contrato esperado.",
            502
        )