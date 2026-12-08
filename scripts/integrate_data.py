"""Integra os resultados das carreiras coa lista de inscritos no circuíto.

O módulo:
- identifica os inscritos polo seu dorsal fixo;
- analiza os participantes non inscritos mediante nome normalizado;
- non fusiona automaticamente nomes coincidentes entre carreiras;
- conserva e documenta os casos dubidosos;
- audita os inscritos que teñen dorsal 0.
"""

import unicodedata
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
# Directorios
CLEAN_DIR = PROJECT_ROOT / "data" / "clean"
PRIMER_FILTRO_DIR = CLEAN_DIR / "primer_filtro"
INTEGRACION_DIR = CLEAN_DIR / "integracion"
INCIDENCIAS_DIR = CLEAN_DIR / "integracion_incidencias"

# Datos de entrada
INSCRITOS_FILE = PRIMER_FILTRO_DIR / "inscritos.parquet"
RESULTADOS_FILE = PRIMER_FILTRO_DIR / "resultados_2026.parquet"

# Datos de salida
INTEGRADOS_FILE = INTEGRACION_DIR / "resultados_integrados_2026.parquet"
SEN_INSCRITO_FILE = INTEGRACION_DIR / "resultados_sen_inscrito_2026.parquet"
DUBIDOSOS_FILE = INTEGRACION_DIR / "resultados_dubidosos_identidade_2026.parquet"

DORSAIS_CERO_FILE = INCIDENCIAS_DIR / "auditoria_dorsais_cero_2026.csv"
INCIDENCIAS_FILE = INCIDENCIAS_DIR / "incidencias_integracion_2026.txt"


def normalizar_nombre(nombre, apellidos):
    """Normaliza nome e apelidos: maiúsculas, sen acentos e espazos repetidos."""

    if pd.isna(nombre) or pd.isna(apellidos):
        return None

    texto = f"{nombre} {apellidos}".upper().strip()
    texto = unicodedata.normalize("NFKD", texto)
    texto = "".join(
        caracter
        for caracter in texto
        if not unicodedata.combining(caracter)
    )
    return " ".join(texto.split())


def cargar_datos():
    """Carga os datos limpos de inscritos e resultados."""

    if not INSCRITOS_FILE.exists():
        raise FileNotFoundError(f"Non existe: {INSCRITOS_FILE}")

    if not RESULTADOS_FILE.exists():
        raise FileNotFoundError(f"Non existe: {RESULTADOS_FILE}")

    inscritos = pd.read_parquet(INSCRITOS_FILE)
    resultados = pd.read_parquet(RESULTADOS_FILE)

    return inscritos, resultados


