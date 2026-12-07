"""Descarga os resultados do ano actual ou do anterior."""

import argparse
import logging
import sys
from datetime import date
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from src.navigation import CorunaCorreNavigator
from src.results import CorunaCorreResults


OUTPUT_DIR = PROJECT_ROOT / "data" / "raw"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)


def parse_arguments(argv=None):
    """Le se se debe descargar a edición actual ou a do ano anterior."""
    parser = argparse.ArgumentParser(
        description=(
            "Descarga os resultados do ano actual ou do ano anterior."
        )
    )
    parser.add_argument(
        "--periodo",
        choices=("actual", "anterior"),
        default="actual",
        help="Ano que se quere descargar (por defecto: actual).",
    )
    return parser.parse_args(argv)


def scrape_year(year):
    """Descarga e garda os resultados dunha única edición."""
    output_file = OUTPUT_DIR / f"resultados_{year}.csv"
    logging.info("Ano solicitado: %s", year)
    navigator = CorunaCorreNavigator()
    scraper = CorunaCorreResults(navigator)

    editions = navigator.discover_editions_for_year(year)

    if not editions:
        logging.warning("Non se atopou a edición de %s.", year)
        return None

    print("\n========== EDICIÓNS QUE SE VAN DESCARGAR ==========")

    for edition in editions:
        print(f"- {edition['name']}")

    print(f"\nTotal de edicións: {len(editions)}")

    all_results = []
    summary = []

    # Percorrer todas as edicións seleccionadas.
    for edition in editions:
        edition_name = edition["name"]
        edition_url = edition["url"]

        logging.info("Procesando edición: %s", edition_name)

        events = navigator.discover_edition_events(
            edition_url,
            edition_name,
        )

        logging.info(
            "Carreiras detectadas en %s: %s",
            edition_name,
            len(events),
        )

        for event in events:
            event_name = event["name"]

            if "date" in event:
                event_date = event["date"]

                if event_date is None:
                    logging.warning(
                        "Omitindo %s: non se puido verificar a data da carreira.",
                        event_name,
                    )
                    summary.append({
                        "edicion": edition_name,
                        "carreira": event_name,
                        "resultados": 0,
                        "estado": "Omitida: data non dispoñible",
                    })
                    continue

                if event_date > date.today():
                    logging.info(
                        "Omitindo %s: aínda non se celebrou (data: %s).",
                        event_name,
                        event_date.isoformat(),
                    )
                    summary.append({
                        "edicion": edition_name,
                        "carreira": event_name,
                        "resultados": 0,
                        "estado": (
                            "Omitida: aínda non celebrada "
                            f"({event_date.isoformat()})"
                        ),
                    })
                    continue

            logging.info("Procesando carreira: %s", event_name)

            competition_url = navigator.discover_absolute_category(
                event["url"]
            )

            if competition_url is None:
                logging.warning(
                    "Non se atopou a clasificación absoluta: %s",
                    event_name,
                )
                summary.append({
                    "edicion": edition_name,
                    "carreira": event_name,
                    "resultados": 0,
                    "estado": "Sen clasificación absoluta localizada",
                })
                continue

            results = scraper.scrape_competition(
                competition_url,
                edition_name=edition_name,
                event_name=event_name,
            )

                        # guardo los resultados y compruebo si terminé la descarga
            if results:
                all_results.extend(results)

                if scraper.descarga_completa:
                    status = "OK"
                else:
                    status = "Incompleta"
            else:
                status = "Sen resultados"

            summary.append({
                "edicion": edition_name,
                "carreira": event_name,
                "resultados": len(results),
                "estado": status,
            })

            logging.info(
                "%s: %s resultados",
                event_name,
                len(results),
            )

    # Gardar os resultados.
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    if all_results:
        dataframe = pd.DataFrame(all_results)
        dataframe.to_csv(
            output_file,
            index=False,
            encoding="utf-8-sig",
        )

        print("\n========== DESCARGA FINALIZADA ==========")
        print(f"Edicións procesadas: {len(editions)}")
        print(f"Carreiras procesadas: {len(summary)}")
        print(f"Total de resultados: {len(dataframe)}")
        print(f"Ficheiro gardado: {output_file}")

    else:
        print("\nNon se descargaron resultados.")
        print("Non se creou ningún CSV baleiro.")

    # Resumo das carreiras, incluídas as que non teñen resultados.
    print("\n========== RESUMO POR CARREIRA ==========")

    for item in summary:
        print(
            f"{item['edicion']} | "
            f"{item['carreira']} | "
            f"{item['resultados']} resultados | "
            f"{item['estado']}"
        )

    return output_file if all_results else None


def scrape_current_year():
    """Descarga os resultados do ano actual."""
    return scrape_year(date.today().year)


def scrape_previous_year():
    """Descarga os resultados do ano anterior."""
    return scrape_year(date.today().year - 1)


def main():
    args = parse_arguments()

    if args.periodo == "actual":
        scrape_current_year()
    else:
        scrape_previous_year()


if __name__ == "__main__":
    main()