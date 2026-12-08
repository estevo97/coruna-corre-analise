
"""Protege los resultados integrados mediante HMAC-SHA256."""

import hashlib
import hmac
import os
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv


# ============================================================
# CONFIGURACIÓN
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CLEAN_DIR = PROJECT_ROOT / "data" / "clean"
ENV_FILE = PROJECT_ROOT / ".env"

INPUT_FILE = CLEAN_DIR / "resultados_integrados_2026.parquet"

PARTICIPACIONS_FILE = CLEAN_DIR / "participacions.csv"
CARREIRAS_FILE = CLEAN_DIR / "carreiras.csv"
INFORME_FILE = CLEAN_DIR / "informe_proteccion_datos.md"

PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
PARTICIPACIONS_FILE = PROCESSED_DIR / "participacions.parquet"
CARREIRAS_FILE = PROCESSED_DIR / "carreiras.parquet"

COLUMNAS_RESULTADO = [
    "puesto",
    "puesto_sexo",
    "puesto_categoria",
    "tiempo",
]


# ============================================================
# SECRETO HMAC
# ============================================================

def cargar_secreto():
    """Carga el secreto privado desde .env."""

    load_dotenv(ENV_FILE)

    secreto = os.getenv("HMAC_SECRET")

    if not secreto:
        raise ValueError(
            "No se encontró HMAC_SECRET en el archivo .env."
        )

    secreto_bytes = secreto.encode("utf-8")

    if len(secreto_bytes) < 32:
        raise ValueError(
            "HMAC_SECRET debe tener al menos 32 bytes."
        )

    return secreto_bytes


def generar_id(secret, ambito, clave):
    """Genera un identificador HMAC-SHA256 determinista."""

    mensaje = (
        f"coruna-corre|2026|{ambito}|{clave}"
    ).encode("utf-8")

    return hmac.new(
        secret,
        mensaje,
        hashlib.sha256,
    ).hexdigest()


# ============================================================
# CARGA Y VALIDACIÓN
# ============================================================

def cargar_datos():
    """Carga los resultados integrados y valida sus columnas."""

    if not INPUT_FILE.exists():
        raise FileNotFoundError(
            f"No existe el archivo {INPUT_FILE}"
        )

    df = pd.read_parquet(INPUT_FILE)

    columnas_necesarias = [
        "carreira",
        "edicion",
        "url_competicion",
        "inscrito_circuito",
        "metodo_identificacion",
        "identificador_provisional",
        "identidade_dubidosa",
        "motivo_incidencia",
        "dorsal",
        *COLUMNAS_RESULTADO,
    ]

    faltantes = [
        columna
        for columna in columnas_necesarias
        if columna not in df.columns
    ]

    if faltantes:
        raise ValueError(
            f"Faltan columnas necesarias: {faltantes}"
        )

    return df


# ============================================================
# CATÁLOGO DE CARRERAS
# ============================================================

def crear_catalogo_carreiras(df):
    """Crea un identificador y orden para cada carrera."""

    carreras = (
        df[
            ["carreira", "edicion", "url_competicion"]
        ]
        .drop_duplicates(subset=["carreira"])
        .reset_index(drop=True)
        .copy()
    )

    carreras["id_carreira"] = [
        f"C{i:02d}"
        for i in range(1, len(carreras) + 1)
    ]

    carreras["orden_circuito"] = range(
        1, len(carreras) + 1
    )

    carreras = carreras.rename(
        columns={"carreira": "nome_carreira"}
    )

    return carreras[
        [
            "id_carreira",
            "orden_circuito",
            "nome_carreira",
            "edicion",
            "url_competicion",
        ]
    ]


# ============================================================
# CLASIFICACIÓN DE IDENTIDADES
# ============================================================

