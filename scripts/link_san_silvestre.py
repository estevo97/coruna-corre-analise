
"""Cruza San Silvestre con Coruña Corre mediante HMAC-SHA256.

Utiliza el mismo secreto HMAC y la misma normalización de nombres
en ambas fuentes.

No modifica los datos originales ni los archivos generados por
protect_data.py.

Las coincidencias se clasifican de forma conservadora: compartir
un nombre no demuestra por sí solo que se trate de la misma persona.
"""

import pandas as pd

from scripts.protect_data import (
    cargar_secreto,
    cargar_datos,
    crear_catalogo_carreiras,
    clasificar_identidades,
    generar_id,
    PROJECT_ROOT,
)


# ------------------------------------------------------------
# 1. RUTAS Y CONFIGURACIÓN
# ------------------------------------------------------------

SAN_FILE = (
    PROJECT_ROOT
    / "data"
    / "clean"
    / "san_silvestre"
    / "resultados_san_silvestre.parquet"
)

OUTPUT_DIR = PROJECT_ROOT / "data" / "processed"

OUTPUT_CRUCE = (
    OUTPUT_DIR / "cruce_san_silvestre_coruna.csv"
)

OUTPUT_RESUMEN = (
    OUTPUT_DIR / "resumen_cruce_san_silvestre_coruna.md"
)

OUTPUT_SEXO = (
    OUTPUT_DIR / "resumen_cruce_por_sexo.csv"
)

AMBITO_CRUCE = "cruce_competiciones"


# ------------------------------------------------------------
# 2. FUNCIONES AUXILIARES
# ------------------------------------------------------------

def generar_id_cruce(secret, nombre_normalizado):
    """Genera un HMAC común para un nombre normalizado."""

    if pd.isna(nombre_normalizado):
        return pd.NA

    nombre = str(nombre_normalizado).strip()

    if not nombre:
        return pd.NA

    return generar_id(
        secret,
        AMBITO_CRUCE,
        nombre,
    )


def convertir_booleano(valor):
    """Convierte distintos formatos de valores booleanos."""

    if pd.isna(valor):
        return False

    if isinstance(valor, bool):
        return valor

    return str(valor).strip().lower() in {
        "true",
        "1",
        "si",
        "sí",
        "yes",
    }


def valor_unico(serie):
    """Devuelve un valor solo cuando existe uno único."""

    valores = serie.dropna().unique()

    if len(valores) == 1:
        return valores[0]

    return pd.NA


# ------------------------------------------------------------
# 3. PREPARAR DATOS DE CORUÑA CORRE
# ------------------------------------------------------------

def preparar_coruna(secret):
    """Prepara los resultados de Coruña Corre para el cruce."""

    original = cargar_datos()

    catalogo = crear_catalogo_carreiras(original)

    clasificado = clasificar_identidades(original)

    df = clasificado.merge(
        catalogo[
            [
                "nome_carreira",
                "id_carreira",
                "orden_circuito",
            ]
        ],
        left_on="carreira",
        right_on="nome_carreira",
        how="left",
        validate="many_to_one",
    )

    if df["id_carreira"].isna().any():
        raise ValueError(
            "Hay resultados de Coruña Corre sin carrera asociada."
        )

    # Reproducimos los identificadores protegidos utilizando
    # exactamente la lógica de protect_data.py.
    df["id_participante"] = pd.NA

    validos = df["estado_identificacion"].isin(
        ["vinculable", "solo_carrera"]
    )

    df.loc[validos, "id_participante"] = [
        generar_id(secret, ambito, clave)
        for ambito, clave in zip(
            df.loc[validos, "ambito_proteccion"],
            df.loc[validos, "clave_proteccion"],
        )
    ]

    # HMAC del nombre normalizado para poder comparar fuentes.
    df["id_cruce_nombre"] = (
        df["nombre_normalizado"].apply(
            lambda nombre: generar_id_cruce(secret, nombre)
        )
    )

    df["es_dudoso"] = (
        df["identidade_dubidosa"]
        .apply(convertir_booleano)
    )

    df["inscrito_bool"] = (
        df["inscrito_circuito"]
        .apply(convertir_booleano)
    )

    return df