def integrar_datos(inscritos, resultados):
    """Integra resultados, asigna identidades provisionais e detecta dúbidas."""

    columnas_inscritos = {"dorsal", "nombre", "apellidos"}
    columnas_resultados = {"dorsal", "nombre", "apellidos", "carreira"}

    if not columnas_inscritos.issubset(inscritos.columns):
        faltan = columnas_inscritos - set(inscritos.columns)
        raise ValueError(f"Faltan columnas en inscritos: {sorted(faltan)}")

    if not columnas_resultados.issubset(resultados.columns):
        faltan = columnas_resultados - set(resultados.columns)
        raise ValueError(f"Faltan columnas en resultados: {sorted(faltan)}")

    inscritos = inscritos.copy().reset_index(drop=True)
    resultados = resultados.copy().reset_index(drop=True)

    # Identificador técnico para comprobar que cada resultado se conserva.
    resultados["_fila_resultado"] = range(len(resultados))
    inscritos["_fila_inscrito"] = range(len(inscritos))

    # Normalizar dorsais e nomes.
    for df in (inscritos, resultados):
        df["dorsal"] = df["dorsal"].astype("string").str.strip()

    inscritos["nombre_normalizado"] = [
        normalizar_nombre(nombre, apellidos)
        for nombre, apellidos in zip(
            inscritos["nombre"], inscritos["apellidos"]
        )
    ]

    resultados["nombre_normalizado"] = [
        normalizar_nombre(nombre, apellidos)
        for nombre, apellidos in zip(
            resultados["nombre"], resultados["apellidos"]
        )
    ]

    # --------------------------------------------------
    # 1. Auditar inscritos con dorsal 0.
    # --------------------------------------------------

    inscritos_cero = inscritos[
        inscritos["dorsal"].eq("0")
    ].copy()

    dorsales_validos = inscritos[
        inscritos["dorsal"].notna()
        & inscritos["dorsal"].ne("")
        & inscritos["dorsal"].ne("0")
    ].copy()

    candidatos_dorsal = dorsales_validos.loc[
        dorsales_validos["nombre_normalizado"].notna(),
        ["nombre_normalizado", "dorsal"],
    ].rename(columns={"dorsal": "dorsal_candidato"})

    comprobacion_cero = inscritos_cero[
        ["_fila_inscrito", "nombre", "apellidos", "dorsal",
         "nombre_normalizado"]
    ].rename(columns={"dorsal": "dorsal_original"}).merge(
        candidatos_dorsal,
        on="nombre_normalizado",
        how="left",
    )

    if comprobacion_cero.empty:
        comprobacion_cero = pd.DataFrame(
            columns=[
                "nombre", "apellidos", "dorsal_original",
                "dorsal_candidato", "numero_candidatos",
            ]
        )
    else:
        comprobacion_cero["numero_candidatos"] = (
            comprobacion_cero.groupby("_fila_inscrito")[
                "dorsal_candidato"
            ].transform("count")
        )
        comprobacion_cero["numero_candidatos"] = (
            comprobacion_cero["numero_candidatos"].fillna(0).astype(int)
        )

    # Non reasignamos o dorsal 0 automaticamente: os candidatos
    # deben revisarse antes de decidir se son a mesma persoa.

    # --------------------------------------------------
    # 2. Validar dorsais dos inscritos.
    # --------------------------------------------------

    duplicados = dorsales_validos[
        dorsales_validos.duplicated("dorsal", keep=False)
    ].sort_values("dorsal")

    if not duplicados.empty:
        detalle = duplicados[["dorsal", "nombre", "apellidos"]]
        raise ValueError(
            "Hai dorsais duplicados entre os inscritos válidos:\n"
            f"{detalle.to_string(index=False)}"
        )

    # --------------------------------------------------
    # 3. Integrar por dorsal fixo do circuíto.
    # --------------------------------------------------

    inscritos_para_merge = dorsales_validos[
        ["dorsal", "nombre_normalizado"]
    ].rename(
        columns={"nombre_normalizado": "nombre_inscrito_normalizado"}
    )

    integrados = resultados.merge(
        inscritos_para_merge,
        on="dorsal",
        how="left",
        validate="many_to_one",
        indicator="_coincidencia_inscrito",
        sort=False,
    )

    integrados["inscrito_circuito"] = (
        integrados["_coincidencia_inscrito"].eq("both")
    )
    integrados = integrados.drop(columns="_coincidencia_inscrito")

    # Comprobar que o left join non multiplicou nin eliminou resultados.
    if len(integrados) != len(resultados):
        raise ValueError(
            "O merge modificou o número de resultados: "
            f"{len(resultados)} orixinais fronte a {len(integrados)} integrados."
        )

    # --------------------------------------------------
    # 4. Crear columnas de identificación.
    # --------------------------------------------------

    integrados["metodo_identificacion"] = pd.Series(
        pd.NA, index=integrados.index, dtype="string"
    )
    integrados["identificador_provisional"] = pd.Series(
        pd.NA, index=integrados.index, dtype="string"
    )
    integrados["identidade_dubidosa"] = False
    integrados["motivo_incidencia"] = pd.Series(
        pd.NA, index=integrados.index, dtype="string"
    )

    inscritos_circuito = integrados["inscrito_circuito"]
    non_inscritos = ~inscritos_circuito

    # Os inscritos teñen un dorsal fixo: é a clave prioritaria.
    integrados.loc[
        inscritos_circuito, "metodo_identificacion"
    ] = "dorsal_circuito"

    integrados.loc[
        inscritos_circuito, "identificador_provisional"
    ] = (
        "CIRCUITO:"
        + integrados.loc[inscritos_circuito, "dorsal"].astype("string")
    )

    # --------------------------------------------------
    # 5. Analizar participantes non inscritos con nome.
    # --------------------------------------------------

    con_nome = (
        non_inscritos
        & integrados["nombre_normalizado"].notna()
    )

    # Cantas veces aparece o nome en cada carreira?
    frecuencia_nome_carreira = (
        integrados.loc[con_nome]
        .groupby(["carreira", "nombre_normalizado"])["_fila_resultado"]
        .transform("size")
    )

    # En cantas carreiras diferentes aparece ese nome?
    carreiras_por_nome = (
        integrados.loc[con_nome]
        .groupby("nombre_normalizado")["carreira"]
        .nunique()
    )
    nomes_en_varias_carreiras = carreiras_por_nome[
        carreiras_por_nome > 1
    ].index

    indices_nome_multicarreira = integrados.index[
        con_nome
        & integrados["nombre_normalizado"].isin(
            nomes_en_varias_carreiras
        )
    ]

    # Se o nome aparece en carreiras distintas, non podemos saber
    # só co nome se é a mesma persoa ou dúas persoas homónimas.
    integrados.loc[
        indices_nome_multicarreira, "identidade_dubidosa"
    ] = True
    integrados.loc[
        indices_nome_multicarreira, "motivo_incidencia"
    ] = "nome_coincidente_entre_carreiras"

    # --------------------------------------------------
    # 6. Distinguir homónimos dentro dunha mesma carreira.
    # --------------------------------------------------

    repetido_na_carreira = frecuencia_nome_carreira > 1
    indices_nome_repetido = frecuencia_nome_carreira.index[
        repetido_na_carreira
    ]

    dorsal_valido_resultado = (
        integrados["dorsal"].notna()
        & integrados["dorsal"].ne("")
        & integrados["dorsal"].ne("0")
    )

    con_dorsal_local = non_inscritos & dorsal_valido_resultado

    # Un dorsal debe identificar unha única fila dentro desa carreira.
    frecuencia_dorsal_carreira = (
        integrados.loc[con_dorsal_local]
        .groupby(["carreira", "dorsal"])["_fila_resultado"]
        .transform("size")
    )

    dorsal_unico = pd.Series(False, index=integrados.index)
    dorsal_unico.loc[frecuencia_dorsal_carreira.index] = (
        frecuencia_dorsal_carreira.eq(1).to_numpy()
    )

    # Homónimos na mesma carreira con dorsais distintos:
    # son identidades locais distintas, non se fusionan polo nome.
    homonimos_con_dorsal = (
        con_nome
        & integrados.index.isin(indices_nome_repetido)
        & dorsal_unico
        & ~integrados.index.isin(indices_nome_multicarreira)
    )

    integrados.loc[
        homonimos_con_dorsal, "metodo_identificacion"
    ] = "nome_e_dorsal_local"

    integrados.loc[
        homonimos_con_dorsal, "identificador_provisional"
    ] = (
        "LOCAL:"
        + integrados.loc[homonimos_con_dorsal, "carreira"].astype("string")
        + ":"
        + integrados.loc[homonimos_con_dorsal, "dorsal"].astype("string")
    )

    # Se o mesmo nome aparece repetido e o dorsal non permite
    # distinguir as filas, queda como incidencia.
    homonimos_sen_dorsal_unico = (
        con_nome
        & integrados.index.isin(indices_nome_repetido)
        & ~dorsal_unico
        & ~integrados.index.isin(indices_nome_multicarreira)
    )

    integrados.loc[
        homonimos_sen_dorsal_unico, "identidade_dubidosa"
    ] = True
    integrados.loc[
        homonimos_sen_dorsal_unico, "motivo_incidencia"
    ] = "homonimo_na_carreira_sen_dorsal_unico"

    # Nome que aparece unha soa vez no conxunto: identidade provisional.
    nome_unico = (
        con_nome
        & ~integrados.index.isin(indices_nome_multicarreira)
        & ~integrados.index.isin(indices_nome_repetido)
    )

    integrados.loc[
        nome_unico, "metodo_identificacion"
    ] = "nome_unico"

    integrados.loc[
        nome_unico, "identificador_provisional"
    ] = (
        "NOME:"
        + integrados.loc[nome_unico, "nombre_normalizado"].astype("string")
    )

    # --------------------------------------------------
    # 7. Participantes sen nome: só identidade local por dorsal.
    # --------------------------------------------------

    sen_nome = (
        non_inscritos
        & integrados["nombre_normalizado"].isna()
    )

    sen_nome_con_dorsal_unico = sen_nome & dorsal_unico

    integrados.loc[
        sen_nome_con_dorsal_unico, "metodo_identificacion"
    ] = "dorsal_local"

    integrados.loc[
        sen_nome_con_dorsal_unico, "identificador_provisional"
    ] = (
        "LOCAL:"
        + integrados.loc[sen_nome_con_dorsal_unico, "carreira"].astype("string")
        + ":"
        + integrados.loc[sen_nome_con_dorsal_unico, "dorsal"].astype("string")
    )

    sen_nome_sen_dorsal_unico = sen_nome & ~dorsal_unico

    integrados.loc[
        sen_nome_sen_dorsal_unico, "identidade_dubidosa"
    ] = True
    integrados.loc[
        sen_nome_sen_dorsal_unico, "motivo_incidencia"
    ] = "sen_nome_e_sen_dorsal_local_unico"

    # --------------------------------------------------
    # 8. Separar rexistros identificables e dubidosos.
    # --------------------------------------------------

    dubidosos = integrados[
        integrados["identidade_dubidosa"]
    ].copy()

    identificables = integrados[
        ~integrados["identidade_dubidosa"]
    ].copy()

    sen_inscrito = integrados[
        ~integrados["inscrito_circuito"]
    ].copy()

    # --------------------------------------------------
    # 9. Comprobacións de integridade.
    # --------------------------------------------------

    total_original = len(resultados)
    total_final = len(identificables) + len(dubidosos)

    if total_original != total_final:
        raise ValueError(
            "Perdéronse resultados ao separar identificables e dubidosos: "
            f"{total_original} orixinais fronte a {total_final} finais."
        )

    if integrados["_fila_resultado"].duplicated().any():
        raise ValueError(
            "O merge duplicou algunha fila dos resultados."
        )

    if integrados["_fila_resultado"].nunique() != total_original:
        raise ValueError(
            "Hai filas orixinais que non aparecen na integración."
        )

    print("\nRESUMO DA INTEGRACIÓN")
    print("----------------------")
    print(f"Resultados orixinais: {total_original}")
    print(f"Inscritos no circuíto: {int(inscritos_circuito.sum())}")
    print(f"Participantes non inscritos: {len(sen_inscrito)}")
    print(f"Rexistros identificables: {len(identificables)}")
    print(f"Rexistros dubidosos: {len(dubidosos)}")
    print(f"Inscritos con dorsal 0: {len(inscritos_cero)}")

    return identificables, dubidosos, sen_inscrito, comprobacion_cero