def clasificar_identidades(df):
    """
    Clasifica los registros en tres categorías:

    vinculable:
        Identidad estable mediante dorsal del circuito
        o nombre único.

    solo_carrera:
        Identidad diferenciable dentro de una carrera,
        pero sin evidencia suficiente para vincularla
        con otras carreras.

    no_resoluble:
        No existe información suficiente para distinguir
        al participante de otras personas.
    """

    df = df.copy()

    df["estado_identificacion"] = "no_resoluble"
    df["clave_proteccion"] = pd.NA
    df["ambito_proteccion"] = pd.NA

    metodo = df["metodo_identificacion"].fillna("")
    provisional = df["identificador_provisional"]

    dudosa = (
        df["identidade_dubidosa"]
        .fillna(False)
        .astype(bool)
    )

    # --------------------------------------------------------
    # 1. Identidades vinculables
    # --------------------------------------------------------

    mascara_vinculable = (
        ~dudosa
        & metodo.isin([
            "dorsal_circuito",
            "nome_unico",
        ])
        & provisional.notna()
    )

    df.loc[
        mascara_vinculable,
        "estado_identificacion"
    ] = "vinculable"

    df.loc[
        mascara_vinculable,
        "clave_proteccion"
    ] = provisional[mascara_vinculable]

    df.loc[
        mascara_vinculable,
        "ambito_proteccion"
    ] = "participante"

    # --------------------------------------------------------
    # 2. Identidades locales ya identificadas
    # --------------------------------------------------------

    mascara_local = (
        ~dudosa
        & metodo.isin([
            "nome_e_dorsal_local",
            "dorsal_local",
        ])
        & provisional.notna()
    )

    df.loc[
        mascara_local,
        "estado_identificacion"
    ] = "solo_carrera"

    df.loc[
        mascara_local,
        "clave_proteccion"
    ] = provisional[mascara_local]

    df.loc[
        mascara_local,
        "ambito_proteccion"
    ] = "solo_carrera"

    # --------------------------------------------------------
    # 3. Registros dudosos
    # --------------------------------------------------------

    # Se pueden incluir como solo_carrera si tienen un dorsal
    # válido y único dentro de toda la carrera.

    candidatos = df.loc[dudosa].copy()

    candidatos["dorsal_limpio"] = (
        candidatos["dorsal"]
        .fillna("")
        .astype(str)
        .str.strip()
    )

    dorsal_valido = (
        candidatos["dorsal_limpio"].ne("")
        & candidatos["dorsal_limpio"].ne("0")
    )

    candidatos = candidatos.loc[dorsal_valido]

    todos = df.copy()

    todos["dorsal_limpio"] = (
        todos["dorsal"]
        .fillna("")
        .astype(str)
        .str.strip()
    )

    conteos = (
        todos.groupby(
            ["carreira", "dorsal_limpio"],
            dropna=False,
        )
        .size()
    )

    for indice, fila in candidatos.iterrows():

        carrera = fila["carreira"]
        dorsal = fila["dorsal_limpio"]

        numero = conteos.get(
            (carrera, dorsal),
            0,
        )

        if numero != 1:
            continue

        clave = f"LOCAL:{carrera}:{dorsal}"

        df.loc[
            indice,
            "estado_identificacion"
        ] = "solo_carrera"

        df.loc[
            indice,
            "clave_proteccion"
        ] = clave

        df.loc[
            indice,
            "ambito_proteccion"
        ] = "solo_carrera"

    return df


# ============================================================
# GENERACIÓN DE PARTICIPACIONES
# ============================================================

def crear_participacions(df, secret, catalogo):
    """Genera la tabla protegida de participaciones."""

    df = df.copy()

    df = df.merge(
        catalogo[
            [
                "nome_carreira",
                "id_carreira",
                "orden_circuito",
            ]
        ],
        left_on="carreira",
        right_on="nome_carreira",
        how="left",
        validate="many_to_one",
    )

    if df["id_carreira"].isna().any():
        raise ValueError(
            "Hay resultados sin correspondencia con el catálogo."
        )

    # Se excluyen únicamente los casos no resolubles.
    df = df[
        df["estado_identificacion"].isin([
            "vinculable",
            "solo_carrera",
        ])
    ].copy()

    # Generar identificadores HMAC.
    df["id_participante"] = [
        generar_id(
            secret,
            ambito,
            clave,
        )
        for ambito, clave in zip(
            df["ambito_proteccion"],
            df["clave_proteccion"],
        )
    ]

    columnas_salida = [
        "id_participante",
        "id_carreira",
        "orden_circuito",
        *COLUMNAS_RESULTADO,
        "inscrito_circuito",
        "estado_identificacion",
    ]

    participacions = df[columnas_salida].copy()

    # No puede haber dos registros del mismo participante
    # en una misma carrera.
    duplicados = participacions.duplicated(
        subset=[
            "id_participante",
            "id_carreira",
        ],
        keep=False,
    )

    if duplicados.any():
        ejemplos = participacions.loc[
            duplicados,
            [
                "id_participante",
                "id_carreira",
            ],
        ].head(10)

        raise ValueError(
            "Se encontraron duplicados de participante y carrera:\n"
            f"{ejemplos.to_string(index=False)}"
        )

    # Comprobar que no se filtran datos personales.
    columnas_prohibidas = {
        "nombre",
        "apellidos",
        "dorsal",
        "nombre_normalizado",
        "identificador_provisional",
        "clave_proteccion",
        "url_competicion",
        "pagina",
    }

    presentes = columnas_prohibidas.intersection(
        participacions.columns
    )

    if presentes:
        raise ValueError(
            f"Hay columnas personales en la salida: {presentes}"
        )

    return participacions


