"""Callbacks extraídos de Notebook 09. Inicializar una vez por proceso.
Alcance experimental: no autoriza producción no supervisada ni código arbitrario.
"""
import ast, json, hashlib, subprocess, time, re, unicodedata, uuid
from pathlib import Path
from typing import Literal
import pandas as pd
import duckdb
import requests
from pydantic import BaseModel, ConfigDict, Field, field_validator
from langchain_ollama import ChatOllama
from langchain_core.messages import SystemMessage, HumanMessage


def calcular_sha256_09(ruta):
    return hashlib.sha256(Path(ruta).read_bytes()).hexdigest()


class SolicitudMotor09(BaseModel):

    model_config = ConfigDict(
        extra="forbid"
    )

    consulta_id: str = Field(
        default_factory=lambda: str(uuid.uuid4())
    )

    sesion_id: str = Field(
        default_factory=lambda: str(uuid.uuid4())
    )

    pregunta: str = Field(
        min_length=3,
        max_length=10000
    )

    contexto: dict = Field(
        default_factory=dict
    )

    @field_validator("pregunta")
    @classmethod
    def validar_pregunta(cls, valor):

        valor = valor.strip()

        if len(valor) < 3:

            raise ValueError(
                "La consulta es demasiado corta."
            )

        return valor

CODIGO_MOTOR_NS_09 = r'''
import sys
import json
import pandas as pd

from pathlib import Path

entrada = json.load(sys.stdin)

raiz = Path(entrada["ruta_proyecto"])

sys.path.insert(0, str(raiz / "src"))

from inferencia_no_supervisada import MotorNoSupervisado

motor = MotorNoSupervisado(raiz)

catalogo = motor.obtener_herramientas()


# Ejecución individual de herramientas

if entrada["operacion"] == "herramienta":

    resultado = motor.ejecutar_herramienta(
        entrada["nombre"],
        entrada["argumentos"]
    )

    print(json.dumps(
        resultado,
        ensure_ascii=False,
        allow_nan=False
    ))

    sys.exit(0)


# Recuperar observaciones históricas

df_test = pd.read_parquet(
    raiz
    / "datos"
    / "caracteristicas"
    / "no_supervisado"
    / "test_no_supervisado.parquet"
)

columnas = sorted(
    set().union(
        *motor.columnas_espacios.values()
    ) | {"hist_partidos_validos"}
)

observacion = None
caracteristicas = None

for _, fila in df_test.iterrows():

    candidata = {
        columna: (
            float(fila[columna])
            if pd.notna(fila[columna])
            else None
        )
        for columna in columnas
    }

    elegibilidad = motor.validar_elegibilidad(
        candidata
    )

    if elegibilidad["elegible"]:

        observacion = fila
        caracteristicas = candidata
        break

if observacion is None:

    raise ValueError(
        "No se encontró una observación elegible."
    )


# 3. Ejecutar seis modelos de agrupamiento

perfiles = []

for experimento in [
    "A_basico",
    "B_dinamico",
    "C_avanzado"
]:

    for modalidad in [
        "rigida",
        "probabilistica"
    ]:

        respuesta = motor.ejecutar_herramienta(

            "consultar_perfil_deportivo",

            {
                "experimento": experimento,
                "modalidad": modalidad,
                "caracteristicas": caracteristicas
            }
        )

        assert respuesta["estado"] == "EVALUADO"

        perfiles.append(respuesta)


# 4. Ejecutar cuatro detectores de anomalías

anomalias = []

for experimento in [
    "B_dinamico",
    "C_avanzado"
]:

    respuesta = motor.ejecutar_herramienta(

        "consultar_anomalias_deportivas",

        {
            "experimento": experimento,
            "caracteristicas": caracteristicas
        }
    )

    assert respuesta["estado"] == "EVALUADO"

    anomalias.append(respuesta)


# 5. Recuperar transiciones y evidencias

transiciones = []
evidencias = []

for perfil in perfiles:

    transiciones.append(

        motor.ejecutar_herramienta(

            "consultar_transicion_perfiles",

            {
                "modelo": perfil["modelo"],
                "perfil_origen": perfil["perfil_id"],
                "pasos": 1
            }
        )
    )

    evidencias.append(

        motor.ejecutar_herramienta(

            "consultar_evidencia_perfiles",

            {
                "modelo": perfil["modelo"],
                "perfil_id": perfil["perfil_id"]
            }
        )
    )


# 6. Comprobar abstención ante datos insuficientes

caracteristicas_insuficientes = (
    caracteristicas.copy()
)

caracteristicas_insuficientes[
    "hist_partidos_validos"
] = 2

abstencion = motor.ejecutar_herramienta(

    "consultar_perfil_deportivo",

    {
        "experimento": "A_basico",
        "modalidad": "probabilistica",
        "caracteristicas":
            caracteristicas_insuficientes
    }
)


# 7. Rechazar herramientas desconocidas

herramienta_invalida_rechazada = False

try:

    motor.ejecutar_herramienta(
        "herramienta_inexistente",
        {}
    )

except ValueError:

    herramienta_invalida_rechazada = True


# 8. Consolidar respuesta interoperable

print(json.dumps({

    "integridad": motor.verificar_integridad(),

    "modelos_clustering": len(
        motor.modelos_clustering
    ),

    "detectores": len(
        motor.modelos_anomalias
    ),

    "catalogo": catalogo,

    "observacion": {
        "match_id": int(observacion["match_id"]),
        "team_id": int(observacion["team_id"]),
        "fecha": str(observacion["fecha_partido"])
    },

    "caracteristicas": caracteristicas,

    "perfiles": perfiles,

    "anomalias": anomalias,

    "transiciones": transiciones,

    "evidencias": evidencias,

    "abstencion": abstencion,

    "herramienta_invalida_rechazada":
        herramienta_invalida_rechazada,

    "spark_importado":
        "pyspark" in sys.modules,

    "ipython_importado":
        "IPython" in sys.modules

}, ensure_ascii=False, allow_nan=False))
'''


