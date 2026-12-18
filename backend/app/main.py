from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field

from app.config import DB_PATH, MAX_CORE_SOURCE_FILES
from app.db import init_db
from app.repo_service import (
    RepoError,
    RepoLimitExceededError,
    cleanup_all_clones,
    clone_and_scan_repo,
)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    init_db()
    yield


app = FastAPI(
    title="RepoLens API",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class RepoInspectRequest(BaseModel):
    repo_url: str = Field(..., min_length=1, description="Public GitHub repository URL")


class CoreFileSchema(BaseModel):
    path: str
    size_bytes: int
    line_count: int


class RepoInspectResponse(BaseModel):
    clone_id: str
    repo_url: str
    repo_name: str
    total_files: int
    core_file_count: int
    max_core_source_files: int
    tree_text: str
    core_files: list[CoreFileSchema]


@app.get("/", include_in_schema=False)
def root() -> RedirectResponse:
    return RedirectResponse(url="/docs")


@app.get("/api/health")
def health_check() -> dict[str, object]:
    return {
        "status": "ok",
        "service": "repolens-backend",
        "db_ready": DB_PATH.exists(),
        "max_core_source_files": MAX_CORE_SOURCE_FILES,
    }


@app.post("/api/repos/inspect", response_model=RepoInspectResponse)
def inspect_repository(payload: RepoInspectRequest) -> RepoInspectResponse:
    try:
        result = clone_and_scan_repo(payload.repo_url)
    except RepoLimitExceededError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RepoError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return RepoInspectResponse(
        clone_id=result.clone_id,
        repo_url=result.repo_url,
        repo_name=result.repo_name,
        total_files=result.total_files,
        core_file_count=result.core_file_count,
        max_core_source_files=MAX_CORE_SOURCE_FILES,
        tree_text=result.tree_text,
        core_files=[
            CoreFileSchema(
                path=item.path,
                size_bytes=item.size_bytes,
                line_count=item.line_count,
            )
            for item in result.core_files
        ],
    )


@app.delete("/api/repos/clones")
def clear_temp_clones() -> dict[str, int]:
    removed = cleanup_all_clones()
    return {"removed_clones": removed}
