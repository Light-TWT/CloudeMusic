from pathlib import Path

import pytest

from cloudemusic.browser import BrowserPathNotFoundError, resolve_browser_executable


def test_resolve_browser_executable_prefers_configured_path(tmp_path: Path):
    configured_path = tmp_path / "chrome.exe"
    configured_path.write_text("", encoding="utf-8")
    other_path = tmp_path / "msedge.exe"
    other_path.write_text("", encoding="utf-8")

    resolved = resolve_browser_executable(
        configured_path=str(configured_path),
        candidate_paths=[str(other_path)],
    )

    assert resolved == configured_path


def test_resolve_browser_executable_uses_first_existing_candidate(tmp_path: Path):
    candidate_path = tmp_path / "chrome.exe"
    candidate_path.write_text("", encoding="utf-8")

    resolved = resolve_browser_executable(
        configured_path="",
        candidate_paths=[str(tmp_path / "missing.exe"), str(candidate_path)],
    )

    assert resolved == candidate_path


def test_resolve_browser_executable_raises_when_no_path_available(tmp_path: Path):
    with pytest.raises(BrowserPathNotFoundError):
        resolve_browser_executable(
            configured_path="",
            candidate_paths=[str(tmp_path / "missing.exe")],
        )
