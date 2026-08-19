# Especificacion Tecnica - LIMS para Concreto Fresco, Curado y Ensaye

## Proposito

Este documento define la arquitectura tecnica, el modelo de datos y la estrategia de desarrollo para un sistema integral web y movil offline-first orientado a digitalizar la hoja de campo, el seguimiento fisico de especimenes, el curado y los ensayes de compresion/flexion en laboratorio de control de calidad de materiales.

El sistema debe preservar trazabilidad completa desde el muestreo hasta el informe oficial, reducir captura duplicada, operar sin conexion en obra, mantener evidencia auditable y soportar reglas tecnicas configurables conforme a los procedimientos internos y normas aplicables, por ejemplo ONNCCE, ASTM y criterios de acreditacion del laboratorio.

## Principios de Arquitectura

- Fuente unica de verdad: PostgreSQL central para datos sincronizados y auditables.
- Offline-first real: la app movil puede capturar, cerrar y resguardar evidencia sin red.
- Trazabilidad fisica: cada especimen tiene identidad propia, estado, ubicacion y bitacora.
- Inmutabilidad selectiva: resultados tecnicos firmados no se editan; se corrigen mediante versiones, anulaciones o rectificaciones auditadas.
- Normalizacion: catalogos y entidades separadas para evitar duplicidad de cliente, obra, personal, equipo, mezcla y especimen.
- Configurabilidad normativa: tolerancias, edades, tipos de molde, unidades y reglas de alerta deben parametrizarse.
- Evidencia verificable: firmas, fotos, QR, hash de documentos y auditoria de cambios.

---

# A. Modelo de Datos Normalizado (3FN)

## Convenciones Generales

- Motor: PostgreSQL 15+.
- Identificadores internos: `uuid` como PK.
- Folios visibles: secuencias anuales legibles, por ejemplo `2026-M-000123`, sin usarlas como PK.
- Fechas de evento: `timestamptz` cuando incluyan hora real.
- Campos de catalogo: `is_active`, `created_at`, `updated_at`.
- Borrado: preferir baja logica (`is_active=false`) para catalogos usados historicamente.
- Auditoria: todo cambio sensible debe registrarse en `audit_log`.
- Unidades: guardar unidad explicita cuando el valor pueda migrar o coexistir con otra unidad.

## Esquema ER Resumido

```text
clientes 1---N obras 1---N muestras_campo 1---1 tiempos_logistica
                                  |
                                  1---1 especificaciones_mezcla
                                  |
                                  1---N especimenes 1---N movimientos_especimen
                                  |        |
                                  |        N---1 ubicaciones_laboratorio
                                  |
                                  N---N equipos_laboratorio via muestra_equipo_uso

personal 1---N muestras_campo como laboratorista_campo
personal 1---N muestras_campo como residente_obra
personal 1---N resultados_ensaye como operador

especimenes 1---0..1 resultados_ensaye
informes 1---N informe_resultados
```

## Catalogos Base

### `clientes`

```sql
CREATE TABLE clientes (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  codigo varchar(30) UNIQUE,
  razon_social varchar(200) NOT NULL,
  rfc varchar(13),
  contacto_nombre varchar(120),
  contacto_email varchar(160),
  contacto_telefono varchar(30),
  direccion text,
  is_active boolean NOT NULL DEFAULT true,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT clientes_rfc_format_chk CHECK (rfc IS NULL OR rfc ~ '^[A-Z&Ñ0-9]{12,13}$')
);

CREATE INDEX idx_clientes_razon_social ON clientes USING gin (to_tsvector('spanish', razon_social));
```

### `obras`

```sql
CREATE TABLE obras (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  cliente_id uuid NOT NULL REFERENCES clientes(id),
  codigo varchar(40),
  nombre varchar(220) NOT NULL,
  localizacion text,
  procedencia_default varchar(180),
  is_active boolean NOT NULL DEFAULT true,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT obras_cliente_codigo_uk UNIQUE (cliente_id, codigo)
);

CREATE INDEX idx_obras_cliente ON obras(cliente_id);
CREATE INDEX idx_obras_nombre ON obras USING gin (to_tsvector('spanish', nombre));
```

### `personal`

```sql
CREATE TYPE personal_rol AS ENUM (
  'administrador',
  'jefatura_laboratorio',
  'laboratorista_campo',
  'tecnico_laboratorio',
  'residente_obra',
  'cliente_consulta'
);

CREATE TABLE personal (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  nombre varchar(160) NOT NULL,
  rol personal_rol NOT NULL,
  email varchar(160),
  telefono varchar(30),
  numero_acreditacion varchar(80),
  empresa varchar(180),
  is_active boolean NOT NULL DEFAULT true,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT personal_email_uk UNIQUE (email)
);

CREATE INDEX idx_personal_rol ON personal(rol);
CREATE INDEX idx_personal_nombre ON personal USING gin (to_tsvector('spanish', nombre));
```

## Muestras de Campo

### `muestras_campo`

Entidad principal del muestreo. Corresponde al encabezado de la hoja de campo.

