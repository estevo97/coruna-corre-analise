
"""Limpa os datos de inscritos e resultados das competicións."""

import logging
from pathlib import Path

import pandas as pd
from bs4 import BeautifulSoup


PROJECT_ROOT = Path(__file__).resolve().parents[1]

RAW_DIR = PROJECT_ROOT / "data" / "raw"
RAW_INSCRITOS_DIR = RAW_DIR / "inscritos"
CLEAN_DIR = PROJECT_ROOT / "data" / "clean"

INSCRITOS_FILE = CLEAN_DIR / "inscritos.csv"
INCIDENCIAS_FILE = CLEAN_DIR / "incidencias_duplicados.csv"

YEAR = 2026

CABECEIRAS_ESPERADAS = [
    "Nombre",
    "Apellidos",
    "Dorsal",
    "Pagado",
    "Estado",
]

COLUMNAS_RESULTADOS = [
    "puesto",
    "dorsal",
    "nombre",
    "apellidos",
    "puesto_sexo",
    "puesto_categoria",
    "tiempo",
    "edicion",
    "carreira",
    "url_competicion",
]

logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s | %(message)s",
)


# ============================================================
# INSCRITOS
# ============================================================

def extraer_participantes(ficheiro):
    """Extrae os participantes dunha páxina HTML."""

    sopa = BeautifulSoup(
        ficheiro.read_bytes(),
        "html.parser",
    )

    participantes = []

    for tabla in sopa.select("table"):
        cabeceiras = [
            th.get_text(strip=True)
            for th in tabla.select("thead th")
        ]

        if cabeceiras != CABECEIRAS_ESPERADAS:
            continue

        for fila in tabla.select("tbody tr"):
            celas = fila.find_all("td")

            if len(celas) != 5:
                logging.warning(
                    "Fila ignorada en %s: estrutura inesperada.",
                    ficheiro.name,
                )
                continue

            participantes.append({
                "nombre": celas[0].get_text(strip=True),
                "apellidos": celas[1].get_text(strip=True),
                "dorsal": celas[2].get_text(strip=True),
                "pagado": celas[3].get_text(strip=True),
                "estado": bool(
                    celas[4].find(
                        "i",
                        class_="fa-check-circle-o",
                    )
                ),
                "pagina": ficheiro.stem,
            })

    return participantes


def detectar_incidencias(dataframe):
    """Detecta duplicados por nome e apelidos e por dorsal."""

    dataframe = dataframe.copy()

    # Conservar o índice orixinal para localizar os rexistros.
    dataframe.index.name = "indice_origen"

    # Duplicados por nome e apelidos.
    duplicados_nome = dataframe[
        dataframe.duplicated(
            subset=["nombre", "apellidos"],
            keep=False,
        )
    ].copy()

    duplicados_nome["incidencia"] = (
        "nombre_y_apellidos_duplicados"
    )

    # Duplicados por dorsal, excluíndo o dorsal 0.
    dorsais_validos = dataframe[
        dataframe["dorsal"].notna()
        & (dataframe["dorsal"].str.strip() != "")
        & (dataframe["dorsal"].str.strip() != "0")
    ]

    duplicados_dorsal = dorsais_validos[
        dorsais_validos.duplicated(
            subset=["dorsal"],
            keep=False,
        )
    ].copy()

    duplicados_dorsal["incidencia"] = "dorsal_duplicado"

    # Unir todas as incidencias.
    incidencias = pd.concat(
        [duplicados_nome, duplicados_dorsal],
        axis=0,
    )

    incidencias = incidencias.reset_index()

    # Evitar repetir o mesmo rexistro polo mesmo motivo.
    incidencias = incidencias.drop_duplicates(
        subset=["indice_origen", "incidencia"],
    )

    incidencias = incidencias.sort_values(
        ["incidencia", "nombre", "apellidos"],
    )

    return incidencias


def cargar_inscritos():
    """Extrae inscritos, garda os datos e detecta incidencias."""

    ficheiros = sorted(
        RAW_INSCRITOS_DIR.glob("*.html"),
        key=lambda ficheiro: int(
            ficheiro.stem.split("_")[-1]
        ),
    )

    if not ficheiros:
        raise FileNotFoundError(
            f"Non se atoparon ficheiros HTML en {RAW_INSCRITOS_DIR}"
        )

    participantes = []

    for ficheiro in ficheiros:
        filas = extraer_participantes(ficheiro)
        participantes.extend(filas)

        logging.info(
            "%s: %s participantes extraídos.",
            ficheiro.name,
            len(filas),
        )

    if not participantes:
        raise ValueError(
            "Non se atoparon participantes nos ficheiros HTML."
        )

    dataframe = pd.DataFrame(participantes)

    # Garantir que o dorsal sexa unha cadea de texto.
    dataframe["dorsal"] = dataframe["dorsal"].astype("string")

    CLEAN_DIR.mkdir(parents=True, exist_ok=True)

    # Gardar inscritos.
    dataframe.to_csv(
        INSCRITOS_FILE,
        index=False,
        encoding="utf-8-sig",
    )

    # Gardar Parquet.
    dataframe.to_parquet(
        INSCRITOS_FILE.with_suffix(".parquet"),
        index=False,
    )

    logging.info(
        "Total: %s participantes extraídos.",
        len(dataframe),
    )
    logging.info("CSV de inscritos gardado en: %s", INSCRITOS_FILE)

    # Detectar e gardar incidencias.
    incidencias = detectar_incidencias(dataframe)

    incidencias.to_csv(
        INCIDENCIAS_FILE,
        index=False,
        encoding="utf-8-sig",
    )

    incidencias.to_parquet(
        INCIDENCIAS_FILE.with_suffix(".parquet"),
        index=False,
    )

    logging.info(
        "Total: %s incidencias detectadas.",
        len(incidencias),
    )
    logging.info(
        "CSV de incidencias gardado en: %s",
        INCIDENCIAS_FILE,
    )

    if not incidencias.empty:
        logging.info("Incidencias por tipo:")
        logging.info(
            "\n%s",
            incidencias["incidencia"].value_counts().to_string(),
        )

    return dataframe


