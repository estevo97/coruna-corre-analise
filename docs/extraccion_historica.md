# Extracción histórica de resultados – Edición 2025

## Extracción de los datos

Para realizar esta tarea aproveché el código que ya estaba desarrollado en el proyecto, evitando crear otro scraper para la edición anterior.

La descarga sigue la misma estructura de navegación:

Edición → Carrera → Categoría Absoluta → Resultados.

Para descargar los resultados del año anterior utilicé el siguiente comando:

```bash
python scripts/scrape_results.py --periodo anterior
```

Los resultados se guardan en `data/raw/resultados_2025.csv`.

## Problemas encontrados

Durante las primeras descargas encontré varios problemas de conexión con la web.

En la primera ejecución se interrumpió la descarga de Novo Mesoiro y en la segunda ocurrió lo mismo con Os Rosales.

| Ejecución | Resultados | Carrera incompleta |
| --------- | ---------: | ------------------ |
| Primera   |       5365 | Novo Mesoiro       |
| Segunda   |       5309 | Os Rosales         |
| Tercera   |       5857 | Ninguna            |

También observé que el programa mostraba el estado `OK` aunque solo se descargase una parte de los resultados de una carrera.

## Cambios realizados

Para mejorar el funcionamiento de la descarga realicé los siguientes cambios:

- Añadí un máximo de tres intentos cuando falla una petición a la web.
- Añadí un indicador para saber si se completó la descarga de una carrera.
- Modifiqué el resumen final para distinguir las descargas completas de las incompletas.
- Adapté una prueba existente a la búsqueda de ediciones por año.
- Añadí pruebas para comprobar el comportamiento de las descargas y los estados del resumen.

De esta forma pude aprovechar el código existente sin duplicar la lógica de extracción.

## Resultados obtenidos

El 7 de diciembre de 2026 realicé la tercera descarga, que terminó correctamente con las siete carreras de la edición de 2025.

| Carrera            | Resultados |
| ------------------ | ---------: |
| Torre de Hércules  |       1562 |
| Matogrande-Xuxán   |        930 |
| San Pedro de Visma |        646 |
| Os Rosales         |        798 |
| Volta a Oza        |        653 |
| Ventorrillo        |        701 |
| Novo Mesoiro       |        567 |
| **Total**          |   **5857** |

Todas las carreras aparecieron con el estado `OK` en el resumen final.

## Validación de los datos

Utilicé pandas para revisar el contenido del CSV generado.

Comprobé el número de filas y columnas, la edición a la que pertenecen los resultados, los valores nulos y la existencia de registros duplicados.

| Comprobación                             | Resultado |
| ---------------------------------------- | --------- |
| Número de filas                          | 5857      |
| Número de columnas                       | 10        |
| Edición                                  | 2025      |
| Número de carreras                       | 7         |
| Valores nulos                            | 0         |
| Filas duplicadas                         | 0         |
| Dorsales repetidos dentro de una carrera | 0         |

## Pruebas automatizadas

Para comprobar que los cambios funcionaban correctamente y que no afectaban a las pruebas anteriores, ejecuté:

```bash
python -m pytest -v
```

El resultado fue:

```text
10 passed in 0.55s
```

Todas las pruebas se superaron correctamente.

## Protección de datos

El CSV descargado contiene datos personales de los participantes, por lo que no se incluye en el repositorio de GitHub.

Comprobé que el directorio `data/` está incluido en el fichero `.gitignore`.

## Limitaciones

Aunque añadí reintentos para reducir los problemas de conexión, todavía puede ocurrir que fallen los tres intentos.

Si una descarga falla en la primera página, el resumen muestra `Sen resultados`. Además, el programa conserva los resultados parciales cuando una descarga queda incompleta.

En la última ejecución las siete carreras terminaron correctamente.

## Conclusión

Con esta tarea conseguimos descargar los resultados de las siete carreras de la edición de 2025 y comprobar el contenido del fichero generado.

Estos datos servirán como punto de partida para comparar la participación y el rendimiento de los corredores entre las dos ediciones del circuito.
