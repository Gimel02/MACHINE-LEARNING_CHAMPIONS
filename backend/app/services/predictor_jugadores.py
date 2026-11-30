import hashlib
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

from .consultas_jugadores import normalizar


class PredictorJugadores:

    def __init__(self, ruta_proyecto, motor):

        self.motor = motor
        self.raiz = Path(ruta_proyecto)
        self.ruta = self.raiz / "modelos" / "jugadores"

        self.manifiesto = json.loads(
            (self.ruta / "manifiesto_jugadores.json")
            .read_text(encoding="utf-8")
        )

        if self.manifiesto["estado"] != "experimental_no_autorizado":
            raise ValueError("Estado científico inesperado.")

        firma = hashlib.sha256(
            (self.ruta / "modelo_jugadores.joblib").read_bytes()
        ).hexdigest()

        if firma != self.manifiesto["sha256"]:
            raise ValueError("Integridad del modelo comprometida.")

        self.ranking = pd.read_csv(
            self.ruta / "ranking_jugadores_nombres.csv"
        )

        original = pd.read_csv(
            self.ruta / "ranking_jugadores.csv"
        )

        columnas = [
            "player",
            "team",
            "fecha_referencia",
            "prev_matches",
            "probabilidad_marcar_condicional",
            "goles_esperados_condicional"
        ]

        r = self.ranking

        if r.player.duplicated().any():
            raise ValueError("Jugadores duplicados.")

        if r[columnas].isna().any().any():
            raise ValueError("Ranking incompleto.")

        pd.testing.assert_frame_equal(
            r[columnas].sort_values("player").reset_index(drop=True),
            original[columnas].sort_values("player").reset_index(drop=True),
            check_dtype=False
        )

        p = r["probabilidad_marcar_condicional"]
        g = r["goles_esperados_condicional"]

        if not np.isfinite(p).all() or not p.between(0, 1).all():
            raise ValueError("Probabilidades inválidas.")

        if not np.isfinite(g).all() or not g.ge(0).all():
            raise ValueError("Goles esperados inválidos.")

        fechas = pd.to_datetime(
            r.fecha_referencia, utc=True, errors="raise"
        )

        corte = pd.Timestamp(self.manifiesto["corte"])

        if not fechas.eq(corte).all():
            raise ValueError("Corte temporal inconsistente.")

        nombres = r.player.map(motor.catalogo)

        identidad_valida = (
            nombres.notna()
            & nombres.map(normalizar).eq(r.jugador.map(normalizar))
        )

        equipos = pd.read_parquet(
            self.raiz / "datos/limpios/parquet/equipos.parquet"
        )

        equipos = (
            equipos.sort_values("temporada_consultada")
            .drop_duplicates("id", keep="last")
            .set_index("id")["name"]
        )

        equipo_valido = (
            r.team.map(equipos).map(normalizar)
            .eq(r.equipo.map(normalizar))
        )

        self.ranking = r.loc[
            identidad_valida & equipo_valido
        ].copy()

        self.excluidos = len(r) - len(self.ranking)

        self.ranking["probabilidad_pct"] = (
            self.ranking["probabilidad_marcar_condicional"] * 100
        ).round(2)

        self.ranking = self.ranking.sort_values(
            ["probabilidad_marcar_condicional", "player"],
            ascending=[False, True]
        )

    def consultar_id(self, player_id):

        filas = self.ranking.loc[
            self.ranking.player.eq(player_id)
        ]

        return filas.to_dict("records")

    def ranking_general(self, limite=10):

        if not 1 <= limite <= 50:
            raise ValueError("Límite inválido.")

        return self.ranking.head(limite).to_dict("records")

    def ranking_equipo(self, equipo, limite=10):

        if not 1 <= limite <= 50:
            raise ValueError("Límite inválido.")

        clave = normalizar(equipo)

        filas = self.ranking.loc[
            self.ranking.equipo.map(normalizar).eq(clave)
        ]

        return filas.head(limite).to_dict("records")

    def respuesta(self, filas):

        if not filas:

            return {
                "estado": "sin_datos",
                "respuesta": (
                    "No hay predicciones experimentales "
                    "disponibles para esta consulta."
                ),
                "autorizado": False
            }

        lineas = [
            "## Predicciones experimentales de jugadores",
            "",
            "| Jugador | Último equipo registrado | Probabilidad de marcar | Goles esperados | Partidos previos |",
            "|---|---|---:|---:|---:|"
        ]

        for fila in filas:

            lineas.append(
                f"| {fila['jugador']} "
                f"| {fila['equipo']} "
                f"| {fila['probabilidad_pct']:.2f}% "
                f"| {fila['goles_esperados_condicional']:.3f} "
                f"| {fila['prev_matches']} |"
            )

        lineas.extend([
            "",
            "**Corte histórico:** 31 de octubre de 2026.",
            "",
            "**Modelos:** Random Forest y Random Forest Conteo.",
            "",
            "**Advertencia:** estimaciones experimentales "
            "condicionales a que el jugador participe.",
            "",
            "No consideran rival, lesiones, titularidad "
            "ni alineaciones confirmadas.",
            "",
            "El equipo mostrado corresponde al último "
            "registro histórico, no a una plantilla confirmada.",
            "",
            "No autorizado para producción."
        ])

        return {
            "estado": "experimental",
            "respuesta": "\n".join(lineas),
            "autorizado": False,
            "produccion_autorizada": False,
            "modifica_probabilidades_1x2": False,
            "resultado_predictivo_jugadores": {
                "modelo_probabilidad": self.manifiesto["probabilidad"],
                "modelo_conteo": self.manifiesto["conteo"],
                "corte": self.manifiesto["corte"],
                "resultados": filas,
                "excluidos_identidad": self.excluidos,
                "limitaciones": self.manifiesto["limitaciones"]
            }
        }