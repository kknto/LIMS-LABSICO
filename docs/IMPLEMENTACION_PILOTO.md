# Implementación del piloto de compresión

Inicio: 2026-09-09. Base revisada: `bccfe1d`.

## Objetivo aprobado

Un laboratorio, compresión, captura de campo offline y operaciones de laboratorio con conexión. Informes parciales exclusivamente con resultados aprobados. Entorno web separado con PostgreSQL, archivos persistentes y respaldo restaurable.

## Estado de las entregas

| Entrega | Estado | Validación pendiente |
| --- | --- | --- |
| Integridad y permisos REST/sync | Implementada y probada localmente | Concurrencia real en PostgreSQL |
| IndexedDB, archivos y recuperación offline | Implementada localmente | Recorrido manual entre dos dispositivos |
| Recepción, curado, ensaye y aprobación | Implementada y probada localmente | Validación de procedimiento por jefatura |
| PDF parcial/final e historia por versión | Implementada y probada localmente | Revisión visual del formato por jefatura |
| Migraciones, entorno y respaldos | Configuración preparada | Crear Render/S3 y ejecutar restauración real |

## Línea base comprobada

Validación del 2026-09-09: backend 69/69 e interfaz 31/31. La fecha de calibración quedó estable respecto de la fecha del ensaye. La suite de interfaz usa servidor y base aislados; incluye una recarga real sin red con Service Worker, borrador y fotografía en IndexedDB. El recorrido completo entre dos dispositivos permanece como aceptación del piloto.

## Criterios de aceptación

Diez muestras controladas entre dos dispositivos de campo, técnico y jefatura; sin pérdida ni duplicados; fotografías y firmas visibles desde otro equipo; cada resultado emitido aprobado; PDF y QR históricos recuperables; respaldo restaurado en entorno limpio.

La validación técnica del procedimiento, unidades, edades y formato por jefatura y la ejecución humana del piloto son requisitos externos. El registro habitual se conserva en paralelo.

## Pendientes externos

No se han identificado credenciales de Render/S3 ni un despliegue verificable. Se prepara la configuración mientras se implementa y valida localmente. No se considera demostrada persistencia externa por el solo hecho de pasar pruebas locales.
