"""Navegación e descubrimento de edicións e carreiras de Coruña Corre."""

import logging
import re
import time
from datetime import date
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup


BASE_URL = "https://corunacorre.com"

HEADERS = {
    "User-Agent": (
        "CorunaCorreAnalise/1.0 "
        "(academic sports data analysis project)"
    )
}

ABSOLUTE_PATTERN = re.compile(
    r"^ABSOLUTA\s*\(\d{4}\s+e\s+anteriores\)$",
    re.IGNORECASE,
)

EDITION_PATTERN = re.compile(
    r"/resultado/edicion-\d+(?:/eventos)?/?$"
)
EVENT_PATTERN = re.compile(r"/resultado/evento-\d+/?$")
COMPETITION_PATTERN = re.compile(r"/resultado/competicion-\d+/?$")
EVENT_DATE_PATTERN = re.compile(
    r"\b(?P<day>\d{1,2})\s+de\s+"
    r"(?P<month>[a-záéíóúüñ]+)\s+de\s+"
    r"(?P<year>\d{4})\b",
    re.IGNORECASE,
)

MONTHS = {
    "xaneiro": 1,
    "enero": 1,
    "febreiro": 2,
    "febrero": 2,
    "marzo": 3,
    "abril": 4,
    "maio": 5,
    "mayo": 5,
    "xuño": 6,
    "junio": 6,
    "xullo": 7,
    "julio": 7,
    "agosto": 8,
    "setembro": 9,
    "septiembre": 9,
    "outubro": 10,
    "octubre": 10,
    "novembro": 11,
    "noviembre": 11,
    "decembro": 12,
    "diciembre": 12,
}

EVENTS_2012 = [
    {
        "name": "I CARRERA POPULAR LOS ROSALES",
        "url": "https://corunacorre.ovh/es/web/resultado/evento--11122",
    },
    {
        "name": "II CARRERA POPULAR NOVO MESOIRO",
        "url": "https://corunacorre.ovh/es/web/resultado/evento--11132",
    },
]

EVENTS_2013_2014 = [
    {
        "name": "II CARRERA POPULAR LOS ROSALES",
        "url": "https://corunacorre.ovh/es/web/resultado/evento--11555",
    },
    {
        "name": "III CARREIRA POPULAR NOVO MESOIRO",
        "url": "https://corunacorre.ovh/es/web/resultado/evento--11566",
    },
    {
        "name": "IV CARRERA POPULAR TORRE DE HERCULES ADULTOS",
        "url": "https://corunacorre.ovh/es/web/resultado/evento--11656",
    },
    {
        "name": "VII BAIXADA POPULAR DE CROSS SAN PEDRO DE VISMA",
        "url": "https://corunacorre.ovh/es/web/resultado/evento--11775",
    },
    {
        "name": "II CARRERA POPULAR VENTORRILLO 2014",
        "url": "https://corunacorre.ovh/es/web/resultado/evento--11792",
    },
    {
        "name": "III CARRERA POPULAR VOLTA A OZA ADULTOS",
        "url": "https://corunacorre.ovh/es/web/resultado/evento--11828",
    },
]

EVENTS_2014_2015 = [
    {
        "name": "III CARRERA POPULAR DE LOS ROSALES",
        "url": "https://corunacorre.ovh/es/web/resultado/competicion-739",
        "category": "ADULTOS",
    },
    {
        "name": "IV CARRERA POPULAR NOVO MESOIRO - Memorial Ivan Rocha",
        "url": "https://corunacorre.ovh/es/web/resultado/competicion-744",
        "category": "ADULTOS",
    },
    {
        "name": "V CARRERA POPULAR TORRE DE HÉRCULES",
        "url": "https://corunacorre.ovh/es/web/resultado/competicion-749",
        "category": "ADULTOS",
    },
    {
        "name": "VIII BAIXADA POPULAR SAN PEDRO DE VISMA",
        "url": "https://corunacorre.ovh/es/web/resultado/competicion-770",
        "category": "ADULTOS",
    },
    {
        "name": "III CARRERA POPULAR VENTORRILLO",
        "url": "https://corunacorre.ovh/es/web/resultado/competicion-777",
        "category": "ADULTOS",
    },
    {
        "name": "IV CARRERA POPULAR VOLTA A OZA",
        "url": "https://corunacorre.ovh/es/web/resultado/competicion-784",
        "category": "ADULTOS",
    },
]


