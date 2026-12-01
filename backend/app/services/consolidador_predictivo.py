
from copy import deepcopy

import math


# ============================================================
# 1. CONSOLIDADOR DE PREDICCIONES AUDITADAS
# ============================================================

class ConsolidadorPredictivo:

    def __init__(self, planificador):

        self.planificador = planificador
        self.planificador.inicializar()

    # ========================================================
    # 2. RECUPERAR IDENTIDAD DEL ENCUENTRO
    # ========================================================

    def recuperar_identidad(self, datos):

        modalidad = datos["modalidad"]

        local_id = datos.get("local_id")
        visitante_id = datos.get("visitante_id")
        fecha = datos.get("fecha_objetivo")
        match_id = datos.get("match_id")

        # Las predicciones históricas pueden no incluir
        # directamente los identificadores de los equipos.

        if modalidad == "historica":

            historico = (
                self.planificador.resolvedor.historico
            )

            coincidencias = historico.loc[
                historico["match_id"].eq(match_id)
            ]

            if len(coincidencias) != 1:

                raise ValueError(
                    "No se pudo recuperar la identidad "
                    "del encuentro histórico."
                )

            partido = coincidencias.iloc[0]

            local_id = int(
                partido["home_team_id"]
            )

            visitante_id = int(
                partido["away_team_id"]
            )

            fecha = partido[
                "fecha_partido"
            ].isoformat()

        equipos = self.planificador.equipos

        if (
            local_id not in equipos
            or visitante_id not in equipos
        ):

            raise ValueError(
                "Identidad de equipos no reconocida."
            )

        return {
            "match_id": match_id,
            "local_id": local_id,
            "visitante_id": visitante_id,
            "local": equipos[local_id],
            "visitante": equipos[visitante_id],
            "fecha_utc": fecha,
            "modalidad": modalidad
        }

    # ========================================================
    # 3. CONSTRUIR FILA AUTORIZADA
    # ========================================================

    def construir_fila(self, registro):

        prediccion = registro["prediccion"]

        if registro["estado"] != "exitoso":

            raise ValueError(
                "El resultado no fue exitoso."
            )

        if not prediccion.get(
            "autorizado_para_respuesta", False
        ):

            raise ValueError(
                "Predicción no autorizada."
            )

        if prediccion["dictamen"] not in {
            "aprobado",
            "aprobado_con_observaciones"
        }:

            raise ValueError(
                "Dictamen predictivo no favorable."
            )

        datos = prediccion["datos_verificados"]

        identidad = self.recuperar_identidad(
            datos
        )

        probabilidades = {
            clave: float(
                datos["probabilidades"][clave]
            )
            for clave in [
                "local",
                "empate",
                "visitante"
            ]
        }

        if not all(
            math.isfinite(p)
            and 0 <= p <= 1
            for p in probabilidades.values()
        ):

            raise ValueError(
                "Probabilidades inválidas."
            )

        if not math.isclose(
            sum(probabilidades.values()),
            1.0,
            rel_tol=0,
            abs_tol=1e-6
        ):

            raise ValueError(
                "Probabilidades no normalizadas."
            )

        goles = {
            clave: float(
                datos["goles_esperados"][clave]
            )
            for clave in ["local", "visitante"]
        }

        if not all(
            math.isfinite(g) and g >= 0
            for g in goles.values()
        ):

            raise ValueError(
                "Goles esperados inválidos."
            )

        maximo = max(probabilidades.values())

        resultados_mas_probables = [
            clave
            for clave, valor in probabilidades.items()
            if valor == maximo
        ]

        return {
            "indice": registro["indice"],
            **identidad,
            "probabilidades": probabilidades,
            "goles_esperados": goles,
            "resultados_mas_probables": (
                resultados_mas_probables
            ),
            "modelo": datos["modelo"],
            "dictamen": prediccion["dictamen"],
            "resultado_id": prediccion["resultado_id"],
            "tarea_id": prediccion["tarea_id"],
            "huella_resultado": (
                prediccion["huella_resultado"]
            ),
            "limitaciones": deepcopy(
                prediccion["limitaciones"]
            ),
            "calendario": deepcopy(
                registro.get("calendario")
            ),
            "autorizado_para_respuesta": True
        }

    # ========================================================
    # 4. CONSOLIDAR TODOS LOS RESULTADOS
    # ========================================================

    def consolidar(self, ejecucion):

        filas = []

        incidencias = deepcopy(
            ejecucion["incidencias"]
        )

        for registro in ejecucion["resultados"]:

            if registro["estado"] != "exitoso":

                incidencias.append({
                    "indice": registro["indice"],
                    "estado": "fallo_ejecucion",
                    "plan": deepcopy(
                        registro["plan"]
                    ),
                    "motivo": registro["motivo"]
                })

                continue

            filas.append(
                self.construir_fila(registro)
            )

        if len(filas) != (
            ejecucion["predicciones_autorizadas"]
        ):

            raise RuntimeError(
                "Se perdieron predicciones "
                "durante la consolidación."
            )

        indices = [
            fila["indice"]
            for fila in filas
        ]

        if len(indices) != len(set(indices)):

            raise RuntimeError(
                "Existen índices duplicados."
            )

        contabilizados = (
            len(filas)
            + ejecucion["fallos_ejecucion"]
            + ejecucion["bloqueados_resolucion"]
            + ejecucion["duplicados"]
        )

        if contabilizados != ejecucion["solicitados"]:

            raise RuntimeError(
                "La consolidación no conserva "
                "la cobertura de la solicitud."
            )

        filas.sort(
            key=lambda fila: fila["indice"]
        )

        return {
            "estado": ejecucion["estado"],
            "solicitados": ejecucion["solicitados"],
            "predicciones_autorizadas": len(filas),
            "bloqueados_resolucion": (
                ejecucion["bloqueados_resolucion"]
            ),
            "fallos_ejecucion": (
                ejecucion["fallos_ejecucion"]
            ),
            "duplicados": ejecucion["duplicados"],
            "predicciones": filas,
            "incidencias": incidencias,
            "mensaje": ejecucion["mensaje"],
            "tiempo_ejecucion": (
                ejecucion["tiempo_segundos"]
            ),
            "competicion_verificada_independientemente": False
        }

    # ========================================================
    # 5. GENERAR TABLA MARKDOWN
    # ========================================================

    @staticmethod
    def tabla_markdown(consolidado):

        if not consolidado["predicciones"]:

            lineas = [
                consolidado.get("mensaje")
                or "No hay predicciones autorizadas."
            ]

            for incidencia in consolidado.get("incidencias", []):

                motivo = incidencia.get("motivo")

                if motivo:

                    lineas.append(
                        "- Motivo: " + str(motivo)
                    )

            return "\n\n".join(lineas)

        lineas = [
            "| Encuentro | Modalidad | Local | Empate | "
            "Visitante | Goles esp. local | Goles esp. visitante |",
            "|---|---|---:|---:|---:|---:|---:|"
        ]

        for fila in consolidado["predicciones"]:

            p = fila["probabilidades"]
            g = fila["goles_esperados"]

            encuentro = (
                f"{fila['local']} vs. "
                f"{fila['visitante']}"
            ).replace("|", "\\|")

            lineas.append(
                f"| {encuentro} "
                f"| {fila['modalidad']} "
                f"| {p['local']:.2%} "
                f"| {p['empate']:.2%} "
                f"| {p['visitante']:.2%} "
                f"| {g['local']:.2f} "
                f"| {g['visitante']:.2f} |"
            )

        lineas.extend([
            "",
            f"Predicciones autorizadas: "
            f"{consolidado['predicciones_autorizadas']}.",
            f"Encuentros solicitados: "
            f"{consolidado['solicitados']}.",
            f"Bloqueados en resolución: "
            f"{consolidado['bloqueados_resolucion']}.",
            f"Fallos de ejecución: "
            f"{consolidado['fallos_ejecucion']}.",
            f"Duplicados: "
            f"{consolidado['duplicados']}."
        ])

        # Conservar las limitaciones de cada encuentro.

        for fila in consolidado["predicciones"]:

            lineas.extend([
                "",
                f"**{fila['local']} vs. "
                f"{fila['visitante']}**",
                f"- Modelo: {fila['modelo']}",
                f"- Dictamen: {fila['dictamen']}"
            ])

            
            if fila["fecha_utc"] is not None:

                lineas.append(
                    f"- Fecha UTC: {fila['fecha_utc']}"
                )

            for limite in fila["limitaciones"]:

                if limite == (
                    "Resultado pendiente de auditoría "
                    "predictiva definitiva."
                ):
                    continue

                lineas.append(
                    f"- {limite}"
                )

        if consolidado["incidencias"]:


            lineas.extend([
                "",
                "### Encuentros no procesados"
            ])

            for incidencia in consolidado["incidencias"]:

                lineas.append(
                    f"- Solicitud {incidencia['indice']}: "
                    f"{incidencia['motivo']}"
                )

        if any(
            fila["modalidad"] == "futura"
            for fila in consolidado["predicciones"]
        ):

            lineas.extend([
                "",
                "Fuente de programación: calendario "
                "BALLDONTLIE disponible.",
                "La competición no ha sido verificada "
                "independientemente."
            ])

        return "\n".join(lineas)
