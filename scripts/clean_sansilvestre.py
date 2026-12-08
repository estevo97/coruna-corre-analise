
"""Limpa os resultados da San Silvestre da Coruña."""

import logging
import sys
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

# Reutilizar exactamente a normalización de Coruña Corre.
from scripts.integrate_data import normalizar_nombre


# ============================================================
# CONFIGURACIÓN
# ============================================================

RAW_DIR = PROJECT_ROOT / "data" / "raw"
CLEAN_DIR = PROJECT_ROOT / "data" / "clean" / "san_silvestre"
INCIDENCIAS_DIR = (
    PROJECT_ROOT / "data" / "clean" / "san_silvestre_incidencias"
)

INPUT_FILE = RAW_DIR / "resultados_san_silvestre.csv"
OUTPUT_FILE = CLEAN_DIR / "resultados_san_silvestre.parquet"
INCIDENCIAS_FILE = (
    INCIDENCIAS_DIR / "incidencias_san_silvestre.csv"
)

COLUMNAS_REQUERIDAS = [
    "puesto",
    "dorsal",
    "nombre",
    "apellidos",
    "puesto_sexo",
    "puesto_categoria",
    "tiempo",
]

logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s | %(message)s",
)


# ============================================================
# CARGA DE DATOS
# ============================================================

def cargar_datos():
    """Carga os resultados orixinais da San Silvestre."""

    if not INPUT_FILE.exists():
        raise FileNotFoundError(f"Non existe: {INPUT_FILE}")

    df = pd.read_csv(INPUT_FILE)

    columnas_faltantes = [
        columna
        for columna in COLUMNAS_REQUERIDAS
        if columna not in df.columns
    ]

    if columnas_faltantes:
        raise ValueError(
            f"Faltan columnas obrigatorias: {columnas_faltantes}"
        )

    logging.info("Resultados orixinais: %s", len(df))

    return df


# ============================================================
# LIMPEZA
# ============================================================

def limpar_datos(df):
    """Limpa e prepara os resultados para a integración posterior."""

    df = df.copy()

    # --------------------------------------------------------
    # 1. Limpar nomes e apelidos.
    # --------------------------------------------------------

    for columna in ["nombre", "apellidos"]:
        df[columna] = (
            df[columna]
            .astype("string")
            .str.strip()
            .replace("", pd.NA)
        )

    df["nombre_normalizado"] = [
        normalizar_nombre(nombre, apellidos)
        for nombre, apellidos in zip(
            df["nombre"],
            df["apellidos"],
        )
    ]

    # --------------------------------------------------------
    # 2. Limpar sexo.
    # --------------------------------------------------------

    df["puesto_sexo"] = (
        df["puesto_sexo"]
        .astype("string")
        .str.strip()
        .replace({
            "—": pd.NA,
            "-": pd.NA,
            "": pd.NA,
        })
    )

    # Extraer M/F sen inferir os valores ausentes.
    df["sexo"] = df["puesto_sexo"].str.extract(
        r"^([MF])-\d+$",
        expand=False,
    )

    # --------------------------------------------------------
    # 3. Limpar categorías.
    # --------------------------------------------------------

    df["puesto_categoria"] = (
        df["puesto_categoria"]
        .astype("string")
        .str.strip()
    )

    # --------------------------------------------------------
    # 4. Converter variables numéricas.
    # --------------------------------------------------------

    for columna in ["puesto", "dorsal"]:
        df[columna] = pd.to_numeric(
            df[columna],
            errors="coerce",
        ).astype("Int64")

    # --------------------------------------------------------
    # 5. Converter tempo.
    # --------------------------------------------------------

    df["tiempo"] = pd.to_timedelta(
        df["tiempo"],
        errors="coerce",
    )

    return df


# ============================================================
# AUDITORÍA DE INCIDENCIAS
# ============================================================

def auditar_incidencias(df):
    """Rexistra posibles problemas sen eliminar participantes."""

    columnas = [
        "puesto",
        "dorsal",
        "nombre",
        "apellidos",
        "puesto_sexo",
        "puesto_categoria",
        "tiempo",
    ]

    incidencias = []

    comprobacions = [
        (
            df["sexo"].isna(),
            "Sexo non identificado",
        ),
        (
            df["nombre_normalizado"].isna(),
            "Nome ou apelidos ausentes",
        ),
        (
            df["puesto"].isna(),
            "Puesto non válido",
        ),
        (
            df["dorsal"].isna(),
            "Dorsal non válido",
        ),
        (
            df["tiempo"].isna(),
            "Tempo non válido",
        ),
        (
            df["dorsal"].notna()
            & df["dorsal"].duplicated(keep=False),
            "Dorsal duplicado",
        ),
    ]

    for mascara, tipo in comprobacions:
        afectados = df.loc[mascara, columnas].copy()

        if not afectados.empty:
            afectados.insert(0, "incidencia", tipo)
            incidencias.append(afectados)

    if incidencias:
        auditoria = pd.concat(
            incidencias,
            ignore_index=True,
        )
    else:
        auditoria = pd.DataFrame(
            columns=["incidencia"] + columnas
        )

    return auditoria


# ============================================================
# GUARDADO
# ============================================================

def gardar_resultados(df, auditoria, total_antes):
    """Garda os resultados limpos e o informe de incidencias."""

    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    INCIDENCIAS_DIR.mkdir(parents=True, exist_ok=True)

    if len(df) != total_antes:
        raise ValueError(
            "A limpeza modificou o número de participantes."
        )

    df.to_parquet(
        OUTPUT_FILE,
        index=False,
    )

    auditoria.to_csv(
        INCIDENCIAS_FILE,
        index=False,
        encoding="utf-8-sig",
    )

    logging.info(
        "Parquet gardado en: %s",
        OUTPUT_FILE,
    )
    logging.info(
        "Auditoría gardada en: %s",
        INCIDENCIAS_FILE,
    )


# ============================================================
# EXECUCIÓN
# ============================================================

def main():
    """Executa o proceso completo de limpeza."""

    logging.info("Comezando a limpeza da San Silvestre.")

    df = cargar_datos()
    total_antes = len(df)

    df = limpar_datos(df)

    auditoria = auditar_incidencias(df)

    gardar_resultados(
        df,
        auditoria,
        total_antes,
    )

    logging.info("Participantes conservados: %s", len(df))
    logging.info(
        "Participantes con sexo identificado: %s",
        df["sexo"].notna().sum(),
    )
    logging.info(
        "Participantes sen sexo identificado: %s",
        df["sexo"].isna().sum(),
    )
    logging.info(
        "Dorsais duplicados: %s",
        df.loc[
            df["dorsal"].notna()
            & df["dorsal"].duplicated(keep=False),
            "dorsal",
        ].nunique(),
    )
    logging.info(
        "Incidencias rexistradas: %s",
        len(auditoria),
    )
    logging.info("Limpeza completada.")


if __name__ == "__main__":
    main()
