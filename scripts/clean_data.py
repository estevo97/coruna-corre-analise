
"""Extrae os datos dos inscritos a partir dos HTML descargados."""

import logging
from pathlib import Path

import pandas as pd
from bs4 import BeautifulSoup


PROJECT_ROOT = Path(__file__).resolve().parents[1]

RAW_DIR = PROJECT_ROOT / "data" / "raw" / "inscritos"
CLEAN_DIR = PROJECT_ROOT / "data" / "clean"
OUTPUT_FILE = CLEAN_DIR / "inscritos.csv"

CABECEIRAS_ESPERADAS = [
    "Nombre",
    "Apellidos",
    "Dorsal",
    "Pagado",
    "Estado",
]

logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s | %(message)s",
)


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


def cargar_inscritos():
    """Carga os participantes de todos os HTML descargados."""
    ficheiros = sorted(
        RAW_DIR.glob("*.html"),
        key=lambda ficheiro: int(
            ficheiro.stem.split("_")[-1]
        ),
    )

    if not ficheiros:
        raise FileNotFoundError(
            f"Non se atoparon ficheiros HTML en {RAW_DIR}"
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

    CLEAN_DIR.mkdir(parents=True, exist_ok=True)

    dataframe.to_csv(
        OUTPUT_FILE,
        index=False,
        encoding="utf-8-sig",
    )

    logging.info(
        "Total: %s participantes extraídos.",
        len(dataframe),
    )
    logging.info("CSV gardado en: %s", OUTPUT_FILE)

    return dataframe


if __name__ == "__main__":
    cargar_inscritos()