# 9. Crear ejecutor reutilizable desde el motor

def ejecutar_motor_ns_09(
    operacion="validacion",
    nombre=None,
    argumentos=None
):

    if calcular_sha256_09(
        RUTA_MODULO_NO_SUPERVISADO_09
    ) != manifiesto_no_supervisado_09[
        "modulo_sha256"
    ]:

        raise RuntimeError(
            "El módulo de inferencia fue alterado."
        )

    if calcular_sha256_09(
        RUTA_MANIFIESTO_NO_SUPERVISADO_09
    ) != SHA_MANIFIESTO_NO_SUPERVISADO_09:

        raise RuntimeError(
            "El manifiesto no supervisado fue alterado."
        )

    entrada = {

        "ruta_proyecto": str(RAIZ),

        "operacion": operacion,

        "nombre": nombre,

        "argumentos": argumentos or {}

    }

    proceso = subprocess.run(

        [
            str(PYTHON_SUPERVISADO_09),
            "-c",
            CODIGO_MOTOR_NS_09
        ],

        input=json.dumps(
            entrada,
            ensure_ascii=False,
            allow_nan=False
        ),

        cwd=str(RAIZ),

        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=180

    )

    if proceso.returncode != 0:

        print(proceso.stderr)

        raise RuntimeError(
            "Falló la ejecución independiente "
            "del motor no supervisado."
        )

    return json.loads(proceso.stdout.strip())


def ejecutar_herramienta_ns_09(
    nombre,
    argumentos
):

    nombres_autorizados = {

        herramienta["nombre"]

        for herramienta in herramientas_ns_09
    }

    if nombre not in nombres_autorizados:

        raise ValueError(
            "Herramienta no reconocida."
        )

    resultado = ejecutar_motor_ns_09(
        operacion="herramienta",
        nombre=nombre,
        argumentos=argumentos
    )

    if resultado.get(
        "modifica_probabilidades_1x2"
    ) is not False:

        raise RuntimeError(
            "Restricción predictiva incumplida."
        )

    if resultado.get(
        "produccion_autorizada"
    ) is not False:

        raise RuntimeError(
            "Autorización de producción inesperada."
        )

    return resultado


def normalizar_texto_programador_09(texto):

    texto = unicodedata.normalize(
        "NFKD",
        texto.lower()
    )

    return "".join(
        caracter
        for caracter in texto
        if not unicodedata.combining(caracter)
    )


def seleccionar_fuentes_programador_09(
    pregunta,
    max_tablas=3,
    max_caracteres=6000
):

    texto = normalizar_texto_programador_09(
        pregunta
    )

    terminos = set(
        re.findall(r"[a-z0-9]+", texto)
    )

    palabras_vacias = {
        "para", "como", "sobre", "entre",
        "genera", "codigo", "obtener",
        "calcular", "utilizando", "datos",
        "tabla", "una", "los", "las",
        "del", "por", "con", "que",
        "cantidad", "mayor", "promedio"
    }

    terminos = {
        termino
        for termino in terminos
        if len(termino) >= 3
        and termino not in palabras_vacias
    }

    equivalencias = {

        "gol": [
            "gol", "goles", "goles_favor_90"
        ],

        "equipo": [
            "equipo", "team", "team_id"
        ],

        "temporada": [
            "temporada", "season"
        ],

        "partido": [
            "partido", "match"
        ],

        "jugador": [
            "jugador", "player"
        ],

        "victoria": [
            "victoria", "puntos", "resultado"
        ],

        "empate": [
            "empate", "resultado"
        ],

        "derrota": [
            "derrota", "resultado"
        ],

        "lesion": [
            "lesion", "injury"
        ],

        "disparo": [
            "disparo", "shot"
        ]
    }

    for concepto, sinonimos in equivalencias.items():

        if concepto in texto:

            terminos.update(sinonimos)

    puntuaciones = []

    for tabla, columnas in (
        catalogo_programador_09.items()
    ):

        nombre = normalizar_texto_programador_09(
            tabla
        )

        contenido = (
            normalizar_texto_programador_09(
                " ".join(columnas)
            )
        )

        puntuacion = sum(
            5 * int(termino in nombre)
            + int(termino in contenido)
            for termino in terminos
        )

        if (
            tabla == "analitico.equipos_por_partido"
            and "gol" in texto
            and (
                "equipo" in texto
                or "temporada" in texto
            )
        ):

            puntuacion += 15

        if puntuacion > 0:

            puntuaciones.append(
                (tabla, puntuacion)
            )

    puntuaciones.sort(
        key=lambda elemento: (
            -elemento[1],
            elemento[0]
        )
    )

    seleccion = {}

    for tabla, puntuacion in puntuaciones:

        if len(seleccion) >= max_tablas:
            break

        candidata = {
            **seleccion,
            tabla: catalogo_programador_09[tabla]
        }

        if len(json.dumps(
            candidata,
            ensure_ascii=False
        )) <= max_caracteres:

            seleccion = candidata

    return seleccion