class CorunaCorreNavigator:
    """Xestiona a navegación pola web de resultados."""

    def __init__(self, delay=1.5, timeout=20):
        self.session = requests.Session()
        self.session.headers.update(HEADERS)
        self.delay = delay
        self.timeout = timeout
        self.last_request = 0

    def get_soup(self, url):
        """Descarga unha páxina respectando o intervalo entre peticións."""

        # permito un máximo de tres intentos si falla la conexión
        for intento in range(1, 4):
            elapsed = time.monotonic() - self.last_request

            if elapsed < self.delay:
                time.sleep(self.delay - elapsed)

            try:
                response = self.session.get(
                    url,
                    timeout=self.timeout,
                )
                response.raise_for_status()

                return BeautifulSoup(response.text, "html.parser")

            except requests.RequestException as error:
                logging.warning(
                    "Erro ao acceder a %s (intento %s/3): %s",
                    url,
                    intento,
                    error,
                )

                # no repito la petición si el error HTTP es permanente
                if isinstance(error, requests.HTTPError) and error.response is not None:
                    codigo = error.response.status_code
                    if codigo < 500 and codigo not in (408, 429):
                        return None

            finally:
                self.last_request = time.monotonic()

        return None

    @staticmethod
    def get_links(soup, base_url=BASE_URL):
        """Obtén os enlaces dunha páxina como texto e URL absoluta."""

        if soup is None:
            return []

        links = []

        for anchor in soup.find_all("a", href=True):
            text = anchor.get_text(" ", strip=True)
            href = urljoin(base_url, anchor["href"])

            if text:
                links.append({
                    "text": text,
                    "url": href,
                })

        return links

    def discover_editions(self, historic_url=None):
        """Descobre as edicións adultas dispoñibles no histórico."""

        if historic_url is None:
            historic_url = f"{BASE_URL}/es/page/historico"

        soup = self.get_soup(historic_url)

        if soup is None:
            return []

        # Localizar o iframe que contén o histórico de resultados.
        iframe = soup.find("iframe", src=True)

        if iframe:
            results_url = urljoin(historic_url, iframe["src"])
            results_soup = self.get_soup(results_url)
        else:
            results_url = historic_url
            results_soup = soup

        if results_soup is None:
            return []

        editions = {}

        for link in self.get_links(results_soup, base_url=results_url):
            name = link["text"].strip()
            upper_name = name.upper()
            path = link["url"].replace(
                "https://corunacorre.ovh", ""
            ).replace(
                "https://corunacorre.com", ""
            )

            if not EDITION_PATTERN.search(path):
                continue

            # Excluír explicitamente as edicións de menores.
            if "MENORES" in upper_name:
                continue

            # Admitir edicións etiquetadas como ADULTOS e as antigas
            # que só indican o ano ou o período.
            if "ADULTOS" in upper_name or re.match(r"^\d{4}", name):
                editions[link["url"]] = {
                    "name": name,
                    "url": link["url"],
                }

        logging.info("Edicións adultas descubertas: %s", len(editions))

        return list(editions.values())

    def discover_current_editions(self, results_url=None):
        """Descobre as edicións dispoñibles desde a páxina de resultados."""
        if results_url is None:
            results_url = f"{BASE_URL}/es/web/resultado/"

        soup = self.get_soup(results_url)

        if soup is None:
            return []

        editions = {}

        for link in self.get_links(soup, base_url=results_url):
            path = urlparse(link["url"]).path

            if not EDITION_PATTERN.search(path):
                continue

            name = link["text"].strip()
            year_match = re.search(r"\b(20\d{2})\b", name)

            if year_match is None and "ACTUAL" in name.upper():
                edition_soup = self.get_soup(link["url"])
                title = (
                    edition_soup.title.get_text(" ", strip=True)
                    if edition_soup and edition_soup.title
                    else ""
                )
                year_match = re.search(r"\b(20\d{2})\b", title)

            if year_match is None:
                logging.warning(
                    "Non se puido identificar o ano da edición: %s",
                    name,
                )
                continue

            year = int(year_match.group(1))
            editions[link["url"]] = {
                "name": str(year),
                "url": link["url"],
            }

        logging.info(
            "Edicións descubertas desde Resultados: %s",
            len(editions),
        )
        return list(editions.values())

    def discover_editions_for_year(self, year):
        """Descobre a edición dun ano concreto na páxina de resultados."""

        editions = [
            edition
            for edition in self.discover_current_editions()
            if edition["name"] == str(year)
        ]

        logging.info(
            "Edicións descubertas para %s: %s",
            year,
            len(editions),
        )
        return editions

    def discover_edition_events(self, edition_url, edition_name=None):
        """Localiza a páxina de eventos dunha edición."""

        # As edicións antigas teñen estruturas de navegación diferentes.
        manual_events = self.get_manual_events(edition_name)

        if manual_events is not None:
            logging.info(
                "Usando carreiras adultas definidas para %s: %s",
                edition_name,
                len(manual_events),
            )
            return manual_events

        if edition_url.rstrip("/").endswith("/eventos"):
            return self.discover_events(edition_url)

        soup = self.get_soup(edition_url)

        if soup is None:
            return []

        event_pages = []

        for link in self.get_links(soup, base_url=edition_url):
            path = urlparse(link["url"]).path

            if path.rstrip("/").endswith("/eventos"):
                event_pages.append(link["url"])

        if event_pages:
            events_url = event_pages[0]
        else:
            events_url = urljoin(
                edition_url.rstrip("/") + "/",
                "eventos",
            )

        return self.discover_events(events_url)

    def discover_events(self, events_url):
        """Descobre as carreiras dunha edición."""

        soup = self.get_soup(events_url)

        if soup is None:
            return []

        events = {}
        for link in self.get_links(soup, base_url=events_url):
            path = link["url"].replace(BASE_URL, "")

            if EVENT_PATTERN.search(path):
                events[link["url"]] = {
                    "name": link["text"],
                    "url": link["url"],
                    "date": self.discover_event_date(link["url"]),
                }

        logging.info(
            "Carreiras descubertas en %s: %s",
            events_url,
            len(events),
        )

        return list(events.values())

    def discover_event_date(self, event_url):
        """Obtén a data da ficha oficial asociada a un evento de resultados."""

        match = re.search(
            r"/resultado/evento-(\d+)/?$",
            urlparse(event_url).path,
        )

        if match is None:
            logging.warning(
                "Non se pode localizar a ficha do evento para obter a data: %s",
                event_url,
            )
            return None

        detail_url = urljoin(
            event_url,
            f"/es/web/evento/{match.group(1)}/",
        )
        soup = self.get_soup(detail_url)

        if soup is None:
            return None

        schedule = soup.find(id="horarios")
        date_text = schedule.get_text(" ", strip=True) if schedule else ""
        date_match = EVENT_DATE_PATTERN.search(date_text)

        if date_match is None:
            logging.warning(
                "Non se puido identificar a data na ficha do evento: %s",
                detail_url,
            )
            return None

        month = MONTHS.get(date_match.group("month").casefold())

        if month is None:
            logging.warning(
                "Mes non recoñecido na data da carreira en %s",
                detail_url,
            )
            return None

        try:
            return date(
                int(date_match.group("year")),
                month,
                int(date_match.group("day")),
            )
        except ValueError:
            logging.warning(
                "Data non válida na ficha do evento: %s",
                detail_url,
            )
            return None

    def discover_absolute_category(self, event_url):
        """
        Localiza a categoría adulta ou devolve a URL se xa é unha
        competición adulta ou unha páxina directa de resultados absolutos.
        """

        path = urlparse(event_url).path

        # Se xa é unha páxina de competición, non hai que buscar categoría.
        if COMPETITION_PATTERN.search(path):
            return event_url

        soup = self.get_soup(event_url)

        if soup is None:
            return None

        adult_patterns = [
            ABSOLUTE_PATTERN,
            re.compile(
                r"^ADULTOS\s*\(NACIDOS EN 1997 Y ANTERIORES\)$",
                re.IGNORECASE,
            ),
        ]

        for link in self.get_links(soup, base_url=event_url):
            label = link["text"].strip()

            if any(pattern.fullmatch(label) for pattern in adult_patterns):
                logging.info("Categoría adulta localizada: %s", link["url"])
                return link["url"]

        title = soup.title.get_text(" ", strip=True) if soup.title else ""

        title_upper = title.upper()

        if (
            "PRUEBA ABSOLUTA" in title_upper
            or title_upper.rstrip().endswith("ABSOLUTA")
        ):
            logging.info("Resultados absolutos directos: %s", event_url)
            return event_url

        logging.warning("Non se atopou categoría adulta en %s", event_url)
        return None

    def get_manual_events(self, edition_name):
        """Obtén as carreiras das edicións antigas."""

        if not edition_name:
            return None

        normalized = " ".join(edition_name.split())

        if normalized.startswith("2012"):
            edition_key = "2012"
        elif normalized.startswith("2013") and "2014" in normalized:
            edition_key = "2013 - 2014"
        elif normalized.startswith("2014") and "2015" in normalized:
            edition_key = "2014 - 2015"
        else:
            return None

        events_by_edition = {
            "2012": EVENTS_2012,
            "2013 - 2014": EVENTS_2013_2014,
            "2014 - 2015": EVENTS_2014_2015,
        }

        events = events_by_edition[edition_key]
        resolved_events = []

        for event in events:
            event_path = urlparse(event["url"]).path

            if COMPETITION_PATTERN.search(event_path):
                competition_url = event["url"]
            else:
                competition_url = self.discover_competition_url(
                    event["url"]
                )

            if competition_url is None:
                logging.warning(
                    "Non se puido descubrir a competición de %s",
                    event["name"],
                )
                continue

            resolved_events.append({
                "name": event["name"],
                "url": competition_url,
            })

        return resolved_events

    def discover_competition_url(self, event_url):
        """Obtén a URL da competición a partir da páxina do evento."""

        soup = self.get_soup(event_url)

        if soup is None:
            logging.warning(
                "Non se puido descargar o evento: %s",
                event_url,
            )
            return None

        form = soup.find("form", action=True)

        if form is None:
            logging.warning(
                "Non se atopou o formulario de competición en %s",
                event_url,
            )
            return None

        return urljoin(event_url, form["action"])