"""seed: funciones de seed."""

import hashlib
import csv
import io
import json
import math
import re
import uuid
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
import unicodedata
import os
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from .. import models as m
from .auth import hash_password
from .base import normalize_inventory_code

def seed_catalogs(db: Session):
    moldes = [
        {"codigo": "E-15x30", "familia": m.FamiliaEspecimen.cilindro, "descripcion": "Cilindro 15 x 30 cm", "diametro_cm": 15, "altura_cm": 30, "area_cm2": math.pi * (7.5**2)},
        {"codigo": "e-10x20", "familia": m.FamiliaEspecimen.cilindro, "descripcion": "Cilindro 10 x 20 cm", "diametro_cm": 10, "altura_cm": 20, "area_cm2": math.pi * (5**2)},
        {"codigo": "V-50", "familia": m.FamiliaEspecimen.viga, "descripcion": "Viga 50 x 15 x 15 cm", "ancho_cm": 15, "peralte_cm": 15, "largo_cm": 50},
    ]
    for item in moldes:
        if not db.scalar(select(m.TipoMolde).where(m.TipoMolde.codigo == item["codigo"])):
            db.add(m.TipoMolde(**item))

    ubicaciones = [
        ("RECEPCION", m.UbicacionTipo.recepcion, "Mesa de recepcion"),
        ("PILA-01", m.UbicacionTipo.pila_curado, "Pila de curado 01"),
        ("CAMARA-01", m.UbicacionTipo.camara_humeda, "Camara humeda 01"),
        ("RUPTURA", m.UbicacionTipo.mesa_ruptura, "Mesa de ruptura"),
        ("ARCHIVO", m.UbicacionTipo.archivo, "Archivo fisico"),
        ("DESECHO", m.UbicacionTipo.desecho, "Disposicion final"),
    ]
    for codigo, tipo, descripcion in ubicaciones:
        if not db.scalar(select(m.UbicacionLaboratorio).where(m.UbicacionLaboratorio.codigo == codigo)):
            db.add(m.UbicacionLaboratorio(codigo=codigo, tipo=tipo, descripcion=descripcion))
    db.flush()

    reglas = [
        (m.TipoEnsaye.compresion, 3, 2 * 60),
        (m.TipoEnsaye.compresion, 7, 6 * 60),
        (m.TipoEnsaye.compresion, 14, 12 * 60),
        (m.TipoEnsaye.compresion, 28, 20 * 60),
        (m.TipoEnsaye.flexion, 28, 20 * 60),
    ]
    for tipo, edad, despues in reglas:
        if not db.scalar(select(m.ReglaEdadEnsaye).where(m.ReglaEdadEnsaye.tipo_ensaye == tipo, m.ReglaEdadEnsaye.edad_dias == edad)):
            db.add(m.ReglaEdadEnsaye(tipo_ensaye=tipo, edad_dias=edad, tolerancia_despues_min=despues))

    demo_seed = os.getenv("LIMS_SEED_DEMO", "").lower() in {"1", "true", "yes"}
    admin_email = os.getenv("LIMS_BOOTSTRAP_ADMIN_EMAIL", "admin@lims.local" if demo_seed else "")
    admin_password = os.getenv("LIMS_BOOTSTRAP_ADMIN_PASSWORD", "admin123" if demo_seed else "")
    admin = db.scalar(select(m.Personal).where(m.Personal.email == admin_email)) if admin_email else None
    if admin_email and admin_password and not admin:
        admin = m.Personal(nombre="Administrador LIMS", rol=m.PersonalRol.administrador, email="admin@lims.local")
        admin.email = admin_email
        admin.password_hash = hash_password(admin_password)
        admin.must_change_password = True
        db.add(admin)
    elif admin and admin_password and not admin.password_hash:
        admin.password_hash = hash_password(admin_password)
        admin.must_change_password = True
    if not db.scalar(select(m.EquipoLaboratorio).where(m.EquipoLaboratorio.codigo == "PRENSA-01")):
        db.add(
            m.EquipoLaboratorio(
                codigo="PRENSA-01",
                tipo=m.EquipoTipo.prensa_compresion,
                descripcion="Prensa de compresion principal",
                numero_serie="DEMO-PRENSA-01",
                fecha_calibracion=date.today(),
                fecha_vencimiento_calibracion=date.today() + timedelta(days=365),
            )
        )
    molde_15 = db.scalar(select(m.TipoMolde).where(m.TipoMolde.codigo == "E-15x30"))
    molde_10 = db.scalar(select(m.TipoMolde).where(m.TipoMolde.codigo == "e-10x20"))
    molde_viga = db.scalar(select(m.TipoMolde).where(m.TipoMolde.codigo == "V-50"))
    recepcion = db.scalar(select(m.UbicacionLaboratorio).where(m.UbicacionLaboratorio.codigo == "RECEPCION"))

    def add_inventory_item(
        codigo: str,
        categoria: m.InventarioCategoria,
        tipo_molde: m.TipoMolde | None = None,
        observaciones: str | None = None,
    ):
        normalized = normalize_inventory_code(codigo)
        if not db.scalar(select(m.InventarioItem).where(m.InventarioItem.codigo_normalizado == normalized)):
            db.add(
                m.InventarioItem(
                    codigo=codigo,
                    codigo_normalizado=normalized,
                    categoria=categoria,
                    tipo_molde_id=tipo_molde.id if tipo_molde else None,
                    ubicacion_actual_id=recepcion.id if recepcion else None,
                    estado=m.InventarioEstado.disponible,
                    condicion=m.InventarioCondicion.bueno,
                    fecha_alta=date.today(),
                    observaciones=observaciones,
                )
            )

    inventory_series = [
        ("CR", 1, 7, m.InventarioCategoria.herramienta, None, "Cono de revenimiento"),
        ("PLR", 1, 7, m.InventarioCategoria.herramienta, None, "Placa de revenimiento"),
        ("VR", 1, 7, m.InventarioCategoria.herramienta, None, "Varilla"),
        ("CH", 1, 7, m.InventarioCategoria.herramienta, None, "Cucharon"),
        ("TE", 1, 7, m.InventarioCategoria.equipo_auxiliar, None, "Termometro"),
        ("CAR", 1, 7, m.InventarioCategoria.equipo_auxiliar, None, "Carretilla"),
        ("E-", 1, 100, m.InventarioCategoria.molde_cilindro, molde_15, "Cilindro E-15x30"),
        ("e-", 1, 100, m.InventarioCategoria.molde_cilindro, molde_10, "Cilindro e-10x20"),
        ("V", 1, 20, m.InventarioCategoria.molde_viga, molde_viga, "Viga V-50x15x15"),
    ]
    for prefix, start, end, categoria, tipo_molde, observaciones in inventory_series:
        for number in range(start, end + 1):
            add_inventory_item(f"{prefix}{number:03d}" if prefix in {"E-", "e-", "V"} else f"{prefix}{number:02d}", categoria, tipo_molde, observaciones)

    db.commit()
