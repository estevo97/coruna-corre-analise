
import argparse
import time
from pathlib import Path
from urllib.parse import urljoin
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup


BASE = "https://corunacorre.com/"
URL_INSCRITOS = urljoin(BASE, "es/web/inscripcion/listado/")
CABECEIRAS = {
    "User-Agent": "E4_Concellos (carolinamesacurso@gmail.com)"
}
PAUSA = 1.0
TIMEOUT = 10

# Ruta do proxecto, independentemente do directorio desde o que se execute
PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW = PROJECT_ROOT / "data" / "raw" / "inscritos"



def comprobar_robots(session):
    """Consulta robots.txt se existe; se non, continúa coas pausas definidas."""
    url_robots = urljoin(BASE, "/robots.txt")

    resposta = session.get(url_robots, timeout=TIMEOUT)

    if resposta.status_code == 404:
        print("robots.txt non dispoñible. Continuando coa pausa definida.")
        return 0

    resposta.raise_for_status()

    robots = RobotFileParser()
    robots.set_url(resposta.url)
    robots.parse(resposta.text.lstrip("\ufeff").splitlines())

    if not robots.can_fetch(CABECEIRAS["User-Agent"], URL_INSCRITOS):
        raise PermissionError(
            f"O acceso a {URL_INSCRITOS} non está permitido por robots.txt"
        )

    return robots.crawl_delay(CABECEIRAS["User-Agent"])



def scrapear_inscritos(forzar=False):
    """Descarga e garda todas as páxinas do listado de inscritos."""
    RAW.mkdir(parents=True, exist_ok=True)

    with requests.Session() as session:
        session.headers.update(CABECEIRAS)

        crawl_delay = comprobar_robots(session)
        pausa = max(PAUSA, crawl_delay or 0)

        url = URL_INSCRITOS
        numero_pagina = 1

        while url:
            resposta = session.get(url, timeout=TIMEOUT)
            resposta.raise_for_status()

            ficheiro = RAW / f"pagina_{numero_pagina}.html"

            if forzar or not ficheiro.exists():
                ficheiro.write_bytes(resposta.content)
                estado = "gardada"
            else:
                estado = "xa existía"

            print(f"Página {numero_pagina}: {estado}")

            sopa = BeautifulSoup(resposta.content, "html.parser")

            seguinte = next(
                (
                    enlace
                    for enlace in sopa.select("a[href]")
                    if enlace.get_text(strip=True).lower() == "siguiente"
                ),
                None
            )

            url = (
                urljoin(resposta.url, seguinte["href"])
                if seguinte
                else None
            )

            numero_pagina += 1

            if url:
                time.sleep(pausa)


def main():
    parser = argparse.ArgumentParser(
        description="Descarga as páxinas HTML dos inscritos en Coruña Corre."
    )
    parser.add_argument(
        "--forzar",
        action="store_true",
        help="Volver descargar as páxinas aínda que xa existan."
    )
    args = parser.parse_args()

    scrapear_inscritos(forzar=args.forzar)


if __name__ == "__main__":
    main()