# ------------------------------------------------------------
# 4. PREPARAR DATOS DE SAN SILVESTRE
# ------------------------------------------------------------

def preparar_san_silvestre(secret):
    """Prepara los resultados de San Silvestre."""

    if not SAN_FILE.exists():
        raise FileNotFoundError(
            f"No se encuentra el archivo: {SAN_FILE}"
        )

    san = pd.read_parquet(SAN_FILE)

    columnas_necesarias = {
        "nombre_normalizado",
        "sexo",
    }

    faltantes = columnas_necesarias - set(san.columns)

    if faltantes:
        raise ValueError(
            f"Faltan columnas en San Silvestre: {faltantes}"
        )

    san["id_cruce_nombre"] = (
        san["nombre_normalizado"].apply(
            lambda nombre: generar_id_cruce(secret, nombre)
        )
    )

    if san["id_cruce_nombre"].isna().any():
        raise ValueError(
            "Hay nombres sin identificador HMAC en San Silvestre."
        )

    return san


# ------------------------------------------------------------
# 5. AGRUPAR SAN SILVESTRE
# ------------------------------------------------------------

def agregar_san_silvestre(san):
    """Agrupa los registros de San Silvestre por nombre."""

    return (
        san.groupby("id_cruce_nombre")
        .agg(
            registros_san=("id_cruce_nombre", "size"),
            sexo=("sexo", valor_unico),
        )
        .reset_index()
    )


# ------------------------------------------------------------
# 6. AGRUPAR CORUÑA CORRE
# ------------------------------------------------------------

def agregar_coruna(coruna):
    """Agrupa los resultados de Coruña Corre por nombre."""

    def resumir_grupo(grupo):
        ids = grupo["id_participante"].dropna().unique()

        inscritos = (
            grupo["inscrito_circuito"]
            .dropna()
            .apply(convertir_booleano)
            .unique()
        )

        return pd.Series(
            {
                "registros_coruna": len(grupo),
                "carreras_coruna": grupo["id_carreira"].nunique(),
                "participantes_coruna": len(ids),
                "tiene_dudosos": grupo["es_dudoso"].any(),
                "tiene_no_resolubles": (
                    grupo["estado_identificacion"]
                    .eq("no_resoluble")
                    .any()
                ),
                "valores_inscripcion": len(inscritos),
                "inscrito_circuito": (
                    inscritos[0]
                    if len(inscritos) == 1
                    else pd.NA
                ),
            }
        )

    return (
        coruna.groupby("id_cruce_nombre")
        .apply(resumir_grupo, include_groups=False)
        .reset_index()
    )


# ------------------------------------------------------------
# 7. CLASIFICAR LAS COINCIDENCIAS
# ------------------------------------------------------------

def clasificar_cruce(fila):
    """Clasifica cada coincidencia de forma conservadora."""

    if pd.isna(fila["registros_coruna"]):
        return "sin_coincidencia"

    if fila["registros_san"] > 1:
        return "ambiguo_san_silvestre"

    if fila["tiene_dudosos"] or fila["tiene_no_resolubles"]:
        return "ambiguo_por_identificacion"

    if fila["participantes_coruna"] == 0:
        return "no_resoluble_coruna"

    if fila["participantes_coruna"] > 1:
        return "ambiguo_coruna"

    if fila["valores_inscripcion"] != 1:
        return "inscripcion_inconsistente"

    return "candidato_unico"


# ------------------------------------------------------------
# 8. REALIZAR EL CRUCE
# ------------------------------------------------------------

