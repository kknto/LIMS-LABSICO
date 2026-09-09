from contextlib import asynccontextmanager
import json
import logging
import uuid
import os

from fastapi import FastAPI
from fastapi import Request
from sqlalchemy import text
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, RedirectResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .api import router
from .database import Base, SessionLocal, engine
from .migrations import ensure_sqlite_schema
from .services import seed_catalogs
from .services.auth import get_user_for_token


@asynccontextmanager
async def lifespan(app: FastAPI):
    from alembic import command
    from alembic.config import Config
    command.upgrade(Config("alembic.ini"), "head")
    Base.metadata.create_all(bind=engine)
    ensure_sqlite_schema(engine)
    with SessionLocal() as db:
        seed_catalogs(db)
    yield


app = FastAPI(title="GestionLaboratorio LIMS Concreto", version="0.1.0", lifespan=lifespan)


@app.middleware("http")
async def request_context(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    path = request.url.path
    protected_read = request.method == "GET" and path.startswith("/api/") and not path.startswith(("/api/public/", "/api/auth/", "/api/health"))
    dev_headers = os.getenv("LIMS_DEV_AUTH_HEADERS", "").lower() in {"1", "true", "yes"}
    if protected_read and not dev_headers:
        authorization = request.headers.get("Authorization", "")
        token = authorization[7:].strip() if authorization.lower().startswith("bearer ") else None
        with SessionLocal() as db:
            if not get_user_for_token(db, token):
                return JSONResponse({"detail": "Autenticación requerida"}, status_code=401, headers={"X-Request-ID": request_id})
    try:
        response = await call_next(request)
    except Exception:
        logging.getLogger("lims").exception(json.dumps({"event": "request_failed", "request_id": request_id, "path": request.url.path}))
        raise
    response.headers["X-Request-ID"] = request_id
    logging.getLogger("lims").info(json.dumps({"event": "request", "request_id": request_id, "method": request.method, "path": request.url.path, "status": response.status_code}))
    return response

app.add_middleware(
    CORSMiddleware,
    allow_origins=[item.strip() for item in os.getenv("LIMS_ALLOWED_ORIGINS", "http://127.0.0.1:8000,http://127.0.0.1:8001").split(",") if item.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(router)


@app.get("/v/r/{qr_token}", include_in_schema=False)
def verify_remision_short(qr_token: str):
    return RedirectResponse(url=f"/api/public/verify/remision/{qr_token}", status_code=307)


@app.get("/v/m/{qr_token}", include_in_schema=False)
def verify_muestra_short(qr_token: str):
    return RedirectResponse(url=f"/api/public/verify/muestra/{qr_token}", status_code=307)


@app.get("/v/e/{qr_token}", include_in_schema=False)
def verify_especimen_short(qr_token: str):
    return RedirectResponse(url=f"/api/public/verify/especimen/{qr_token}", status_code=307)


@app.get("/v/{qr_token}", include_in_schema=False)
def verify_informe_page(qr_token: str):
    return FileResponse("web/verify.html", media_type="text/html")


app.mount("/", StaticFiles(directory="web", html=True), name="web")
