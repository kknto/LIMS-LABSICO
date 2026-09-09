import os
import sys
from pathlib import Path

import uvicorn


root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
database_path = root / "data" / "playwright.db"
database_path.unlink(missing_ok=True)
os.environ["DATABASE_URL"] = f"sqlite:///{database_path.as_posix()}"
os.environ["LIMS_DEV_AUTH_HEADERS"] = "1"
os.environ["LIMS_SEED_DEMO"] = "1"
uvicorn.run("app.main:app", host="127.0.0.1", port=int(os.getenv("PLAYWRIGHT_PORT", "8001")))
