import enum
import uuid

"""Modelos SQLAlchemy del LIMS de concreto.

Dominios: catálogos base, inventario, muestras de campo, especímenes,
resultados, informes, alertas, auditoría, sincronización e importaciones CSV.
Las entidades sincronizables llevan origen_dispositivo_id + client_local_id
(UNIQUE compuesto) y sync_version (optimistic locking).
"""

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def uuid_str() -> str:
    return str(uuid.uuid4())


# ---- Enums y mixins ---------------------------------------------------------
class PersonalRol(str, enum.Enum):
    administrador = "administrador"
    jefatura_laboratorio = "jefatura_laboratorio"
    laboratorista_campo = "laboratorista_campo"
    tecnico_laboratorio = "tecnico_laboratorio"
    residente_obra = "residente_obra"
    cliente_consulta = "cliente_consulta"


class MuestraEstado(str, enum.Enum):
    borrador_local = "borrador_local"
    cerrada_en_campo = "cerrada_en_campo"
    sincronizada = "sincronizada"
    recibida_laboratorio = "recibida_laboratorio"
    en_proceso = "en_proceso"
    cerrada = "cerrada"
    anulada = "anulada"


class RemisionEstado(str, enum.Enum):
    abierta = "abierta"
    cerrada = "cerrada"
    anulada = "anulada"


class FamiliaEspecimen(str, enum.Enum):
    cilindro = "cilindro"
    viga = "viga"


class EspecimenEstado(str, enum.Enum):
    creado_campo = "creado_campo"
    en_transito = "en_transito"
    recibido_curado = "recibido_curado"
    listo_ruptura = "listo_ruptura"
    ensayado = "ensayado"
    archivado = "archivado"
    descartado = "descartado"
    anulado = "anulado"


class EquipoTipo(str, enum.Enum):
    placa_revenimiento = "placa_revenimiento"
    cono = "cono"
    varilla = "varilla"
    cucharon = "cucharon"
    termometro = "termometro"
    carretilla = "carretilla"
    equipo_contenido_aire = "equipo_contenido_aire"
    prensa_compresion = "prensa_compresion"
    maquina_flexion = "maquina_flexion"
    bascula = "bascula"
    calibrador = "calibrador"
    otro = "otro"


class UbicacionTipo(str, enum.Enum):
    recepcion = "recepcion"
    pila_curado = "pila_curado"
    camara_humeda = "camara_humeda"
    mesa_ruptura = "mesa_ruptura"
    archivo = "archivo"
    desecho = "desecho"


class TipoEnsaye(str, enum.Enum):
    compresion = "compresion"
    flexion = "flexion"


class ResultadoEstado(str, enum.Enum):
    capturado = "capturado"
    revisado = "revisado"
    aprobado = "aprobado"
    anulado = "anulado"
    rectificado = "rectificado"


class EvidenciaTipo(str, enum.Enum):
    foto = "foto"
    firma_residente = "firma_residente"
    firma_laboratorista = "firma_laboratorista"
    documento = "documento"
    qr = "qr"
    otro = "otro"


class InformeEstado(str, enum.Enum):
    borrador = "borrador"
    emitido = "emitido"
    anulado = "anulado"
    rectificado = "rectificado"


class AlertaTipo(str, enum.Enum):
    revenimiento_fuera_tolerancia = "revenimiento_fuera_tolerancia"
    descarga_prolongada = "descarga_prolongada"
    espera_obra_prolongada = "espera_obra_prolongada"
    especimen_vencido = "especimen_vencido"
    calibracion_vencida = "calibracion_vencida"
    dato_incompleto = "dato_incompleto"
    conflicto_sync = "conflicto_sync"


class AlertaEstado(str, enum.Enum):
    abierta = "abierta"
    reconocida = "reconocida"
    resuelta = "resuelta"
    descartada = "descartada"


class AlertaSeveridad(str, enum.Enum):
    baja = "baja"
    media = "media"
    alta = "alta"
    critica = "critica"


class ImportacionCsvEstado(str, enum.Enum):
    analizada = "analizada"
    preview_generado = "preview_generado"
    importada = "importada"
    importada_con_errores = "importada_con_errores"
    error = "error"


class ImportacionFilaEstado(str, enum.Enum):
    pendiente = "pendiente"
    valida = "valida"
    error_validacion = "error_validacion"
    importada = "importada"
    omitida = "omitida"


class InventarioCategoria(str, enum.Enum):
    molde_cilindro = "molde_cilindro"
    molde_viga = "molde_viga"
    herramienta = "herramienta"
    equipo_auxiliar = "equipo_auxiliar"
    consumible = "consumible"


class InventarioEstado(str, enum.Enum):
    disponible = "disponible"
    reservado_campo = "reservado_campo"
    en_uso = "en_uso"
    en_curado = "en_curado"
    en_limpieza = "en_limpieza"
    mantenimiento = "mantenimiento"
    baja = "baja"


class InventarioCondicion(str, enum.Enum):
    bueno = "bueno"
    requiere_revision = "requiere_revision"
    danado = "danado"


class MantenimientoTipo(str, enum.Enum):
    preventivo = "preventivo"
    correctivo = "correctivo"
    limpieza = "limpieza"
    revision = "revision"
    calibracion = "calibracion"


class MantenimientoEstado(str, enum.Enum):
    programado = "programado"
    en_proceso = "en_proceso"
    completado = "completado"
    vencido = "vencido"
    cancelado = "cancelado"


class TimestampMixin:
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[object] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)


