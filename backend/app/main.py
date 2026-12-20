import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import anyio
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse, StreamingResponse
from pydantic import BaseModel, Field

from app.agent_service import LlmConfig, format_sse, stream_analyze_repository
from app.claim_history import claim_history
from app.config import DB_PATH, MAX_CORE_SOURCE_FILES
from app.db import init_db
from app.repo_service import (
    RepoError,
    RepoLimitExceededError,
    clone_and_scan_repo,
    remove_dir_safe,
)
from app.report_store import ReportRecord, delete_report, get_report, list_reports
from app.visitors import VisitorMiddleware


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    init_db(DB_PATH)
    yield


app = FastAPI(
    title="RepoLens API",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(VisitorMiddleware)

PROVIDERS = {
    "https://api.openai.com/v1",
    "https://api.deepseek.com",
    "https://api.deepseek.com/v1",
    "https://dashscope.aliyuncs.com/compatible-mode/v1",
    "https://dashscope-intl.aliyuncs.com/compatible-mode/v1",
    "https://api.siliconflow.cn/v1",
    "https://openrouter.ai/api/v1",
    "https://api.moonshot.cn/v1",
    "https://open.bigmodel.cn/api/paas/v4",
    "https://generativelanguage.googleapis.com/v1beta/openai",
}
PROVIDERS.update(
    url.strip().rstrip("/")
    for url in os.getenv("REPOLENS_EXTRA_BASE_URLS", "").split(",")
    if url.strip().startswith("https://")
)


@app.exception_handler(RequestValidationError)
async def invalid_request(_request: Request, _exc: RequestValidationError):
    # FastAPI's default validation response can echo the input, including credentials.
    return JSONResponse({"detail": "请检查请求参数和 API 设置。"}, 422)


class ClaimRequest(BaseModel):
    code: str = Field(min_length=43, max_length=43)


@app.post("/api/history/claim")
def bind_history(payload: ClaimRequest, request: Request):
    if not request.state.known:
        raise HTTPException(403, "请允许本站使用 Cookie 后重试。")
    count = claim_history(DB_PATH, payload.code, request.state.owner_id)
    if not count:
        raise HTTPException(410, "旧报告绑定链接已失效或已使用。")
    return {"count": count}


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
    api_key: str = Field(..., min_length=1, max_length=2048, pattern=r"^[!-~]+$")
    model: str = Field(default="gpt-4o-mini", min_length=1, max_length=200)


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

    remove_dir_safe(result.clone_path)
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


class AnalysisResponse(StreamingResponse):
    """Close the synchronous worker before releasing its slot, even on disconnect."""

    def __init__(self, events):
        self.events = events
        super().__init__(
            self.encode_events(),
            media_type="text/event-stream",
            headers={"X-Accel-Buffering": "no"},
        )

    def encode_events(self):
        for item in self.events:
            yield format_sse(item["event"], item["data"])

    async def __call__(self, scope, receive, send):
        try:
            await super().__call__(scope, receive, send)
        finally:
            with anyio.CancelScope(shield=True):
                await anyio.to_thread.run_sync(self.events.close)


@app.post("/api/analyze/stream")
def analyze_repository_stream(payload: AnalyzeStreamRequest, request: Request) -> StreamingResponse:
    if not request.state.known:
        raise HTTPException(403, "请允许本站使用 Cookie 并刷新页面后重试。")
    base = payload.base_url.strip().rstrip("/")
    if base not in PROVIDERS:
        raise HTTPException(400, "该 Base URL 未获允许，请检查地址或联系管理员添加。")
    llm_config = LlmConfig(base_url=base, api_key=payload.api_key, model=payload.model)
    return AnalysisResponse(
        stream_analyze_repository(
            payload.repo_url, llm_config, owner_id=request.state.owner_id, db_path=DB_PATH
        )
    )


@app.get("/api/reports", response_model=list[ReportSummarySchema])
def get_reports(request: Request, limit: int = 50) -> list[ReportSummarySchema]:
    safe_limit = max(1, min(limit, 200))
    return [
        _to_summary(item)
        for item in list_reports(limit=safe_limit, owner_id=request.state.owner_id, db_path=DB_PATH)
    ]


@app.get("/api/reports/{report_id}", response_model=ReportDetailSchema)
def get_report_detail(report_id: str, request: Request) -> ReportDetailSchema:
    record = get_report(report_id, owner_id=request.state.owner_id, db_path=DB_PATH)
    if record is None:
        raise HTTPException(status_code=404, detail="报告不存在。")
    return _to_detail(record)


@app.delete("/api/reports/{report_id}")
def remove_report(report_id: str, request: Request) -> dict[str, bool]:
    deleted = delete_report(report_id, owner_id=request.state.owner_id, db_path=DB_PATH)
    if not deleted:
        raise HTTPException(status_code=404, detail="报告不存在。")
    return {"deleted": True}
