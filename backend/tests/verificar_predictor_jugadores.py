from pathlib import Path

from app.services.consultas_jugadores import ConsultasJugadores
from app.services.predictor_jugadores import PredictorJugadores


RAIZ = Path.home() / "ADML2026" / "PROYECTO"

motor = ConsultasJugadores(RAIZ / "datos")

predictor = PredictorJugadores(RAIZ, motor)

print("=" * 65)
print("VALIDACION DEL PREDICTOR EXPERIMENTAL DE JUGADORES")
print("=" * 65)

print("[OK] Modelo y ranking verificados")
print("Jugadores disponibles:", len(predictor.ranking))
print("Jugadores excluidos:", predictor.excluidos)

print("\nPRUEBA 1 - RANKING GENERAL")

top = predictor.ranking_general(10)

assert len(top) == 10

print(predictor.respuesta(top)["respuesta"])

print("\nPRUEBA 2 - CONSULTA INDIVIDUAL")

candidatos = motor.resolver("Harry Kane")

assert len(candidatos) == 1

filas = predictor.consultar_id(
    candidatos[0]["player_id"]
)

assert len(filas) == 1

print(predictor.respuesta(filas)["respuesta"])

print("\nPRUEBA 3 - RANKING CHELSEA")

chelsea = predictor.ranking_equipo("Chelsea", 5)

assert chelsea

print(predictor.respuesta(chelsea)["respuesta"])

print("\nPRUEBA 4 - RANKING PSG")

psg = predictor.ranking_equipo("Paris Saint-Germain", 5)

assert psg

print(predictor.respuesta(psg)["respuesta"])

print("\nPRUEBA 5 - IDENTIDAD INEXISTENTE")

assert predictor.consultar_id(-1) == []

print("[OK] Identidad inexistente rechazada")

print("\nPRUEBA 6 - CONTROL DE AUTORIZACION")

resultado = predictor.respuesta(top)

assert resultado["autorizado"] is False
assert resultado["produccion_autorizada"] is False
assert resultado["modifica_probabilidades_1x2"] is False

print("[OK] Restricciones experimentales respetadas")

print("\n[OK] 6/6 PRUEBAS SUPERADAS")