"""Descarga los resultados de la San Silvestre da Coruña y los guarda en CSV."""

import logging
import sys
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from src.navigation_sansilvestre import SanSilvestreNavigator
from src.results_sansilvestre import SanSilvestreResults


COMPETITION_URL = (
    "https://sansilvestrecoruna.com/es/web/resultado/competicion-16683"
)

OUTPUT_DIR = PROJECT_ROOT / "data" / "raw"
OUTPUT_FILE = OUTPUT_DIR / "resultados_san_silvestre.csv"


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)


def scrape_results():
    """Descarga los resultados y los guarda en un archivo CSV."""
    logging.info("Comenzando la descarga de la San Silvestre")

    navigator = SanSilvestreNavigator()
    scraper = SanSilvestreResults(navigator)

    results = scraper.scrape_competition(COMPETITION_URL)

    if not results:
        logging.warning("No se descargaron resultados.")
        return None

    dataframe = pd.DataFrame(results)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    dataframe.to_csv(
        OUTPUT_FILE,
        index=False,
        encoding="utf-8-sig",
    )

    logging.info("Total de participantes: %s", len(dataframe))
    logging.info("Archivo guardado: %s", OUTPUT_FILE)

    return OUTPUT_FILE


if __name__ == "__main__":
    scrape_results()