# 4. Recuperar fuentes directamente desde el AST

def extraer_fuentes_codigo_09(codigo):

    arbol = ast.parse(codigo)

    fuentes = set()

    for nodo in ast.walk(arbol):

        if (
            isinstance(nodo, ast.Subscript)
            and isinstance(nodo.value, ast.Name)
            and nodo.value.id == "datos"
        ):

            if (
                not isinstance(
                    nodo.slice,
                    ast.Constant
                )
                or not isinstance(
                    nodo.slice.value,
                    str
                )
            ):

                raise ValueError(
                    "El acceso a fuentes debe utilizar "
                    "nombres literales."
                )

            fuentes.add(nodo.slice.value)

    return sorted(fuentes)


def contiene_resultado_09(codigo):

    arbol = ast.parse(codigo)

    return any(
        isinstance(nodo, ast.Name)
        and nodo.id == "resultado"
        and isinstance(nodo.ctx, ast.Store)
        for nodo in ast.walk(arbol)
    )


# 5. Contrato simplificado para el LLM

class PropuestaCodigoLLM09(BaseModel):

    model_config = ConfigDict(extra="forbid")

    decision: Literal[
        "generar",
        "aclarar",
        "fuera_alcance"
    ]

    objetivo: str

    codigo: str

    biblioteca: Literal[
        "pandas",
        "polars",
        "ninguna"
    ]

    tipo_resultado: Literal[
        "tabla",
        "escalar",
        "ninguno"
    ]

    visualizacion_recomendada: Literal[
        "barras",
        "lineas",
        "histograma",
        "dispersion",
        "ninguna"
    ]

    justificacion: str


# Contrato definitivo del motor

class PlanCodigo09(PropuestaCodigoLLM09):

    fuentes: list[str]

    operaciones: list[str] = Field(
        default_factory=list
    )

    limitaciones: list[str] = Field(
        default_factory=list
    )



PROMPT_CODIGO_DIRECTO_09 = """
Eres un programador Python especializado en
análisis histórico de UEFA Champions League.

Responde exclusivamente con código Python válido.

Si la solicitud está fuera del dominio deportivo,
responde exactamente:
FUERA_ALCANCE

Si falta información necesaria, responde:
ACLARAR

Reglas del código:

- Pandas está disponible como pd.
- Polars está disponible como pl.
- Las tablas están disponibles en datos.
- Usa únicamente las tablas y columnas proporcionadas.
- Accede a las tablas con datos["esquema.tabla"].
- Trabaja sobre copias.
- Asigna el resultado final a resultado.
- Devuelve un DataFrame o valor escalar.
- No devuelvas Series: conviértelas a DataFrame.
- Los cero goles son valores válidos.
- Para goles válidos utiliza dropna, no filtres goles > 0.
- Agrupa equipos por team_id y nombre_equipo.
- No utilices query ni eval.
- No utilices import, open, exec, os o subprocess.
- No accedas a archivos, internet o APIs.
- No entrenes modelos ni generes pronósticos.
- No utilices XGBoost.
- Utiliza saltos de línea reales.
- No devuelvas JSON ni explicaciones.
- No escapes las comillas innecesariamente.

El código será validado antes de ejecutarse.
"""


# 3. Limpiar formato de respuesta

def limpiar_codigo_directo_09(texto):

    texto = texto.strip()

    coincidencia = re.fullmatch(
        r"```(?:python|py)?\s*\n(.*?)\n?```",
        texto,
        flags=re.DOTALL | re.IGNORECASE
    )

    if coincidencia:
        texto = coincidencia.group(1).strip()

    # No modificar código que ya es válido.

    try:

        ast.parse(texto)

        return texto

    except SyntaxError:

        pass

    # Recuperar código devuelto como cadena JSON.

    try:

        decodificado = json.loads(texto)

        if isinstance(decodificado, str):

            ast.parse(decodificado)

            return decodificado.strip()

    except (ValueError, SyntaxError):

        pass

    # No realizar reemplazos indiscriminados
    # de comillas o caracteres escapados.

    return texto