# ============================================================
# RESULTADOS
# ============================================================

def limpiar_resultados(year):
    """Limpa os resultados dunha edición e garda o CSV limpo."""

    input_file = RAW_DIR / f"resultados_{year}.csv"
    output_file = CLEAN_DIR / f"resultados_{year}.csv"

    if not input_file.exists():
        raise FileNotFoundError(
            f"Non se atopou o ficheiro: {input_file}"
        )

    logging.info("Lendo resultados de %s.", year)

    dataframe = pd.read_csv(
        input_file,
        dtype={"dorsal": "string"},
    )

    if dataframe.empty:
        raise ValueError(
            "O ficheiro de resultados non contén rexistros."
        )

    total_inicial = len(dataframe)

    # Comprobar que existen as columnas necesarias.
    columnas_faltantes = [
        columna
        for columna in COLUMNAS_RESULTADOS
        if columna not in dataframe.columns
    ]

    if columnas_faltantes:
        raise ValueError(
            f"Faltan columnas no ficheiro: {columnas_faltantes}"
        )

    # Converter tempo en duración.
    dataframe["tiempo"] = pd.to_timedelta(
        dataframe["tiempo"],
        errors="raise",
    )

    # Substituír os valores que representan identidades non dispoñibles.
    dataframe["nombre"] = dataframe["nombre"].replace(
        "Sin Datos del Dorsal",
        pd.NA,
    )

    dataframe["apellidos"] = dataframe["apellidos"].replace(
        "—",
        pd.NA,
    )

    # Normalizar nomes e apelidos.
    dataframe["nombre"] = (
        dataframe["nombre"].str.strip().str.upper()
    )

    dataframe["apellidos"] = (
        dataframe["apellidos"].str.strip().str.upper()
    )

    # Crear o directorio de saída se non existe.
    CLEAN_DIR.mkdir(parents=True, exist_ok=True)

    # Gardar resultados limpos.
    dataframe.to_csv(
        output_file,
        index=False,
        encoding="utf-8-sig",
    )

    # Guardar Parquet.
    dataframe.to_parquet(
        output_file.with_suffix(".parquet"),
        index=False
    )

    logging.info("Limpeza dos resultados finalizada.")
    logging.info("Rexistros orixinais: %s", total_inicial)
    logging.info("Rexistros limpos: %s", len(dataframe))
    logging.info(
        "Nomes ausentes: %s",
        dataframe["nombre"].isna().sum(),
    )
    logging.info(
        "Apelidos ausentes: %s",
        dataframe["apellidos"].isna().sum(),
    )
    logging.info(
        "Tipo de dorsal: %s",
        dataframe["dorsal"].dtype,
    )
    logging.info(
        "Tipo de tempo: %s",
        dataframe["tiempo"].dtype,
    )
    logging.info("CSV de resultados gardado en: %s", output_file)

    return dataframe


# ============================================================
# EXECUCIÓN
# ============================================================

def ejecutar_todo():
    """Executa todos os procesos de limpeza."""

    logging.info("INICIO DA LIMPEZA COMPLETA")

    cargar_inscritos()
    limpiar_resultados(YEAR)

    logging.info("TODOS OS PROCESOS FINALIZADOS.")


def main():
    """Permite seleccionar os procesos de limpeza."""

    print("\n===================================")
    print("       LIMPEZA DE DATOS")
    print("===================================")
    print("1. Executar todos os procesos")
    print("2. Extraer inscritos e detectar incidencias")
    print("3. Limpar resultados")
    print("0. Saír")
    print("===================================")

    opcion = input("Escolle unha opción: ").strip()

    if opcion == "1":
        ejecutar_todo()

    elif opcion == "2":
        cargar_inscritos()

    elif opcion == "3":
        limpiar_resultados(YEAR)

    elif opcion == "0":
        logging.info("Execución cancelada.")

    else:
        logging.warning("Opción non válida.")


if __name__ == "__main__":
    main()

