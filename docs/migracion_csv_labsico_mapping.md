# Mapeo De Migracion CSV Historico LABSICO

Este documento define el contrato inicial para migrar archivos CSV historicos al LIMS.

## Flujo

1. Cargar CSV en Operacion / Migracion CSV.
2. Analizar archivo y conservar filas crudas.
3. Revisar columnas detectadas, errores y preview.
4. Ejecutar migracion solo con filas validas.
5. Descargar errores para corregir el CSV si aplica.

## Mapeo Canonico

| Campo LIMS | Alias CSV aceptados |
| --- | --- |
| `cliente` | Cliente, Razon social, Nombre cliente |
| `obra` | Obra, Proyecto, Nombre obra |
| `fecha_muestreo` | Fecha muestreo, Fecha de Muestreo, Fecha, Fecha colado |
| `numero_remision` | Remision, No remision, Numero remision |
| `concretera` | Concretera, Proveedor, Planta |
| `camion` | Camion, Unidad |
| `volumen_m3` | Volumen, Volumen m3, m3 |
| `codigo_muestra` | ID muestra, No muestra, Muestra, Codigo muestra |
| `numero_especimen` | Especimen, No especimen, Numero especimen, Cilindro |
| `codigo_especimen` | Codigo especimen, Codigo cilindro, ID especimen |
| `tipo_molde_codigo` | Molde, Tipo molde, Tipo cilindro |
| `inventario_item_codigo` | Cilindro fisico, Molde fisico, Codigo molde, Inventario |
| `edad_programada_dias` | Edad, Edad dias, Dias |
| `resistencia_diseno_kg_cm2` | f'c, fc, Resistencia diseno |
| `revenimiento_obtenido_cm` | Revenimiento obtenido, Rev obtenido, Revenimiento |
| `fecha_ensaye` | Fecha ensaye, Fecha ruptura |
| `resistencia_kg_cm2` | Resistencia, Resultado, kg/cm2 |

## Reglas

- El CSV se trata como evidencia historica: cada fila se guarda cruda en `importacion_filas`.
- La importacion deduplica clientes, obras, remisiones y muestras con las reglas del backend.
- Los codigos QR se generan nuevos dentro del LIMS.
- Los codigos historicos se preservan como mapeos legacy y observaciones.
- Los moldes fisicos detectados se crean como inventario si no existen.
- Las filas con datos obligatorios faltantes quedan en error y no se importan.