```sql
CREATE TYPE muestra_estado AS ENUM (
  'borrador_local',
  'cerrada_en_campo',
  'sincronizada',
  'recibida_laboratorio',
  'en_proceso',
  'cerrada',
  'anulada'
);

CREATE TABLE muestras_campo (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  folio varchar(40) UNIQUE,
  cliente_id uuid NOT NULL REFERENCES clientes(id),
  obra_id uuid NOT NULL REFERENCES obras(id),
  fecha_muestreo timestamptz NOT NULL,
  localizacion text,
  procedencia varchar(180),
  elemento varchar(180) NOT NULL,
  residente_obra_id uuid REFERENCES personal(id),
  laboratorista_campo_id uuid NOT NULL REFERENCES personal(id),
  observaciones text,
  estado muestra_estado NOT NULL DEFAULT 'borrador_local',
  origen_dispositivo_id uuid,
  client_created_at timestamptz,
  client_updated_at timestamptz,
  sync_version bigint NOT NULL DEFAULT 1,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  closed_at timestamptz,
  CONSTRAINT muestras_fecha_no_futura_chk CHECK (fecha_muestreo <= now() + interval '1 day')
);

CREATE INDEX idx_muestras_fecha ON muestras_campo(fecha_muestreo);
CREATE INDEX idx_muestras_cliente_obra ON muestras_campo(cliente_id, obra_id);
CREATE INDEX idx_muestras_estado ON muestras_campo(estado);
CREATE INDEX idx_muestras_laboratorista ON muestras_campo(laboratorista_campo_id);
```

### `tiempos_logistica`

Separado de `muestras_campo` para mantener la informacion temporal de traslado y descarga en una relacion 1:1.

```sql
CREATE TABLE tiempos_logistica (
  muestra_id uuid PRIMARY KEY REFERENCES muestras_campo(id) ON DELETE CASCADE,
  salida_planta timestamptz,
  llegada_obra timestamptz,
  inicio_descarga timestamptz,
  fin_descarga timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT tiempos_orden_chk CHECK (
    (salida_planta IS NULL OR llegada_obra IS NULL OR salida_planta <= llegada_obra)
    AND (llegada_obra IS NULL OR inicio_descarga IS NULL OR llegada_obra <= inicio_descarga)
    AND (inicio_descarga IS NULL OR fin_descarga IS NULL OR inicio_descarga <= fin_descarga)
  )
);

CREATE INDEX idx_tiempos_salida ON tiempos_logistica(salida_planta);
CREATE INDEX idx_tiempos_fin_descarga ON tiempos_logistica(fin_descarga);
```

## Especificacion de Mezcla y Ensayos en Fresco

### `concreteras`

```sql
CREATE TABLE concreteras (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  nombre varchar(180) NOT NULL UNIQUE,
  planta varchar(120),
  is_active boolean NOT NULL DEFAULT true,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);
```

### `especificaciones_mezcla`

```sql
CREATE TABLE especificaciones_mezcla (
  muestra_id uuid PRIMARY KEY REFERENCES muestras_campo(id) ON DELETE CASCADE,
  concretera_id uuid REFERENCES concreteras(id),
  remision varchar(80),
  camion varchar(60),
  volumen_m3 numeric(8,3),
  cemento varchar(120),
  tipo_concreto varchar(120),
  resistencia_diseno_kg_cm2 numeric(8,2) NOT NULL,
  tma_mm numeric(6,2),
  revenimiento_nominal_cm numeric(5,2),
  revenimiento_tolerancia_cm numeric(5,2),
  revenimiento_obtenido_cm numeric(5,2),
  contenido_aire_pct numeric(5,2),
  temperatura_ambiente_c numeric(5,2),
  temperatura_concreto_c numeric(5,2),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT mezcla_resistencia_chk CHECK (resistencia_diseno_kg_cm2 > 0),
  CONSTRAINT mezcla_volumen_chk CHECK (volumen_m3 IS NULL OR volumen_m3 >= 0),
  CONSTRAINT mezcla_tma_chk CHECK (tma_mm IS NULL OR tma_mm > 0),
  CONSTRAINT mezcla_revenimiento_chk CHECK (
    revenimiento_nominal_cm IS NULL OR revenimiento_nominal_cm >= 0
  ),
  CONSTRAINT mezcla_aire_chk CHECK (contenido_aire_pct IS NULL OR contenido_aire_pct BETWEEN 0 AND 15),
  CONSTRAINT mezcla_temp_concreto_chk CHECK (
    temperatura_concreto_c IS NULL OR temperatura_concreto_c BETWEEN 0 AND 60
  )
);

CREATE INDEX idx_mezcla_concretera ON especificaciones_mezcla(concretera_id);
CREATE INDEX idx_mezcla_remision ON especificaciones_mezcla(remision);
CREATE INDEX idx_mezcla_fc ON especificaciones_mezcla(resistencia_diseno_kg_cm2);
```

## Moldes, Especimenes y Resultados

### `tipos_molde`

