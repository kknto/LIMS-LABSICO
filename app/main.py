from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from .api import router
from .database import Base, SessionLocal, engine
from .migrations import ensure_sqlite_schema
from .services import seed_catalogs


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    ensure_sqlite_schema(engine)
    with SessionLocal() as db:
        seed_catalogs(db)
    yield


app = FastAPI(title="GestionLaboratorio LIMS Concreto", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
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
