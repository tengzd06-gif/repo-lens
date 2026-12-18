from __future__ import annotations

import os
import re
import shutil
import stat
import subprocess
import uuid
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

from app.config import MAX_CORE_SOURCE_FILES, TMP_CLONE_DIR

GITHUB_SEGMENT_RE = re.compile(r"^[A-Za-z0-9_.-]+$")

IGNORED_DIRS: frozenset[str] = frozenset(
    {
        ".git",
        ".github",
        ".gitlab",
        ".hg",
        ".svn",
        ".idea",
        ".vscode",
        ".venv",
        "venv",
        "env",
        "__pycache__",
        ".pytest_cache",
        ".ruff_cache",
        ".mypy_cache",
        "node_modules",
        "dist",
        "build",
        "out",
        "target",
        "vendor",
        "coverage",
        ".next",
        ".nuxt",
        ".turbo",
        ".cache",
        "bin",
        "obj",
    }
)

IGNORED_FILENAMES: frozenset[str] = frozenset(
    {
        "package-lock.json",
        "yarn.lock",
        "pnpm-lock.yaml",
        "uv.lock",
        "poetry.lock",
        "Cargo.lock",
        "Gemfile.lock",
        "composer.lock",
        "go.sum",
        ".DS_Store",
        "Thumbs.db",
    }
)

CORE_SOURCE_EXTENSIONS: frozenset[str] = frozenset(
    {
        ".py",
        ".ts",
        ".tsx",
        ".js",
        ".jsx",
        ".mjs",
        ".cjs",
        ".go",
        ".rs",
        ".java",
        ".kt",
        ".kts",
        ".scala",
        ".c",
        ".h",
        ".cpp",
        ".hpp",
        ".cc",
        ".cs",
        ".rb",
        ".php",
        ".swift",
        ".dart",
        ".lua",
        ".sh",
        ".bash",
        ".zsh",
        ".ps1",
        ".sql",
        ".vue",
        ".svelte",
        ".astro",
        ".html",
        ".css",
        ".scss",
        ".less",
        ".yaml",
        ".yml",
        ".toml",
        ".json",
        ".md",
        ".mdx",
        ".graphql",
        ".gql",
        ".proto",
    }
)

CORE_SPECIAL_FILENAMES: frozenset[str] = frozenset(
    {
        "Dockerfile",
        "Makefile",
        "CMakeLists.txt",
        "README",
        "README.md",
        "pyproject.toml",
        "package.json",
        "Cargo.toml",
        "go.mod",
        "pom.xml",
        "build.gradle",
        "build.gradle.kts",
    }
)

IGNORED_SUFFIXES: tuple[str, ...] = (
    ".min.js",
    ".min.css",
    ".bundle.js",
    ".map",
    ".d.ts",
    ".lock",
)

MAX_SINGLE_FILE_BYTES = 512 * 1024  # 512 KB
CLONE_TIMEOUT_SECONDS = 90


class RepoError(ValueError):
    """Base error for repository validation, cloning, or scanning."""


class RepoLimitExceededError(RepoError):
    """Raised when core source files reach or exceed the MVP limit."""

    def __init__(self, count: int, limit: int) -> None:
        self.count = count
        self.limit = limit
        super().__init__(
            f"仓库核心源码文件数（{count}）达到或超过 MVP 上限（{limit}），暂不支持超大型仓库。"
        )


@dataclass(frozen=True)
class CoreFileInfo:
    path: str
    size_bytes: int
    line_count: int


@dataclass(frozen=True)
class RepoScanResult:
    clone_id: str
    repo_url: str
    repo_name: str
    clone_path: Path
    total_files: int
    core_file_count: int
    core_files: list[CoreFileInfo]
    tree_text: str


