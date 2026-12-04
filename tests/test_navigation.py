from datetime import date

from bs4 import BeautifulSoup

from src.navigation import ABSOLUTE_PATTERN, CorunaCorreNavigator


def test_discover_current_editions_includes_year_from_current_edition_title():
    results_url = "https://corunacorre.com/es/web/resultado/"
    current_url = "https://corunacorre.com/es/web/resultado/edicion-63"
    editions_html = BeautifulSoup(
        """
        <a href="/es/web/resultado/edicion-63">Edición Actual</a>
        <a href="/es/web/resultado/edicion-58">2025</a>
        <a href="/es/web/resultado/edicion-55">2024</a>
        """,
        "html.parser",
    )
    current_html = BeautifulSoup(
        "<title>Resultados de Circuito Coruña Corre 2026</title>",
        "html.parser",
    )
    navigator = CorunaCorreNavigator()
    navigator.get_soup = lambda url: {
        results_url: editions_html,
        current_url: current_html,
    }.get(url)

    editions = navigator.discover_current_editions(results_url)

    assert [(edition["name"], edition["url"]) for edition in editions] == [
        ("2026", current_url),
        ("2025", "https://corunacorre.com/es/web/resultado/edicion-58"),
        ("2024", "https://corunacorre.com/es/web/resultado/edicion-55"),
    ]


def test_absolute_category_pattern_accepts_year_specific_cutoffs():
    assert ABSOLUTE_PATTERN.fullmatch("ABSOLUTA (2008 e anteriores)")
    assert ABSOLUTE_PATTERN.fullmatch("ABSOLUTA (2007 e anteriores)")
    assert ABSOLUTE_PATTERN.fullmatch("ABSOLUTA (2006 e anteriores)")


def test_discover_event_date_reads_the_official_event_details():
    event_url = "https://corunacorre.com/es/web/resultado/evento-3210"
    detail_url = "https://corunacorre.com/es/web/evento/3210/"
    details = BeautifulSoup(
        """
        <div id="horarios">
            <p><strong>14 de Marzo de 2026 a las 17:00</strong></p>
        </div>
        """,
        "html.parser",
    )
    navigator = CorunaCorreNavigator()
    navigator.get_soup = lambda url: details if url == detail_url else None

    assert navigator.discover_event_date(event_url) == date(2026, 3, 14)


def test_discover_events_includes_the_event_date():
    events_url = "https://corunacorre.com/es/web/resultado/edicion-63/eventos"
    event_url = "https://corunacorre.com/es/web/resultado/evento-3210"
    events_page = BeautifulSoup(
        '<a href="/es/web/resultado/evento-3210">Carrera</a>',
        "html.parser",
    )
    navigator = CorunaCorreNavigator()
    navigator.get_soup = lambda url: events_page
    navigator.discover_event_date = lambda url: date(2026, 3, 14)

    events = navigator.discover_events(events_url)

    assert events == [{
        "name": "Carrera",
        "url": event_url,
        "date": date(2026, 3, 14),
    }]
def test_discover_editions_for_year_excludes_other_years():
    navigator = CorunaCorreNavigator()
    navigator.discover_current_editions = lambda: [
        {"name": "2026", "url": "https://example.com/2026"},
        {"name": "2025", "url": "https://example.com/2025"},
        {"name": "2024", "url": "https://example.com/2024"},
    ]

    assert navigator.discover_editions_for_year(2025) == [
        {"name": "2025", "url": "https://example.com/2025"},
    ]
