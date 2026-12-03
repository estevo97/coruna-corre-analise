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
