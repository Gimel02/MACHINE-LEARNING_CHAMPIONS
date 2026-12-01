from copy import deepcopy

from app.services.storyteller import (
    Storyteller,
    validar_narrativa
)

from app.services.storyteller_jugadores import (
    construir_evidencias_jugadores
)


resultado = {
    "estado": "experimental",
    "autorizado": False,
    "produccion_autorizada": False,
    "modifica_probabilidades_1x2": False,
    "respuesta": "Tabla experimental original",
    "resultado_predictivo_jugadores": {
        "resultados": [
            {
                "player": 733,
                "jugador": "Harry Kane",
                "equipo": "Bayern Munich",
                "probabilidad_marcar_condicional": 0.5189277,
                "goles_esperados_condicional": 0.7597997,
                "prev_matches": 16
            },
            {
                "player": 1675,
                "jugador": "Kylian Mbappe",
                "equipo": "Real Madrid",
                "probabilidad_marcar_condicional": 0.5150058,
                "goles_esperados_condicional": 0.7879489,
                "prev_matches": 14
            }
        ]
    }
}


print("=" * 65)
print("VALIDACION DEL STORYTELLING DE JUGADORES")
print("=" * 65)

hechos = construir_evidencias_jugadores(resultado)

assert hechos
print("[OK] P01 - Evidencias generadas")

assert any(
    "51.89%" in texto
    for texto in hechos.values()
)
print("[OK] P02 - Probabilidad preservada")

assert any(
    "0.788" in texto
    for texto in hechos.values()
)
print("[OK] P03 - Goles esperados preservados")

assert any(
    "Harry Kane presenta la mayor probabilidad" in texto
    for texto in hechos.values()
)
print("[OK] P04 - Lider de probabilidad correcto")

assert any(
    "Kylian Mbappe presenta la mayor cantidad" in texto
    for texto in hechos.values()
)
print("[OK] P05 - Lider de goles esperados correcto")

alterado = deepcopy(resultado)
alterado["produccion_autorizada"] = True

assert construir_evidencias_jugadores(alterado) == {}
print("[OK] P06 - Autorizacion indebida rechazada")

alterado = deepcopy(resultado)

alterado["resultado_predictivo_jugadores"][
    "resultados"
][0]["probabilidad_marcar_condicional"] = 1.5

assert construir_evidencias_jugadores(alterado) == {}
print("[OK] P07 - Probabilidad invalida rechazada")

try:

    validar_narrativa({
        "secuencia": [{
            "evidencia": "E999",
            "conector": "inicio"
        }]
    }, hechos)

except ValueError:

    print("[OK] P08 - Evidencia inventada rechazada")

else:

    raise AssertionError("Se acepto evidencia inexistente")


class LLMSimulado:

    def consultar_llm(self, **kwargs):

        return {
            "secuencia": [{
                "evidencia": "E1",
                "conector": "inicio"
            }]
        }


original = deepcopy(resultado)

narrador = Storyteller(LLMSimulado())

salida = narrador.complementar(
    "Compara Harry Kane y Mbappe",
    resultado
)

assert salida["storytelling"]["estado"] == "validado"

assert "51.89%" in salida["respuesta"]

assert "Tabla experimental original" in salida["respuesta"]

print("[OK] P09 - Storytelling integrado")


assert salida["estado"] == "experimental"
assert salida["autorizado"] is False
assert salida["produccion_autorizada"] is False
assert salida["modifica_probabilidades_1x2"] is False
assert resultado == original

print("[OK] P10 - Restricciones y datos originales intactos")


class LLMInvalido:

    def consultar_llm(self, **kwargs):

        return {
            "secuencia": [{
                "evidencia": "E999",
                "conector": "inicio"
            }]
        }


salida = Storyteller(LLMInvalido()).complementar(
    "Consulta experimental",
    resultado
)

assert salida["storytelling"]["estado"] == "respaldo"
assert salida["respuesta"] == resultado["respuesta"]

print("[OK] P11 - Respaldo ante fallo del LLM")

print("\n[OK] 11/11 CONTROLES SUPERADOS")