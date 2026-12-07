"""Extracción de las clasificaciones de la San Silvestre da Coruña."""

import logging
from urllib.parse import urljoin


class SanSilvestreResults:
    """Descarga y extrae los resultados de la competición."""

    def __init__(self, navigator):
        self.navigator = navigator

    @staticmethod
    def extract_rows(soup):
        """Extrae los participantes de la tabla de resultados."""
        table = soup.find("table")

        if table is None:
            logging.warning("No se encontró ninguna tabla de resultados")
            return []

        results = []

        for row in table.find_all("tr"):
            if row.find("th"):
                continue

            cells = [
                cell.get_text(" ", strip=True)
                for cell in row.find_all(["td", "th"], recursive=False)
            ]

            # Algunas tablas pueden incluir una primera celda vacía.
            if len(cells) == 8 and not cells[0]:
                cells = cells[1:]

            if len(cells) != 7:
                continue

            puesto, dorsal, nombre, apellidos, sexo, categoria, tiempo = cells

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
        """Busca el enlace de la página siguiente."""
        for link in soup.find_all("a", href=True):
            text = link.get_text(" ", strip=True).lower()

            if text.startswith("seguinte") or text.startswith("siguiente"):
                return urljoin(current_url, link["href"])

        return None

    def scrape_competition(self, competition_url):
        """Recorre las páginas de resultados y reúne todos los participantes."""
        all_results = []
        visited_urls = set()
        current_url = competition_url
        page_number = 1

        while current_url and current_url not in visited_urls:
            visited_urls.add(current_url)

            logging.info(
                "Descargando página %s: %s",
                page_number,
                current_url,
            )

            soup = self.navigator.get_soup(current_url)

            if soup is None:
                logging.warning(
                    "No se pudo descargar la página %s",
                    page_number,
                )
                break

            page_results = self.extract_rows(soup)

            if not page_results:
                logging.warning(
                    "No se encontraron resultados en la página %s",
                    page_number,
                )
                break

            all_results.extend(page_results)

            logging.info(
                "Página %s: %s resultados extraídos",
                page_number,
                len(page_results),
            )

            current_url = self.get_next_page(soup, current_url)
            page_number += 1

        logging.info(
            "Total de resultados extraídos: %s",
            len(all_results),
        )

        return all_results
