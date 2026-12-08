# Coruña Corre

## Autores: Estevo Arias, Carolina Mesa e Paula Vargas

## 1. Obxectivos e alcance

O obxectivo é construír un proceso reproducible que permita estudar a participación e o rendemento deportivo, distinguindo entre as persoas inscritas no circuíto completo e as que corren por proba. Tamén buscamos preparar entregas adaptadas a diferentes destinatarios sen divulgar información persoal innecesaria.

A análise principal corresponde á edición de 2026 e céntrase na categoría Absoluta e nas categorías adultas. Como traballo complementario, recuperamos os resultados de 2025 e incorporamos un proceso de extracción, limpeza e cruzamento coa San Silvestre da Coruña.

## 2. Fontes de datos

| Fonte                                                                                        | Información                                             | Obtención                               |
| -------------------------------------------------------------------------------------------- | ------------------------------------------------------- | --------------------------------------- |
| [Coruña Corre](https://corunacorre.com/)                                                     | Resultados, postos, dorsais, nomes, categorías e tempos | Extracción das páxinas de clasificación |
| [Listado de inscritos](https://corunacorre.com/es/web/inscripcion/listado/)                  | Inscricións no circuíto, dorsal e estado                | Descarga das páxinas HTML               |
| [Regulamento de 2026](data/externos/reglamento_coruna_corre_2026.pdf)                        | Categorías, distancias e normas                         | Consulta do PDF oficial                 |
| [San Silvestre da Coruña](https://sansilvestrecoruna.com/es/web/resultado/competicion-16683) | Resultados da competición                               | Extracción da clasificación paxinada    |

A descarga histórica completa realizouse o 07/12/2026. Os datos das webs poden cambiar, polo que unha nova extracción non ten por que devolver exactamente os mesmos resultados.

## 3. Estrutura do repositorio

```text
coruna-corre-analise/
├── data/
│   ├── raw/          # datos orixinais e HTML
│   ├── interim/      # espazo para datos intermedios
│   ├── clean/        # datos limpos, integración e incidencias
│   ├── processed/    # táboas de análise e informes locais
│   └── externos/     # documentación e fontes externas
├── docs/             # documentación técnica
├── notebooks/        # exploración e análise
├── output/
│   ├── charts/
│   ├── reports/
│   ├── prensa/
│   ├── investigacion/
│   └── organizacion/
├── scripts/          # etapas do procesamento
├── src/              # navegación e extracción de resultados
├── tests/            # probas automatizadas
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

Os directorios de datos xerados localmente poden non existir ao clonar o repositorio. Os scripts crean os directorios de saída que necesitan. Os datos brutos e os ficheiros de traballo con información persoal non se deben subir a GitHub.

## 4. Instalación e configuración

Necesitamos Git, Python (recoméndase 3.12, versión utilizada nas probas da extracción histórica) e pip.

```bash
git clone https://github.com/estevo97/coruna-corre-analise.git
cd coruna-corre-analise
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

As dependencias inclúen requests, BeautifulSoup, lxml, pandas, NumPy, PyArrow, Matplotlib, seaborn, python-dotenv, pytest e nbconvert. Para executar os notebooks en Jupyter, instalar tamén:

```bash
python -m pip install jupyter
```

Para a protección dos datos é necesario crear un ficheiro `.env` na raíz do proxecto coa variable `HMAC_SECRET`. O segredo debe ter polo menos 32 bytes. Pódese xerar un valor aleatorio con:

```bash
python -c 'import secrets; print(secrets.token_hex(32))'
```

Gardar o valor xerado no ficheiro `.env` co formato `HMAC_SECRET=valor_xerado`, substituíndo `valor_xerado` polo segredo real. O equipo debe utilizar o mesmo segredo para obter identificadores compatibles. Non se debe publicar nin incluír nun commit.

## 5. Execución do pipeline

Os comandos seguintes execútanse desde a raíz do repositorio, co entorno virtual activado.

### 5.1. Extracción

```bash
python scripts/scrape_results.py --periodo actual
python scripts/scrape_inscritos.py
```

Na edición de 2026, o primeiro comando xera `data/raw/resultados_2026.csv`. O segundo garda as páxinas HTML en `data/raw/inscritos/`. O parámetro `actual` depende do ano de execución; para reproducir a análise de 2026 noutro ano é necesario dispoñer dos datos desa edición. O proceso de limpeza principal está configurado para 2026.

### 5.2. Limpeza

```bash
python scripts/clean_data.py
```

Seleccionar a opción `1` para executar a limpeza completa. Xéranse `data/clean/primer_filtro/inscritos.parquet` e `data/clean/primer_filtro/resultados_2026.parquet`, ademais dos ficheiros de incidencias.

### 5.3. Integración

```bash
python scripts/integrate_data.py
```

Relaciona os resultados coa lista de inscritos e garda os datos integrados en `data/clean/integracion/resultados_integrados_2026.parquet`. Tamén garda resultados sen inscrito, casos dubidosos e información de auditoría.

### 5.4. Protección

```bash
python scripts/protect_data.py
```

A partir dos resultados integrados e do segredo de `.env`, xera:

- `data/processed/participacions.parquet`: unha fila por participación, con identificadores pseudónimos.
- `data/processed/carreiras.parquet`: catálogo de carreiras e orde no circuíto.
- `data/processed/informe_proteccion_datos.md`: comprobacións e decisións de protección.

### 5.5. Análise

```bash
jupyter notebook
```

Abrir `notebooks/analisis_participacion_rendimiento.ipynb` e executar as celas en orde, utilizando o entorno virtual do proxecto. O notebook le os dous Parquet anteriores, prepara as variables e xera as táboas e gráficas da análise. As rutas relativas están preparadas para o directorio `notebooks/`.

O notebook `notebooks/scrapping_inscritos.ipynb` recolle a exploración inicial dos inscritos e dos resultados. É documentación do proceso de desenvolvemento; non é un paso obrigatorio do pipeline actual, xa que os scripts realizan a limpeza e integración.

### 5.6. Entregas

```bash
python scripts/create_destination_deliveries.py
```

Xera os ficheiros para prensa, investigación e organización en `output/`. Antes de compartilos hai que comprobar que o destinatario está autorizado e que o contido non inclúe datos innecesarios.

## 6. Extracción e calidade dos datos

O scraper de Coruña Corre localiza a edición, as carreiras e a categoría Absoluta. Percorre as páxinas seguindo a ligazón á seguinte páxina, sen establecer previamente o número de páxinas. Nas edicións descubertas automaticamente, omite as carreiras futuras ou con data non verificada. As peticións incorporan pausas e o scraper de resultados permite ata tres intentos ante fallos de conexión.

Durante a limpeza utilizamos pandas para revisar os formatos, detectar incidencias e preparar os datos para a integración. As principais decisións foron:

| Problema                                                       | Dimensión              | Tratamento                                                                                    |
| -------------------------------------------------------------- | ---------------------- | --------------------------------------------------------------------------------------------- |
| Nomes con espazos ou diferenzas de maiúsculas                  | Consistencia           | Normalización de nomes e apelidos                                                             |
| Identidades ausentes ou marcadores como `Sin Datos del Dorsal` | Completitude           | Representación como valores nulos                                                             |
| Dorsais con valor cero ou repetidos                            | Unicidade e validez    | Detección e auditoría antes de relacionar identidades                                         |
| Tempos en formato texto                                        | Consistencia e validez | Conversión a duración; revisión dos tempos no notebook e conversión a segundos para a análise |
| Postos e categorías con información combinada                  | Consistencia           | Preparación de variables de sexo, categoría e posto nas etapas posteriores                    |
| Coincidencias de identidade ambiguas                           | Exactitude             | Rexistro separado e tratamento conservador                                                    |

Non se considera que dúas persoas sexan a mesma só por compartir un nome. Os ficheiros de incidencias e os informes xerados permiten revisar os casos concretos e as cantidades de cada execución sen publicar os datos identificativos.

## 7. Integración e protección dos datos

A integración utiliza o dorsal e o nome normalizado para relacionar resultados e inscritos. Revísanse os dorsais non fiables, as coincidencias múltiples e os casos nos que non se pode confirmar a identidade. Mantense un identificador técnico de fila para comprobar que a integración non perde nin multiplica resultados.

A protección distingue entre identidades vinculables entre carreiras e rexistros `solo_carrera`, que non se poden relacionar con suficiente seguridade. Utilizamos HMAC-SHA256 cun segredo privado para crear identificadores pseudónimos. Isto permite estudar a evolución dos participantes sen utilizar directamente os seus nomes.

A pseudonimización non é unha anonimización irreversible. Unha coincidencia incorrecta pode unir dúas persoas distintas (falso positivo), e unha coincidencia non detectada pode separar participaciones da mesma persoa (falso negativo). Por iso os casos dubidosos non se deben interpretar como identidades confirmadas.

Na exploración inicial comprobouse que o `robots.txt` de Coruña Corre non estaba dispoñible. Isto non implica permiso ilimitado para extraer ou reutilizar datos. Deben respectarse as condicións de uso, limitar as peticións e ter en conta o RGPD e a LOPDGDD. Os datos persoais utilízanse para a finalidade académica do proxecto e deben conservarse con acceso restrinxido. Non se deben mostrar nomes nas saídas públicas dos notebooks nin publicar os ficheiros brutos.

## 8. Análise e resultados

O notebook de análise une as participacións co catálogo de carreiras e utiliza agrupacións, porcentaxes, medianas e percentís. As gráficas permiten comparar a participación por sexo e categoría, o tipo de inscrición e a evolución do rendemento.

### Participación

- Nas sete carreiras analizadas, a participación masculina foi superior á feminina. A participación descendeu en xeral, aínda que houbo un repunte na cuarta carreira.
- A participación feminina pasou de 558 a 165 e a masculina de 928 a 390 entre a primeira e a última carreira.
- A categoría SNR foi a que rexistrou máis participacións: 732 femininas e 1.071 masculinas. Excluíronse da gráfica 18 rexistros sen categoría nin sexo identificado.
- Os inscritos no circuíto representan a maioría das participacións en case todas as categorías. En MS3 e MS4 superan o 80 %.

### Rendemento

| Indicador                                                                   |    Resultado |
| --------------------------------------------------------------------------- | -----------: |
| Percentil medio de posto xeral dos inscritos no circuíto                    |        53,22 |
| Percentil medio de posto xeral dos inscritos por proba                      |        42,01 |
| Inscritos no circuíto vinculables con dúas ou máis carreiras                |          978 |
| Variación media do percentil por sexo entre primeira e última participación | −4,01 puntos |
| Mediana da variación                                                        | −3,59 puntos |
| Maior mellora individual observada                                          | 82,11 puntos |

Os inscritos no circuíto obtiveron mellores postos relativos de media, pero isto non demostra que a inscrición sexa a causa do mellor rendemento. Para estudar a evolución individual empregamos o percentil dentro de cada carreira e sexo, xa que os percorridos non son iguais.

Non se detectaron participacións repetidas entre os corredores por proba cuxa identidade puido vincularse. Por iso non podemos comparar a súa evolución coa dos inscritos no circuíto. Tampouco podemos confirmar a repetición dos rexistros `solo_carrera`.

As táboas, gráficas e explicacións completas están no [notebook de análise](notebooks/analisis_participacion_rendimiento.ipynb).

## 9. Entregas segundo o destinatario

| Destinatario                                              | Contido e protección                                                                                                                                      |
| --------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------- |
| [Prensa municipal](output/prensa/README.md)               | Participación agregada por carreira, sexo e categoría xeneralizada. Elimínanse as celas con menos de cinco participantes.                                 |
| [Investigación deportiva](output/investigacion/README.md) | Participacións pseudonimizadas, categorías xeneralizadas e supresión de grupos con k inferior a 5. Suprimíronse 29 filas na entrega documentada.          |
| [Organización](output/organizacion/README.md)             | Información operativa de carreira, dorsal, posto e inscrición. Non inclúe nomes, pero o dorsal pode identificar unha persoa e require acceso restrinxido. |

A entrega de investigación non debe combinarse con datos identificativos. A entrega de organización non é unha publicación pública e debe almacenarse con acceso restrinxido e cifrado. A existencia destes ficheiros no repositorio non substitúe a revisión dos permisos de acceso antes da entrega.

## 10. Traballos complementarios

### 10.1. Extracción histórica de 2025

```bash
python scripts/scrape_results.py --periodo anterior
```

Este comando selecciona o ano anterior ao da execución. En decembro de 2026 permitiu descargar a edición de 2025. Nas primeiras dúas execucións producíronse erros de conexión que deixaron carreiras incompletas. Engadíronse reintentos e unha comprobación do estado da descarga para distinguir resultados completos e parciais.

| Carreira           | Resultados |
| ------------------ | ---------: |
| Torre de Hércules  |       1562 |
| Matogrande-Xuxán   |        930 |
| San Pedro de Visma |        646 |
| Os Rosales         |        798 |
| Volta a Oza        |        653 |
| Ventorrillo        |        701 |
| Novo Mesoiro       |        567 |
| **Total**          |   **5857** |

O CSV obtido o 07/12/2026 contén 5.857 filas e 10 columnas. Non se detectaron valores nulos, filas duplicadas nin dorsais repetidos dentro dunha mesma carreira. O ficheiro gárdase localmente en `data/raw/resultados_2025.csv`.

Esta extracción proporciona os datos necesarios para unha futura comparación entre edicións, pero non implica que o pipeline principal de 2026 procese automaticamente o histórico.

Máis información: [Extracción histórica](docs/extraccion_historica.md).

### 10.2. San Silvestre da Coruña

```bash
python scripts/scrape_results_sansilvestre.py
python scripts/clean_sansilvestre.py
python -m scripts.link_san_silvestre
```

O último comando require tamén os resultados integrados de Coruña Corre e o segredo HMAC configurado. O cruzamento emprega a mesma normalización de nomes e o mesmo segredo para as dúas fontes, tratando as coincidencias de forma conservadora.

Na extracción documentada percorréronse 215 páxinas e obtivéronse 5.366 rexistros con sete variables. Non se detectaron nulos nin dorsais ou postos duplicados. Detectáronse cinco postos ausentes na secuencia de clasificación, que deben contrastarse coa fonte antes de atribuír a súa causa ao scraper.

Os resultados brutos gárdanse en `data/raw/resultados_san_silvestre.csv` e os limpos en `data/clean/san_silvestre/resultados_san_silvestre.parquet`. O cruzamento xera ficheiros e resumos locais en `data/processed/`.

### 10.3. Regulamento

Consultamos o regulamento oficial de 2026 para coñecer as categorías, distancias, condicións de participación e normas de clasificación. A información recollida está en [docs/reglamento.md](docs/reglamento.md). A consulta do regulamento non equivale a unha reconstrución validada da clasificación xeral.

## 11. Validación, limitacións e conclusións

Para executar as probas automatizadas:

```bash
python -m pytest -v
```

Na validación da extracción histórica do 07/12/2026 superáronse as dez probas existentes nese momento. As probas comproban a navegación, a extracción e o tratamento de descargas completas e incompletas. Este resultado corresponde á execución documentada, non a unha nova execución de todo o pipeline.

As principais limitacións son a dependencia da dispoñibilidade e estrutura das webs, os casos de identidade que non se poden resolver con seguridade e as diferenzas de distancia e dificultade entre carreiras. Se se esgotan os reintentos, poden conservarse resultados parciais, polo que é necesario revisar o resumo antes de utilizar os datos. Os grupos pequenos tamén poden producir porcentaxes pouco representativas.

O traballo permite pasar dos resultados publicados nas webs a táboas preparadas para analizar a participación e o rendemento. A análise mostra diferenzas entre tipos de inscrición e unha tendencia xeral de descenso da participación, pero non permite establecer relacións causais. A extracción de 2025 e o cruzamento coa San Silvestre amplían as posibilidades de análise.

A comparación completa entre edicións, a reconstrución da clasificación do circuíto e a análise da influencia meteorolóxica non se presentan aquí como resultados validados, ao non estar documentados na versión revisada.

## 12. Documentación e traballo en equipo

- [Estrutura da web e navegación](docs/estrutura_web.md)
- [Regulamento](docs/reglamento.md)
- [Extracción histórica](docs/extraccion_historica.md)
- [Exploración de inscritos](notebooks/scrapping_inscritos.ipynb)
- [Análise de participación e rendemento](notebooks/analisis_participacion_rendimiento.ipynb)

O equipo organizou o traballo mediante issues, ramas e pull requests. As tarefas e as contribucións individuais poden consultarse no historial do repositorio. Paula Vargas encargouse, entre outras tarefas, da [revisión do regulamento (#7)](https://github.com/estevo97/coruna-corre-analise/issues/7), da [extracción histórica (#16)](https://github.com/estevo97/coruna-corre-analise/issues/16), integrada mediante a [PR #32](https://github.com/estevo97/coruna-corre-analise/pull/32), e da [documentación final (#13)](https://github.com/estevo97/coruna-corre-analise/issues/13).

- [Issues do proxecto](https://github.com/estevo97/coruna-corre-analise/issues?q=is%3Aissue)
- [Pull requests integradas](https://github.com/estevo97/coruna-corre-analise/pulls?q=is%3Apr+is%3Amerged)
- [Historial de commits](https://github.com/estevo97/coruna-corre-analise/commits/main/)

Utilizouse IA como apoio na revisión de código, na resolución de dúbidas e na organización e redacción da documentación. Os resultados da extracción histórica proceden das execucións e comprobacións reais documentadas.

## 13. Uso dos datos

O repositorio ten finalidade académica. Non se inclúe unha licenza específica na versión revisada. A publicación dos resultados orixinais na web non implica que se poidan redistribuír libremente os datos persoais. As entregas deben utilizarse unicamente para a finalidade e o destinatario previstos.
