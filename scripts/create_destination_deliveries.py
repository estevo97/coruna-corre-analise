"""Crea las tres entregas diferenciadas por destinatario."""

from pathlib import Path
import re

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]

PARTICIPATIONS_FILE = PROJECT_ROOT / "data" / "processed" / "participacions.parquet"
RACES_FILE = PROJECT_ROOT / "data" / "processed" / "carreiras.parquet"
INTEGRATED_FILE = PROJECT_ROOT / "data" / "clean" / "integracion" / "resultados_integrados_2026.parquet"
OUTPUT_DIR = PROJECT_ROOT / "output"

K_MINIMO = 5


def extraer_sexo(valor):
    if pd.isna(valor):
        return pd.NA
    coincidencia = re.match(r"^([MF])-", str(valor).strip())
    return coincidencia.group(1) if coincidencia else pd.NA


def generalizar_categoria(valor):
    if pd.isna(valor):
        return "non_informada"
    texto = str(valor).strip().upper()

    if texto.startswith("SUB20"):
        return "sub20"
    if texto.startswith("SUB23"):
        return "sub23"
    if texto.startswith("SNR"):
        return "senior"
    if texto.startswith("MS"):
        return "master"
    if texto.startswith("ESP"):
        return "especial"
    return "outra"


def crear_entrega_prensa(participacions, carreiras):
    destino = OUTPUT_DIR / "prensa"
    destino.mkdir(parents=True, exist_ok=True)

    datos = participacions.merge(
        carreiras[
            ["id_carreira", "nome_carreira"]
        ],
        on="id_carreira",
        how="left",
        validate="many_to_one",
    )
    datos["sexo"] = datos["puesto_sexo"].apply(extraer_sexo)
    datos["categoria_agregada"] = datos["puesto_categoria"].apply(
        generalizar_categoria
    )

    agregados = (
        datos.groupby(
            [
                "id_carreira",
                "nome_carreira",
                "orden_circuito",
                "sexo",
                "categoria_agregada",
            ],
            dropna=False,
        )
        .agg(
            participantes=("id_participante", "nunique"),
            inscritos_circuito=(
                "inscrito_circuito",
                lambda serie: serie.fillna(False).astype(bool).sum(),
            ),
        )
        .reset_index()
    )
    agregados["porcentaxe_inscritos"] = (
        100
        * agregados["inscritos_circuito"]
        / agregados["participantes"]
    ).round(2)
    agregados = agregados.loc[
        agregados["participantes"].ge(K_MINIMO)
    ].reset_index(drop=True)

    agregados.to_csv(destino / "participacion_agregada.csv", index=False)

    texto = """# Entrega para prensa municipal

## Contido
La entrega contiene cifras agregadas de participación por carrera, sexo
generalizado y categoría adulta generalizada.

## Protección aplicada
- Solo se usan tablas agregadas.
- No se incluyen nombres, apellidos, dorsales ni identificadores individuales.
- El sexo se mantiene como M/F y las categorías se agrupan en sub20,
  sub23, sénior, máster, especial ou outra.
- Se eliminan las celdas con menos de 5 participantes.

## Por qué es adecuada
Permite informar sobre participación sin ofrecer datos sobre personas
concretas. No hay una tabla fila a fila ni identificadores pseudónimos.

## Archivo
- `participacion_agregada.csv`
"""
    (destino / "README.md").write_text(texto, encoding="utf-8")


