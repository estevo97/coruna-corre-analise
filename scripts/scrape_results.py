"""Descarga os resultados históricos de Coruña Corre por intervalo de anos."""

import argparse
import logging
import re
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


def parse_arguments():
    """Le os anos indicados na orde de execución."""
    parser = argparse.ArgumentParser(
        description="Descarga resultados de Coruña Corre por intervalo de anos."
    )
    parser.add_argument(
        "--desde",
        type=int,
        required=True,
        help="Primeiro ano que se quere descargar.",
    )
    parser.add_argument(
        "--ata",
        type=int,
        required=True,
        help="Último ano que se quere descargar.",
    )

    args = parser.parse_args()

    if args.desde > args.ata:
        parser.error("--desde non pode ser posterior a --ata.")

    return args


def get_edition_start_year(edition_name):
    """Obtén o primeiro ano do nome dunha edición."""
    match = re.search(r"\b(20\d{2})\b", edition_name)

    if match is None:
        return None

    return int(match.group(1))


def main():
    args = parse_arguments()

    output_file = (
        OUTPUT_DIR
        / f"resultados_{args.desde}_{args.ata}.csv"
    )

    logging.info(
        "Intervalo solicitado: %s–%s",
        args.desde,
        args.ata,
    )

    navigator = CorunaCorreNavigator()
    scraper = CorunaCorreResults(navigator)

    # Descubrir as edicións dispoñibles na web.
    all_editions = navigator.discover_editions()
    all_editions.extend(navigator.discover_current_editions())
    all_editions = list({
        edition["url"]: edition for edition in all_editions
    }.values())

    editions = []

    for edition in all_editions:
        year = get_edition_start_year(edition["name"])

        if year is None:
            logging.warning(
                "Non se puido identificar o ano da edición: %s",
                edition["name"],
            )
            continue

        if args.desde <= year <= args.ata:
            editions.append(edition)

    if not editions:
        logging.warning(
            "Non se atoparon edicións entre %s e %s.",
            args.desde,
            args.ata,
        )
        return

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

            if results:
                all_results.extend(results)
                status = "OK"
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


if __name__ == "__main__":
    main()