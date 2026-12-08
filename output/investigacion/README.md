# Entrega para investigación deportiva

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
- Se aplica supresión de grupos pequeños con umbral k = 5.
- K mide participantes pseudónimos distintos dentro de cada combinación
  de carrera, sexo y categoría generalizada.
- El k mínimo de los grupos conservados es 5.
- Se suprimieron 29 filas de grupos con k inferior a 5.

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
