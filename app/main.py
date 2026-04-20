from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import load_config
from app.db import init_db, close_db
from app.routers import openai_proxy, admin, knowledge


def _find_web_dist() -> Path | None:
    for base in [Path(__file__).resolve().parent.parent, Path.cwd()]:
        dist = base / "web" / "dist"
        if dist.exists() and (dist / "index.html").exists():
            return dist
    return None


@asynccontextmanager
async def lifespan(app: FastAPI):
    load_config()
    await init_db()
    from app.config import get_config
    Path(get_config().data.uploads_path).mkdir(parents=True, exist_ok=True)
    yield
    await close_db()


app = FastAPI(title="RAG Proxy", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(openai_proxy.router)
app.include_router(admin.router)
app.include_router(knowledge.router)

# 静态文件托管
_dist = _find_web_dist()
if _dist:
    app.mount("/assets", StaticFiles(directory=str(_dist / "assets")), name="assets")

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        file = _dist / full_path
        if file.is_file():
            return FileResponse(str(file))
        return FileResponse(str(_dist / "index.html"))


def run():
    from app.config import get_config
    cfg = get_config()
    uvicorn.run("app.main:app", host=cfg.server.host, port=cfg.server.port, reload=True)


if __name__ == "__main__":
    run()