# 4. Sustituir función de generación


# PROGRAMADOR_LLM_CENTRAL_V1
from app.services.adaptador_programador import generar_codigo_central

def generar_codigo_analitico_09(
    pregunta,
    max_intentos=3
):

    solicitud = SolicitudMotor09(
        pregunta=pregunta
    )

    inicio = time.perf_counter()

    seleccion = seleccionar_fuentes_programador_09(
        solicitud.pregunta
    )

    caracteres = len(
        json.dumps(
            seleccion,
            ensure_ascii=False
        )
    )

    errores = []
    respuestas_originales = []

    for intento in range(1, max_intentos + 1):

        try:

            respuesta = generar_codigo_central([

                SystemMessage(
                    content=PROMPT_CODIGO_DIRECTO_09
                ),

                HumanMessage(
                    content=json.dumps({

                        "pregunta": solicitud.pregunta,

                        "catalogo": seleccion,

                        "correccion": (
                            errores[-1][:500]
                            if errores else ""
                        )

                    }, ensure_ascii=False)
                )

            ])

            texto = respuesta.content

            if not isinstance(texto, str):
                raise ValueError(
                    "Respuesta no textual."
                )

            respuestas_originales.append(texto)

            codigo = limpiar_codigo_directo_09(
                texto
            )

            fuentes = []

            # Identificar abstenciones

            if codigo.strip().upper() == "FUERA_ALCANCE":

                decision = "fuera_alcance"
                biblioteca = "ninguna"
                tipo_resultado = "ninguno"
                codigo = ""

            elif codigo.strip().upper() == "ACLARAR":

                decision = "aclarar"
                biblioteca = "ninguna"
                tipo_resultado = "ninguno"
                codigo = ""

            else:

                decision = "generar"

                if not codigo:
                    raise ValueError("Código vacío.")

                arbol = ast.parse(codigo)

                fuentes = extraer_fuentes_codigo_09(
                    codigo
                )

                if not fuentes:

                    raise ValueError(
                        "Utiliza datos con nombres "
                        "literales de tablas."
                    )

                if not set(fuentes).issubset(seleccion):

                    raise ValueError(
                        "Fuente no autorizada."
                    )

                if not contiene_resultado_09(codigo):

                    raise ValueError(
                        "Falta asignar resultado."
                    )

                # Comprobaciones preliminares.
                # No constituyen un sandbox.

                for nodo in ast.walk(arbol):

                    if isinstance(
                        nodo,
                        (ast.Import, ast.ImportFrom)
                    ):

                        raise ValueError(
                            "Importaciones no permitidas."
                        )

                    if isinstance(nodo, ast.Attribute):

                        if nodo.attr in {
                            "query", "eval"
                        }:

                            raise ValueError(
                                f"Operación no permitida: "
                                f"{nodo.attr}"
                            )

                # CORRECCION_WEB_V1

                validar_codigo_restringido_09(
                    codigo,
                    list(seleccion)
                )

                if any(
                    not isinstance(n, ast.Assign)
                    or len(n.targets) != 1
                    or not isinstance(n.targets[0], ast.Name)
                    or n.targets[0].id in {"datos", "pd", "pl"}
                    for n in arbol.body
                ):

                    raise ValueError(
                        "Utiliza asignaciones simples "
                        "a variables no reservadas."
                    )

                nombres = {

                    nodo.id

                    for nodo in ast.walk(arbol)

                    if isinstance(nodo, ast.Name)

                }

                biblioteca = (
                    "polars" if "pl" in nombres
                    else "pandas"
                )

                # Tipo y visualización pendientes
                # de comprobar tras la ejecución.

                tipo_resultado = "ninguno"

            plan = PlanCodigo09(

                decision=decision,

                objetivo=solicitud.pregunta,

                codigo=codigo,

                biblioteca=biblioteca,

                tipo_resultado=tipo_resultado,

                visualizacion_recomendada="ninguna",

                justificacion=(
                    "Propuesta generada por el LLM. "
                    "Pendiente de comprobación."
                ),

                fuentes=fuentes,

                operaciones=[],

                limitaciones=[
                    "Tipo de resultado, seguridad y "
                    "exactitud pendientes de ejecución "
                    "controlada."
                ] if decision == "generar" else []

            )

            metadatos = (
                respuesta.usage_metadata or {}
            )

            return {

                "estado": "plan_generado",

                "consulta_id": solicitud.consulta_id,

                "pregunta": solicitud.pregunta,

                "modelo_llm": respuesta.modelo_llm,

                "plan": plan.model_dump(mode="json"),

                "fuentes_seleccionadas": list(seleccion),

                "fuentes_extraidas_ast": fuentes,

                "caracteres_catalogo": caracteres,

                "tokens_entrada":
                    metadatos.get("input_tokens"),

                "tokens_salida":
                    metadatos.get("output_tokens"),

                "codigo_sha256": hashlib.sha256(
                    codigo.encode("utf-8")
                ).hexdigest(),

                "consultas_llm": intento,

                "tiempo_segundos":
                    time.perf_counter() - inicio,

                "errores_previos": errores,

                "respuestas_originales":
                    respuestas_originales,

                "codigo_ejecutado": False,

                "seguridad_validada": False,

                "autorizado": False

            }

        except Exception as error:

            errores.append(
                f"{type(error).__name__}: {error}"
            )

    return {

        "estado": "error",

        "pregunta": pregunta,

        "errores": errores,

        "respuestas_originales":
            respuestas_originales,

        "consultas_llm": max_intentos,

        "fuentes_seleccionadas": list(seleccion),

        "fuentes_extraidas_ast": [],

        "caracteres_catalogo": caracteres,

        "tiempo_segundos":
            time.perf_counter() - inicio,

        "codigo_ejecutado": False,

        "seguridad_validada": False,

        "autorizado": False

    }