def crear_entrega_investigacion(participacions, carreiras):
    destino = OUTPUT_DIR / "investigacion"
    destino.mkdir(parents=True, exist_ok=True)

    datos = participacions.merge(
        carreiras[
            ["id_carreira", "nome_carreira"]
        ],
        on="id_carreira",
        how="left",
        validate="many_to_one",
    )
    datos["sexo"] = datos["puesto_sexo"].apply(extraer_sexo)
    datos["categoria_agregada"] = datos["puesto_categoria"].apply(
        generalizar_categoria
    )
    datos["tiempo_segundos"] = (
        datos["tiempo"]
        .apply(lambda valor: valor.total_seconds() if pd.notna(valor) else pd.NA)
    )
    datos["percentil_sexo"] = (
        datos.groupby(["id_carreira", "sexo"])["tiempo_segundos"]
        .rank(pct=True, method="average")
    )

    equivalencias = (
        datos.groupby(
            ["id_carreira", "sexo", "categoria_agregada"],
            dropna=False,
        )["id_participante"]
        .nunique()
        .reset_index(name="k")
    )

    datos = datos.merge(
        equivalencias,
        on=["id_carreira", "sexo", "categoria_agregada"],
        how="left",
        validate="many_to_one",
    )
    investigacion = datos.loc[
        datos["k"].ge(K_MINIMO),
        [
            "id_participante",
            "id_carreira",
            "orden_circuito",
            "sexo",
            "categoria_agregada",
            "puesto",
            "tiempo_segundos",
            "percentil_sexo",
            "inscrito_circuito",
            "estado_identificacion",
            "k",
        ],
    ].copy()

    investigacion.to_csv(destino / "rendemento_pseudonimizado.csv", index=False)
    equivalencias.to_csv(destino / "k_por_equivalencia.csv", index=False)

    k_minimo_real = int(investigacion["k"].min()) if not investigacion.empty else 0
    filas_suprimidas = int(len(datos) - len(investigacion))

    texto = f"""# Entrega para investigación deportiva

## Contido
La entrega contiene una fila por participación y permite estudiar la evolución
de participantes pseudónimos a través del circuito.

Campos principales:
- `id_participante`: pseudónimo HMAC-SHA256.
- carrera y orden.
- sexo generalizado.
- categoría adulta generalizada.
- puesto, tiempo en segundos y percentil dentro del sexo.
- condición de inscripción en el circuito.
- estado de identificación.

## Protección aplicada
- Se eliminan nombres, apellidos y dorsales.
- Los participantes se representan mediante el pseudónimo HMAC-SHA256.
- Las categorías detalladas se generalizan en sub20, sub23, sénior,
  máster, especial ou outra.
- Se aplica supresión de grupos pequeños con umbral k = {K_MINIMO}.
- K mide participantes pseudónimos distintos dentro de cada combinación
  de carrera, sexo y categoría generalizada.
- El k mínimo de los grupos conservados es {k_minimo_real}.
- Se suprimieron {filas_suprimidas} filas de grupos con k inferior a {K_MINIMO}.

## Por qué es adecuada
La pseudonimización permite vincular participaciones sin revelar nombres,
mientras las categorías generalizadas reducen la granularidad. El cálculo
de k evita entregar comparaciones de grupos demasiado pequeños.

## Limitaciones
HMAC no constituye anonimización irreversible. Esta entrega debe mantenerse
en un entorno de investigación autorizado y no debe combinarse con los
datos identificativos.

## Archivos
- `rendemento_pseudonimizado.csv`
- `k_por_equivalencia.csv`
"""
    (destino / "README.md").write_text(texto, encoding="utf-8")


def crear_entrega_organizacion(integrados, carreiras):
    destino = OUTPUT_DIR / "organizacion"
    destino.mkdir(parents=True, exist_ok=True)

    datos = integrados.merge(
        carreiras[
            ["nome_carreira", "id_carreira", "orden_circuito"]
        ],
        left_on="carreira",
        right_on="nome_carreira",
        how="left",
        validate="many_to_one",
    )
    operativa = datos[
        [
            "id_carreira",
            "orden_circuito",
            "carreira",
            "dorsal",
            "puesto",
            "puesto_sexo",
            "inscrito_circuito",
        ]
    ].copy()
    operativa.to_csv(destino / "xestion_operativa.csv", index=False)

    texto = """# Entrega restringida para la organización del circuito

## Contido
La entrega contiene únicamente los campos operativos necesarios para
relacionar un dorsal con una carrera:
- identificador y nombre de la carrera;
- orden dentro del circuito;
- dorsal;
- puesto y puesto por sexo;
- condición de inscripción.

No contiene nombres ni apellidos, y no se entrega a terceros.

## Minimización
No se incluyen tiempos detallados, categoría individual, datos de enlace,
HMAC ni tablas de análisis. Estos campos no son necesarios para el control
operativo básico y pueden aumentar el riesgo si el fichero se comparte.

## Uso permitido
La organización puede usar este fichero para comprobar dorsales y
participación durante la gestión del circuito. Debe almacenarse con acceso
restringido, cifrado en reposo y con control de compartición.

El dorsal es un identificador personal de uso operativo. No debe convertirse
en una publicación pública ni enviarse a proveedores externos.

## Archivo
- `xestion_operativa.csv`
"""
    (destino / "README.md").write_text(texto, encoding="utf-8")


def main():
    participacions = pd.read_parquet(PARTICIPATIONS_FILE)
    carreiras = pd.read_parquet(RACES_FILE)
    integrados = pd.read_parquet(INTEGRATED_FILE)

    crear_entrega_prensa(participacions, carreiras)
    crear_entrega_investigacion(participacions, carreiras)
    crear_entrega_organizacion(integrados, carreiras)

    print("Entregas creadas en:", OUTPUT_DIR)


if __name__ == "__main__":
    main()