def crear_cruce(san, coruna):
    """Cruza ambas fuentes mediante los HMAC de los nombres."""

    san_agrupado = agregar_san_silvestre(san)

    coruna_agrupado = agregar_coruna(coruna)

    cruce = san_agrupado.merge(
        coruna_agrupado,
        on="id_cruce_nombre",
        how="left",
        validate="one_to_one",
    )

    cruce["clasificacion"] = cruce.apply(
        clasificar_cruce,
        axis=1,
    )

    # Solo se atribuye la inscripción a coincidencias
    # clasificadas como candidatas únicas.
    cruce["inscrito_circuito_confirmado"] = pd.NA

    candidatos = cruce["clasificacion"].eq("candidato_unico")

    cruce.loc[
        candidatos,
        "inscrito_circuito_confirmado",
    ] = cruce.loc[
        candidatos,
        "inscrito_circuito",
    ]

    return cruce


# ------------------------------------------------------------
# 9. GUARDAR RESULTADOS Y GENERAR INFORME
# ------------------------------------------------------------

def guardar_resultados(cruce):
    """Guarda el cruce anonimizado y sus resúmenes."""

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    columnas_auditoria = [
        "id_cruce_nombre",
        "registros_san",
        "sexo",
        "registros_coruna",
        "carreras_coruna",
        "participantes_coruna",
        "tiene_dudosos",
        "tiene_no_resolubles",
        "clasificacion",
        "inscrito_circuito_confirmado",
    ]

    # El CSV no contiene nombres ni apellidos.
    auditoria = cruce[columnas_auditoria].copy()

    auditoria.to_csv(
        OUTPUT_CRUCE,
        index=False,
    )

    # Estadísticas generales.
    total_registros_san = int(
        cruce["registros_san"].sum()
    )

    nombres_san = len(cruce)

    coincidencias = cruce[
        cruce["registros_coruna"].notna()
    ]

    total_nombres_coincidentes = len(coincidencias)

    candidatos = cruce[
        cruce["clasificacion"].eq("candidato_unico")
    ].copy()

    total_candidatos = len(candidatos)

    total_inscritos = int(
        candidatos["inscrito_circuito_confirmado"]
        .fillna(False)
        .astype(bool)
        .sum()
    )

    total_no_inscritos = (
        total_candidatos - total_inscritos
    )

    # Recuento de las distintas clasificaciones.
    clasificaciones = (
        cruce["clasificacion"]
        .value_counts()
        .to_dict()
    )

    # Resumen por sexo, únicamente para candidatos únicos.
    resumen_sexo = (
        candidatos.groupby("sexo", dropna=False)
        .agg(
            coincidencias=("id_cruce_nombre", "size"),
            inscritos_circuito=(
                "inscrito_circuito_confirmado",
                lambda serie: (
                    serie.fillna(False)
                    .astype(bool)
                    .sum()
                ),
            ),
        )
        .reset_index()
    )

    resumen_sexo.to_csv(
        OUTPUT_SEXO,
        index=False,
    )

    # Informe metodológico.
    lineas = [
        "# Cruce San Silvestre - Coruña Corre",
        "",
        "## 1. Metodología",
        "",
        "Se han comparado los resultados de San Silvestre "
        "con los resultados de las carreras de Coruña Corre.",
        "",
        "La comparación se realiza mediante nombres normalizados. "
        "Se utiliza la misma función de normalización que en "
        "el proceso de integración de Coruña Corre.",
        "",
        "Para proteger la información personal, se genera un "
        "identificador HMAC-SHA256 a partir del nombre normalizado "
        "y del secreto utilizado por el proyecto.",
        "",
        "Los identificadores HMAC permiten comparar ambas fuentes "
        "sin incluir nombres ni apellidos en el archivo de cruce.",
        "",
        "## 2. Resultados generales",
        "",
        f"- Registros de San Silvestre: {total_registros_san}",
        f"- Nombres normalizados diferentes en San Silvestre: {nombres_san}",
        f"- Nombres coincidentes entre ambas fuentes: {total_nombres_coincidentes}",
        f"- Candidatos únicos: {total_candidatos}",
        f"- Candidatos inscritos en el circuito: {total_inscritos}",
        f"- Candidatos no inscritos en el circuito: {total_no_inscritos}",
        "",
        "## 3. Clasificación de coincidencias",
        "",
    ]

    for clasificacion, cantidad in sorted(clasificaciones.items()):
        lineas.append(
            f"- {clasificacion}: {cantidad}"
        )

    lineas.extend(
        [
            "",
            "## 4. Resultados por sexo",
            "",
            resumen_sexo.to_string(index=False),
            "",
            "## 5. Limitaciones",
            "",
            "La coincidencia de nombres no demuestra que dos "
            "registros pertenezcan a la misma persona.",
            "",
            "Dos personas diferentes pueden compartir nombre "
            "y apellidos. En ese caso, el HMAC será idéntico.",
            "",
            "También pueden existir diferencias ortográficas "
            "o variaciones en los nombres que impidan encontrar "
            "coincidencias aunque se trate de la misma persona.",
            "",
            "La repetición de un nombre en varias carreras de "
            "Coruña Corre no demuestra por sí sola que sean "
            "personas diferentes. Por prudencia, cuando aparecen "
            "varios identificadores de participante, la coincidencia "
            "se clasifica como ambigua.",
            "",
            "Los registros dudosos o no resolubles no se consideran "
            "coincidencias únicas.",
            "",
            "Por tanto, los candidatos únicos son coincidencias "
            "compatibles con una misma identidad, pero no constituyen "
            "una identificación personal verificada.",
            "",
            "La fuente de San Silvestre no proporciona edades, "
            "por lo que no se realiza un análisis por edad.",
            "",
            "## 6. Archivos generados",
            "",
            f"- `{OUTPUT_CRUCE.relative_to(PROJECT_ROOT)}`",
            f"- `{OUTPUT_SEXO.relative_to(PROJECT_ROOT)}`",
            f"- `{OUTPUT_RESUMEN.relative_to(PROJECT_ROOT)}`",
            "",
        ]
    )

    OUTPUT_RESUMEN.write_text(
        "\n".join(lineas),
        encoding="utf-8",
    )

    # Mostrar resultados en terminal.
    print("\nCRUCE COMPLETADO")
    print("----------------")

    print(
        f"Registros San Silvestre: {total_registros_san}"
    )

    print(
        f"Nombres diferentes en San Silvestre: {nombres_san}"
    )

    print(
        f"Nombres coincidentes: {total_nombres_coincidentes}"
    )

    print(
        f"Candidatos únicos: {total_candidatos}"
    )

    print(
        f"Inscritos en el circuito (candidatos): {total_inscritos}"
    )

    print(
        f"No inscritos en el circuito (candidatos): {total_no_inscritos}"
    )

    print("\nCLASIFICACIÓN:")

    for clasificacion, cantidad in sorted(clasificaciones.items()):
        print(f"{clasificacion}: {cantidad}")

    print("\nARCHIVOS GENERADOS:")

    print(OUTPUT_CRUCE)
    print(OUTPUT_SEXO)
    print(OUTPUT_RESUMEN)


# ------------------------------------------------------------
# 10. EJECUCIÓN PRINCIPAL
# ------------------------------------------------------------

def main():
    print("Cargando secreto HMAC...")
    secret = cargar_secreto()

    print("Preparando datos de Coruña Corre...")
    coruna = preparar_coruna(secret)

    print("Preparando datos de San Silvestre...")
    san = preparar_san_silvestre(secret)

    print("Realizando el cruce...")
    cruce = crear_cruce(san, coruna)

    print("Generando resultados...")
    guardar_resultados(cruce)


if __name__ == "__main__":
    main()
