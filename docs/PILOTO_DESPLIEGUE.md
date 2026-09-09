# Despliegue y recuperación del piloto

## Recursos por crear

1. Crear el Blueprint de `render.yaml` en un entorno separado.
2. Crear un bucket S3 privado con versionado y bloqueo de acceso público.
3. Configurar `S3_BUCKET`, `S3_ENDPOINT`, `S3_REGION`, `S3_ACCESS_KEY_ID` y `S3_SECRET_ACCESS_KEY` en Render.
4. Configurar `LIMS_ALLOWED_ORIGINS` con la URL HTTPS exacta del servicio.
5. Configurar `LIMS_BOOTSTRAP_ADMIN_EMAIL` y `LIMS_BOOTSTRAP_ADMIN_PASSWORD` solo para el primer arranque; retirar la contraseña del entorno después de verificar el acceso.

`DATABASE_URL` la entrega PostgreSQL de Render. `LIMS_SEED_DEMO` debe permanecer en `0`. Las claves S3 requieren únicamente lectura, escritura, listado y borrado dentro del bucket del piloto.

## Comprobación posterior al despliegue

1. Consultar `/api/health` y confirmar `database: ok`.
2. Iniciar sesión con la cuenta inicial y cambiar su contraseña.
3. Capturar una muestra y una fotografía, sincronizarla y abrir la evidencia desde otro navegador autenticado.
4. Recibir un espécimen, marcarlo listo, ensayarlo, aprobarlo y emitir el informe.
5. Reiniciar el servicio y volver a descargar la evidencia y la misma versión PDF.
6. Verificar el QR en sesión privada y confirmar su estado y hash.

## Respaldo

El trabajo programado diario debe ejecutar `pg_dump` y copiar los objetos del bucket hacia un destino de respaldo independiente, con retención mínima de 14 días. Para almacenamiento local, la herramienta incluida empaqueta base y archivos:

```powershell
$env:DATABASE_URL = "postgresql://..."
py -3 tools/pilot_backup.py create --storage-dir data/reports --output-dir backups --retention-days 14
```

La restauración es destructiva para la base de destino y exige una confirmación explícita:

```powershell
py -3 tools/pilot_backup.py restore backups\lims-backup-AAAAMMDDTHHMMSSZ.zip --storage-dir data/reports --confirm RESTORE_DATABASE
```

Antes del piloto, restaurar el paquete en una base y un almacén vacíos, iniciar la aplicación y repetir la consulta de muestra, evidencia, PDF y QR. Registrar fecha, responsable, archivo utilizado, hashes y resultado.

## Guía por rol

- Campo: inicia sesión, prepara catálogos, captura muestra y evidencias sin red, cierra la muestra y revisa cada operación pendiente o en conflicto al reconectar.
- Técnico: busca el espécimen, registra recepción y ubicación, confirma que está listo, elige una prensa vigente y captura masa, carga y falla.
- Jefatura: aprueba o rectifica resultados, justifica desviaciones y emite informes parciales o finales.
- Administración: gestiona cuentas, roles, configuración, anulaciones, migraciones, respaldos y auditoría.

Durante las diez muestras de aceptación se mantiene el registro habitual en paralelo. Jefatura debe validar previamente campos, unidades, cálculos, edades y formato PDF contra el procedimiento vigente.
