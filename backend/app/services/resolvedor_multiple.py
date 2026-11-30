
from datetime import date, timedelta

import pandas as pd

from app.services.planificador_multiple import (
    PlanPredictivoMultiple,
    IntervaloPredictivo
)


# ============================================================
# 1. RESOLVEDOR PREDICTIVO MÚLTIPLE
# ============================================================

class ResolvedorMultiple:

    def __init__(
        self,
        planificador,
        max_encuentros=18
    ):

        if (
            not isinstance(max_encuentros, int)
            or isinstance(max_encuentros, bool)
            or max_encuentros < 1
        ):

            raise ValueError(
                "El límite de encuentros debe ser un entero positivo."
            )

        self.planificador = planificador
        self.resolvedor = planificador.resolvedor
        self.max_encuentros = max_encuentros

    # ========================================================
    # 2. CONSULTAR INTERVALO DEL CALENDARIO
    # ========================================================

    def consultar_intervalo(
        self,
        intervalo,
        ahora=None
    ):

        self.planificador.inicializar()

        intervalo = IntervaloPredictivo.model_validate(
            intervalo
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

        inicio = pd.Timestamp(
            intervalo.fecha_inicio,
            tz="UTC"
        )

        fin_exclusivo = pd.Timestamp(
            date.fromisoformat(
                intervalo.fecha_fin
            ) + timedelta(days=1),
            tz="UTC"
        )

        calendario = self.resolvedor.calendario

        estados = (
            calendario["status_state"]
            .astype("string")
            .str.lower()
            .str.strip()
        )

        encuentros = calendario.loc[
            calendario["date"].ge(inicio)
            & calendario["date"].lt(fin_exclusivo)
            & calendario["date"].gt(ahora)
            & estados.eq("scheduled")
        ].copy()

        encuentros = encuentros.sort_values(
            ["date", "id"]
        )

        cantidad = len(encuentros)

        resultado = {
            "estado": "exitoso",
            "fecha_inicio": intervalo.fecha_inicio,
            "fecha_fin": intervalo.fecha_fin,
            "cantidad_encontrada": cantidad,
            "fuente": "Calendario congelado BALLDONTLIE",
            "sha256_calendario": (
                self.resolvedor.sha_calendario
            ),
            "competicion_verificada_independientemente": False,
            "encuentros": [],
            "motivo": None
        }

        # No afirmar inexistencia fuera de nuestra fuente.

        if cantidad == 0:

            resultado["estado"] = "bloqueado"

            resultado["motivo"] = (
                "No se encontraron encuentros futuros "
                "programados en el intervalo consultado "
                "del calendario disponible."
            )

            return resultado

        # No truncar silenciosamente el calendario.

        if cantidad > self.max_encuentros:

            resultado["estado"] = "bloqueado"

            resultado["motivo"] = (
                f"El intervalo contiene {cantidad} encuentros "
                f"y el límite por consulta es "
                f"{self.max_encuentros}. "
                "Reduce el intervalo solicitado."
            )

            return resultado

        for _, partido in encuentros.iterrows():

            resultado["encuentros"].append({
                "modalidad": "futura",
                "match_id": int(partido["id"]),
                "local_id": int(partido["home_team_id"]),
                "visitante_id": int(partido["away_team_id"]),
                "fecha_objetivo": partido["date"].isoformat(),
                "precision_temporal": "exacta"
            })

        return resultado

    # ========================================================
    # 3. IDENTIFICAR PREDICCIONES DUPLICADAS
    # ========================================================

    @staticmethod
    def firma_prediccion(argumentos):

        modalidad = argumentos["modalidad"]

        if argumentos.get("match_id") is not None:

            return (
                modalidad,
                argumentos["match_id"]
            )

        return (
            modalidad,
            argumentos.get("local_id"),
            argumentos.get("visitante_id"),
            argumentos.get("fecha_objetivo")
        )

    # ========================================================
    # 4. RESOLVER EL PLAN COMPLETO
    # ========================================================

    def resolver_plan(
        self,
        plan,
        ahora=None
    ):

        plan = PlanPredictivoMultiple.model_validate(
            plan
        )

        self.planificador.inicializar()

        resultado = {
            "estado": "bloqueado",
            "objetivo": plan.objetivo,
            "alcance": plan.alcance,
            "solicitados": 0,
            "resueltos": 0,
            "bloqueados": 0,
            "duplicados": 0,
            "planes": [],
            "incidencias": [],
            "calendario": None,
            "mensaje": None
        }

        if plan.decision != "ejecutar":

            resultado["estado"] = plan.decision

            resultado["mensaje"] = (
                plan.mensaje_usuario
            )

            return resultado

        # ----------------------------------------------------
        # CONSULTA POR INTERVALO
        # ----------------------------------------------------

        if plan.alcance == "intervalo":

            calendario = self.consultar_intervalo(
                plan.intervalo,
                ahora=ahora
            )

            resultado["calendario"] = calendario

            resultado["solicitados"] = (
                calendario["cantidad_encontrada"]
            )

            if calendario["estado"] != "exitoso":

                resultado["bloqueados"] = (
                    resultado["solicitados"]
                )

                resultado["mensaje"] = (
                    calendario["motivo"]
                )

                return resultado

            intenciones = calendario["encuentros"]

        # ----------------------------------------------------
        # ENCUENTROS EXPLÍCITOS
        # ----------------------------------------------------

        else:

            intenciones = [
                encuentro.model_dump(mode="json")
                for encuentro in plan.encuentros
            ]

            resultado["solicitados"] = len(
                intenciones
            )

            if len(intenciones) > self.max_encuentros:

                resultado["bloqueados"] = (
                    resultado["solicitados"]
                )

                resultado["mensaje"] = (
                    "La cantidad de encuentros supera "
                    "el límite permitido por consulta."
                )

                return resultado

        # ----------------------------------------------------
        # RESOLVER CADA ENCUENTRO
        # ----------------------------------------------------

        firmas = set()

        for indice, intencion in enumerate(
            intenciones,
            start=1
        ):

            plan_intermedio = {
                "decision": "ejecutar",
                "argumentos": intencion,
                "justificacion": (
                    "Encuentro solicitado en plan múltiple."
                ),
                "mensaje_usuario": None
            }

            try:

                plan_original = (
                    self.planificador.resolver_intencion(
                        plan_intermedio,
                        ahora=ahora
                    )
                )

            except (ValueError, TypeError) as error:

                resultado["bloqueados"] += 1

                resultado["incidencias"].append({
                    "indice": indice,
                    "estado": "bloqueado",
                    "intencion": intencion,
                    "motivo": str(error)
                })

                continue

            if plan_original.decision != "ejecutar":

                resultado["bloqueados"] += 1

                resultado["incidencias"].append({
                    "indice": indice,
                    "estado": "bloqueado",
                    "intencion": intencion,
                    "motivo": (
                        plan_original.mensaje_usuario
                    )
                })

                continue

            datos = plan_original.model_dump(
                mode="json"
            )

            firma = self.firma_prediccion(
                datos["argumentos"]
            )

            # Detectar el mismo partido identificado
            # mediante distintos argumentos.

            if firma in firmas:

                resultado["duplicados"] += 1

                resultado["incidencias"].append({
                    "indice": indice,
                    "estado": "duplicado",
                    "intencion": intencion,
                    "motivo": (
                        "El encuentro ya fue identificado "
                        "dentro de esta solicitud."
                    )
                })

                continue

            firmas.add(firma)

            resultado["planes"].append({
                "indice": indice,
                "plan": datos
            })

            resultado["resueltos"] += 1

        # ----------------------------------------------------
        # VERIFICAR COBERTURA DE RESOLUCIÓN
        # ----------------------------------------------------

        contabilizados = (
            resultado["resueltos"]
            + resultado["bloqueados"]
            + resultado["duplicados"]
        )

        if contabilizados != resultado["solicitados"]:

            raise RuntimeError(
                "La resolución no contabilizó "
                "todos los encuentros solicitados."
            )

        if resultado["resueltos"] == 0:

            resultado["estado"] = "bloqueado"

        elif resultado["bloqueados"] > 0:

            resultado["estado"] = "parcial"

        elif resultado["duplicados"] > 0:

            resultado["estado"] = "parcial"

        else:

            resultado["estado"] = "exitoso"

        resultado["mensaje"] = (
            f"Encuentros solicitados: "
            f"{resultado['solicitados']}. "
            f"Resueltos: {resultado['resueltos']}. "
            f"Bloqueados: {resultado['bloqueados']}. "
            f"Duplicados: {resultado['duplicados']}."
        )

        return resultado
