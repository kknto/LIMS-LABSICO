"""Contratos Pydantic por dominio.

Migración incremental: los endpoints hoy reciben dicts y validan en los
servicios. Estos modelos definen los contratos canónicos de request/response
para conectar conforme se toque cada dominio.
"""

from .catalogos import ClienteIn, ClienteOut, ObraIn, ObraOut, PersonalIn, PersonalOut, RemisionIn, RemisionOut
from .muestras import EspecimenPayload, MuestraPayload, SyncBatchRequest, SyncBatchResponse

__all__ = [
    "ClienteIn",
    "ClienteOut",
    "ObraIn",
    "ObraOut",
    "PersonalIn",
    "PersonalOut",
    "RemisionIn",
    "RemisionOut",
    "MuestraPayload",
    "EspecimenPayload",
    "SyncBatchRequest",
    "SyncBatchResponse",
]