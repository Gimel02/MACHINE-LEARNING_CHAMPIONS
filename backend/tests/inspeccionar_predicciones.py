from pathlib import Path

import pandas as pd


RUTA_PROYECTO = (
    Path(__file__).resolve().parents[2].parent
    / "PROYECTO"
)

RUTA_SUPERVISADO = (
    RUTA_PROYECTO
    / "datos"
    / "control"
    / "aprendizaje_supervisado"
)

RUTA_CARACTERISTICAS = (
    RUTA_PROYECTO
    / "datos"
    / "caracteristicas"
    / "supervisado"
)


archivos = {
    "TEST BASE":
        RUTA_CARACTERISTICAS / "test_base.parquet",

    "PREDICCIONES TEST":
        RUTA_SUPERVISADO / "predicciones_test.parquet",

    "EXPLICACIONES TEST":
        RUTA_SUPERVISADO / "explicaciones_test.parquet",
}


for nombre, ruta in archivos.items():

    print("\n" + "=" * 65)
    print(nombre)
    print("=" * 65)

    if not ruta.is_file():

        print("[FALLO] Archivo no encontrado:", ruta)
        continue

    df = pd.read_parquet(ruta)

    print("Registros:", len(df))
    print("Columnas:", len(df.columns))

    print("\nNOMBRES DE COLUMNAS")

    for columna in df.columns:
        print(" -", columna)

    print("\nPRIMER REGISTRO")

    print(
        df.head(1).T.to_string()
    )


print("\n[OK] Inspección finalizada.")