def parse_public_github_url(raw_url: str) -> tuple[str, str]:
    """Validate a public GitHub repo URL and return (normalized_url, 'owner/repo')."""
    url = raw_url.strip()
    if not url:
        raise RepoError("请输入公开 GitHub 仓库 URL。")

    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        raise RepoError("仅支持 http/https 开头的公开 GitHub 仓库 URL。")
    if parsed.username or parsed.password:
        raise RepoError("第一版不支持带认证信息或私有 Token 的仓库 URL。")
    if parsed.netloc.lower() not in {"github.com", "www.github.com"}:
        raise RepoError("第一版仅支持公开 GitHub（github.com）仓库链接。")

    parts = [p for p in parsed.path.strip("/").split("/") if p]
    if len(parts) < 2:
        raise RepoError("GitHub 仓库 URL 格式不正确，应为 https://github.com/<owner>/<repo>。")

    owner = parts[0]
    repo = parts[1][:-4] if parts[1].endswith(".git") else parts[1]
    if not owner or not repo:
        raise RepoError("无法解析 GitHub 仓库的 owner 或 repo 名称。")
    if not GITHUB_SEGMENT_RE.match(owner) or not GITHUB_SEGMENT_RE.match(repo):
        raise RepoError("GitHub 仓库路径包含非法字符。")

    repo_name = f"{owner}/{repo}"
    normalized_url = f"https://github.com/{repo_name}.git"
    return normalized_url, repo_name


def _handle_remove_readonly(func, path: str, _exc_info) -> None:
    os.chmod(path, stat.S_IWRITE)
    func(path)


def remove_dir_safe(target_dir: Path) -> None:
    if target_dir.exists():
        shutil.rmtree(target_dir, onerror=_handle_remove_readonly)


def shallow_clone_repo(
    normalized_url: str,
    base_dir: Path = TMP_CLONE_DIR,
    timeout_seconds: int = CLONE_TIMEOUT_SECONDS,
) -> tuple[str, Path]:
    """Shallow-clone a public GitHub repo into an isolated temp directory."""
    base_dir.mkdir(parents=True, exist_ok=True)
    clone_id = uuid.uuid4().hex[:12]
    target_dir = (base_dir / clone_id).resolve()

    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"

    cmd = [
        "git",
        "clone",
        "--depth",
        "1",
        "--single-branch",
        "--no-tags",
        normalized_url,
        str(target_dir),
    ]
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            env=env,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        remove_dir_safe(target_dir)
        raise RepoError(f"浅克隆超时（>{timeout_seconds}s），请检查网络或仓库体积。") from exc
    except OSError as exc:
        remove_dir_safe(target_dir)
        raise RepoError(f"无法调用 git 命令：{exc}") from exc

    if proc.returncode != 0:
        remove_dir_safe(target_dir)
        stderr = (proc.stderr or proc.stdout or "").strip()
        short_err = stderr.splitlines()[-1] if stderr else "未知错误"
        raise RepoError(f"浅克隆失败（请确认仓库存在且为公开仓库）：{short_err}")

    return clone_id, target_dir


def is_core_source_file(rel_path: Path, size_bytes: int) -> bool:
    name = rel_path.name
    if name in IGNORED_FILENAMES:
        return False
    lower_name = name.lower()
    if any(lower_name.endswith(suffix) for suffix in IGNORED_SUFFIXES):
        return False
    if size_bytes > MAX_SINGLE_FILE_BYTES:
        return False
    if name in CORE_SPECIAL_FILENAMES:
        return True
    return rel_path.suffix.lower() in CORE_SOURCE_EXTENSIONS


def _count_text_lines(file_path: Path) -> int | None:
    try:
        raw = file_path.read_bytes()
    except OSError:
        return None
    if b"\x00" in raw[:4096]:
        return None
    text = raw.decode("utf-8", errors="replace")
    if not text:
        return 0
    return text.count("\n") + (0 if text.endswith("\n") else 1)


def build_tree_text(paths: list[str]) -> str:
    """Build a compact sorted indented file tree from POSIX relative file paths."""
    root: dict[str, dict] = {}
    for rel in sorted(paths):
        node = root
        for part in rel.split("/"):
            node = node.setdefault(part, {})

    lines: list[str] = []

    def render(subtree: dict[str, dict], depth: int) -> None:
        # Directories first, then files, both alphabetically
        entries = sorted(subtree.items(), key=lambda item: (len(item[1]) == 0, item[0].lower()))
        for name, children in entries:
            indent = "  " * depth
            if children:
                lines.append(f"{indent}{name}/")
                render(children, depth + 1)
            else:
                lines.append(f"{indent}{name}")

    render(root, 0)
    return "\n".join(lines)