```sql
CREATE TYPE familia_especimen AS ENUM ('cilindro', 'viga');

CREATE TABLE tipos_molde (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  codigo varchar(30) NOT NULL UNIQUE,
  familia familia_especimen NOT NULL,
  descripcion varchar(160) NOT NULL,
  diametro_cm numeric(6,2),
  altura_cm numeric(6,2),
  ancho_cm numeric(6,2),
  peralte_cm numeric(6,2),
  largo_cm numeric(6,2),
  area_cm2 numeric(10,3),
  is_active boolean NOT NULL DEFAULT true,
  CONSTRAINT molde_cilindro_dims_chk CHECK (
    familia <> 'cilindro' OR (diametro_cm IS NOT NULL AND altura_cm IS NOT NULL AND area_cm2 IS NOT NULL)
  ),
  CONSTRAINT molde_viga_dims_chk CHECK (
    familia <> 'viga' OR (ancho_cm IS NOT NULL AND peralte_cm IS NOT NULL AND largo_cm IS NOT NULL)
  )
);
```

Catalogo inicial recomendado:

- `E-15x30`: cilindro 15 x 30 cm.
- `e-10x20`: cilindro 10 x 20 cm.
- `V-50`: viga 50 x 15 x 15 cm.

### `especimenes`

```sql
CREATE TYPE especimen_estado AS ENUM (
  'creado_campo',
  'en_transito',
  'recibido_curado',
  'listo_ruptura',
  'ensayado',
  'archivado',
  'descartado',
  'anulado'
);

CREATE TABLE especimenes (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  muestra_id uuid NOT NULL REFERENCES muestras_campo(id) ON DELETE CASCADE,
  tipo_molde_id uuid NOT NULL REFERENCES tipos_molde(id),
  numero_consecutivo integer NOT NULL,
  codigo_fisico varchar(80) NOT NULL UNIQUE,
  edad_programada_dias integer NOT NULL,
  fecha_muestreo_base timestamptz NOT NULL,
  fecha_ruptura_programada timestamptz NOT NULL,
  fecha_ruptura_limite timestamptz,
  estado especimen_estado NOT NULL DEFAULT 'creado_campo',
  ubicacion_actual_id uuid,
  observaciones text,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT especimen_muestra_numero_uk UNIQUE (muestra_id, numero_consecutivo),
  CONSTRAINT especimen_edad_chk CHECK (edad_programada_dias > 0),
  CONSTRAINT especimen_fecha_chk CHECK (fecha_ruptura_programada >= fecha_muestreo_base)
);

CREATE INDEX idx_especimenes_muestra ON especimenes(muestra_id);
CREATE INDEX idx_especimenes_estado_fecha ON especimenes(estado, fecha_ruptura_programada);
CREATE INDEX idx_especimenes_codigo_fisico ON especimenes(codigo_fisico);
```

### `resultados_ensaye`

```sql
CREATE TYPE tipo_ensaye AS ENUM ('compresion', 'flexion');
CREATE TYPE resultado_estado AS ENUM ('capturado', 'revisado', 'aprobado', 'anulado', 'rectificado');

CREATE TABLE resultados_ensaye (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  especimen_id uuid NOT NULL UNIQUE REFERENCES especimenes(id),
  tipo_ensaye tipo_ensaye NOT NULL,
  fecha_ensaye timestamptz NOT NULL,
  operador_id uuid NOT NULL REFERENCES personal(id),
  equipo_prensa_id uuid REFERENCES equipos_laboratorio(id),
  carga_maxima_kgf numeric(12,2),
  resistencia_kg_cm2 numeric(10,2),
  modulo_ruptura_kg_cm2 numeric(10,2),
  tipo_falla varchar(120),
  edad_real_dias numeric(8,3),
  estado resultado_estado NOT NULL DEFAULT 'capturado',
  firmado_por_id uuid REFERENCES personal(id),
  firmado_at timestamptz,
  hash_resultado char(64),
  observaciones text,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT resultado_valor_chk CHECK (
    resistencia_kg_cm2 IS NOT NULL OR modulo_ruptura_kg_cm2 IS NOT NULL OR carga_maxima_kgf IS NOT NULL
  )
);

CREATE INDEX idx_resultados_fecha ON resultados_ensaye(fecha_ensaye);
CREATE INDEX idx_resultados_operador ON resultados_ensaye(operador_id);
CREATE INDEX idx_resultados_estado ON resultados_ensaye(estado);
```

Nota: `resultados_ensaye` referencia `equipos_laboratorio`, definido mas adelante. En migraciones reales, crear primero `equipos_laboratorio` o agregar esta FK despues.

## Equipos e Instrumentacion

### `equipos_laboratorio`

```sql
CREATE TYPE equipo_tipo AS ENUM (
  'placa_revenimiento',
  'cono',
  'varilla',
  'cucharon',
  'termometro',
  'carretilla',
  'equipo_contenido_aire',
  'prensa_compresion',
  'maquina_flexion',
  'bascula',
  'calibrador',
  'otro'
);

CREATE TABLE equipos_laboratorio (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  codigo varchar(50) NOT NULL UNIQUE,
  tipo equipo_tipo NOT NULL,
  descripcion varchar(180) NOT NULL,
  marca varchar(100),
  modelo varchar(100),
  numero_serie varchar(120),
  fecha_calibracion date,
  fecha_vencimiento_calibracion date,
  requiere_calibracion boolean NOT NULL DEFAULT true,
  certificado_url text,
  is_active boolean NOT NULL DEFAULT true,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT equipo_serie_uk UNIQUE (tipo, numero_serie),
  CONSTRAINT equipo_calibracion_orden_chk CHECK (
    fecha_calibracion IS NULL
    OR fecha_vencimiento_calibracion IS NULL
    OR fecha_calibracion <= fecha_vencimiento_calibracion
  )
);

CREATE INDEX idx_equipos_tipo ON equipos_laboratorio(tipo);
CREATE INDEX idx_equipos_vencimiento ON equipos_laboratorio(fecha_vencimiento_calibracion);
```

