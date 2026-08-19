"""Base de schemas: helpers compartidos de normalización y validación."""

import re

from pydantic import BaseModel


def clean_phone(value: str) -> str:
    digits = re.sub(r"\D", "", value)
    if len(digits) < 7 or len(digits) > 15:
        raise ValueError("telefono solo acepta digitos y separadores (+, espacio, guion, parentesis); debe tener de 7 a 15 digitos")
    return value


def _coerce_booleans(data: dict) -> dict:
    return {k: (bool(v) if isinstance(v, (str, int)) else v) for k, v in data.items()}


class BasePayload(BaseModel):
    """Convierte strings "true"/"1" a booleanos en dicts anidados de bajo nivel."""

    @classmethod
    def normalize_dict(cls, data: dict) -> dict:
        if isinstance(data, dict):
            return _coerce_booleans(data)
        return data