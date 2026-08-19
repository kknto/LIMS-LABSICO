"""Modelos Pydantic de muestreo y sincronización offline-first."""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class EspecimenPayload(BaseModel):
    tipo_molde_codigo: str = Field(default="E-15x30")
    edad_programada_dias: int | None = None
    local_id: str | None = None
    observaciones: str | None = None


class MuestraPayload(BaseModel):
    local_id: str | None = None
    client_local_id: str | None = None
    origen_dispositivo_id: str | None = None
    cliente: dict[str, Any] | None = None
    obra: dict[str, Any] | None = None
    residente: dict[str, Any] | None = None
    laboratorista: dict[str, Any] | None = None
    remision: dict[str, Any] | None = None
    remision_id: str | None = None
    remision_local_id: str | None = None
    mezcla: dict[str, Any] | None = None
    elemento: str | None = None
    fecha_muestreo: str | None = None
    observaciones: str | None = None
    especimenes: list[EspecimenPayload] | dict[str, Any] | None = None


class SyncBatchRequest(BaseModel):
    device_id: str = Field(min_length=1)
    operations: list[dict[str, Any]] = Field(default_factory=list)


class SyncBatchResponse(BaseModel):
    model_config = ConfigDict(extra="allow")

    results: list[dict[str, Any]] = Field(default_factory=list)
    conflicts: list[dict[str, Any]] = Field(default_factory=list)
    id_map: dict[str, Any] = Field(default_factory=dict)
    folios: dict[str, Any] = Field(default_factory=dict)