### `muestra_equipo_uso`

Registra que equipo se uso durante captura de campo o ensaye, preservando calibracion vigente al momento de uso.

```sql
CREATE TABLE muestra_equipo_uso (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  muestra_id uuid REFERENCES muestras_campo(id) ON DELETE CASCADE,
  especimen_id uuid REFERENCES especimenes(id) ON DELETE CASCADE,
  equipo_id uuid NOT NULL REFERENCES equipos_laboratorio(id),
  uso varchar(80) NOT NULL,
  usado_at timestamptz NOT NULL DEFAULT now(),
  calibracion_vigente boolean NOT NULL,
  observaciones text,
  CONSTRAINT equipo_uso_objetivo_chk CHECK (
    muestra_id IS NOT NULL OR especimen_id IS NOT NULL
  )
);

CREATE INDEX idx_equipo_uso_muestra ON muestra_equipo_uso(muestra_id);
CREATE INDEX idx_equipo_uso_especimen ON muestra_equipo_uso(especimen_id);
CREATE INDEX idx_equipo_uso_equipo ON muestra_equipo_uso(equipo_id);
```

## Ubicaciones, Evidencia, Auditoria e Informes

### `ubicaciones_laboratorio`

```sql
CREATE TYPE ubicacion_tipo AS ENUM ('recepcion', 'pila_curado', 'camara_humeda', 'mesa_ruptura', 'archivo', 'desecho');

CREATE TABLE ubicaciones_laboratorio (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  codigo varchar(60) NOT NULL UNIQUE,
  tipo ubicacion_tipo NOT NULL,
  descripcion varchar(180),
  capacidad integer,
  is_active boolean NOT NULL DEFAULT true
);
```

### `movimientos_especimen`

```sql
CREATE TABLE movimientos_especimen (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  especimen_id uuid NOT NULL REFERENCES especimenes(id) ON DELETE CASCADE,
  ubicacion_origen_id uuid REFERENCES ubicaciones_laboratorio(id),
  ubicacion_destino_id uuid NOT NULL REFERENCES ubicaciones_laboratorio(id),
  estado_anterior especimen_estado,
  estado_nuevo especimen_estado NOT NULL,
  responsable_id uuid NOT NULL REFERENCES personal(id),
  moved_at timestamptz NOT NULL DEFAULT now(),
  observaciones text
);

CREATE INDEX idx_movimientos_especimen ON movimientos_especimen(especimen_id, moved_at DESC);
CREATE INDEX idx_movimientos_destino ON movimientos_especimen(ubicacion_destino_id);
```

### `evidencias_digitales`

```sql
CREATE TYPE evidencia_tipo AS ENUM ('foto', 'firma_residente', 'firma_laboratorista', 'documento', 'qr', 'otro');

CREATE TABLE evidencias_digitales (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  muestra_id uuid REFERENCES muestras_campo(id) ON DELETE CASCADE,
  especimen_id uuid REFERENCES especimenes(id) ON DELETE CASCADE,
  tipo evidencia_tipo NOT NULL,
  storage_key text NOT NULL,
  mime_type varchar(80) NOT NULL,
  sha256 char(64) NOT NULL,
  captured_by_id uuid REFERENCES personal(id),
  captured_at timestamptz NOT NULL DEFAULT now(),
  metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
  CONSTRAINT evidencia_objetivo_chk CHECK (
    muestra_id IS NOT NULL OR especimen_id IS NOT NULL
  )
);

CREATE INDEX idx_evidencias_muestra ON evidencias_digitales(muestra_id);
CREATE INDEX idx_evidencias_especimen ON evidencias_digitales(especimen_id);
CREATE INDEX idx_evidencias_sha ON evidencias_digitales(sha256);
```

### `audit_log`

```sql
CREATE TABLE audit_log (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  actor_id uuid REFERENCES personal(id),
  entidad varchar(80) NOT NULL,
  entidad_id uuid NOT NULL,
  accion varchar(60) NOT NULL,
  before_data jsonb,
  after_data jsonb,
  reason text,
  ip_address inet,
  user_agent text,
  request_id uuid,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_audit_entidad ON audit_log(entidad, entidad_id, created_at DESC);
CREATE INDEX idx_audit_actor ON audit_log(actor_id, created_at DESC);
```

### `informes`

