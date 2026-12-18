from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse, StreamingResponse
from pydantic import BaseModel, Field

from app.agent_service import LlmConfig, format_sse, stream_analyze_repository
from app.config import DB_PATH, MAX_CORE_SOURCE_FILES
from app.db import init_db
from app.repo_service import (
    RepoError,
    RepoLimitExceededError,
    cleanup_all_clones,
    clone_and_scan_repo,
)
from app.report_store import ReportRecord, delete_report, get_report, list_reports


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


class AnalyzeStreamRequest(BaseModel):
    repo_url: str = Field(..., min_length=1)
    base_url: str = Field(default="https://api.openai.com/v1", min_length=1)
    api_key: str = Field(..., min_length=1)
    model: str = Field(default="gpt-4o-mini", min_length=1)


class ReportSummarySchema(BaseModel):
    id: str
    repo_url: str
    repo_name: str
    status: str
    step_count: int
    created_at: str


class ReportDetailSchema(BaseModel):
    id: str
    repo_url: str
    repo_name: str
    status: str
    steps: list[dict[str, Any]]
    markdown_content: str
    created_at: str


def _to_summary(record: ReportRecord) -> ReportSummarySchema:
    return ReportSummarySchema(
        id=record.id,
        repo_url=record.repo_url,
        repo_name=record.repo_name,
        status=record.status,
        step_count=len(record.steps),
        created_at=record.created_at,
    )


def _to_detail(record: ReportRecord) -> ReportDetailSchema:
    return ReportDetailSchema(
        id=record.id,
        repo_url=record.repo_url,
        repo_name=record.repo_name,
        status=record.status,
        steps=record.steps,
        markdown_content=record.markdown_content,
        created_at=record.created_at,
    )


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


@app.post("/api/analyze/stream")
def analyze_repository_stream(payload: AnalyzeStreamRequest) -> StreamingResponse:
    llm_config = LlmConfig(
        base_url=payload.base_url,
        api_key=payload.api_key,
        model=payload.model,
    )

    def event_generator() -> Iterator[str]:
        for item in stream_analyze_repository(payload.repo_url, llm_config):
            yield format_sse(item["event"], item["data"])

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@app.get("/api/reports", response_model=list[ReportSummarySchema])
def get_reports(limit: int = 50) -> list[ReportSummarySchema]:
    safe_limit = max(1, min(limit, 200))
    return [_to_summary(item) for item in list_reports(limit=safe_limit)]


@app.get("/api/reports/{report_id}", response_model=ReportDetailSchema)
def get_report_detail(report_id: str) -> ReportDetailSchema:
    record = get_report(report_id)
    if record is None:
        raise HTTPException(status_code=404, detail="报告不存在。")
    return _to_detail(record)


@app.delete("/api/reports/{report_id}")
def remove_report(report_id: str) -> dict[str, bool]:
    deleted = delete_report(report_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="报告不存在。")
    return {"deleted": True}