import copy


# 1. Definir operaciones analíticas autorizadas

METODOS_PERMITIDOS_09 = {

    "copy": set(),

    "dropna": {"subset"},

    "groupby": {
        "by", "as_index", "sort", "dropna"
    },

    "agg": set(),

    "round": {"decimals"},

    "sort_values": {
        "by", "ascending"
    },

    "head": {"n"},

    "tail": {"n"},

    "reset_index": {"drop"},

    "mean": set(),

    "sum": set(),

    "count": set(),

    "min": set(),

    "max": set()

}

AGREGACIONES_PERMITIDAS_09 = {
    "mean", "sum", "count",
    "min", "max", "median", "std"
}

MAX_FILAS_EJECUCION_09 = 100000


# 2. Definir tipos analíticos admitidos

from pandas.core.groupby.generic import (
    DataFrameGroupBy,
    SeriesGroupBy
)

TIPOS_ANALITICOS_09 = (

    pd.DataFrame,
    pd.Series,
    DataFrameGroupBy,
    SeriesGroupBy

)


# 3. Validar instrucciones mediante AST

def validar_codigo_restringido_09(
    codigo,
    fuentes_autorizadas
):

    if len(codigo) > 12000:
        raise ValueError("Código demasiado extenso.")

    arbol = ast.parse(codigo)

    nodos_permitidos = (

        ast.Module,
        ast.Assign,
        ast.Name,
        ast.Load,
        ast.Store,
        ast.Constant,
        ast.Subscript,
        ast.Attribute,
        ast.Call,
        ast.keyword,
        ast.List,
        ast.Tuple,
        ast.Dict

    )

    if len(list(ast.walk(arbol))) > 300:

        raise ValueError(
            "Complejidad máxima superada."
        )

    for nodo in ast.walk(arbol):

        if not isinstance(
            nodo,
            nodos_permitidos
        ):

            raise ValueError(
                f"Instrucción no autorizada: "
                f"{type(nodo).__name__}"
            )

        if isinstance(nodo, ast.Name):

            if nodo.id.startswith("_"):

                raise ValueError(
                    "Nombre privado no autorizado."
                )

        if isinstance(nodo, ast.Attribute):

            if nodo.attr not in METODOS_PERMITIDOS_09:

                raise ValueError(
                    f"Método no autorizado: {nodo.attr}"
                )

        if isinstance(nodo, ast.Call):

            if not isinstance(
                nodo.func,
                ast.Attribute
            ):

                raise ValueError(
                    "Llamada directa no autorizada."
                )

    fuentes = extraer_fuentes_codigo_09(
        codigo
    )

    if not fuentes:

        raise ValueError(
            "No existen fuentes analíticas."
        )

    if not set(fuentes).issubset(
        fuentes_autorizadas
    ):

        raise ValueError(
            "Fuente no autorizada."
        )

    if not contiene_resultado_09(codigo):

        raise ValueError(
            "Variable resultado no encontrada."
        )

    return arbol


# 4. Recuperar datos en modo de solo lectura

def cargar_fuentes_restringidas_09(
    fuentes
):

    if calcular_sha256_09(
        RUTA_DUCKDB
    ) != sha_db_programador_09:

        raise RuntimeError(
            "La base de datos fue modificada."
        )

    datos = {}

    with duckdb.connect(
        str(RUTA_DUCKDB),
        read_only=True
    ) as conexion:

        for fuente in fuentes:

            if fuente not in catalogo_programador_09:

                raise ValueError(
                    "Fuente inexistente."
                )

            esquema, tabla = fuente.split(".", 1)

            identificador = ".".join(
                '"' + nombre.replace('"', '""') + '"'
                for nombre in [esquema, tabla]
            )

            df = conexion.execute(
                f"""
                SELECT *
                FROM {identificador}
                LIMIT {MAX_FILAS_EJECUCION_09 + 1}
                """
            ).df()

            if len(df) > MAX_FILAS_EJECUCION_09:

                raise ValueError(
                    "Fuente demasiado extensa."
                )

            datos[fuente] = df

    return datos