```sql
CREATE TYPE informe_estado AS ENUM ('borrador', 'emitido', 'anulado', 'rectificado');

CREATE TABLE informes (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  folio varchar(50) NOT NULL UNIQUE,
  cliente_id uuid NOT NULL REFERENCES clientes(id),
  obra_id uuid NOT NULL REFERENCES obras(id),
  muestra_id uuid REFERENCES muestras_campo(id),
  estado informe_estado NOT NULL DEFAULT 'borrador',
  emitido_por_id uuid REFERENCES personal(id),
  emitido_at timestamptz,
  pdf_storage_key text,
  pdf_sha256 char(64),
  qr_token varchar(120) UNIQUE,
  version integer NOT NULL DEFAULT 1,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_informes_cliente_obra ON informes(cliente_id, obra_id);
CREATE INDEX idx_informes_estado ON informes(estado);
CREATE INDEX idx_informes_qr ON informes(qr_token);
```

---

# B. Flujo de Vida del Especimen y Trazabilidad Fisica

## Maquina de Estados

```text
creado_campo
  -> en_transito
  -> recibido_curado
  -> listo_ruptura
  -> ensayado
  -> archivado

Estados excepcionales:
  creado_campo/en_transito/recibido_curado -> descartado
  cualquier estado previo a informe emitido -> anulado
  ensayado -> archivado
```

## Definicion de Estados

| Estado | Responsable usual | Condicion de entrada | Condicion de salida |
|---|---|---|---|
| `creado_campo` | Laboratorista de campo | Se captura muestra y se genera especimen | Se cierra muestra o se registra traslado |
| `en_transito` | Laboratorista de campo | Muestra cerrada y especimen identificado fisicamente | Recepcion en laboratorio |
| `recibido_curado` | Tecnico de laboratorio | Check-in con QR/codigo fisico y ubicacion asignada | Fecha programada alcanzada o aprobacion manual |
| `listo_ruptura` | Jefatura/laboratorio | Edad programada dentro de ventana de ensaye | Captura de resultado |
| `ensayado` | Operador de prensa/flexion | Resultado capturado, calculado y firmado | Archivo fisico o disposicion |
| `archivado` | Laboratorio | Resultado preservado y/o remanente almacenado | Cierre historico |
| `descartado` | Jefatura | Especimen dañado, perdido o no conforme | No participa en informe salvo como observacion |
| `anulado` | Administrador/Jefatura | Registro invalido con causa documentada | Queda inmutable como historial |

## Trazabilidad Fisica

Cada especimen debe tener:

- `codigo_fisico` unico impreso en etiqueta resistente, idealmente QR + texto legible.
- Relacion directa con `muestra_id`, tipo de molde, edad programada y fecha de ruptura.
- Ubicacion actual en `especimenes.ubicacion_actual_id`.
- Historial completo en `movimientos_especimen`.

Flujo recomendado de ubicacion:

1. En campo se etiqueta el molde con `codigo_fisico`.
2. Al recibir en laboratorio, se escanea el QR, se valida contra muestra sincronizada o pendiente de conciliacion, y se asigna ubicacion `recepcion`.
3. El tecnico mueve el especimen a `pila_curado` o `camara_humeda`, registrando responsable y hora.
4. Un job programa el estado `listo_ruptura` cuando entra a la ventana de ensaye.
5. Al ensayar, el sistema exige ubicacion `mesa_ruptura`, equipo valido y usuario autorizado.
6. Despues del resultado, se mueve a `archivo` o `desecho` segun procedimiento interno.

Regla clave: no se debe sobrescribir la ubicacion sin insertar un registro en `movimientos_especimen`. El campo de ubicacion actual es una denormalizacion controlada para consultas rapidas.

---

# C. Arquitectura Tecnologica y Captura Offline-First

## Vista General

```text
App Movil/PWA Offline
  - SQLite / WatermelonDB
  - Camara, firma, QR
  - Sync queue idempotente
        |
        v
API Backend
  - REST para CRUD transaccional
  - GraphQL opcional para consultas compuestas
  - RBAC, auditoria, validaciones
        |
        v
PostgreSQL + Object Storage
  - Datos normalizados
  - Evidencia digital
  - PDF emitidos
        |
        v
Web Laboratorio / Portal Cliente
  - Recepcion, curado, ruptura, informes
  - Consulta por QR
```

## Stack Recomendado

Opcion conservadora:

- Backend: Django + Django REST Framework o FastAPI.
- Base de datos: PostgreSQL.
- Jobs: Celery/RQ o scheduler nativo segun stack.
- Storage: S3 compatible o almacenamiento local con abstraccion.
- Web: React + TypeScript.
- Movil: Flutter con SQLite/Drift o React Native con WatermelonDB.

Decision recomendada si el equipo busca rapidez y bajo riesgo:

- Flutter + SQLite/Drift para campo, por su robustez offline y builds Android.
- Backend Django/DRF si se requiere admin, permisos y reportes rapidamente.
- React web para laboratorio y cliente si ya existe experiencia frontend.

## Estrategia Offline-First

La app de campo debe operar con tres capas locales:

- Tablas locales normalizadas: clientes, obras asignadas, personal, catalogos, equipos, muestras, especimenes y evidencias.
- Cola de sincronizacion: operaciones pendientes con estado `pending`, `failed`, `synced`.
- Carpeta local de evidencias: fotos y firmas con hash SHA-256 antes de sincronizar.

### Modelo de Sincronizacion

Usar sincronizacion bidireccional por lotes:

```http
POST /api/sync/batches
Content-Type: application/json
Idempotency-Key: <device_id>:<batch_id>
```

Payload conceptual:

