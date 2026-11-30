
import sys
import json

from pathlib import Path


RUTA_BACKEND = Path(__file__).resolve().parents[1]
RUTA_PROYECTO = RUTA_BACKEND.parent.parent / "PROYECTO"

sys.path.insert(0, str(RUTA_BACKEND))

from app.services.resolvedor_encuentros import ResolvedorEncuentros


resolver = ResolvedorEncuentros(RUTA_PROYECTO)

resolver.inicializar()

# Fecha fija para que las pruebas sean reproducibles.
AHORA = "2026-11-29T00:00:00Z"

print("=" * 65)
print("VALIDACIÓN DEL RESOLVEDOR DE ENCUENTROS")
print("=" * 65)

print("Histórico Test:", len(resolver.historico))
print("Calendario:", len(resolver.calendario))


# ============================================================
# 1. ENCUENTRO HISTÓRICO POR EQUIPOS Y FECHA
# ============================================================

historico = resolver.resolver_historico(
    local_id=40,
    visitante_id=2,
    fecha_objetivo="2025-09-16"
)


# ============================================================
# 2. ENCUENTRO FUTURO SIN HORA EXACTA
# ============================================================

futuro = resolver.resolver_futuro(
    local_id=42,
    visitante_id=13,
    fecha_objetivo="2026-12-08",
    ahora=AHORA
)


# ============================================================
# 3. ENCUENTRO FUTURO POR IDENTIFICADOR
# ============================================================

por_id = resolver.resolver_futuro(
    match_id=5091428,
    ahora=AHORA
)


# ============================================================
# 4. SEGUNDO ENCUENTRO FUTURO
# ============================================================

segundo = resolver.resolver_futuro(
    local_id=2,
    visitante_id=53,
    fecha_objetivo="2026-12-09",
    ahora=AHORA
)


# ============================================================
# 5. ENCUENTRO NO LOCALIZADO
# ============================================================

inexistente = resolver.resolver_futuro(
    local_id=53,
    visitante_id=13,
    fecha_objetivo="2026-12-25",
    ahora=AHORA
)


# ============================================================
# 6. IDENTIFICADOR INCOMPATIBLE
# ============================================================

incompatible = resolver.resolver_futuro(
    match_id=5091428,
    local_id=2,
    ahora=AHORA
)


# ============================================================
# 7. HORA EXPLÍCITA INCORRECTA
# ============================================================

hora_incorrecta = resolver.resolver_futuro(
    local_id=42,
    visitante_id=13,
    fecha_objetivo="2026-12-08T00:00:00Z",
    precision="exacta",
    ahora=AHORA
)


# ============================================================
# 8. ENCUENTRO QUE YA NO ES FUTURO
# ============================================================

pasado = resolver.resolver_futuro(
    match_id=5091428,
    ahora="2026-12-10T00:00:00Z"
)


resultados = {
    "Histórico": historico,
    "Futuro por día": futuro,
    "Futuro por ID": por_id,
    "Segundo encuentro": segundo,
    "Encuentro inexistente": inexistente,
    "ID incompatible": incompatible,
    "Hora incorrecta": hora_incorrecta,
    "Encuentro pasado": pasado
}

for nombre, resultado in resultados.items():

    print("\n" + "=" * 65)
    print(nombre.upper())
    print("=" * 65)

    print(json.dumps(
        resultado,
        indent=2,
        ensure_ascii=False
    ))


# ============================================================
# 9. CONTROLES
# ============================================================

controles = {

    "Histórico resuelto correctamente":
        historico.get("argumentos") == {
            "modalidad": "historica",
            "match_id": 2938
        },

    "Futuro resuelto por día":
        futuro.get("estado") == "exitoso",

    "Identificador futuro correcto":
        (futuro.get("argumentos") or {}).get("match_id")
        == 5091428,

    "Hora exacta recuperada":
        (futuro.get("argumentos") or {}).get("fecha_objetivo")
        == "2026-12-08T20:00:00+00:00",

    "Resolución consistente por ID":
        por_id.get("estado") == "exitoso"
        and por_id.get("argumentos") == futuro.get("argumentos"),

    "Segundo encuentro identificado":
        (segundo.get("argumentos") or {}).get("match_id")
        == 5159278,

    "Abstención ante encuentro inexistente":
        inexistente["estado"] == "bloqueado",

    "Rechazo de identificador incompatible":
        incompatible["estado"] == "bloqueado",

    "Respeto de hora explícita":
        hora_incorrecta["estado"] == "bloqueado",

    "Rechazo de encuentro pasado":
        pasado["estado"] == "bloqueado"
}

print("\n" + "=" * 65)
print("CONTROLES DEL RESOLVEDOR")
print("=" * 65)

for nombre, correcto in controles.items():

    print(
        "[OK]" if correcto else "[FALLO]",
        nombre
    )

print(
    "\nControles superados:",
    sum(controles.values()),
    "/",
    len(controles)
)

if not all(controles.values()):
    raise RuntimeError("Existen controles pendientes.")

print("\n[OK] Resolvedor validado.")
