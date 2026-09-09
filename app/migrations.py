from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine


def ensure_sqlite_schema(engine: Engine):
    if engine.dialect.name not in {"sqlite", "postgresql"}:
        return

    inspector = inspect(engine)
    with engine.begin() as conn:
        if inspector.has_table("inventario_items"):
            existing = {column["name"] for column in inspector.get_columns("inventario_items")}
            additions = {
                "requiere_calibracion": "BOOLEAN NOT NULL DEFAULT FALSE",
                "fecha_ultima_calibracion": "DATE",
                "fecha_vencimiento_calibracion": "DATE",
                "intervalo_calibracion_dias": "INTEGER",
                "certificado_url": "TEXT",
                "proveedor_calibracion": "VARCHAR(180)",
            }
            for name, ddl in additions.items():
                if name not in existing:
                    conn.execute(text(f"ALTER TABLE inventario_items ADD COLUMN {name} {ddl}"))

        if inspector.has_table("muestras_campo"):
            existing = {column["name"] for column in inspector.get_columns("muestras_campo")}
            additions = {
                "remision_id": "VARCHAR(36)",
                "codigo_muestra": "VARCHAR(80)",
                "qr_token": "VARCHAR(120)",
            }
            for name, ddl in additions.items():
                if name not in existing:
                    conn.execute(text(f"ALTER TABLE muestras_campo ADD COLUMN {name} {ddl}"))
            conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS ix_muestras_codigo_muestra ON muestras_campo(codigo_muestra)"))
            conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS ix_muestras_qr_token ON muestras_campo(qr_token)"))

        if inspector.has_table("especimenes"):
            existing = {column["name"] for column in inspector.get_columns("especimenes")}
            additions = {
                "codigo_especimen": "VARCHAR(100)",
                "qr_token": "VARCHAR(120)",
            }
            for name, ddl in additions.items():
                if name not in existing:
                    conn.execute(text(f"ALTER TABLE especimenes ADD COLUMN {name} {ddl}"))
            conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS ix_especimenes_codigo_especimen ON especimenes(codigo_especimen)"))
            conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS ix_especimenes_qr_token ON especimenes(qr_token)"))

        if inspector.has_table("resultados_ensaye"):
            existing = {column["name"] for column in inspector.get_columns("resultados_ensaye")}
            additions = {
                "masa_kg": "NUMERIC(10, 3)",
            }
            for name, ddl in additions.items():
                if name not in existing:
                    conn.execute(text(f"ALTER TABLE resultados_ensaye ADD COLUMN {name} {ddl}"))

        if inspector.has_table("informes"):
            existing = {column["name"] for column in inspector.get_columns("informes")}
            additions = {
                "fecha_colado": "TIMESTAMP",
                "fc_diseno_kg_cm2": "NUMERIC(10, 2)",
                "edad_maxima_dias": "INTEGER",
                "tipo_molde_codigo": "VARCHAR(80)",
            }
            for name, ddl in additions.items():
                if name not in existing:
                    conn.execute(text(f"ALTER TABLE informes ADD COLUMN {name} {ddl}"))

        if inspector.has_table("personal"):
            existing = {column["name"] for column in inspector.get_columns("personal")}
            additions = {
                "password_hash": "VARCHAR(200)",
                "must_change_password": "BOOLEAN NOT NULL DEFAULT FALSE",
                "last_login_at": "TIMESTAMP",
                "sync_version": "INTEGER NOT NULL DEFAULT 1",
            }
            for name, ddl in additions.items():
                if name not in existing:
                    conn.execute(text(f"ALTER TABLE personal ADD COLUMN {name} {ddl}"))

        conn.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS user_sessions (
                    id VARCHAR(36) PRIMARY KEY,
                    personal_id VARCHAR(36) NOT NULL,
                    token_hash VARCHAR(64) NOT NULL UNIQUE,
                    expires_at TIMESTAMP NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
                    last_used_at TIMESTAMP,
                    ip_address VARCHAR(80),
                    user_agent TEXT,
                    is_active BOOLEAN NOT NULL DEFAULT TRUE,
                    FOREIGN KEY(personal_id) REFERENCES personal(id)
                )
                """
            )
        )
        conn.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS configuracion_lab (
                    id VARCHAR(36) PRIMARY KEY,
                    nombre VARCHAR(220) NOT NULL DEFAULT 'Laboratorio de Concreto y Control de Calidad',
                    lema VARCHAR(220) NOT NULL DEFAULT 'Soporte Técnico Especializado',
                    web VARCHAR(240) NOT NULL DEFAULT 'Visita nuestra página Web',
                    emisor VARCHAR(180) NOT NULL DEFAULT 'Ing. Civil. Israel Canto Sansores',
                    emisor_cedula VARCHAR(120) NOT NULL DEFAULT 'Céd. Prof. 02142855',
                    emisor_aci VARCHAR(180) NOT NULL DEFAULT 'ID American Concrete Institute',
                    coordinador VARCHAR(180) NOT NULL DEFAULT 'Arq. Carlos Perez Ortiz',
                    coordinador_rol VARCHAR(180) NOT NULL DEFAULT 'Coordinación de Operaciones',
                    direccion TEXT,
                    telefono VARCHAR(40),
                    email VARCHAR(160),
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL
                )
                """
            )
        )

        conn.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS importaciones_csv (
                    id VARCHAR(36) PRIMARY KEY,
                    nombre_original VARCHAR(240) NOT NULL,
                    sha256 VARCHAR(64) NOT NULL UNIQUE,
                    encoding VARCHAR(40) NOT NULL,
                    delimiter VARCHAR(10) NOT NULL,
                    estado VARCHAR(24) NOT NULL,
                    total_filas INTEGER NOT NULL DEFAULT FALSE,
                    filas_validas INTEGER NOT NULL DEFAULT FALSE,
                    filas_error INTEGER NOT NULL DEFAULT FALSE,
                    columnas_json TEXT NOT NULL DEFAULT '[]',
                    mapeo_json TEXT NOT NULL DEFAULT '{}',
                    sample_rows_json TEXT NOT NULL DEFAULT '[]',
                    errores_json TEXT NOT NULL DEFAULT '[]',
                    resumen_json TEXT NOT NULL DEFAULT '{}',
                    created_by_id VARCHAR(36),
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
                    executed_by_id VARCHAR(36),
                    executed_at TIMESTAMP,
                    FOREIGN KEY(created_by_id) REFERENCES personal(id),
                    FOREIGN KEY(executed_by_id) REFERENCES personal(id)
                )
                """
            )
        )
        conn.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS importacion_filas (
                    id VARCHAR(36) PRIMARY KEY,
                    importacion_id VARCHAR(36) NOT NULL,
                    row_number INTEGER NOT NULL,
                    row_hash VARCHAR(64) NOT NULL,
                    payload_json TEXT NOT NULL,
                    normalized_json TEXT NOT NULL DEFAULT '{}',
                    estado VARCHAR(24) NOT NULL,
                    errores_json TEXT NOT NULL DEFAULT '[]',
                    created_entity_json TEXT NOT NULL DEFAULT '{}',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
                    FOREIGN KEY(importacion_id) REFERENCES importaciones_csv(id) ON DELETE CASCADE,
                    CONSTRAINT importacion_fila_hash_uk UNIQUE(importacion_id, row_hash)
                )
                """
            )
        )
        conn.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS importacion_mapeos_legacy (
                    id VARCHAR(36) PRIMARY KEY,
                    importacion_id VARCHAR(36) NOT NULL,
                    fila_id VARCHAR(36),
                    legacy_tipo VARCHAR(60) NOT NULL,
                    legacy_key VARCHAR(180) NOT NULL,
                    entidad VARCHAR(80) NOT NULL,
                    entidad_id VARCHAR(36) NOT NULL,
                    accion VARCHAR(40) NOT NULL,
                    metadata_json TEXT NOT NULL DEFAULT '{}',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
                    FOREIGN KEY(importacion_id) REFERENCES importaciones_csv(id) ON DELETE CASCADE,
                    FOREIGN KEY(fila_id) REFERENCES importacion_filas(id) ON DELETE SET NULL,
                    CONSTRAINT importacion_legacy_key_uk UNIQUE(importacion_id, legacy_tipo, legacy_key)
                )
                """
            )
        )
        conn.execute(text("CREATE INDEX IF NOT EXISTS idx_importaciones_csv_estado ON importaciones_csv(estado, created_at)"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS idx_importacion_filas_importacion_estado ON importacion_filas(importacion_id, estado, row_number)"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS idx_importacion_mapeos_entidad ON importacion_mapeos_legacy(entidad, entidad_id)"))