```json
{
  "device_id": "uuid",
  "user_id": "uuid",
  "client_clock": "2026-08-17T10:30:00-05:00",
  "last_server_cursor": "opaque-cursor",
  "operations": [
    {
      "op_id": "uuid",
      "entity": "muestras_campo",
      "action": "upsert",
      "local_id": "uuid",
      "base_version": 1,
      "data": {}
    }
  ]
}
```

Respuesta:

```json
{
  "processed": true,
  "server_cursor": "opaque-cursor",
  "id_map": {
    "local_uuid": "server_uuid"
  },
  "folios": {
    "sample_uuid": "2026-M-000123"
  },
  "conflicts": [],
  "server_changes": []
}
```

### Reglas de Conflicto

- Muestra en `borrador_local`: permite merge de cambios locales.
- Muestra `cerrada_en_campo`: solo permite agregar evidencia o sincronizar; no editar datos tecnicos sin reapertura autorizada.
- Resultado `aprobado`: inmutable; correccion mediante rectificacion versionada.
- Catalogos: servidor gana salvo que el registro sea creado localmente con permisos.
- Evidencias: se deduplican por hash.

### Requisitos Offline

- Capturar muestra completa sin red.
- Crear N especimenes y etiquetas locales.
- Guardar firma del residente y laboratorista.
- Adjuntar fotos obligatorias si el procedimiento lo exige.
- Validar datos minimos antes de cerrar muestra.
- Reintentar sincronizacion manual o automatica.
- Mostrar estado: pendiente, fallido, sincronizado.

## API REST Principal

Endpoints minimos:

```text
POST   /api/auth/login
POST   /api/sync/batches
GET    /api/catalogs/bootstrap

GET    /api/clientes
POST   /api/clientes
GET    /api/obras?cliente_id=
POST   /api/obras

GET    /api/muestras
POST   /api/muestras
GET    /api/muestras/{id}
PATCH  /api/muestras/{id}
POST   /api/muestras/{id}/cerrar
POST   /api/muestras/{id}/anular

POST   /api/especimenes/{id}/recepcion
POST   /api/especimenes/{id}/movimientos
POST   /api/especimenes/{id}/ensaye
POST   /api/resultados/{id}/aprobar
POST   /api/resultados/{id}/rectificar

GET    /api/alertas
POST   /api/informes
POST   /api/informes/{id}/emitir
GET    /api/public/verify/{qr_token}
```

GraphQL puede agregarse para pantallas de consulta compuesta, por ejemplo tablero de laboratorio con muestra, especimenes, ubicacion, alerta y resultado en una sola solicitud. No debe sustituir las mutaciones transaccionales criticas si el equipo no tiene madurez operativa en GraphQL.

## RBAC

| Rol | Permisos principales |
|---|---|
| Administrador | Catalogos, usuarios, permisos, anulaciones, configuracion normativa |
| Jefatura de Laboratorio | Revisar/aprobar resultados, rectificar, emitir informes, ver auditoria |
| Laboratorista de Campo | Capturar muestras, firmas, fotos, cerrar en campo, sincronizar |
| Tecnico de Laboratorio | Recepcion, ubicaciones, movimientos, captura de ensaye segun permiso |
| Cliente/Consulta | Ver informes emitidos y estado autorizado de sus obras |

Controles minimos:

- Permisos por accion, no solo por pantalla.
- Restriccion por obra/cliente para usuarios externos.
- MFA para administradores y jefatura.
- Sesiones cortas para aprobacion de resultados.
- Auditoria obligatoria en acciones de cierre, anulacion, aprobacion y rectificacion.

## Firma Digital

La firma digital operativa no sustituye por si misma una firma electronica avanzada; debe tratarse como evidencia de conformidad de captura.

Modulo requerido:

- Canvas de firma para residente.
- Canvas de firma para laboratorista.
- Nombre, rol, fecha/hora, geolocalizacion opcional y hash del payload.
- Bloqueo de firma al cerrar muestra.
- Almacenamiento local offline como imagen o vector de trazos.
- Sincronizacion con `evidencias_digitales` y `sha256`.

Payload recomendado:

```json
{
  "schema": "lims-signature-v1",
  "signed_by_name": "Nombre",
  "signed_by_role": "residente_obra",
  "sample_local_id": "uuid",
  "captured_at": "2026-08-17T10:30:00-05:00",
  "stroke_data": [],
  "image_sha256": "hex"
}
```

---

# D. Logica de Negocio y Reglas de Calidad

## Calculo de Fechas de Ruptura

Entrada:

- `fecha_muestreo`: fecha/hora real de elaboracion del especimen.
- `edad_programada_dias`: por ejemplo 3, 7, 14, 28.
- Calendario laboral del laboratorio.
- Ventanas normativas configurables por edad y tipo de ensaye.

Algoritmo base:

```text
fecha_ruptura_programada = fecha_muestreo + edad_programada_dias
edad_real_dias = (fecha_ensaye - fecha_muestreo) / 24 horas
```

Pseudocodigo:

```python
def calcular_programacion(fecha_muestreo, edad_dias, regla):
    objetivo = fecha_muestreo + timedelta(days=edad_dias)
    ventana_inicio = objetivo - regla.tolerancia_antes
    ventana_fin = objetivo + regla.tolerancia_despues

    if regla.ajustar_a_horario_laboratorio:
        objetivo_operativo = ajustar_a_horario_disponible(objetivo)
    else:
        objetivo_operativo = objetivo

    return {
        "fecha_ruptura_programada": objetivo_operativo,
        "fecha_ruptura_limite": ventana_fin,
        "ventana_inicio": ventana_inicio,
        "ventana_fin": ventana_fin
    }
```

La configuracion normativa debe estar en tablas, no fija en codigo:

```sql
CREATE TABLE reglas_edad_ensaye (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tipo_ensaye tipo_ensaye NOT NULL,
  edad_dias integer NOT NULL,
  tolerancia_antes interval NOT NULL DEFAULT interval '0 minutes',
  tolerancia_despues interval NOT NULL DEFAULT interval '0 minutes',
  ajustar_a_horario_laboratorio boolean NOT NULL DEFAULT false,
  is_active boolean NOT NULL DEFAULT true,
  CONSTRAINT reglas_edad_uk UNIQUE (tipo_ensaye, edad_dias)
);
```

## Alertas Automaticas

### Revenimiento fuera de tolerancia

Condicion:

```text
abs(revenimiento_obtenido_cm - revenimiento_nominal_cm) > revenimiento_tolerancia_cm
```

Accion:

- Crear alerta de severidad media/alta.
- Exigir observacion antes de cerrar muestra.
- Mostrar desviacion en informe si el procedimiento lo requiere.

### Tiempos de descarga prolongados

Condiciones configurables:

- `fin_descarga - salida_planta > limite_total_transporte_descarga`.
- `fin_descarga - inicio_descarga > limite_descarga`.
- `inicio_descarga - llegada_obra > limite_espera_obra`.

Accion:

- Alerta por muestra.
- Requiere comentario del laboratorista.
- Visible para jefatura antes de emitir informe.

### Especimen vencido sin ensayar

Condicion:

```text
now() > fecha_ruptura_limite
AND estado IN ('recibido_curado', 'listo_ruptura')
```

Accion:

- Alerta alta.
- Tablero diario de ruptura.
- Escalamiento a jefatura.
- Justificacion obligatoria si se ensaya fuera de ventana.

### Equipo con calibracion vencida

Condicion:

```text
requiere_calibracion = true
AND fecha_vencimiento_calibracion < fecha de uso
```

Accion:

- Bloquear captura de resultado critico o permitir solo con autorizacion de jefatura, segun politica.
- Registrar en auditoria.

## Tabla de Alertas

```sql
CREATE TYPE alerta_tipo AS ENUM (
  'revenimiento_fuera_tolerancia',
  'descarga_prolongada',
  'especimen_vencido',
  'calibracion_vencida',
  'dato_incompleto',
  'conflicto_sync'
);

CREATE TYPE alerta_estado AS ENUM ('abierta', 'reconocida', 'resuelta', 'descartada');
CREATE TYPE alerta_severidad AS ENUM ('baja', 'media', 'alta', 'critica');

CREATE TABLE alertas (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tipo alerta_tipo NOT NULL,
  severidad alerta_severidad NOT NULL,
  estado alerta_estado NOT NULL DEFAULT 'abierta',
  muestra_id uuid REFERENCES muestras_campo(id),
  especimen_id uuid REFERENCES especimenes(id),
  mensaje text NOT NULL,
  datos jsonb NOT NULL DEFAULT '{}'::jsonb,
  created_at timestamptz NOT NULL DEFAULT now(),
  acknowledged_by_id uuid REFERENCES personal(id),
  acknowledged_at timestamptz,
  resolved_by_id uuid REFERENCES personal(id),
  resolved_at timestamptz
);

CREATE INDEX idx_alertas_estado ON alertas(estado, severidad, created_at DESC);
CREATE INDEX idx_alertas_muestra ON alertas(muestra_id);
CREATE INDEX idx_alertas_especimen ON alertas(especimen_id);
```

## Trazabilidad e Inmutabilidad

Reglas:

- Una muestra cerrada en campo no modifica campos tecnicos sin reapertura autorizada.
- Un resultado aprobado no se edita; se crea rectificacion con liga al resultado anterior.
- Cada aprobacion genera `hash_resultado` con los valores tecnicos relevantes.
- Cada PDF emitido genera `pdf_sha256`.
- El QR publico apunta a una pagina de verificacion, no directamente al archivo editable.
- Los cambios sensibles requieren `reason`.

Campos que deben auditarse siempre:

- Fecha de muestreo.
- Resistencia de diseno.
- Revenimiento nominal y obtenido.
- Tiempos de logistica.
- Tipo y edad de especimen.
- Resultado de resistencia/modulo de ruptura.
- Equipo usado.
- Estado de informe.
- Anulaciones y rectificaciones.

Mecanismo recomendado:

- Triggers de base de datos para `audit_log` en tablas criticas.
- Middleware de aplicacion para asociar usuario, IP y `request_id`.
- Politica de solo insercion para `audit_log`.
- Backups periodicos y retencion conforme a politica de calidad.

---

# E. Roadmap de Implementacion por Fases

