from __future__ import annotations

import json
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from openai import DefaultHttpxClient, OpenAI

from app.config import DB_PATH, MAX_CORE_SOURCE_FILES, TMP_CLONE_DIR
from app.repo_service import (
    RepoError,
    RepoScanResult,
    clone_and_scan_repo,
    parse_public_github_url,
    read_repo_file_with_lines,
    remove_dir_safe,
)
from app.report_store import create_report, update_report

MAX_AGENT_ROUNDS = 6
MAX_READ_LINES = 150
MAX_TOOL_OUTPUT_CHARS = 6000
MAX_SEARCH_HITS = 15

SYSTEM_PROMPT = """你是 RepoLens，一位专注于中小型开源代码仓库深度拆解的架构师 Agent。
你的任务是通过自主调用工具（read_file、search_files）按需精读核心源码文件，
最终输出一份结构清晰、证据严谨的单页简体中文研究报告（Markdown 格式）。

工作原则（含 Token 预算纪律）：
1. 先浏览文件树，优先读取 README、项目配置（如 package.json / pyproject.toml / go.mod）
   与程序入口文件，再顺着调用链精读最核心的 4~8 个源码文件；默认跳过 tests/ 测试文件。
2. 尽量在同一轮并行批量调用工具，单次只读需要的行段，控制在 3~5 轮内收口生成报告。
3. 严禁编造未读取过的代码细节、文件路径或行号；所有关键结论都必须附带精确的
   文件路径与行号范围（例如 `src/main.py:12-45`）。
4. 每次工具调用前，可用简短的一句话说明你接下来要查什么以及原因（供前端展示）。
5. 收集到足够证据后，停止调用工具并直接输出完整的单页 Markdown 报告，包含以下章节：
   - `# <repo_name> 深度拆解报告`
   - `## 1. 项目概览与技术栈`
   - `## 2. 系统架构图`（必须含合法的 ```mermaid 代码块，如 `flowchart TD`，
     节点标签含特殊字符时用双引号包裹）
   - `## 3. 核心入口与主调用链路`（附带精确 `path:start-end` 引用）
   - `## 4. 关键模块与实现细节`（按模块拆解，附带精确 `path:start-end` 引用）
   - `## 5. 阅读建议与扩展点`

以下写作要求仅用于最终报告。读者刚开始学编程，即使跳过函数名和源码引用，也应能读懂项目做什么、怎么做、为什么这样做。
- 概览先用两三句话讲清谁遇到了什么问题、这个项目能帮他得到什么结果。选一个符合项目实际用途的
  具体例子贯穿全文，明确示例输入和预期结果。假设的场景不要写成仓库已有功能或实测结果。
  只介绍与例子相关的关键技术，说明各自负责什么。专业术语第一次出现时用一句日常用语解释。
- 架构图用简短的中文动作或职责标注节点。图下沿箭头讲解例子中的数据从哪里来、到哪里去。
- 主调用链先讲用户从哪里开始操作，再按目的把相邻调用合并成几个步骤。每步用中文动词短语做小标题，
  用短句交代接收什么、做了什么、为什么需要这一步、结果交给谁。不要逐个罗列函数或用代码箭头代替解释。
  例如，若项目处理表单，可写“检查必填项：用户漏填邮箱时，程序先提示补填，避免把不完整的资料存进数据库。”
  只借鉴讲法，具体行为以当前仓库源码为准。
- 结合当前仓库的例子解释各模块解决的难题，说明源码中的关键判断如何影响用户看到的结果。
  区分代码实际行为与推测的设计动机，避免重复调用链。阅读建议给出一个入门起点和一个能跟着源码验证的小问题。
- 每小节正文后用“**源码依据**”短列表集中列出函数名和精确引用。
  格式为“中文动作 — `函数名`（`path:start-end`）”，逐项对应关键结论。
  合并重复引用，避免在叙述中反复插入路径、参数和公式。使用普通 Markdown，保持单页紧凑。
"""

AGENT_TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": (
                "按 1-based 行号读取仓库内指定源码文件的内容，用于精读核心实现并获取精确行号引用。"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "仓库内 POSIX 相对路径，例如 src/app/main.py",
                    },
                    "start_line": {
                        "type": "integer",
                        "description": "起始行号（从 1 开始，默认 1）",
                        "default": 1,
                    },
                    "end_line": {
                        "type": "integer",
                        "description": f"结束行号（可选，单次最多返回 {MAX_READ_LINES} 行）",
                    },
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_files",
            "description": (
                "在已过滤的核心源码文件中按关键词做不区分大小写的文本检索，"
                "返回匹配的文件路径与行号。"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "要搜索的关键字、函数名、类名或路由片段",
                    },
                },
                "required": ["query"],
            },
        },
    },
]


@dataclass(frozen=True)
class LlmConfig:
    base_url: str
    api_key: str
    model: str


