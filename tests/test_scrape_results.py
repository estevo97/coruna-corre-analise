from datetime import date, timedelta
from types import SimpleNamespace

from scripts import scrape_results


def test_main_skips_future_and_unverified_event_dates(monkeypatch, tmp_path, capsys):
    future_date = date.today() + timedelta(days=1)
    past_date = date.today() - timedelta(days=1)
    events = [
        {"name": "Futura", "url": "future", "date": future_date},
        {"name": "Pasada", "url": "past", "date": past_date},
        {"name": "Sen data", "url": "unknown", "date": None},
        {"name": "Manual histórica", "url": "manual"},
    ]
    scraped_competitions = []

    class FakeNavigator:
        def __init__(self):
            self.scraped_categories = []

        def discover_editions(self):
            return []

        def discover_current_editions(self):
            return [{"name": str(date.today().year), "url": "edition"}]

        # adapto la prueba a la búsqueda de ediciones por año
        def discover_editions_for_year(self, year):
            return [
                edition
                for edition in self.discover_current_editions()
                if edition["name"] == str(year)
            ]

        def discover_edition_events(self, edition_url, edition_name):
            return events

        def discover_absolute_category(self, event_url):
            self.scraped_categories.append(event_url)
            return f"competition-{event_url}"

    class FakeResults:
        def __init__(self, navigator):
            self.navigator = navigator

        def scrape_competition(self, competition_url, **kwargs):
            scraped_competitions.append(competition_url)
            return []

    navigator = FakeNavigator()
    monkeypatch.setattr(
        scrape_results,
        "parse_arguments",
        lambda: SimpleNamespace(periodo="actual"),
    )
    monkeypatch.setattr(scrape_results, "CorunaCorreNavigator", lambda: navigator)
    monkeypatch.setattr(scrape_results, "CorunaCorreResults", FakeResults)
    monkeypatch.setattr(scrape_results, "OUTPUT_DIR", tmp_path)

    scrape_results.main()

    assert navigator.scraped_categories == ["past", "manual"]
    assert scraped_competitions == ["competition-past", "competition-manual"]
    output = capsys.readouterr().out
    assert "Omitida: aínda non celebrada" in output
    assert "Omitida: data non dispoñible" in output


def test_resumen_descargas(monkeypatch, tmp_path, capsys):
    year = date.today().year - 1

    # preparo dos carreras de la edición anterior
    events = [
        {"name": "Completa", "url": "complete"},
        {"name": "Parcial", "url": "partial"},
    ]

    class FakeNavigator:
        def discover_editions_for_year(self, year):
            return [{"name": str(year), "url": "edition"}]

        def discover_edition_events(self, edition_url, edition_name):
            return events

        def discover_absolute_category(self, event_url):
            return event_url

    class FakeResults:
        def __init__(self, navigator):
            self.descarga_completa = False

        def scrape_competition(self, competition_url, **kwargs):
            # simulo una descarga completa y otra incompleta
            self.descarga_completa = competition_url == "complete"

            return [{"puesto": "1", "dorsal": "25"}]

    monkeypatch.setattr(
        scrape_results, "CorunaCorreNavigator", FakeNavigator
    )
    monkeypatch.setattr(
        scrape_results, "CorunaCorreResults", FakeResults
    )
    monkeypatch.setattr(scrape_results, "OUTPUT_DIR", tmp_path)

    archivo = scrape_results.scrape_previous_year()

    # compruebo los estados que aparecen en el resumen
    output = capsys.readouterr().out

    assert f"{year} | Completa | 1 resultados | OK" in output
    assert f"{year} | Parcial | 1 resultados | Incompleta" in output

    # compruebo que se guardaron los resultados
    assert archivo.exists()
    assert archivo.name == f"resultados_{year}.csv"