# 5. Interpretar expresiones sin utilizar exec ni eval

def interpretar_expresion_09(
    nodo,
    variables,
    datos
):

    if isinstance(nodo, ast.Constant):

        if type(nodo.value) not in {
            str, int, float, bool, type(None)
        }:

            raise ValueError(
                "Constante no autorizada."
            )

        return nodo.value

    if isinstance(nodo, ast.Name):

        if nodo.id not in variables:

            raise ValueError(
                f"Variable desconocida: {nodo.id}"
            )

        return variables[nodo.id]

    if isinstance(nodo, (ast.List, ast.Tuple)):

        valores = [
            interpretar_expresion_09(
                elemento, variables, datos
            )
            for elemento in nodo.elts
        ]

        return (
            valores
            if isinstance(nodo, ast.List)
            else tuple(valores)
        )

    if isinstance(nodo, ast.Dict):

        return {

            interpretar_expresion_09(
                clave, variables, datos
            ):

            interpretar_expresion_09(
                valor, variables, datos
            )

            for clave, valor
            in zip(nodo.keys, nodo.values)

        }

    if isinstance(nodo, ast.Subscript):

        clave = interpretar_expresion_09(
            nodo.slice, variables, datos
        )

        if (
            isinstance(nodo.value, ast.Name)
            and nodo.value.id == "datos"
        ):

            if not isinstance(clave, str):

                raise ValueError(
                    "Fuente inválida."
                )

            if clave not in datos:

                raise ValueError(
                    "Fuente no disponible."
                )

            return datos[clave].copy(deep=True)

        objeto = interpretar_expresion_09(
            nodo.value, variables, datos
        )

        if not isinstance(
            objeto, TIPOS_ANALITICOS_09
        ):

            raise ValueError(
                "Selección no autorizada."
            )

        if not (
            isinstance(clave, str)
            or (
                isinstance(clave, list)
                and all(
                    isinstance(c, str)
                    for c in clave
                )
            )
        ):

            raise ValueError(
                "Selección de columnas inválida."
            )

        return objeto[clave]

    if isinstance(nodo, ast.Call):

        metodo = nodo.func.attr

        objeto = interpretar_expresion_09(
            nodo.func.value,
            variables,
            datos
        )

        if not isinstance(
            objeto,
            TIPOS_ANALITICOS_09
        ):

            raise ValueError(
                "Objeto analítico no autorizado."
            )

        argumentos = [

            interpretar_expresion_09(
                argumento, variables, datos
            )

            for argumento in nodo.args

        ]

        opciones = {

            opcion.arg:

            interpretar_expresion_09(
                opcion.value,
                variables,
                datos
            )

            for opcion in nodo.keywords

        }

        if not set(opciones).issubset(
            METODOS_PERMITIDOS_09[metodo]
        ):

            raise ValueError(
                f"Argumentos no autorizados: {metodo}"
            )

        # Impedir objetos ejecutables como argumentos.

        def argumento_seguro(valor):

            if type(valor) in {
                str, int, float, bool, type(None)
            }:
                return True

            if isinstance(valor, (list, tuple)):
                return all(
                    argumento_seguro(v)
                    for v in valor
                )

            if isinstance(valor, dict):

                return all(
                    isinstance(k, str)
                    and argumento_seguro(v)
                    for k, v in valor.items()
                )

            return False

        if not all(
            argumento_seguro(v)
            for v in argumentos + list(opciones.values())
        ):

            raise ValueError(
                "Argumento analítico inválido."
            )

        # Restringir cantidad de registros solicitados.

        if metodo in {"head", "tail"}:

            cantidad = opciones.get(
                "n",
                argumentos[0] if argumentos else 5
            )

            if (
                type(cantidad) is not int
                or not 0 <= cantidad <= 1000
            ):

                raise ValueError(
                    "Cantidad de filas no autorizada."
                )

        # Restringir funciones de agregación.

        if metodo == "agg":

            if (
                len(argumentos) != 1
                or not isinstance(argumentos[0], dict)
            ):

                raise ValueError(
                    "Agregación no autorizada."
                )

            for funcion in argumentos[0].values():

                if (
                    not isinstance(funcion, str)
                    or funcion not in
                        AGREGACIONES_PERMITIDAS_09
                ):

                    raise ValueError(
                        "Función de agregación inválida."
                    )

        return getattr(
            objeto,
            metodo
        )(*argumentos, **opciones)

    raise ValueError(
        f"Expresión no autorizada: "
        f"{type(nodo).__name__}"
    )