# ============================================================
# INFORME DE PROTECCIÓN
# ============================================================

def generar_informe(original, clasificado, participacions):

    total = len(original)

    vinculables = (
        clasificado["estado_identificacion"]
        == "vinculable"
    ).sum()

    solo_carrera = (
        clasificado["estado_identificacion"]
        == "solo_carrera"
    ).sum()

    no_resolubles = (
        clasificado["estado_identificacion"]
        == "no_resoluble"
    ).sum()

    contenido = f"""# Informe de protección de datos
## Coruña Corre 2026

### 1. Datos de partida

- Resultados integrados: {total}
- Registros vinculables: {vinculables}
- Identidades locales a una carrera: {solo_carrera}
- Registros no resolubles: {no_resolubles}
- Participaciones protegidas: {len(participacions)}

### 2. Técnica de protección

Se utiliza seudonimización mediante HMAC-SHA256.

El secreto se almacena en `.env`, excluido del repositorio.

Se emplean dos ámbitos:

- `participante`: permite vincular a una persona entre carreras.
- `solo_carrera`: impide vincular automáticamente a esa persona
  entre diferentes carreras.

### 3. Criterios de identificación

- `vinculable`: dorsal de circuito o nombre único.
- `solo_carrera`: identidad diferenciable dentro de una carrera.
- `no_resoluble`: información insuficiente para distinguir
  de forma fiable a la persona.

Los registros no resolubles no se incluyen en la tabla
individual de participaciones, pero permanecen en los
datos integrados para auditoría.

### 4. Minimización de datos

La tabla `participacions.csv` no contiene nombres,
apellidos ni dorsales.

La tabla `carreiras.csv` conserva los datos identificativos
de las competiciones, necesarios para contextualizar
los resultados.

### 5. Limitaciones

La seudonimización no equivale a anonimización.

Los datos individuales siguen siendo seudonimizados y
deben tratarse con las medidas de seguridad adecuadas.

Antes de publicar estadísticas se valorará la agregación
de resultados y la supresión de grupos pequeños.

### 6. Reproducibilidad

Con el mismo secreto y los mismos datos se generan
los mismos identificadores.

Si cambia el secreto, cambian los identificadores.
Por tanto, debe conservarse de forma segura y compartirse
privadamente entre las personas autorizadas del grupo.
"""

    INFORME_FILE.write_text(
        contenido,
        encoding="utf-8",
    )


# ============================================================
# MAIN
# ============================================================

def main():

    print("Cargando secreto HMAC...")
    secret = cargar_secreto()

    print("Cargando resultados integrados...")
    original = cargar_datos()

    print(f"Resultados originales: {len(original)}")

    print("Creando catálogo de carreras...")
    catalogo = crear_catalogo_carreiras(original)

    print(f"Carreras encontradas: {len(catalogo)}")

    print("Clasificando identidades...")
    clasificado = clasificar_identidades(original)

    print("Generando participaciones protegidas...")
    participacions = crear_participacions(
        clasificado,
        secret,
        catalogo,
    )

    CLEAN_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    # print("Guardando archivos...")

    # participacions.to_csv(
    #     PARTICIPACIONS_FILE,
    #     index=False,
    #     encoding="utf-8",
    # )

    # catalogo.to_csv(
    #     CARREIRAS_FILE,
    #     index=False,
    #     encoding="utf-8",
    # )

    print("Guardando archivos...")

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    participacions.to_parquet(
        PARTICIPACIONS_FILE,
        index=False,
    )

    catalogo.to_parquet(
        CARREIRAS_FILE,
        index=False,
    )


    generar_informe(
        original,
        clasificado,
        participacions,
    )

    print("\nProtección completada.")
    print(
        "Vinculables:",
        (clasificado["estado_identificacion"] == "vinculable").sum(),
    )
    print(
        "Solo carrera:",
        (clasificado["estado_identificacion"] == "solo_carrera").sum(),
    )
    print(
        "No resolubles:",
        (clasificado["estado_identificacion"] == "no_resoluble").sum(),
    )
    print(
        "Participaciones protegidas:",
        len(participacions),
    )
    print(
        "Carreras:",
        len(catalogo),
    )

    print("\nArchivos generados:")
    print(PARTICIPACIONS_FILE)
    print(CARREIRAS_FILE)
    print(INFORME_FILE)


if __name__ == "__main__":
    main()
