from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.repo_service import (
    RepoError,
    RepoLimitExceededError,
    cleanup_all_clones,
    parse_public_github_url,
    read_repo_file_with_lines,
    scan_repository_dir,
)


def test_parse_public_github_url_valid() -> None:
    url, name = parse_public_github_url("https://github.com/fastapi/fastapi")
    assert url == "https://github.com/fastapi/fastapi.git"
    assert name == "fastapi/fastapi"

    url2, name2 = parse_public_github_url("https://github.com/owner/my-repo.git/")
    assert url2 == "https://github.com/owner/my-repo.git"
    assert name2 == "owner/my-repo"


@pytest.mark.parametrize(
    "bad_url",
    [
        "",
        "git@github.com:owner/repo.git",
        "https://gitlab.com/owner/repo",
        "https://gitee.com/owner/repo",
        "https://user:token@github.com/owner/repo",
        "https://github.com/only-owner",
    ],
)
def test_parse_public_github_url_rejects_invalid(bad_url: str) -> None:
    with pytest.raises(RepoError):
        parse_public_github_url(bad_url)


def test_scan_repository_dir_filters_non_core_and_builds_tree(tmp_path: Path) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "main.py").write_text("print('hi')\nprint('bye')\n", encoding="utf-8")
    (tmp_path / "README.md").write_text("# Demo\n", encoding="utf-8")

    # Non-core / ignored artifacts
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "pkg.js").write_text("module.exports = {}\n", encoding="utf-8")
    (tmp_path / "package-lock.json").write_text("{}\n", encoding="utf-8")
    (tmp_path / "logo.png").write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00")
    (tmp_path / "app.min.js").write_text("var a=1;", encoding="utf-8")

    result = scan_repository_dir(
        repo_dir=tmp_path,
        repo_url="https://github.com/demo/repo.git",
        repo_name="demo/repo",
        clone_id="abc123",
        max_core_files=200,
    )

    assert result.core_file_count == 2
    assert [f.path for f in result.core_files] == ["README.md", "src/main.py"]
    assert result.core_files[1].line_count == 2
    assert "src/" in result.tree_text
    assert "main.py" in result.tree_text
    assert "node_modules" not in result.tree_text
    assert "package-lock.json" not in result.tree_text


def test_scan_repository_dir_enforces_core_file_limit(tmp_path: Path) -> None:
    for idx in range(5):
        (tmp_path / f"f{idx}.py").write_text(f"x = {idx}\n", encoding="utf-8")

    with pytest.raises(RepoLimitExceededError) as exc_info:
        scan_repository_dir(
            repo_dir=tmp_path,
            repo_url="https://github.com/demo/big.git",
            repo_name="demo/big",
            clone_id="big123",
            max_core_files=5,
        )
    assert exc_info.value.count == 5
    assert exc_info.value.limit == 5


def test_read_repo_file_with_lines_and_path_traversal_guard(tmp_path: Path) -> None:
    repo_dir = tmp_path / "repo"
    repo_dir.mkdir()
    (repo_dir / "app.py").write_text("line1\nline2\nline3\nline4\n", encoding="utf-8")
    (tmp_path / "secret.txt").write_text("secret", encoding="utf-8")

    snippet = read_repo_file_with_lines(repo_dir, "app.py", start_line=2, end_line=3)
    assert "# app.py (lines 2-3 of 4)" in snippet
    assert "2: line2" in snippet
    assert "3: line3" in snippet
    assert "1: line1" not in snippet

    with pytest.raises(RepoError):
        read_repo_file_with_lines(repo_dir, "../secret.txt")


def test_cleanup_all_clones(tmp_path: Path) -> None:
    (tmp_path / "c1").mkdir()
    (tmp_path / "c1" / "a.txt").write_text("x", encoding="utf-8")
    (tmp_path / "c2").mkdir()

    removed = cleanup_all_clones(tmp_path)
    assert removed == 2
    assert list(tmp_path.iterdir()) == []


def test_inspect_endpoint_rejects_non_github_url() -> None:
    with TestClient(app) as client:
        resp = client.post(
            "/api/repos/inspect",
            json={"repo_url": "https://gitlab.com/foo/bar"},
        )
    assert resp.status_code == 400
    assert "GitHub" in resp.json()["detail"]