# 6. Ejecutar una propuesta validada

def ejecutar_codigo_controlado_09(propuesta):

    inicio = time.perf_counter()

    try:

        plan = PlanCodigo09.model_validate(
            propuesta["plan"]
        )

        if plan.decision != "generar":

            raise ValueError(
                "La propuesta no solicita ejecución."
            )

        sha_codigo = hashlib.sha256(
            plan.codigo.encode("utf-8")
        ).hexdigest()

        if sha_codigo != propuesta["codigo_sha256"]:

            raise ValueError(
                "El código fue modificado."
            )

        fuentes = extraer_fuentes_codigo_09(
            plan.codigo
        )

        if fuentes != sorted(plan.fuentes):

            raise ValueError(
                "Las fuentes no coinciden."
            )

        arbol = validar_codigo_restringido_09(

            plan.codigo,

            propuesta["fuentes_seleccionadas"]

        )

        datos = cargar_fuentes_restringidas_09(
            fuentes
        )

        variables = {}

        for instruccion in arbol.body:

            if not isinstance(
                instruccion, ast.Assign
            ):

                raise ValueError(
                    "Solo se permiten asignaciones."
                )

            if (
                len(instruccion.targets) != 1
                or not isinstance(
                    instruccion.targets[0],
                    ast.Name
                )
            ):

                raise ValueError(
                    "Asignación no autorizada."
                )

            nombre = instruccion.targets[0].id

            if nombre in {"datos", "pd", "pl"}:

                raise ValueError(
                    "Variable reservada."
                )

            variables[nombre] = (
                interpretar_expresion_09(

                    instruccion.value,

                    variables,

                    datos

                )
            )

        resultado = variables["resultado"]

        if isinstance(resultado, pd.Series):

            resultado = resultado.to_frame()

        if isinstance(resultado, pd.DataFrame):

            if not isinstance(
                resultado.index,
                pd.RangeIndex
            ):

                resultado = resultado.reset_index()

            if len(resultado) > 10000:

                raise ValueError(
                    "Resultado demasiado extenso."
                )

            tipo_resultado = "tabla"

            contenido = json.loads(
                resultado.to_json(
                    orient="records",
                    date_format="iso"
                )
            )

        elif pd.api.types.is_scalar(resultado):

            tipo_resultado = "escalar"

            contenido = json.loads(
                pd.Series([resultado]).to_json(
                    orient="values"
                )
            )[0]

        else:

            raise ValueError(
                "Tipo de resultado no autorizado."
            )

        return {

            "estado": "ejecutado",

            "codigo_sha256": sha_codigo,

            "fuentes": fuentes,

            "tipo_resultado": tipo_resultado,

            "resultado": contenido,

            "codigo_ejecutado": True,

            "exactitud_auditada": False,

            "autorizado": False,

            "tiempo_segundos":
                time.perf_counter() - inicio

        }

    except Exception as error:

        return {

            "estado": "bloqueado",

            "error":
                f"{type(error).__name__}: {error}",

            "codigo_ejecutado": False,

            "exactitud_auditada": False,

            "autorizado": False

        }


def consultar_no_supervisado_autonomo_09(pregunta):

    texto = orquestador_original_09._a.normalizar_referencia_equipo_842(
        pregunta
    )

    partido = re.search(r"\bmatch[_ ]id\s*[:=]?\s*(\d+)", texto)
    equipo = re.search(r"\bteam[_ ]id\s*[:=]?\s*(\d+)", texto)

    if not partido or not equipo:
        raise ValueError(
            "Para esta versión experimental especifica "
            "match_id y team_id de una observación histórica Test."
        )

    ruta = (
        RUTA_DATOS / "caracteristicas" /
        "no_supervisado" / "test_no_supervisado.parquet"
    )

    sha_esperado = manifiesto_no_supervisado_09["test_sha256"]

    if calcular_sha256_09(ruta) != sha_esperado:
        raise ValueError("Integridad del conjunto Test incorrecta.")

    df = pd.read_parquet(ruta)

    seleccion = df[
        (df["match_id"] == int(partido.group(1))) &
        (df["team_id"] == int(equipo.group(1)))
    ]

    if len(seleccion) != 1:
        raise ValueError("Observación histórica no identificada.")

    caracteristicas = json.loads(
        seleccion.select_dtypes(include="number")
        .to_json(orient="records")
    )[0]

    if re.search(r"\b(anomalia|anomalias|atipicidad)\b", texto):

        nombre = "consultar_anomalias_deportivas"

        argumentos = {
            "experimento": "B_dinamico",
            "caracteristicas": caracteristicas
        }

    else:

        nombre = "consultar_perfil_deportivo"

        argumentos = {
            "experimento": "A_basico",
            "modalidad": "probabilistica",
            "caracteristicas": caracteristicas
        }

    return ejecutar_herramienta_ns_09(
        nombre=nombre,
        argumentos=argumentos
    )


