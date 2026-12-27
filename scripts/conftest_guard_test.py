#!/usr/bin/env python3
"""Focused tests for the session-level repo-state guard helpers in conftest.py."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


def _load_conftest():
    conftest_path = Path(__file__).with_name("conftest.py")
    spec = importlib.util.spec_from_file_location("_repo_scripts_conftest", conftest_path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


_CONFTEST = _load_conftest()
snapshot_tree = _CONFTEST.snapshot_tree
diff_tree = _CONFTEST.diff_tree


def test_snapshot_tree_missing_dir_returns_empty(tmp_path: Path) -> None:
    assert snapshot_tree(tmp_path, ["audit-results", ".runtime"]) == {}


def test_snapshot_tree_captures_files_with_relative_posix_keys(tmp_path: Path) -> None:
    nested = tmp_path / "audit-results" / "nested"
    nested.mkdir(parents=True)
    (nested / "report.json").write_text('{"ok": true}\n', encoding="utf-8")
    (tmp_path / ".runtime").mkdir()
    (tmp_path / ".runtime" / "state.txt").write_text("hello\n", encoding="utf-8")

    snap = snapshot_tree(tmp_path, ["audit-results", ".runtime"])

    assert set(snap) == {"audit-results/nested/report.json", ".runtime/state.txt"}
    size, digest = snap[".runtime/state.txt"]
    assert size == len(b"hello\n")
    assert len(digest) == 64
    assert digest == snapshot_tree(tmp_path, [".runtime"])[".runtime/state.txt"][1]


def test_diff_tree_reports_added_removed_changed(tmp_path: Path) -> None:
    (tmp_path / "audit-results").mkdir()
    kept = tmp_path / "audit-results" / "kept.json"
    removed = tmp_path / "audit-results" / "removed.json"
    changed = tmp_path / "audit-results" / "changed.json"
    for path in (kept, removed, changed):
        path.write_text(path.name, encoding="utf-8")
    before = snapshot_tree(tmp_path, ["audit-results"])

    removed.unlink()
    changed.write_text("changed-content", encoding="utf-8")
    (tmp_path / "audit-results" / "added.json").write_text("new", encoding="utf-8")
    after = snapshot_tree(tmp_path, ["audit-results"])

    added_paths, removed_paths, changed_paths = diff_tree(before, after)

    assert added_paths == ["audit-results/added.json"]
    assert removed_paths == ["audit-results/removed.json"]
    assert changed_paths == ["audit-results/changed.json"]


def test_diff_tree_is_stable_when_unchanged(tmp_path: Path) -> None:
    (tmp_path / ".runtime").mkdir()
    (tmp_path / ".runtime" / "a.txt").write_text("same", encoding="utf-8")
    before = snapshot_tree(tmp_path, [".runtime"])
    after = snapshot_tree(tmp_path, [".runtime"])
    assert diff_tree(before, after) == ([], [], [])