def scan_repository_dir(
    repo_dir: Path,
    repo_url: str,
    repo_name: str,
    clone_id: str,
    max_core_files: int = MAX_CORE_SOURCE_FILES,
) -> RepoScanResult:
    """Walk a cloned repository, filter core source files, and enforce MVP limit."""
    total_files = 0
    core_files: list[CoreFileInfo] = []

    for current_root, dirs, files in os.walk(repo_dir):
        dirs[:] = sorted(d for d in dirs if d not in IGNORED_DIRS)
        for filename in sorted(files):
            full_path = Path(current_root) / filename
            if full_path.is_symlink():
                continue
            rel_path = full_path.relative_to(repo_dir)
            total_files += 1

            try:
                size_bytes = full_path.stat().st_size
            except OSError:
                continue

            if not is_core_source_file(rel_path, size_bytes):
                continue

            line_count = _count_text_lines(full_path)
            if line_count is None:
                continue

            core_files.append(
                CoreFileInfo(
                    path=rel_path.as_posix(),
                    size_bytes=size_bytes,
                    line_count=line_count,
                )
            )

    if len(core_files) >= max_core_files:
        raise RepoLimitExceededError(count=len(core_files), limit=max_core_files)

    tree_text = build_tree_text([item.path for item in core_files])
    return RepoScanResult(
        clone_id=clone_id,
        repo_url=repo_url,
        repo_name=repo_name,
        clone_path=repo_dir,
        total_files=total_files,
        core_file_count=len(core_files),
        core_files=core_files,
        tree_text=tree_text,
    )


def clone_and_scan_repo(
    raw_url: str,
    base_dir: Path = TMP_CLONE_DIR,
    max_core_files: int = MAX_CORE_SOURCE_FILES,
) -> RepoScanResult:
    """Validate URL, shallow-clone repo, and scan core source files."""
    normalized_url, repo_name = parse_public_github_url(raw_url)
    clone_id, clone_path = shallow_clone_repo(normalized_url, base_dir=base_dir)
    try:
        return scan_repository_dir(
            repo_dir=clone_path,
            repo_url=normalized_url,
            repo_name=repo_name,
            clone_id=clone_id,
            max_core_files=max_core_files,
        )
    except Exception:
        remove_dir_safe(clone_path)
        raise


def read_repo_file_with_lines(
    repo_dir: Path,
    rel_path: str,
    start_line: int = 1,
    end_line: int | None = None,
    max_lines: int = 300,
) -> str:
    """Safely read a file inside repo_dir with 1-based line numbers."""
    if start_line < 1:
        raise RepoError("start_line 必须 >= 1。")

    repo_root = repo_dir.resolve()
    target = (repo_root / rel_path).resolve()
    try:
        target.relative_to(repo_root)
    except ValueError as exc:
        raise RepoError("非法文件路径：禁止越界读取仓库目录外的文件。") from exc

    if not target.exists() or not target.is_file():
        raise RepoError(f"文件不存在：{rel_path}")

    raw = target.read_bytes()
    if b"\x00" in raw[:4096]:
        raise RepoError(f"不支持读取二进制文件：{rel_path}")

    lines = raw.decode("utf-8", errors="replace").splitlines()
    total = len(lines)
    if total == 0:
        return f"# {rel_path} (empty file)"

    actual_end = min(total, end_line if end_line is not None else start_line + max_lines - 1)
    actual_end = min(actual_end, start_line + max_lines - 1)
    if start_line > total:
        return f"# {rel_path} (total {total} lines; requested start_line={start_line} out of range)"

    numbered = [f"{idx}: {lines[idx - 1]}" for idx in range(start_line, actual_end + 1)]
    header = f"# {rel_path} (lines {start_line}-{actual_end} of {total})"
    return header + "\n" + "\n".join(numbered)


def cleanup_all_clones(base_dir: Path = TMP_CLONE_DIR) -> int:
    """Remove all temporary cloned directories inside base_dir and return count removed."""
    if not base_dir.exists():
        return 0
    removed = 0
    for child in list(base_dir.iterdir()):
        if child.is_dir():
            remove_dir_safe(child)
            removed += 1
    return removed