def inicializar_callbacks(ruta_proyecto, orquestador, ollama_url, modelo_llm):
    global RAIZ, RUTA_DATOS, RUTA_DUCKDB, RUTA_MANIFIESTO_NO_SUPERVISADO_09
    global RUTA_MODULO_NO_SUPERVISADO_09, SHA_MANIFIESTO_NO_SUPERVISADO_09
    global manifiesto_no_supervisado_09, PYTHON_SUPERVISADO_09, herramientas_ns_09
    global orquestador_original_09, OLLAMA_URL, MODELO_LLM, llm_codigo_directo_09
    global catalogo_programador_09, sha_db_programador_09
    RAIZ = Path(ruta_proyecto).resolve()
    RUTA_DATOS = RAIZ / "datos"
    RUTA_DUCKDB = RUTA_DATOS / "integrados" / "champions_league.duckdb"
    RUTA_MANIFIESTO_NO_SUPERVISADO_09 = RUTA_DATOS / "control" / "manifiesto_no_supervisado.json"
    RUTA_MODULO_NO_SUPERVISADO_09 = RAIZ / "src" / "inferencia_no_supervisada.py"
    SHA_MANIFIESTO_NO_SUPERVISADO_09 = "7cb95adac7c6a5266af3f53de69644a250423608d520653d6ee06bb68d4666dd"
    if calcular_sha256_09(RUTA_MANIFIESTO_NO_SUPERVISADO_09) != SHA_MANIFIESTO_NO_SUPERVISADO_09:
        raise RuntimeError("Manifiesto no supervisado distinto al validado en Notebook 09.")
    manifiesto_no_supervisado_09 = json.loads(RUTA_MANIFIESTO_NO_SUPERVISADO_09.read_text(encoding="utf-8"))
    if manifiesto_no_supervisado_09.get("produccion_autorizada") is not False or manifiesto_no_supervisado_09.get("modifica_probabilidades_1x2") is not False:
        raise RuntimeError("Restricciones científicas incumplidas.")
    ruta_test = RUTA_DATOS / "caracteristicas" / "no_supervisado" / "test_no_supervisado.parquet"
    if calcular_sha256_09(ruta_test) != manifiesto_no_supervisado_09["test_sha256"]:
        raise RuntimeError("Integridad del conjunto Test incorrecta.")
    candidatos = [RAIZ / ".venv_ml" / "Scripts" / "python.exe", RAIZ / ".venv_ml" / "bin" / "python"]
    PYTHON_SUPERVISADO_09 = next((p for p in candidatos if p.is_file()), None)
    if PYTHON_SUPERVISADO_09 is None:
        raise FileNotFoundError("No se encontró .venv_ml")
    orquestador_original_09 = orquestador
    OLLAMA_URL, MODELO_LLM = ollama_url, modelo_llm
    respuesta = requests.get(f"{OLLAMA_URL.rstrip('/')}/api/tags", timeout=15)
    respuesta.raise_for_status()
    if MODELO_LLM not in [m["name"] for m in respuesta.json()["models"]]:
        raise RuntimeError("Modelo Ollama no disponible")
    # Reutiliza la validación original del motor no supervisado en el subproceso.
    resultado_ns = ejecutar_motor_ns_09()
    if not resultado_ns["integridad"] or resultado_ns["modelos_clustering"] != 6 or resultado_ns["detectores"] != 4:
        raise RuntimeError("Validación no supervisada incorrecta")
    herramientas_ns_09 = resultado_ns["catalogo"]
    if len(herramientas_ns_09) != 4:
        raise RuntimeError("Catálogo no supervisado inesperado")

    sha_db_programador_09 = calcular_sha256_09(
        RUTA_DUCKDB
    )

    with duckdb.connect(
        str(RUTA_DUCKDB),
        read_only=True
    ) as conexion:

        df_catalogo_programador_09 = conexion.execute(
            """
            SELECT
                table_schema,
                table_name,
                column_name,
                data_type
            FROM information_schema.columns
            WHERE table_schema IN ('analitico', 'auxiliar')
            ORDER BY
                table_schema,
                table_name,
                ordinal_position
            """
        ).df()


    catalogo_programador_09 = {}

    for _, fila in df_catalogo_programador_09.iterrows():

        tabla = (
            f"{fila['table_schema']}."
            f"{fila['table_name']}"
        )

        catalogo_programador_09.setdefault(
            tabla, {}
        )[fila["column_name"]] = fila["data_type"]

    llm_codigo_directo_09 = ChatOllama(
        model=MODELO_LLM,
        base_url=OLLAMA_URL,
        temperature=0.0,
        num_ctx=8192,
        num_predict=1024
    )
    return {"fuentes_programador": len(catalogo_programador_09), "herramientas_ns": len(herramientas_ns_09), "modelos_clustering": resultado_ns["modelos_clustering"], "detectores": resultado_ns["detectores"]}