def _make_step(step_type: str, title: str, detail: str = "") -> dict[str, Any]:
    return {
        "type": step_type,
        "title": title,
        "detail": detail,
        "timestamp": datetime.now(UTC).isoformat(),
    }


def search_core_files(scan: RepoScanResult, query: str, max_hits: int = MAX_SEARCH_HITS) -> str:
    needle = query.strip().lower()
    if not needle:
        return "搜索关键词不能为空。"

    hits: list[str] = []
    for item in scan.core_files:
        full_path = scan.clone_path / item.path
        try:
            text = full_path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for idx, line in enumerate(text.splitlines(), start=1):
            if needle in line.lower():
                snippet = line.strip()[:160]
                hits.append(f"{item.path}:{idx}: {snippet}")
                if len(hits) >= max_hits:
                    return f"找到至少 {max_hits} 条匹配（已截断）：\n" + "\n".join(hits)

    if not hits:
        return f"未在核心源码文件中找到包含 `{query}` 的行。"
    return f"共找到 {len(hits)} 条匹配：\n" + "\n".join(hits)


def _truncate_tool_output(text: str, max_chars: int = MAX_TOOL_OUTPUT_CHARS) -> str:
    if len(text) <= max_chars:
        return text
    return text[:max_chars] + f"\n...（已截断，原长 {len(text)} 字符，可指定行号分段读取）"


def _execute_tool(scan: RepoScanResult, tool_name: str, raw_args: str) -> tuple[str, str]:
    """Execute an agent tool call and return (human_summary, tool_output)."""
    try:
        args = json.loads(raw_args) if raw_args else {}
        if not isinstance(args, dict):
            args = {}
    except json.JSONDecodeError:
        return f"参数解析失败（{tool_name}）", "工具参数不是合法 JSON。"

    if tool_name == "read_file":
        path = str(args.get("path", "")).strip()
        start_line = int(args.get("start_line", 1) or 1)
        end_line_val = args.get("end_line")
        end_line = int(end_line_val) if end_line_val is not None else None
        range_label = f"{start_line}-{end_line}" if end_line is not None else f"{start_line}+"
        summary = f"精读文件 `{path}`（行 {range_label}）"
        try:
            content = read_repo_file_with_lines(
                scan.clone_path,
                path,
                start_line=start_line,
                end_line=end_line,
                max_lines=MAX_READ_LINES,
            )
            return summary, _truncate_tool_output(content)
        except RepoError as exc:
            return summary, f"读取失败：{exc}"

    if tool_name == "search_files":
        query = str(args.get("query", "")).strip()
        summary = f"搜索关键词 `{query}`"
        return summary, _truncate_tool_output(search_core_files(scan, query))

    return f"未知工具 `{tool_name}`", f"不支持的工具：{tool_name}"


def _default_client_factory(config: LlmConfig) -> Any:
    return OpenAI(
        api_key=config.api_key,
        base_url=config.base_url.rstrip("/"),
        timeout=90.0,
        http_client=DefaultHttpxClient(follow_redirects=False, trust_env=False),
    )


