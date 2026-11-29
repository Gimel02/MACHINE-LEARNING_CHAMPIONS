import sys
import inspect
from pathlib import Path

RUTA_APLICACION = Path(__file__).resolve().parents[2]

RUTA_PROYECTO = (
    RUTA_APLICACION.parent / "PROYECTO"
).resolve()

sys.path.insert(
    0,
    str(RUTA_PROYECTO / "src")
)

print("=" * 65)
print("VERIFICACIÓN DEL MOTOR LANGGRAPH")
print("=" * 65)

import langgraph
import langchain
import motor_integracion as motor

print("[OK] LangGraph importado")
print("[OK] LangChain importado")
print("[OK] Motor de integración importado")

print("\nFUNCIONES PÚBLICAS")

for nombre in ["crear_motor", "consultar"]:

    funcion = getattr(motor, nombre)

    print(
        nombre,
        inspect.signature(funcion)
    )

print("\n[OK] Motor disponible fuera de Jupyter.")