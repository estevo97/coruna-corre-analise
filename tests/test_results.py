from unittest.mock import Mock

from bs4 import BeautifulSoup
from src.results import CorunaCorreResults


def crear_pagina(siguiente=False):
    # preparo una página con un resultado de ejemplo
    html = """
    <table>
        <tr>
            <td>1</td>
            <td>25</td>
            <td>Nombre</td>
            <td>Apellidos</td>
            <td>1</td>
            <td>1</td>
            <td>00:25:30</td>
        </tr>
    </table>
    """

    if siguiente:
        html += '<a href="?page=2">Siguiente</a>'

    return BeautifulSoup(html, "html.parser")


def test_descarga_completa():
    # simulo dos páginas que se descargan correctamente
    navigator = Mock()
    navigator.get_soup.side_effect = [
        crear_pagina(siguiente=True),
        crear_pagina(),
    ]

    scraper = CorunaCorreResults(navigator)
    resultados = scraper.scrape_competition(
        "https://corunacorre.com/resultados"
    )

    assert len(resultados) == 2
    assert scraper.descarga_completa is True


def test_descarga_incompleta():
    # simulo un fallo al descargar la segunda página
    navigator = Mock()
    navigator.get_soup.side_effect = [
        crear_pagina(siguiente=True),
        None,
    ]

    scraper = CorunaCorreResults(navigator)
    resultados = scraper.scrape_competition(
        "https://corunacorre.com/resultados"
    )

    assert len(resultados) == 1
    assert scraper.descarga_completa is False


def test_fallo_primera_pagina():
    # simulo un fallo antes de obtener ningún resultado
    navigator = Mock()
    navigator.get_soup.return_value = None

    scraper = CorunaCorreResults(navigator)
    resultados = scraper.scrape_competition(
        "https://corunacorre.com/resultados"
    )

    assert len(resultados) == 0
    assert scraper.descarga_completa is False
