import hashlib
import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models as m
from ..database import get_db
from ..services import as_enum, create_audit
from ..services.storage import storage_open, storage_remove, storage_save
from .deps import actor

router = APIRouter()
MAX_EVIDENCE_BYTES = 15 * 1024 * 1024


def serialize_evidence(item: m.EvidenciaDigital) -> dict:
    available = bool(item.storage_key and not item.storage_key.startswith("offline/") and storage_open(item.storage_key) is not None)
    return {
        "id": item.id,
        "client_local_id": item.client_local_id,
        "tipo": item.tipo.value,
        "mime_type": item.mime_type,
        "sha256": item.sha256,
        "captured_at": item.captured_at.isoformat() if item.captured_at else None,
        "available": available,
        "file_url": f"/api/evidencias/{item.id}/archivo" if available else None,
    }


@router.put("/muestras/{sample_id}/evidencias/{client_local_id}")
async def upload_evidence(
    sample_id: str,
    client_local_id: str,
    tipo: str = Form(...),
    sha256: str | None = Form(default=None),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: m.Personal = Depends(actor),
):
    sample = db.get(m.MuestraCampo, sample_id)
    if not sample:
        raise HTTPException(status_code=404, detail="Muestra no encontrada")
    content = await file.read(MAX_EVIDENCE_BYTES + 1)
    if not content or len(content) > MAX_EVIDENCE_BYTES:
        raise HTTPException(status_code=422, detail="La evidencia está vacía o excede 15 MB")
    digest = hashlib.sha256(content).hexdigest()
    if sha256 and sha256.lower() != digest:
        raise HTTPException(status_code=422, detail="El hash de la evidencia no coincide")
    evidence_type = as_enum(m.EvidenciaTipo, tipo, None)
    if evidence_type is None:
        raise HTTPException(status_code=422, detail="Tipo de evidencia inválido")
    item = db.scalar(select(m.EvidenciaDigital).where(m.EvidenciaDigital.muestra_id == sample_id, m.EvidenciaDigital.client_local_id == client_local_id))
    old_key = item.storage_key if item else None
    key = f"evidencias/{sample_id}/{client_local_id}-{uuid.uuid4().hex}"
    stored_key = storage_save(key, content, file.content_type or "application/octet-stream")
    if item is None:
        item = m.EvidenciaDigital(muestra_id=sample_id, client_local_id=client_local_id, tipo=evidence_type, storage_key=stored_key, mime_type=file.content_type or "application/octet-stream", sha256=digest, captured_by_id=user.id)
        db.add(item)
    else:
        item.tipo = evidence_type
        item.storage_key = stored_key
        item.mime_type = file.content_type or "application/octet-stream"
        item.sha256 = digest
        item.captured_by_id = user.id
    db.flush()
    create_audit(db, user.id, "evidencias_digitales", item.id, "subir", after={"muestra_id": sample_id, "sha256": digest})
    db.commit()
    if old_key and old_key != stored_key and not old_key.startswith("offline/"):
        storage_remove(old_key)
    return serialize_evidence(item)


@router.get("/evidencias/{evidence_id}/archivo")
def download_evidence(evidence_id: str, db: Session = Depends(get_db), user: m.Personal = Depends(actor)):
    item = db.get(m.EvidenciaDigital, evidence_id)
    if not item:
        raise HTTPException(status_code=404, detail="Evidencia no encontrada")
    content = storage_open(item.storage_key)
    if content is None:
        raise HTTPException(status_code=404, detail="Archivo de evidencia no disponible")
    return Response(content=content, media_type=item.mime_type, headers={"Content-Disposition": f'inline; filename="evidencia-{item.id}"', "X-Content-SHA256": item.sha256})