# ---- Catálogos base ---------------------------------------------------------
class Cliente(TimestampMixin, Base):
    __tablename__ = "clientes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    codigo: Mapped[str | None] = mapped_column(String(30), unique=True)
    razon_social: Mapped[str] = mapped_column(String(200), nullable=False)
    rfc: Mapped[str | None] = mapped_column(String(13))
    contacto_nombre: Mapped[str | None] = mapped_column(String(120))
    contacto_email: Mapped[str | None] = mapped_column(String(160))
    contacto_telefono: Mapped[str | None] = mapped_column(String(30))
    direccion: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    sync_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")

    obras: Mapped[list["Obra"]] = relationship(back_populates="cliente")


class Obra(TimestampMixin, Base):
    __tablename__ = "obras"
    __table_args__ = (UniqueConstraint("cliente_id", "codigo", name="obras_cliente_codigo_uk"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    cliente_id: Mapped[str] = mapped_column(ForeignKey("clientes.id"), nullable=False)
    codigo: Mapped[str | None] = mapped_column(String(40))
    nombre: Mapped[str] = mapped_column(String(220), nullable=False)
    localizacion: Mapped[str | None] = mapped_column(Text)
    procedencia_default: Mapped[str | None] = mapped_column(String(180))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    sync_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")

    cliente: Mapped[Cliente] = relationship(back_populates="obras")


class Personal(TimestampMixin, Base):
    __tablename__ = "personal"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    nombre: Mapped[str] = mapped_column(String(160), nullable=False)
    rol: Mapped[PersonalRol] = mapped_column(Enum(PersonalRol), nullable=False)
    email: Mapped[str | None] = mapped_column(String(160), unique=True)
    telefono: Mapped[str | None] = mapped_column(String(30))
    numero_acreditacion: Mapped[str | None] = mapped_column(String(80))
    empresa: Mapped[str | None] = mapped_column(String(180))
    password_hash: Mapped[str | None] = mapped_column(String(200))
    must_change_password: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    last_login_at: Mapped[object | None] = mapped_column(DateTime(timezone=True))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    sync_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")

    sessions: Mapped[list["UserSession"]] = relationship(back_populates="personal", cascade="all, delete-orphan")


class UserSession(Base):
    __tablename__ = "user_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    personal_id: Mapped[str] = mapped_column(ForeignKey("personal.id"), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    expires_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    last_used_at: Mapped[object | None] = mapped_column(DateTime(timezone=True))
    ip_address: Mapped[str | None] = mapped_column(String(80))
    user_agent: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    personal: Mapped[Personal] = relationship(back_populates="sessions")


class Concretera(TimestampMixin, Base):
    __tablename__ = "concreteras"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    nombre: Mapped[str] = mapped_column(String(180), nullable=False, unique=True)
    planta: Mapped[str | None] = mapped_column(String(120))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class Remision(TimestampMixin, Base):
    __tablename__ = "remisiones"
    __table_args__ = (
        UniqueConstraint("origen_dispositivo_id", "client_local_id", name="remision_device_local_uk"),
        Index("idx_remisiones_cliente_obra", "cliente_id", "obra_id"),
        Index("idx_remisiones_numero", "numero_remision"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    folio_interno: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    numero_remision: Mapped[str | None] = mapped_column(String(80))
    cliente_id: Mapped[str] = mapped_column(ForeignKey("clientes.id"), nullable=False)
    obra_id: Mapped[str] = mapped_column(ForeignKey("obras.id"), nullable=False)
    concretera_id: Mapped[str | None] = mapped_column(ForeignKey("concreteras.id"))
    camion: Mapped[str | None] = mapped_column(String(60))
    volumen_m3: Mapped[float | None] = mapped_column(Numeric(8, 3))
    fecha_colado: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)
    estado: Mapped[RemisionEstado] = mapped_column(Enum(RemisionEstado), nullable=False, default=RemisionEstado.abierta)
    qr_token: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    origen_dispositivo_id: Mapped[str | None] = mapped_column(String(36))
    client_local_id: Mapped[str | None] = mapped_column(String(80))
    sync_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    observaciones: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    cliente: Mapped[Cliente] = relationship()
    obra: Mapped[Obra] = relationship()
    concretera: Mapped[Concretera | None] = relationship()
    muestras: Mapped[list["MuestraCampo"]] = relationship(back_populates="remision")


class UbicacionLaboratorio(Base):
    __tablename__ = "ubicaciones_laboratorio"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    codigo: Mapped[str] = mapped_column(String(60), nullable=False, unique=True)
    tipo: Mapped[UbicacionTipo] = mapped_column(Enum(UbicacionTipo), nullable=False)
    descripcion: Mapped[str | None] = mapped_column(String(180))
    capacidad: Mapped[int | None] = mapped_column(Integer)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class TipoMolde(Base):
    __tablename__ = "tipos_molde"
    __table_args__ = (
        CheckConstraint("familia != 'cilindro' OR (diametro_cm IS NOT NULL AND altura_cm IS NOT NULL AND area_cm2 IS NOT NULL)", name="molde_cilindro_dims_chk"),
        CheckConstraint("familia != 'viga' OR (ancho_cm IS NOT NULL AND peralte_cm IS NOT NULL AND largo_cm IS NOT NULL)", name="molde_viga_dims_chk"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    codigo: Mapped[str] = mapped_column(String(30), nullable=False, unique=True)
    familia: Mapped[FamiliaEspecimen] = mapped_column(Enum(FamiliaEspecimen), nullable=False)
    descripcion: Mapped[str] = mapped_column(String(160), nullable=False)
    diametro_cm: Mapped[float | None] = mapped_column(Numeric(6, 2))
    altura_cm: Mapped[float | None] = mapped_column(Numeric(6, 2))
    ancho_cm: Mapped[float | None] = mapped_column(Numeric(6, 2))
    peralte_cm: Mapped[float | None] = mapped_column(Numeric(6, 2))
    largo_cm: Mapped[float | None] = mapped_column(Numeric(6, 2))
    area_cm2: Mapped[float | None] = mapped_column(Numeric(10, 3))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class EquipoLaboratorio(TimestampMixin, Base):
    __tablename__ = "equipos_laboratorio"
    __table_args__ = (
        UniqueConstraint("tipo", "numero_serie", name="equipo_serie_uk"),
        CheckConstraint("fecha_calibracion IS NULL OR fecha_vencimiento_calibracion IS NULL OR fecha_calibracion <= fecha_vencimiento_calibracion", name="equipo_calibracion_orden_chk"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    codigo: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    tipo: Mapped[EquipoTipo] = mapped_column(Enum(EquipoTipo), nullable=False)
    descripcion: Mapped[str] = mapped_column(String(180), nullable=False)
    marca: Mapped[str | None] = mapped_column(String(100))
    modelo: Mapped[str | None] = mapped_column(String(100))
    numero_serie: Mapped[str | None] = mapped_column(String(120))
    fecha_calibracion: Mapped[object | None] = mapped_column(Date)
    fecha_vencimiento_calibracion: Mapped[object | None] = mapped_column(Date)
    requiere_calibracion: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    certificado_url: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


# ---- Inventario -------------------------------------------------------------
class InventarioItem(TimestampMixin, Base):
    __tablename__ = "inventario_items"
    __table_args__ = (
        CheckConstraint("categoria NOT IN ('molde_cilindro', 'molde_viga') OR tipo_molde_id IS NOT NULL", name="inventario_molde_tipo_chk"),
        CheckConstraint("fecha_ultima_calibracion IS NULL OR fecha_vencimiento_calibracion IS NULL OR fecha_ultima_calibracion <= fecha_vencimiento_calibracion", name="inventario_calibracion_orden_chk"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    codigo: Mapped[str] = mapped_column(String(80), nullable=False, unique=True)
    codigo_normalizado: Mapped[str] = mapped_column(String(80), nullable=False, unique=True)
    categoria: Mapped[InventarioCategoria] = mapped_column(Enum(InventarioCategoria), nullable=False)
    tipo_molde_id: Mapped[str | None] = mapped_column(ForeignKey("tipos_molde.id"))
    ubicacion_actual_id: Mapped[str | None] = mapped_column(ForeignKey("ubicaciones_laboratorio.id"))
    estado: Mapped[InventarioEstado] = mapped_column(Enum(InventarioEstado), nullable=False, default=InventarioEstado.disponible)
    condicion: Mapped[InventarioCondicion] = mapped_column(Enum(InventarioCondicion), nullable=False, default=InventarioCondicion.bueno)
    fecha_alta: Mapped[object | None] = mapped_column(Date)
    fecha_baja: Mapped[object | None] = mapped_column(Date)
    requiere_calibracion: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    fecha_ultima_calibracion: Mapped[object | None] = mapped_column(Date)
    fecha_vencimiento_calibracion: Mapped[object | None] = mapped_column(Date)
    intervalo_calibracion_dias: Mapped[int | None] = mapped_column(Integer)
    certificado_url: Mapped[str | None] = mapped_column(Text)
    proveedor_calibracion: Mapped[str | None] = mapped_column(String(180))
    observaciones: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    tipo_molde: Mapped[TipoMolde | None] = relationship()
    ubicacion_actual: Mapped[UbicacionLaboratorio | None] = relationship()
    asignaciones: Mapped[list["AsignacionMoldeEspecimen"]] = relationship(back_populates="inventario_item")
    mantenimientos: Mapped[list["MantenimientoInventario"]] = relationship(back_populates="inventario_item", cascade="all, delete-orphan")


# ---- Muestras de campo ------------------------------------------------------
class MuestraCampo(TimestampMixin, Base):
    __tablename__ = "muestras_campo"
    __table_args__ = (
        UniqueConstraint("origen_dispositivo_id", "client_local_id", name="muestra_device_local_uk"),
        Index("idx_muestras_cliente_obra", "cliente_id", "obra_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    folio: Mapped[str | None] = mapped_column(String(40), unique=True)
    remision_id: Mapped[str | None] = mapped_column(ForeignKey("remisiones.id"))
    codigo_muestra: Mapped[str | None] = mapped_column(String(80), unique=True)
    qr_token: Mapped[str | None] = mapped_column(String(120), unique=True)
    cliente_id: Mapped[str] = mapped_column(ForeignKey("clientes.id"), nullable=False)
    obra_id: Mapped[str] = mapped_column(ForeignKey("obras.id"), nullable=False)
    fecha_muestreo: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)
    localizacion: Mapped[str | None] = mapped_column(Text)
    procedencia: Mapped[str | None] = mapped_column(String(180))
    elemento: Mapped[str] = mapped_column(String(180), nullable=False)
    residente_obra_id: Mapped[str | None] = mapped_column(ForeignKey("personal.id"))
    laboratorista_campo_id: Mapped[str] = mapped_column(ForeignKey("personal.id"), nullable=False)
    observaciones: Mapped[str | None] = mapped_column(Text)
    estado: Mapped[MuestraEstado] = mapped_column(Enum(MuestraEstado), nullable=False, default=MuestraEstado.borrador_local)
    origen_dispositivo_id: Mapped[str | None] = mapped_column(String(36))
    client_local_id: Mapped[str | None] = mapped_column(String(80))
    client_created_at: Mapped[object | None] = mapped_column(DateTime(timezone=True))
    client_updated_at: Mapped[object | None] = mapped_column(DateTime(timezone=True))
    sync_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    closed_at: Mapped[object | None] = mapped_column(DateTime(timezone=True))

    cliente: Mapped[Cliente] = relationship()
    obra: Mapped[Obra] = relationship()
    remision: Mapped[Remision | None] = relationship(back_populates="muestras")
    residente_obra: Mapped[Personal | None] = relationship(foreign_keys=[residente_obra_id])
    laboratorista_campo: Mapped[Personal] = relationship(foreign_keys=[laboratorista_campo_id])
    mezcla: Mapped["EspecificacionMezcla"] = relationship(back_populates="muestra", uselist=False, cascade="all, delete-orphan")
    tiempos: Mapped["TiemposLogistica"] = relationship(back_populates="muestra", uselist=False, cascade="all, delete-orphan")
    especimenes: Mapped[list["Especimen"]] = relationship(back_populates="muestra", cascade="all, delete-orphan")


class TiemposLogistica(TimestampMixin, Base):
    __tablename__ = "tiempos_logistica"
    __table_args__ = (
        CheckConstraint(
            "(salida_planta IS NULL OR llegada_obra IS NULL OR salida_planta <= llegada_obra) "
            "AND (llegada_obra IS NULL OR inicio_descarga IS NULL OR llegada_obra <= inicio_descarga) "
            "AND (inicio_descarga IS NULL OR fin_descarga IS NULL OR inicio_descarga <= fin_descarga)",
            name="tiempos_orden_chk",
        ),
    )

    muestra_id: Mapped[str] = mapped_column(ForeignKey("muestras_campo.id", ondelete="CASCADE"), primary_key=True)
    salida_planta: Mapped[object | None] = mapped_column(DateTime(timezone=True))
    llegada_obra: Mapped[object | None] = mapped_column(DateTime(timezone=True))
    inicio_descarga: Mapped[object | None] = mapped_column(DateTime(timezone=True))
    fin_descarga: Mapped[object | None] = mapped_column(DateTime(timezone=True))

    muestra: Mapped[MuestraCampo] = relationship(back_populates="tiempos")


class EspecificacionMezcla(TimestampMixin, Base):
    __tablename__ = "especificaciones_mezcla"
    __table_args__ = (
        CheckConstraint("resistencia_diseno_kg_cm2 > 0", name="mezcla_resistencia_chk"),
        CheckConstraint("volumen_m3 IS NULL OR volumen_m3 >= 0", name="mezcla_volumen_chk"),
        CheckConstraint("tma_mm IS NULL OR tma_mm > 0", name="mezcla_tma_chk"),
        CheckConstraint("contenido_aire_pct IS NULL OR contenido_aire_pct BETWEEN 0 AND 15", name="mezcla_aire_chk"),
        CheckConstraint("temperatura_concreto_c IS NULL OR temperatura_concreto_c BETWEEN 0 AND 60", name="mezcla_temp_concreto_chk"),
    )

    muestra_id: Mapped[str] = mapped_column(ForeignKey("muestras_campo.id", ondelete="CASCADE"), primary_key=True)
    concretera_id: Mapped[str | None] = mapped_column(ForeignKey("concreteras.id"))
    remision: Mapped[str | None] = mapped_column(String(80))
    camion: Mapped[str | None] = mapped_column(String(60))
    volumen_m3: Mapped[float | None] = mapped_column(Numeric(8, 3))
    cemento: Mapped[str | None] = mapped_column(String(120))
    tipo_concreto: Mapped[str | None] = mapped_column(String(120))
    resistencia_diseno_kg_cm2: Mapped[float] = mapped_column(Numeric(8, 2), nullable=False)
    tma_mm: Mapped[float | None] = mapped_column(Numeric(6, 2))
    revenimiento_nominal_cm: Mapped[float | None] = mapped_column(Numeric(5, 2))
    revenimiento_tolerancia_cm: Mapped[float | None] = mapped_column(Numeric(5, 2))
    revenimiento_obtenido_cm: Mapped[float | None] = mapped_column(Numeric(5, 2))
    contenido_aire_pct: Mapped[float | None] = mapped_column(Numeric(5, 2))
    temperatura_ambiente_c: Mapped[float | None] = mapped_column(Numeric(5, 2))
    temperatura_concreto_c: Mapped[float | None] = mapped_column(Numeric(5, 2))

    muestra: Mapped[MuestraCampo] = relationship(back_populates="mezcla")
    concretera: Mapped[Concretera | None] = relationship()


# ---- Especímenes y resultados -----------------------------------------------
class Especimen(TimestampMixin, Base):
    __tablename__ = "especimenes"
    __table_args__ = (
        UniqueConstraint("muestra_id", "numero_consecutivo", name="especimen_muestra_numero_uk"),
        CheckConstraint("edad_programada_dias > 0", name="especimen_edad_chk"),
        Index("idx_especimenes_estado_fecha", "estado", "fecha_ruptura_programada"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    muestra_id: Mapped[str] = mapped_column(ForeignKey("muestras_campo.id", ondelete="CASCADE"), nullable=False)
    tipo_molde_id: Mapped[str] = mapped_column(ForeignKey("tipos_molde.id"), nullable=False)
    numero_consecutivo: Mapped[int] = mapped_column(Integer, nullable=False)
    codigo_fisico: Mapped[str] = mapped_column(String(80), nullable=False, unique=True)
    codigo_especimen: Mapped[str | None] = mapped_column(String(100), unique=True)
    qr_token: Mapped[str | None] = mapped_column(String(120), unique=True)
    edad_programada_dias: Mapped[int] = mapped_column(Integer, nullable=False)
    fecha_muestreo_base: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)
    fecha_ruptura_programada: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)
    fecha_ruptura_limite: Mapped[object | None] = mapped_column(DateTime(timezone=True))
    estado: Mapped[EspecimenEstado] = mapped_column(Enum(EspecimenEstado), nullable=False, default=EspecimenEstado.creado_campo)
    ubicacion_actual_id: Mapped[str | None] = mapped_column(ForeignKey("ubicaciones_laboratorio.id"))
    observaciones: Mapped[str | None] = mapped_column(Text)

    muestra: Mapped[MuestraCampo] = relationship(back_populates="especimenes")
    tipo_molde: Mapped[TipoMolde] = relationship()
    ubicacion_actual: Mapped[UbicacionLaboratorio | None] = relationship()
    resultado: Mapped["ResultadoEnsaye | None"] = relationship(
        primaryjoin="and_(Especimen.id == ResultadoEnsaye.especimen_id, ResultadoEnsaye.es_actual == True)",
        uselist=False,
        viewonly=True,
    )
    resultados: Mapped[list["ResultadoEnsaye"]] = relationship(back_populates="especimen", order_by="ResultadoEnsaye.revision")
    asignaciones_molde: Mapped[list["AsignacionMoldeEspecimen"]] = relationship(back_populates="especimen")


class AsignacionMoldeEspecimen(Base):
    __tablename__ = "asignaciones_molde_especimen"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    inventario_item_id: Mapped[str] = mapped_column(ForeignKey("inventario_items.id"), nullable=False)
    especimen_id: Mapped[str] = mapped_column(ForeignKey("especimenes.id", ondelete="CASCADE"), nullable=False)
    muestra_id: Mapped[str] = mapped_column(ForeignKey("muestras_campo.id", ondelete="CASCADE"), nullable=False)
    assigned_at: Mapped[object] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    released_at: Mapped[object | None] = mapped_column(DateTime(timezone=True))
    assigned_by_id: Mapped[str | None] = mapped_column(ForeignKey("personal.id"))
    released_by_id: Mapped[str | None] = mapped_column(ForeignKey("personal.id"))
    release_reason: Mapped[str | None] = mapped_column(Text)

    inventario_item: Mapped[InventarioItem] = relationship(back_populates="asignaciones")
    especimen: Mapped[Especimen] = relationship(back_populates="asignaciones_molde")


class MovimientoInventario(Base):
    __tablename__ = "movimientos_inventario"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    inventario_item_id: Mapped[str] = mapped_column(ForeignKey("inventario_items.id", ondelete="CASCADE"), nullable=False)
    estado_anterior: Mapped[InventarioEstado | None] = mapped_column(Enum(InventarioEstado))
    estado_nuevo: Mapped[InventarioEstado] = mapped_column(Enum(InventarioEstado), nullable=False)
    ubicacion_anterior_id: Mapped[str | None] = mapped_column(ForeignKey("ubicaciones_laboratorio.id"))
    ubicacion_nueva_id: Mapped[str | None] = mapped_column(ForeignKey("ubicaciones_laboratorio.id"))
    responsable_id: Mapped[str | None] = mapped_column(ForeignKey("personal.id"))
    motivo: Mapped[str | None] = mapped_column(Text)
    moved_at: Mapped[object] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class MantenimientoInventario(TimestampMixin, Base):
    __tablename__ = "mantenimientos_inventario"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    inventario_item_id: Mapped[str] = mapped_column(ForeignKey("inventario_items.id", ondelete="CASCADE"), nullable=False)
    tipo: Mapped[MantenimientoTipo] = mapped_column(Enum(MantenimientoTipo), nullable=False)
    estado: Mapped[MantenimientoEstado] = mapped_column(Enum(MantenimientoEstado), nullable=False, default=MantenimientoEstado.programado)
    fecha_programada: Mapped[object | None] = mapped_column(Date)
    fecha_inicio: Mapped[object | None] = mapped_column(Date)
    fecha_cierre: Mapped[object | None] = mapped_column(Date)
    fecha_proxima: Mapped[object | None] = mapped_column(Date)
    responsable_id: Mapped[str | None] = mapped_column(ForeignKey("personal.id"))
    proveedor: Mapped[str | None] = mapped_column(String(180))
    certificado_url: Mapped[str | None] = mapped_column(Text)
    resultado: Mapped[str | None] = mapped_column(Text)
    observaciones: Mapped[str | None] = mapped_column(Text)

    inventario_item: Mapped[InventarioItem] = relationship(back_populates="mantenimientos")


class MuestraEquipoUso(Base):
    __tablename__ = "muestra_equipo_uso"
    __table_args__ = (CheckConstraint("muestra_id IS NOT NULL OR especimen_id IS NOT NULL", name="equipo_uso_objetivo_chk"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    muestra_id: Mapped[str | None] = mapped_column(ForeignKey("muestras_campo.id", ondelete="CASCADE"))
    especimen_id: Mapped[str | None] = mapped_column(ForeignKey("especimenes.id", ondelete="CASCADE"))
    equipo_id: Mapped[str] = mapped_column(ForeignKey("equipos_laboratorio.id"), nullable=False)
    uso: Mapped[str] = mapped_column(String(80), nullable=False)
    usado_at: Mapped[object] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    calibracion_vigente: Mapped[bool] = mapped_column(Boolean, nullable=False)
    observaciones: Mapped[str | None] = mapped_column(Text)


class MovimientoEspecimen(Base):
    __tablename__ = "movimientos_especimen"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    especimen_id: Mapped[str] = mapped_column(ForeignKey("especimenes.id", ondelete="CASCADE"), nullable=False)
    ubicacion_origen_id: Mapped[str | None] = mapped_column(ForeignKey("ubicaciones_laboratorio.id"))
    ubicacion_destino_id: Mapped[str] = mapped_column(ForeignKey("ubicaciones_laboratorio.id"), nullable=False)
    estado_anterior: Mapped[EspecimenEstado | None] = mapped_column(Enum(EspecimenEstado))
    estado_nuevo: Mapped[EspecimenEstado] = mapped_column(Enum(EspecimenEstado), nullable=False)
    responsable_id: Mapped[str] = mapped_column(ForeignKey("personal.id"), nullable=False)
    moved_at: Mapped[object] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    observaciones: Mapped[str | None] = mapped_column(Text)


class ResultadoEnsaye(TimestampMixin, Base):
    __tablename__ = "resultados_ensaye"
    __table_args__ = (
        CheckConstraint("resistencia_kg_cm2 IS NOT NULL OR modulo_ruptura_kg_cm2 IS NOT NULL OR carga_maxima_kgf IS NOT NULL", name="resultado_valor_chk"),
        UniqueConstraint("especimen_id", "revision", name="resultado_especimen_revision_uk"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    especimen_id: Mapped[str] = mapped_column(ForeignKey("especimenes.id"), nullable=False)
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    es_actual: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")
    sustituye_a_id: Mapped[str | None] = mapped_column(ForeignKey("resultados_ensaye.id"))
    motivo_revision: Mapped[str | None] = mapped_column(Text)
    area_cm2: Mapped[float | None] = mapped_column(Numeric(12, 6))
    diametro_cm: Mapped[float | None] = mapped_column(Numeric(8, 3))
    geometria_origen: Mapped[str | None] = mapped_column(String(40))
    calibracion_snapshot_json: Mapped[str | None] = mapped_column(Text)
    tipo_ensaye: Mapped[TipoEnsaye] = mapped_column(Enum(TipoEnsaye), nullable=False)
    fecha_ensaye: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)
    operador_id: Mapped[str] = mapped_column(ForeignKey("personal.id"), nullable=False)
    equipo_prensa_id: Mapped[str | None] = mapped_column(ForeignKey("equipos_laboratorio.id"))
    masa_kg: Mapped[float | None] = mapped_column(Numeric(10, 3))
    carga_maxima_kgf: Mapped[float | None] = mapped_column(Numeric(12, 2))
    resistencia_kg_cm2: Mapped[float | None] = mapped_column(Numeric(10, 2))
    modulo_ruptura_kg_cm2: Mapped[float | None] = mapped_column(Numeric(10, 2))
    tipo_falla: Mapped[str | None] = mapped_column(String(120))
    edad_real_dias: Mapped[float | None] = mapped_column(Numeric(8, 3))
    estado: Mapped[ResultadoEstado] = mapped_column(Enum(ResultadoEstado), nullable=False, default=ResultadoEstado.capturado)
    firmado_por_id: Mapped[str | None] = mapped_column(ForeignKey("personal.id"))
    firmado_at: Mapped[object | None] = mapped_column(DateTime(timezone=True))
    hash_resultado: Mapped[str | None] = mapped_column(String(64))
    observaciones: Mapped[str | None] = mapped_column(Text)

    especimen: Mapped[Especimen] = relationship(back_populates="resultados", foreign_keys=[especimen_id])


class EvidenciaDigital(Base):
    __tablename__ = "evidencias_digitales"
    __table_args__ = (
        CheckConstraint("muestra_id IS NOT NULL OR especimen_id IS NOT NULL", name="evidencia_objetivo_chk"),
        UniqueConstraint("muestra_id", "client_local_id", name="evidencia_muestra_local_uk"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    muestra_id: Mapped[str | None] = mapped_column(ForeignKey("muestras_campo.id", ondelete="CASCADE"))
    client_local_id: Mapped[str | None] = mapped_column(String(80))
    especimen_id: Mapped[str | None] = mapped_column(ForeignKey("especimenes.id", ondelete="CASCADE"))
    tipo: Mapped[EvidenciaTipo] = mapped_column(Enum(EvidenciaTipo), nullable=False)
    storage_key: Mapped[str] = mapped_column(Text, nullable=False)
    mime_type: Mapped[str] = mapped_column(String(80), nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    captured_by_id: Mapped[str | None] = mapped_column(ForeignKey("personal.id"))
    captured_at: Mapped[object] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    metadata_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")


class Informe(TimestampMixin, Base):
    __tablename__ = "informes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    folio: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    cliente_id: Mapped[str] = mapped_column(ForeignKey("clientes.id"), nullable=False)
    obra_id: Mapped[str] = mapped_column(ForeignKey("obras.id"), nullable=False)
    muestra_id: Mapped[str | None] = mapped_column(ForeignKey("muestras_campo.id"))
    fecha_colado: Mapped[object | None] = mapped_column(DateTime(timezone=True))
    fc_diseno_kg_cm2: Mapped[float | None] = mapped_column(Numeric(10, 2))
    edad_maxima_dias: Mapped[int | None] = mapped_column(Integer)
    tipo_molde_codigo: Mapped[str | None] = mapped_column(String(80))
    estado: Mapped[InformeEstado] = mapped_column(Enum(InformeEstado), nullable=False, default=InformeEstado.borrador)
    emitido_por_id: Mapped[str | None] = mapped_column(ForeignKey("personal.id"))
    emitido_at: Mapped[object | None] = mapped_column(DateTime(timezone=True))
    pdf_storage_key: Mapped[str | None] = mapped_column(Text)
    pdf_sha256: Mapped[str | None] = mapped_column(String(64))
    qr_token: Mapped[str | None] = mapped_column(String(120), unique=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    muestra: Mapped["MuestraCampo | None"] = relationship()
    versiones: Mapped[list["InformeVersion"]] = relationship(back_populates="informe", order_by="InformeVersion.version")


class InformeVersion(Base):
    __tablename__ = "informe_versiones"
    __table_args__ = (UniqueConstraint("informe_id", "version", name="informe_version_uk"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    informe_id: Mapped[str] = mapped_column(ForeignKey("informes.id"), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    tipo: Mapped[str] = mapped_column(String(20), nullable=False, default="parcial")
    estado: Mapped[str] = mapped_column(String(40), nullable=False, default="vigente")
    snapshot_json: Mapped[str] = mapped_column(Text, nullable=False)
    pdf_storage_key: Mapped[str] = mapped_column(Text, nullable=False)
    pdf_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    qr_token: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    emitido_por_id: Mapped[str | None] = mapped_column(ForeignKey("personal.id"))
    emitido_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)
    motivo: Mapped[str | None] = mapped_column(Text)

    informe: Mapped[Informe] = relationship(back_populates="versiones")


class FolioCounter(Base):
    __tablename__ = "folio_counters"

    key: Mapped[str] = mapped_column(String(160), primary_key=True)
    value: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


# ---- Configuración del laboratorio -----------------------------------------
class ConfiguracionLab(Base):
    __tablename__ = "configuracion_lab"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default="lab")
    nombre: Mapped[str] = mapped_column(String(220), nullable=False, default="Laboratorio de Concreto y Control de Calidad")
    lema: Mapped[str] = mapped_column(String(220), nullable=False, default="Soporte Técnico Especializado")
    web: Mapped[str] = mapped_column(String(240), nullable=False, default="Visita nuestra página Web")
    emisor: Mapped[str] = mapped_column(String(180), nullable=False, default="Ing. Civil. Israel Canto Sansores")
    emisor_cedula: Mapped[str] = mapped_column(String(120), nullable=False, default="Céd. Prof. 02142855")
    emisor_aci: Mapped[str] = mapped_column(String(180), nullable=False, default="ID American Concrete Institute")
    coordinador: Mapped[str] = mapped_column(String(180), nullable=False, default="Arq. Carlos Perez Ortiz")
    coordinador_rol: Mapped[str] = mapped_column(String(180), nullable=False, default="Coordinación de Operaciones")
    direccion: Mapped[str | None] = mapped_column(Text)
    telefono: Mapped[str | None] = mapped_column(String(40))
    email: Mapped[str | None] = mapped_column(String(160))
    updated_at: Mapped[object] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)


# ---- Alertas, auditoría y reglas --------------------------------------------
class Alerta(Base):
    __tablename__ = "alertas"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    tipo: Mapped[AlertaTipo] = mapped_column(Enum(AlertaTipo), nullable=False)
    severidad: Mapped[AlertaSeveridad] = mapped_column(Enum(AlertaSeveridad), nullable=False)
    estado: Mapped[AlertaEstado] = mapped_column(Enum(AlertaEstado), nullable=False, default=AlertaEstado.abierta)
    muestra_id: Mapped[str | None] = mapped_column(ForeignKey("muestras_campo.id"))
    especimen_id: Mapped[str | None] = mapped_column(ForeignKey("especimenes.id"))
    mensaje: Mapped[str] = mapped_column(Text, nullable=False)
    datos_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    acknowledged_by_id: Mapped[str | None] = mapped_column(ForeignKey("personal.id"))
    acknowledged_at: Mapped[object | None] = mapped_column(DateTime(timezone=True))
    resolved_by_id: Mapped[str | None] = mapped_column(ForeignKey("personal.id"))
    resolved_at: Mapped[object | None] = mapped_column(DateTime(timezone=True))


class AuditLog(Base):
    __tablename__ = "audit_log"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    actor_id: Mapped[str | None] = mapped_column(ForeignKey("personal.id"))
    entidad: Mapped[str] = mapped_column(String(80), nullable=False)
    entidad_id: Mapped[str] = mapped_column(String(36), nullable=False)
    accion: Mapped[str] = mapped_column(String(60), nullable=False)
    before_data: Mapped[str | None] = mapped_column(Text)
    after_data: Mapped[str | None] = mapped_column(Text)
    reason: Mapped[str | None] = mapped_column(Text)
    ip_address: Mapped[str | None] = mapped_column(String(80))
    user_agent: Mapped[str | None] = mapped_column(Text)
    request_id: Mapped[str | None] = mapped_column(String(36))
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class ReglaEdadEnsaye(Base):
    __tablename__ = "reglas_edad_ensaye"
    __table_args__ = (UniqueConstraint("tipo_ensaye", "edad_dias", name="reglas_edad_uk"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    tipo_ensaye: Mapped[TipoEnsaye] = mapped_column(Enum(TipoEnsaye), nullable=False)
    edad_dias: Mapped[int] = mapped_column(Integer, nullable=False)
    tolerancia_antes_min: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    tolerancia_despues_min: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    ajustar_a_horario_laboratorio: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


# ---- Sincronización ---------------------------------------------------------
class SyncOperation(Base):
    __tablename__ = "sync_operations"
    __table_args__ = (UniqueConstraint("device_id", "op_id", name="sync_device_op_uk"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    idempotency_key: Mapped[str] = mapped_column(String(160), nullable=False)
    device_id: Mapped[str] = mapped_column(String(80), nullable=False)
    op_id: Mapped[str] = mapped_column(String(80), nullable=False)
    entity: Mapped[str] = mapped_column(String(80), nullable=False)
    action: Mapped[str] = mapped_column(String(40), nullable=False)
    local_id: Mapped[str | None] = mapped_column(String(80))
    server_id: Mapped[str | None] = mapped_column(String(36))
    result_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    payload_sha256: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


# ---- Importaciones CSV ------------------------------------------------------
class ImportacionCsv(Base):
    __tablename__ = "importaciones_csv"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    nombre_original: Mapped[str] = mapped_column(String(240), nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    encoding: Mapped[str] = mapped_column(String(40), nullable=False)
    delimiter: Mapped[str] = mapped_column(String(10), nullable=False)
    estado: Mapped[ImportacionCsvEstado] = mapped_column(Enum(ImportacionCsvEstado), nullable=False, default=ImportacionCsvEstado.analizada)
    total_filas: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    filas_validas: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    filas_error: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    columnas_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    mapeo_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    sample_rows_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    errores_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    resumen_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_by_id: Mapped[str | None] = mapped_column(ForeignKey("personal.id"))
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    executed_by_id: Mapped[str | None] = mapped_column(ForeignKey("personal.id"))
    executed_at: Mapped[object | None] = mapped_column(DateTime(timezone=True))

    filas: Mapped[list["ImportacionFila"]] = relationship(back_populates="importacion", cascade="all, delete-orphan")
    mapeos: Mapped[list["ImportacionMapeoLegacy"]] = relationship(back_populates="importacion", cascade="all, delete-orphan")


class ImportacionFila(Base):
    __tablename__ = "importacion_filas"
    __table_args__ = (UniqueConstraint("importacion_id", "row_hash", name="importacion_fila_hash_uk"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    importacion_id: Mapped[str] = mapped_column(ForeignKey("importaciones_csv.id", ondelete="CASCADE"), nullable=False)
    row_number: Mapped[int] = mapped_column(Integer, nullable=False)
    row_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    payload_json: Mapped[str] = mapped_column(Text, nullable=False)
    normalized_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    estado: Mapped[ImportacionFilaEstado] = mapped_column(Enum(ImportacionFilaEstado), nullable=False, default=ImportacionFilaEstado.pendiente)
    errores_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    created_entity_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    importacion: Mapped[ImportacionCsv] = relationship(back_populates="filas")


class ImportacionMapeoLegacy(Base):
    __tablename__ = "importacion_mapeos_legacy"
    __table_args__ = (UniqueConstraint("importacion_id", "legacy_tipo", "legacy_key", name="importacion_legacy_key_uk"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    importacion_id: Mapped[str] = mapped_column(ForeignKey("importaciones_csv.id", ondelete="CASCADE"), nullable=False)
    fila_id: Mapped[str | None] = mapped_column(ForeignKey("importacion_filas.id", ondelete="SET NULL"))
    legacy_tipo: Mapped[str] = mapped_column(String(60), nullable=False)
    legacy_key: Mapped[str] = mapped_column(String(180), nullable=False)
    entidad: Mapped[str] = mapped_column(String(80), nullable=False)
    entidad_id: Mapped[str] = mapped_column(String(36), nullable=False)
    accion: Mapped[str] = mapped_column(String(40), nullable=False)
    metadata_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    importacion: Mapped[ImportacionCsv] = relationship(back_populates="mapeos")


Index("idx_muestras_fecha", MuestraCampo.fecha_muestreo)
Index("idx_muestras_estado", MuestraCampo.estado)
Index("idx_muestras_remision", MuestraCampo.remision_id, MuestraCampo.codigo_muestra)
Index("idx_especimen_codigo_fisico", Especimen.codigo_fisico)
Index("idx_especimen_codigo_especimen", Especimen.codigo_especimen)
Index("idx_remisiones_estado_fecha", Remision.estado, Remision.fecha_colado)
Index("idx_resultados_fecha", ResultadoEnsaye.fecha_ensaye)
Index(
    "uq_resultado_actual",
    ResultadoEnsaye.especimen_id,
    unique=True,
    sqlite_where=ResultadoEnsaye.es_actual.is_(True),
    postgresql_where=ResultadoEnsaye.es_actual.is_(True),
)
Index("idx_alertas_estado", Alerta.estado, Alerta.severidad, Alerta.created_at)
Index("idx_audit_entidad", AuditLog.entidad, AuditLog.entidad_id, AuditLog.created_at)
Index("idx_inventario_estado_categoria", InventarioItem.estado, InventarioItem.categoria)
Index("idx_inventario_calibracion", InventarioItem.requiere_calibracion, InventarioItem.fecha_vencimiento_calibracion)
Index("idx_movimientos_inventario_item", MovimientoInventario.inventario_item_id, MovimientoInventario.moved_at)
Index("idx_mantenimientos_inventario_item", MantenimientoInventario.inventario_item_id, MantenimientoInventario.estado, MantenimientoInventario.fecha_programada)
Index("idx_importaciones_csv_estado", ImportacionCsv.estado, ImportacionCsv.created_at)
Index("idx_importacion_filas_importacion_estado", ImportacionFila.importacion_id, ImportacionFila.estado, ImportacionFila.row_number)
Index("idx_importacion_mapeos_entidad", ImportacionMapeoLegacy.entidad, ImportacionMapeoLegacy.entidad_id)
Index(
    "uq_asignacion_molde_activa",
    AsignacionMoldeEspecimen.inventario_item_id,
    unique=True,
    sqlite_where=AsignacionMoldeEspecimen.released_at.is_(None),
    postgresql_where=AsignacionMoldeEspecimen.released_at.is_(None),
)
