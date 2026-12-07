"""Navegación web para descargar los resultados de la San Silvestre da Coruña."""

import logging
import time

import requests
from bs4 import BeautifulSoup


HEADERS = {
    "User-Agent": (
        "CorunaCorreAnalise/1.0 "
        "(academic sports data analysis project)"
    )
}


class SanSilvestreNavigator:
    """Gestiona las peticiones HTTP y devuelve el HTML como BeautifulSoup."""

    def __init__(self, delay=1.5, timeout=20):
        self.session = requests.Session()
        self.session.headers.update(HEADERS)
        self.delay = delay
        self.timeout = timeout
        self.last_request = 0

    def get_soup(self, url):
        """Descarga una página y devuelve su contenido analizado con BeautifulSoup."""
        elapsed = time.monotonic() - self.last_request

        if elapsed < self.delay:
            time.sleep(self.delay - elapsed)

        try:
            response = self.session.get(url, timeout=self.timeout)
            self.last_request = time.monotonic()
            response.raise_for_status()
            return BeautifulSoup(response.text, "html.parser")

        except requests.RequestException as error:
            logging.warning("Error al acceder a %s: %s", url, error)
            return None