## Fase 0 - Descubrimiento y Paridad Documental

Objetivo: asegurar que el sistema no pierda informacion respecto a la hoja actual.

Entregables:

- Diccionario de datos validado con campo, unidad, obligatoriedad y origen.
- Mapeo de hoja de campo a entidades normalizadas.
- Catalogos iniciales: clientes, obras, concreteras, tipos de molde, equipos, personal.
- Matriz normativa: tolerancias, ventanas de edad, reglas de informe.
- Prototipo navegable de captura de muestra.

Criterio de salida:

- Una muestra real puede mapearse completa del papel al modelo sin campos perdidos.

## Fase 1 - MVP Captura en Campo Offline

Objetivo: reemplazar la hoja de campo para captura y cierre local.

Entregables:

- App movil/PWA offline con SQLite/WatermelonDB.
- Captura de muestra, mezcla, tiempos, clima, equipo y especimenes.
- Firma residente/laboratorista.
- Fotos/evidencia local.
- Validacion de campos obligatorios.
- Generacion local de codigos fisicos/QR temporales.
- Cola de sincronizacion con reintento.
- API `POST /api/sync/batches`.

Criterio de salida:

- El laboratorista puede capturar una muestra completa sin red, cerrarla, y sincronizarla despues sin duplicados.

## Fase 2 - Recepcion y Curado en Laboratorio

Objetivo: controlar fisicamente los especimenes y su ubicacion.

Entregables:

- Web de recepcion con escaneo QR.
- Asignacion a pila/camara humeda.
- Historial de movimientos.
- Tablero de especimenes por fecha de ruptura.
- Alertas de muestras incompletas, especimenes no recibidos y vencimientos proximos.

Criterio de salida:

- Todo especimen recibido tiene ubicacion actual, historial y estado correcto.

## Fase 3 - Ensaye a Compresion/Flexion

Objetivo: capturar resultados con calculos, equipo y aprobacion.

Entregables:

- Pantalla diaria de ruptura.
- Captura de carga maxima, dimensiones, tipo de falla y observaciones.
- Calculo automatico de resistencia kg/cm2 o modulo de ruptura.
- Validacion de equipo con calibracion vigente.
- Firma/aprobacion de jefatura.
- Auditoria de resultados.
- Rectificacion controlada.

Criterio de salida:

- Un resultado aprobado queda inmutable y trazable a especimen, muestra, equipo, operador y ubicacion.

## Fase 4 - Informes Oficiales PDF y Portal Cliente

Objetivo: emitir documentos verificables para cliente.

Entregables:

- Plantillas PDF por compresion, flexion y formatos internos.
- Folio oficial de informe.
- QR de verificacion publica.
- Hash del PDF emitido.
- Portal cliente con consulta por obra/muestra/informe.
- Control de versiones, anulaciones y rectificaciones.

Criterio de salida:

- El cliente puede verificar un informe emitido por QR y ver que el PDF no fue alterado.

## Fase 5 - Operacion Avanzada y Calidad

Objetivo: convertir el sistema en plataforma integral de gestion del laboratorio.

Entregables:

- Dashboard de productividad.
- Indicadores por concretera, obra, resistencia, edad y cumplimiento.
- Backups automatizados.
- Exportacion a Excel/CSV.
- Integracion opcional con maquinas de ensaye.
- Firma electronica avanzada si el marco legal y contractual lo requiere.
- Modulo de calibraciones y mantenimiento.

Criterio de salida:

- La jefatura puede auditar operacion, tiempos, resultados, informes y cumplimiento desde el sistema.

---

# Prioridades Tecnicas del MVP

1. Modelo de datos y migraciones base.
2. Catalogos minimos y autenticacion.
3. Captura offline de muestra.
4. Firma y evidencia local.
5. Sincronizacion idempotente.
6. Recepcion de especimenes con QR.
7. Programacion automatica de ruptura.
8. Captura y aprobacion de resultado.
9. Informe PDF con QR.

# Riesgos y Mitigaciones

| Riesgo | Impacto | Mitigacion |
|---|---:|---|
| Captura offline incompleta | Alto | Validaciones locales iguales al backend y pruebas sin red |
| Duplicidad de muestras al sincronizar | Alto | `op_id`, `batch_id`, `Idempotency-Key` y mapa local-servidor |
| Manipulacion de resultados | Alto | Inmutabilidad, auditoria, hash y rectificacion versionada |
| Perdida de evidencia | Alto | Hash local, reintentos, subida por partes y verificacion servidor |
| Resistencia del usuario en campo | Medio | Flujo rapido, pocos taps, autocompletado y catalogos precargados |
| Reglas normativas codificadas rigidas | Medio | Tablas de reglas y configuracion por tipo de ensaye |
| Reportes que no igualan formatos actuales | Alto | Fase de paridad documental antes de reemplazo oficial |

# Siguiente Decision Recomendada

Antes de codificar, conviene cerrar tres definiciones:

1. Stack definitivo: Django/DRF vs FastAPI; Flutter vs React Native/PWA.
2. Catalogo normativo inicial: edades, tolerancias, ventanas de ensaye y formatos oficiales.
3. Alcance MVP: solo concreto fresco + compresion, o incluir flexion desde la primera version.