def stream_analyze_repository(
    repo_url: str,
    llm_config: LlmConfig,
    *,
    owner_id: str,
    db_path: Path = DB_PATH,
    clone_base_dir: Path = TMP_CLONE_DIR,
    max_core_files: int = MAX_CORE_SOURCE_FILES,
    max_rounds: int = MAX_AGENT_ROUNDS,
    client_factory: Callable[[LlmConfig], Any] = _default_client_factory,
    scanner: Callable[..., RepoScanResult] = clone_and_scan_repo,
) -> Iterator[dict[str, Any]]:
    """Run the full RepoLens pipeline and yield structured SSE event dicts."""
    if not llm_config.api_key.strip():
        yield {
            "event": "error",
            "data": {"message": "请先在右上角“API 设置”中填写有效的 LLM API Key。"},
        }
        return

    try:
        normalized_url, repo_name = parse_public_github_url(repo_url)
    except RepoError as exc:
        yield {"event": "error", "data": {"message": str(exc)}}
        return

    record = create_report(normalized_url, repo_name, owner_id=owner_id, db_path=db_path)
    steps: list[dict[str, Any]] = []
    scan: RepoScanResult | None = None

    def redact(text: str) -> str:
        return text.replace(llm_config.api_key, "[已隐藏]")

    def emit_step(step_type: str, title: str, detail: str = "") -> dict[str, Any]:
        step = _make_step(step_type, redact(title), redact(detail))
        steps.append(step)
        update_report(record.id, steps=steps, owner_id=owner_id, db_path=db_path)
        return {"event": "step", "data": {"report_id": record.id, "step": step}}

    finished = False
    try:
        yield {
            "event": "init",
            "data": {
                "report_id": record.id,
                "repo_url": normalized_url,
                "repo_name": repo_name,
                "created_at": record.created_at,
            },
        }
        yield emit_step("clone", f"正在浅克隆仓库 {repo_name}", normalized_url)
        scan = scanner(
            normalized_url,
            base_dir=clone_base_dir,
            max_core_files=max_core_files,
        )
        yield emit_step(
            "scan",
            f"扫描完成：筛选出 {scan.core_file_count} 个核心源码文件",
            f"仓库总文件数 {scan.total_files}，已过滤构建产物与锁文件，准备交由 Agent 精读。",
        )

        client = client_factory(llm_config)
        user_prompt = (
            f"请深度拆解公开 GitHub 仓库 `{scan.repo_name}`（{scan.repo_url}）。\n"
            f"核心源码文件总数：{scan.core_file_count}。\n\n"
            f"文件树如下：\n```\n{scan.tree_text}\n```\n\n"
            "请自主调用 `read_file` 与 `search_files` 按需精读关键源码，"
            "完成后直接输出完整的单页 Markdown 研究报告。"
        )
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ]

        final_markdown = ""
        total_tokens = 0
        for round_idx in range(1, max_rounds + 1):
            yield emit_step(
                "think",
                f"Agent 第 {round_idx} 轮分析中",
                f"模型：{llm_config.model}",
            )
            response = client.chat.completions.create(
                model=llm_config.model,
                messages=messages,
                tools=AGENT_TOOLS,
                tool_choice="auto",
                temperature=0.2,
            )
            usage = getattr(response, "usage", None)
            if usage is not None:
                total_tokens += int(getattr(usage, "total_tokens", 0) or 0)
            message = response.choices[0].message
            assistant_text = (message.content or "").strip()
            tool_calls = message.tool_calls or []

            if tool_calls:
                if assistant_text:
                    yield emit_step("think", "Agent 检索思路", assistant_text)

                messages.append(
                    {
                        "role": "assistant",
                        "content": assistant_text or None,
                        "tool_calls": [
                            {
                                "id": tc.id,
                                "type": "function",
                                "function": {
                                    "name": tc.function.name,
                                    "arguments": tc.function.arguments,
                                },
                            }
                            for tc in tool_calls
                        ],
                    }
                )

                for tc in tool_calls:
                    summary, tool_output = _execute_tool(
                        scan,
                        tc.function.name,
                        tc.function.arguments,
                    )
                    yield emit_step("tool_call", summary, f"返回 {len(tool_output)} 字符")
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": tc.id,
                            "content": tool_output,
                        }
                    )
                continue

            if assistant_text:
                final_markdown = assistant_text
                break

        if not final_markdown:
            yield emit_step(
                "think",
                "已达到最大精读轮数，正在汇总生成最终报告",
                f"共完成 {max_rounds} 轮检索",
            )
            messages.append(
                {
                    "role": "user",
                    "content": (
                        "请立即基于已读取的源码证据，"
                        "输出完整的单页 Markdown 研究报告（不再调用工具）。"
                    ),
                }
            )
            final_resp = client.chat.completions.create(
                model=llm_config.model,
                messages=messages,
                temperature=0.2,
            )
            final_usage = getattr(final_resp, "usage", None)
            if final_usage is not None:
                total_tokens += int(getattr(final_usage, "total_tokens", 0) or 0)
            final_markdown = (final_resp.choices[0].message.content or "").strip()

        if not final_markdown:
            raise RuntimeError("模型未返回有效的报告内容。")

        final_markdown = redact(final_markdown)
        token_note = f"，累计消耗 {total_tokens} tokens" if total_tokens > 0 else ""
        yield emit_step(
            "report",
            "单页研究报告生成完成",
            f"共 {len(final_markdown)} 字符{token_note}",
        )
        update_report(
            record.id,
            status="done",
            steps=steps,
            markdown_content=final_markdown,
            owner_id=owner_id,
            db_path=db_path,
        )
        finished = True
        yield {
            "event": "report",
            "data": {
                "report_id": record.id,
                "repo_name": scan.repo_name,
                "repo_url": scan.repo_url,
                "status": "done",
                "markdown_content": final_markdown,
            },
        }
    except Exception as exc:
        if isinstance(exc, RepoError):
            err_msg = redact(str(exc))
        else:
            status = getattr(exc, "status_code", None)
            suffix = f"（HTTP {status}）" if isinstance(status, int) else ""
            err_msg = f"分析失败{suffix}，请检查 API Key、模型和服务连接后重试。"
        yield emit_step("error", "拆解任务失败", err_msg)
        yield {
            "event": "error",
            "data": {"report_id": record.id, "message": err_msg},
        }
    finally:
        if scan is not None:
            remove_dir_safe(scan.clone_path)
        if not finished:
            update_report(
                record.id, status="failed", steps=steps, owner_id=owner_id, db_path=db_path
            )


def format_sse(event: str, data: dict[str, Any]) -> str:
    payload = json.dumps(data, ensure_ascii=False)
    return f"event: {event}\ndata: {payload}\n\n"