def gardar_resultados(integrados, dubidosos, sen_inscrito, comprobacion_cero):
    """Garda as táboas intermedias e a auditoría de dorsais cero."""

    INTEGRACION_DIR.mkdir(parents=True, exist_ok=True)
    INCIDENCIAS_DIR.mkdir(parents=True, exist_ok=True)

    integrados.to_parquet(INTEGRADOS_FILE, index=False)
    dubidosos.to_parquet(DUBIDOSOS_FILE, index=False)
    sen_inscrito.to_parquet(SEN_INSCRITO_FILE, index=False)
    comprobacion_cero.to_csv(
        DORSAIS_CERO_FILE, index=False, encoding="utf-8-sig"
    )

    print(f"Integración completa gardada en: {INTEGRADOS_FILE}")
    print(f"Casos dubidosos gardados en: {DUBIDOSOS_FILE}")
    print(f"Participantes non inscritos gardados en: {SEN_INSCRITO_FILE}")
    print(f"Auditoría de dorsais cero gardada en: {DORSAIS_CERO_FILE}")



def xerar_informe(resultados, inscritos, integrados, dubidosos,
                   sen_inscrito, comprobacion_cero):
    """Xera un informe coas comprobacións e incidencias da integración."""

    total = len(resultados)
    inscritos_circuito = int(integrados["inscrito_circuito"].sum())

    # Contar inscritos orixinais con dorsal 0, sen duplicalos polos candidatos.
    dorsais_inscritos = inscritos["dorsal"].astype("string").str.strip()
    total_dorsais_cero = int(dorsais_inscritos.eq("0").sum())

    motivos = (
        dubidosos["motivo_incidencia"].value_counts(dropna=False)
        if not dubidosos.empty
        else pd.Series(dtype="int64")
    )

    informe = [
        "INFORME DE INTEGRACIÓN DE RESULTADOS E INSCRITOS - 2026",
        "=" * 65,
        "",
        "CRITERIOS DE IDENTIFICACIÓN",
        "- Os inscritos no circuíto identifícanse polo seu dorsal fixo.",
        "- Os dorsais 0, baleiros ou nulos non se utilizan no cruce.",
        "- Os participantes non inscritos analízanse mediante nome normalizado.",
        "- Un nome coincidente entre carreiras non se fusiona automaticamente.",
        "- Os homónimos dunha mesma carreira distínguense polo dorsal local.",
        "- Os casos sen información suficiente quedan marcados como dubidosos.",
        "",
        "COMPROBACIÓNS",
        f"Inscritos totais: {len(inscritos)}",
        f"Resultados orixinais: {total}",
        f"Resultados na integración completa: {len(integrados)}",
        f"Inscritos identificados polo dorsal: {inscritos_circuito}",
        f"Resultados de persoas non inscritas: {len(sen_inscrito)}",
        f"Rexistros identificables: {total - len(dubidosos)}",
        f"Rexistros dubidosos: {len(dubidosos)}",
        f"Inscritos con dorsal 0: {total_dorsais_cero}",
        "",
        "INCIDENCIAS POR TIPO",
    ]

    if motivos.empty:
        informe.append("- Non se detectaron incidencias de identidade.")
    else:
        for motivo, cantidad in motivos.items():
            informe.append(f"- {motivo}: {cantidad}")

    informe.extend([
        "",
        "DORSAIS CERO",
        "Os inscritos con dorsal 0 non se reasignan automaticamente.",
        "A auditoría CSV amosa posibles dorsais alternativos por nome normalizado.",
        "Cada candidato debe revisarse antes de modificar a identidade.",
        "",
        "LIMITACIÓNS",
        "Un nome coincidente en varias carreiras non demostra que sexa a mesma persoa.",
        "Os identificadores provisionais desta fase non son pseudónimos HMAC.",
        "A integración completa conserva todos os resultados, incluídos os dubidosos.",
    ])

    INCIDENCIAS_FILE.write_text(
        "\n".join(informe),
        encoding="utf-8",
    )
    print(f"Informe gardado en: {INCIDENCIAS_FILE}")



def main():
    """Executa o proceso completo de integración."""

    print("Cargando datos...")
    inscritos, resultados = cargar_datos()

    print("Integrando resultados e inscritos...")
    identificables, dubidosos, sen_inscrito, comprobacion_cero = (
        integrar_datos(inscritos, resultados)
    )

    # A táboa completa conserva todos os resultados e as marcas de auditoría.
    integrados_completos = pd.concat(
        [identificables, dubidosos],
        ignore_index=True,
    ).sort_values("_fila_resultado")

    if len(integrados_completos) != len(resultados):
        raise ValueError(
            "A integración non conserva o número orixinal de resultados."
        )

    gardar_resultados(
        integrados_completos,
        dubidosos,
        sen_inscrito,
        comprobacion_cero,
    )

    xerar_informe(
        resultados,
        inscritos,
        integrados_completos,
        dubidosos,
        sen_inscrito,
        comprobacion_cero,
    )

    print("\nIntegración completada correctamente.")


if __name__ == "__main__":
    main()
