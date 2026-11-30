
import json
import hashlib

from pathlib import Path
from datetime import date

import pandas as pd


# ============================================================
# 1. RESOLVEDOR DE ENCUENTROS
# ============================================================

class ResolvedorEncuentros:

    def __init__(self, ruta_proyecto):

        self.ruta_proyecto = Path(
            ruta_proyecto
        ).resolve()

        self.historico = None
        self.calendario = None
        self.sha_calendario = None

    # ========================================================
    # 2. CARGAR FUENTES DE INFORMACIÓN
    # ========================================================

    def inicializar(self):

        if self.historico is not None and self.calendario is not None:
            return

        ruta_test = (
            self.ruta_proyecto
            / "datos"
            / "caracteristicas"
            / "supervisado"
            / "test_base.parquet"
        )

        ruta_manifiesto = (
            self.ruta_proyecto
            / "datos"
            / "control"
            / "arquitectura_multiagente"
            / "manifiesto_arquitectura_agente.json"
        )

        manifiesto = json.loads(
            ruta_manifiesto.read_text(encoding="utf-8")
        )

        registro = manifiesto["artefactos"]["calendario_oficial"]

        ruta_calendario = (
            self.ruta_proyecto / registro["archivo"]
        ).resolve()

        if not ruta_calendario.is_relative_to(self.ruta_proyecto):
            raise RuntimeError("Ruta de calendario no autorizada.")

        contenido = ruta_calendario.read_bytes()

        sha = hashlib.sha256(contenido).hexdigest()

        if sha != registro["sha256"]:
            raise RuntimeError(
                "El calendario no coincide con el manifiesto."
            )

        historico = pd.read_parquet(ruta_test)

        historico["fecha_partido"] = pd.to_datetime(
            historico["fecha_partido"],
            utc=True,
            errors="raise"
        )

        documento = json.loads(contenido)

        calendario = pd.DataFrame(
            documento["registros"]
        )

        calendario["date"] = pd.to_datetime(
            calendario["date"],
            utc=True,
            errors="raise"
        )

        if historico["match_id"].duplicated().any():
            raise RuntimeError("IDs históricos duplicados.")

        if calendario["id"].duplicated().any():
            raise RuntimeError("IDs de calendario duplicados.")

        self.historico = historico
        self.calendario = calendario
        self.sha_calendario = sha

    # ========================================================
    # 3. UTILIDADES DE RESOLUCIÓN
    # ========================================================

    @staticmethod
    def bloqueado(motivo, coincidencias=0):

        return {
            "estado": "bloqueado",
            "motivo": motivo,
            "coincidencias": coincidencias,
            "argumentos": None
        }

    @staticmethod
    def filtrar_fecha(
        datos,
        columna,
        fecha_objetivo,
        precision
    ):

        if fecha_objetivo is None:
            return datos

        if precision == "dia":

            dia = date.fromisoformat(
                fecha_objetivo
            )

            return datos.loc[
                datos[columna].dt.date.eq(dia)
            ]

        if precision == "exacta":

            fecha = pd.Timestamp(
                fecha_objetivo
            )

            if fecha.tzinfo is None:
                raise ValueError(
                    "La hora exacta requiere zona horaria."
                )

            fecha = fecha.tz_convert("UTC")

            return datos.loc[
                datos[columna].eq(fecha)
            ]

        raise ValueError("Precisión temporal inválida.")

    # ========================================================
    # 4. RESOLVER ENCUENTRO HISTÓRICO
    # ========================================================

    def resolver_historico(
        self,
        local_id=None,
        visitante_id=None,
        fecha_objetivo=None,
        match_id=None,
        precision="dia"
    ):

        self.inicializar()

        datos = self.historico

        if match_id is None:

            if (
                local_id is None
                or visitante_id is None
                or fecha_objetivo is None
            ):
                return self.bloqueado(
                    "Se requiere identificar el encuentro histórico."
                )

        if match_id is not None:

            datos = datos.loc[
                datos["match_id"].eq(match_id)
            ]

        if local_id is not None:

            datos = datos.loc[
                datos["home_team_id"].eq(local_id)
            ]

        if visitante_id is not None:

            datos = datos.loc[
                datos["away_team_id"].eq(visitante_id)
            ]

        datos = self.filtrar_fecha(
            datos,
            "fecha_partido",
            fecha_objetivo,
            precision
        )

        if len(datos) != 1:

            return self.bloqueado(
                "No existe una coincidencia única en Test.",
                len(datos)
            )

        partido = datos.iloc[0]

        return {
            "estado": "exitoso",
            "coincidencias": 1,
            "fuente": "Conjunto Test",
            "nombre_local": str(partido["nombre_local"]),
            "nombre_visitante": str(partido["nombre_visitante"]),
            "fecha_verificada": partido["fecha_partido"].isoformat(),
            "argumentos": {
                "modalidad": "historica",
                "match_id": int(partido["match_id"])
            }
        }

    # ========================================================
    # 5. RESOLVER ENCUENTRO FUTURO
    # ========================================================

    def resolver_futuro(
        self,
        local_id=None,
        visitante_id=None,
        fecha_objetivo=None,
        match_id=None,
        precision="dia",
        ahora=None
    ):

        self.inicializar()

        if match_id is None:

            if (
                local_id is None
                or visitante_id is None
                or fecha_objetivo is None
            ):
                return self.bloqueado(
                    "Se requieren equipos y fecha del encuentro."
                )

        if ahora is None:

            ahora = pd.Timestamp.now(tz="UTC")

        else:

            ahora = pd.Timestamp(ahora)

            if ahora.tzinfo is None:
                raise ValueError(
                    "La referencia temporal requiere zona horaria."
                )

            ahora = ahora.tz_convert("UTC")

        datos = self.calendario.loc[
            self.calendario["date"].gt(ahora)
            & self.calendario["status_state"]
                .astype("string")
                .str.strip()
                .str.lower()
                .eq("scheduled")
        ]

        if match_id is not None:

            datos = datos.loc[
                datos["id"].eq(match_id)
            ]

        if local_id is not None:

            datos = datos.loc[
                datos["home_team_id"].eq(local_id)
            ]

        if visitante_id is not None:

            datos = datos.loc[
                datos["away_team_id"].eq(visitante_id)
            ]

        datos = self.filtrar_fecha(
            datos,
            "date",
            fecha_objetivo,
            precision
        )

        if len(datos) != 1:

            return self.bloqueado(
                "No existe una coincidencia única programada "
                "en el calendario disponible.",
                len(datos)
            )

        partido = datos.iloc[0]

        return {
            "estado": "exitoso",
            "coincidencias": 1,
            "fuente": "Calendario congelado BALLDONTLIE",
            "sha256_calendario": self.sha_calendario,
            "competicion_verificada_independientemente": False,
            "nombre_partido": str(partido["name"]),
            "argumentos": {
                "modalidad": "futura",
                "match_id": int(partido["id"]),
                "local_id": int(partido["home_team_id"]),
                "visitante_id": int(partido["away_team_id"]),
                "fecha_objetivo": partido["date"].isoformat()
            }
        }
