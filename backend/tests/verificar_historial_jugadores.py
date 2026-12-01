from copy import deepcopy

from app.services.historial_web import recuperar_historial_web


pregunta = "Probabilidad de marcar de Harry Kane"

resultado = {
    "estado": "experimental",
    "respuesta": "Prediccion experimental de Harry Kane",
    "autorizado": False,
    "produccion_autorizada": False,
    "modifica_probabilidades_1x2": False,
    "consulta_resuelta": pregunta,
    "traza_langgraph": [
        "memoria",
        "supervisor",
        "jugadores",
        "respuesta",
        "storytelling",
        "persistir"
    ],
    "resultado_predictivo_jugadores": {
        "modelo_probabilidad": "RandomForest",
        "modelo_conteo": "RandomForestConteo",
        "corte": "2026-11-01T00:00:00+00:00",
        "resultados": [
            {
                "player": 733,
                "jugador": "Harry Kane",
                "equipo": "Bayern Munich",
                "probabilidad_marcar_condicional": 0.5189277124,
                "goles_esperados_condicional": 0.7597997098,
                "prev_matches": 16
            }
        ],
        "limitaciones": [
            "Condicional a participar"
        ]
    }
}

sesion = {
    "session_id": "sesion-prueba",
    "mensajes": [
        {
            "role": "user",
            "content": pregunta
        },
        {
            "role": "assistant",
            "content": resultado["respuesta"]
        }
    ],
    "evidencias_auditadas_09": [
        {
            "pregunta": pregunta,
            "indice_mensaje": 1,
            "resultado": resultado
        }
    ]
}

print("=" * 65)
print("VALIDACION DEL HISTORIAL PREDICTIVO DE JUGADORES")
print("=" * 65)

original = deepcopy(sesion)

# PRUEBA 1: recuperar resultado experimental.

historial = recuperar_historial_web(sesion)

mensaje = historial["mensajes"][1]

assert (
    mensaje["resultadoPredictivoJugadores"]
    == resultado["resultado_predictivo_jugadores"]
)

print("[OK] P01 - Resultado predictivo recuperado")

# PRUEBA 2: no modificar la memoria original.

assert sesion == original

print("[OK] P02 - Memoria original intacta")

# PRUEBA 3: rechazar autorizacion de produccion.

alterada = deepcopy(sesion)

alterada["evidencias_auditadas_09"][0]["resultado"][
    "produccion_autorizada"
] = True

historial = recuperar_historial_web(alterada)

assert (
    "resultadoPredictivoJugadores"
    not in historial["mensajes"][1]
)

print("[OK] P03 - Restriccion experimental preservada")

# PRUEBA 4: rechazar evidencia de otro turno.

alterada = deepcopy(sesion)

alterada["evidencias_auditadas_09"][0][
    "pregunta"
] = "Otra pregunta"

historial = recuperar_historial_web(alterada)

assert (
    "resultadoPredictivoJugadores"
    not in historial["mensajes"][1]
)

print("[OK] P04 - Evidencia ajena rechazada")

# PRUEBA 5: impedir que jugadores modifiquen el 1X2.

alterada = deepcopy(sesion)

alterada["evidencias_auditadas_09"][0]["resultado"][
    "modifica_probabilidades_1x2"
] = True

historial = recuperar_historial_web(alterada)

assert (
    "resultadoPredictivoJugadores"
    not in historial["mensajes"][1]
)

print("[OK] P05 - Independencia del predictor 1X2")

# PRUEBA 6: rechazar evidencias duplicadas.

alterada = deepcopy(sesion)

alterada["evidencias_auditadas_09"].append(
    deepcopy(alterada["evidencias_auditadas_09"][0])
)

historial = recuperar_historial_web(alterada)

assert (
    "resultadoPredictivoJugadores"
    not in historial["mensajes"][1]
)

print("[OK] P06 - Evidencia duplicada rechazada")

print("\n[OK] 6/6 CONTROLES SUPERADOS")