# Entrega restringida para la organización del circuito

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
