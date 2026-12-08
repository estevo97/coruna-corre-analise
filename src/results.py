"""Extracción das clasificacións de Coruña Corre."""

import logging
from urllib.parse import urljoin

from bs4 import BeautifulSoup


class CorunaCorreResults:
    """Descarga e extrae os resultados das competicións."""

    def __init__(self, navigator):
        self.navigator = navigator
        self.descarga_completa = False

    @staticmethod
    def extract_rows(soup):
        """Extrae as filas dunha táboa de resultados."""

        table = soup.find("table")

        if table is None:
            logging.warning("Non se atopou ningunha táboa de resultados")
            return []

        results = []

        for row in table.find_all("tr"):
            # Ignorar filas de encabezamento.
            if row.find("th"):
                continue

            cells = [
                cell.get_text(" ", strip=True)
                for cell in row.find_all(["td", "th"], recursive=False)
            ]

            # Algunhas táboas teñen unha primeira columna baleira
            # destinada a ligazóns ou elementos de interface.
            if len(cells) == 8 and not cells[0]:
                cells = cells[1:]

            if len(cells) != 7:
                continue

            puesto, dorsal, nombre, apellidos, sexo, categoria, tiempo = cells

            # Ignorar filas sen datos identificables.
            if not puesto or not dorsal:
                continue

            results.append({
                "puesto": puesto,
                "dorsal": dorsal,
                "nombre": nombre,
                "apellidos": apellidos,
                "puesto_sexo": sexo,
                "puesto_categoria": categoria,
                "tiempo": tiempo,
            })

        return results

    @staticmethod
    def get_next_page(soup, current_url):
        """Localiza a ligazón á seguinte páxina de resultados."""

        for link in soup.find_all("a", href=True):
            text = link.get_text(" ", strip=True).lower()

            if text.startswith("seguinte") or text.startswith("siguiente"):
                return urljoin(current_url, link["href"])

        return None

    def scrape_competition(
        self,
        competition_url,
        edition_name=None,
        event_name=None,
    ):
        """
        Descarga todas as páxinas dunha competición.

        Non aplica filtros de sexo nin de subcategoría.
        """

        all_results = []
        visited_urls = set()
        current_url = competition_url
        page_number = 1

        # reinicio el estado antes de descargar cada carrera
        self.descarga_completa = False

        while current_url and current_url not in visited_urls:

            visited_urls.add(current_url)

            logging.info(
                "Descargando páxina %s: %s",
                page_number,
                current_url,
            )

            soup = self.navigator.get_soup(current_url)

            if soup is None:
                logging.warning(
                    "Non se puido descargar a páxina %s",
                    current_url,
                )
                break

            page_results = self.extract_rows(soup)

            if not page_results:
                logging.warning(
                    "Non se atoparon resultados na páxina %s",
                    current_url,
                )
                break

            # Engadir información da edición e da carreira.
            for result in page_results:
                result["edicion"] = edition_name
                result["carreira"] = event_name
                result["url_competicion"] = competition_url

            all_results.extend(page_results)

            logging.info(
                "Páxina %s: %s resultados extraídos",
                page_number,
                len(page_results),
            )

            current_url = self.get_next_page(soup, current_url)
            page_number += 1

            # marco la descarga como completa si llego a la última página
            if current_url is None:
                self.descarga_completa = True

        # aviso si no conseguí terminar la descarga de la carrera
        if not self.descarga_completa:
            logging.warning(
                "Descarga incompleta en %s",
                event_name or competition_url,
            )

        logging.info(
            "Total extraído en %s: %s resultados",
            event_name or competition_url,
            len(all_results),
        )

        return all_results