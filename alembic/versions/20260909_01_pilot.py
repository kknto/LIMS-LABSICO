"""Base versionada del piloto de compresión."""
from alembic import op
import sqlalchemy as sa

revision = "20260909_01"
down_revision = None
branch_labels = None
depends_on = None


def _columns(inspector, table):
    return {item["name"] for item in inspector.get_columns(table)} if inspector.has_table(table) else set()


def _upgrade_sqlite_results():
    op.execute(
        """
        CREATE TABLE resultados_ensaye_pilot (
            id VARCHAR(36) NOT NULL PRIMARY KEY,
            especimen_id VARCHAR(36) NOT NULL,
            tipo_ensaye VARCHAR(11) NOT NULL,
            fecha_ensaye DATETIME NOT NULL,
            operador_id VARCHAR(36) NOT NULL,
            equipo_prensa_id VARCHAR(36),
            masa_kg NUMERIC(10, 3),
            carga_maxima_kgf NUMERIC(14, 3),
            resistencia_kg_cm2 NUMERIC(12, 3),
            modulo_ruptura_kg_cm2 NUMERIC(12, 3),
            tipo_falla VARCHAR(80),
            edad_real_dias NUMERIC(8, 3),
            estado VARCHAR(11) NOT NULL,
            firmado_por_id VARCHAR(36),
            firmado_at DATETIME,
            hash_resultado VARCHAR(64),
            observaciones TEXT,
            created_at DATETIME NOT NULL,
            updated_at DATETIME NOT NULL,
            revision INTEGER NOT NULL DEFAULT 1,
            es_actual BOOLEAN NOT NULL DEFAULT 1,
            sustituye_a_id VARCHAR(36),
            motivo_revision TEXT,
            area_cm2 NUMERIC(12, 6),
            diametro_cm NUMERIC(8, 3),
            geometria_origen VARCHAR(40),
            calibracion_snapshot_json TEXT,
            CONSTRAINT resultado_especimen_revision_uk UNIQUE (especimen_id, revision),
            FOREIGN KEY(especimen_id) REFERENCES especimenes (id),
            FOREIGN KEY(operador_id) REFERENCES personal (id),
            FOREIGN KEY(equipo_prensa_id) REFERENCES inventario_items (id),
            FOREIGN KEY(firmado_por_id) REFERENCES personal (id)
        )
        """
    )
    op.execute(
        """
        INSERT INTO resultados_ensaye_pilot (
            id, especimen_id, tipo_ensaye, fecha_ensaye, operador_id, equipo_prensa_id,
            masa_kg, carga_maxima_kgf, resistencia_kg_cm2, modulo_ruptura_kg_cm2,
            tipo_falla, edad_real_dias, estado, firmado_por_id, firmado_at,
            hash_resultado, observaciones, created_at, updated_at
        )
        SELECT id, especimen_id, tipo_ensaye, fecha_ensaye, operador_id, equipo_prensa_id,
            masa_kg, carga_maxima_kgf, resistencia_kg_cm2, modulo_ruptura_kg_cm2,
            tipo_falla, edad_real_dias, estado, firmado_por_id, firmado_at,
            hash_resultado, observaciones, created_at, updated_at
        FROM resultados_ensaye
        """
    )
    op.drop_table("resultados_ensaye")
    op.rename_table("resultados_ensaye_pilot", "resultados_ensaye")
    op.create_index("uq_resultado_actual", "resultados_ensaye", ["especimen_id"], unique=True, sqlite_where=sa.text("es_actual = 1"))


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    for table in ("clientes", "obras", "personal"):
        if inspector.has_table(table) and "sync_version" not in _columns(inspector, table):
            op.add_column(table, sa.Column("sync_version", sa.Integer(), nullable=False, server_default="1"))
    if inspector.has_table("sync_operations") and "payload_sha256" not in _columns(inspector, "sync_operations"):
        op.add_column("sync_operations", sa.Column("payload_sha256", sa.String(64)))
    if inspector.has_table("evidencias_digitales") and "client_local_id" not in _columns(inspector, "evidencias_digitales"):
        op.add_column("evidencias_digitales", sa.Column("client_local_id", sa.String(80)))
        op.create_index("evidencia_muestra_local_uk", "evidencias_digitales", ["muestra_id", "client_local_id"], unique=True)
    if inspector.has_table("resultados_ensaye") and "revision" not in _columns(inspector, "resultados_ensaye"):
        if bind.dialect.name == "sqlite":
            _upgrade_sqlite_results()
        else:
            with op.batch_alter_table("resultados_ensaye") as batch:
                for constraint in inspector.get_unique_constraints("resultados_ensaye"):
                    if constraint.get("column_names") == ["especimen_id"]:
                        batch.drop_constraint(constraint["name"], type_="unique")
                batch.add_column(sa.Column("revision", sa.Integer(), nullable=False, server_default="1"))
                batch.add_column(sa.Column("es_actual", sa.Boolean(), nullable=False, server_default=sa.true()))
                batch.add_column(sa.Column("sustituye_a_id", sa.String(36), sa.ForeignKey("resultados_ensaye.id")))
                batch.add_column(sa.Column("motivo_revision", sa.Text()))
                batch.add_column(sa.Column("area_cm2", sa.Numeric(12, 6)))
                batch.add_column(sa.Column("diametro_cm", sa.Numeric(8, 3)))
                batch.add_column(sa.Column("geometria_origen", sa.String(40)))
                batch.add_column(sa.Column("calibracion_snapshot_json", sa.Text()))
                batch.create_unique_constraint("resultado_especimen_revision_uk", ["especimen_id", "revision"])
            op.create_index("uq_resultado_actual", "resultados_ensaye", ["especimen_id"], unique=True, postgresql_where=sa.text("es_actual = true"))
    inspector = sa.inspect(bind)
    if not inspector.has_table("folio_counters"):
        op.create_table("folio_counters", sa.Column("key", sa.String(160), primary_key=True), sa.Column("value", sa.Integer(), nullable=False, server_default="0"))
    if inspector.has_table("informes") and not inspector.has_table("informe_versiones"):
        op.create_table(
            "informe_versiones", sa.Column("id", sa.String(36), primary_key=True), sa.Column("informe_id", sa.String(36), sa.ForeignKey("informes.id"), nullable=False),
            sa.Column("version", sa.Integer(), nullable=False), sa.Column("tipo", sa.String(20), nullable=False), sa.Column("estado", sa.String(40), nullable=False),
            sa.Column("snapshot_json", sa.Text(), nullable=False), sa.Column("pdf_storage_key", sa.Text(), nullable=False), sa.Column("pdf_sha256", sa.String(64), nullable=False),
            sa.Column("qr_token", sa.String(120), nullable=False, unique=True), sa.Column("emitido_por_id", sa.String(36), sa.ForeignKey("personal.id")),
            sa.Column("emitido_at", sa.DateTime(timezone=True), nullable=False), sa.Column("motivo", sa.Text()), sa.UniqueConstraint("informe_id", "version", name="informe_version_uk"),
        )


def downgrade():
    raise RuntimeError("La migración del piloto conserva historia y no admite downgrade automático")
