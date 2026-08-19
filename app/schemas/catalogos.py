"""Modelos Pydantic del dominio de catálogos (clientes, obras, personal, remisiones)."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .base import clean_phone


class ClienteIn(BaseModel):
    codigo: str | None = Field(default=None, max_length=30)
    razon_social: str = Field(min_length=1, max_length=200)
    contacto_nombre: str | None = Field(default=None, max_length=200)
    contacto_telefono: str | None = Field(default=None, max_length=40)
    contacto_email: str | None = None
    observaciones: str | None = None

    @field_validator("razon_social", "contacto_nombre", mode="before")
    @classmethod
    def limpiar_texto(cls, v):
        return v.strip() if isinstance(v, str) else v

    @field_validator("contacto_telefono", mode="before")
    @classmethod
    def validar_telefono(cls, v):
        return clean_phone(v) if v else v


class ClienteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    codigo: str | None
    razon_social: str
    contacto_nombre: str | None
    contacto_telefono: str | None
    contacto_email: str | None
    observaciones: str | None
    is_active: bool


class ObraIn(BaseModel):
    nombre: str = Field(min_length=1, max_length=200)
    direccion: str | None = None
    cliente_id: str | None = None
    is_active: bool = True


class ObraOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    nombre: str
    direccion: str | None
    cliente_id: str | None
    is_active: bool


class PersonalIn(BaseModel):
    nombre: str = Field(min_length=1, max_length=200)
    rol: Literal[
        "administrador",
        "jefatura_laboratorio",
        "laboratorista_campo",
        "tecnico_laboratorio",
        "residente_obra",
        "cliente_consulta",
    ]
    email: str | None = None
    telefono: str | None = None
    is_active: bool = True


class PersonalOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    nombre: str
    rol: str
    email: str | None
    telefono: str | None
    is_active: bool


class RemisionIn(BaseModel):
    folio: str | None = Field(default=None, max_length=40)
    cliente_id: str
    obra_id: str
    concretera_id: str | None = None
    fecha: date | None = None
    observaciones: str | None = None
    estado: Literal["abierta", "cerrada", "anulada"] = "abierta"


class RemisionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    folio: str | None
    cliente_id: str
    obra_id: str
    concretera_id: str | None
    fecha: date | None
    observaciones: str | None
    estado: str
    is_active: bool