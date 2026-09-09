from typing import Any, Literal

from pydantic import BaseModel, Field


class SyncOperationIn(BaseModel):
    op_id: str = Field(min_length=1, max_length=120)
    entity: Literal["clientes", "obras", "personal", "remisiones", "muestras_campo"]
    action: Literal["create", "upsert", "update", "delete_logical"]
    local_id: str | None = Field(default=None, max_length=80)
    base_version: int | None = Field(default=None, ge=1)
    data: dict[str, Any] = Field(default_factory=dict)


class SyncBatchIn(BaseModel):
    device_id: str = Field(min_length=1, max_length=80)
    client_clock: str | None = None
    last_server_cursor: str | None = None
    operations: list[SyncOperationIn] = Field(default_factory=list, max_length=200)
