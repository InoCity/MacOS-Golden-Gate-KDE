# SPDX-FileCopyrightText: 2026 Lester Cordero Murillo
# SPDX-License-Identifier: GPL-3.0-only
"""The upstream check reports newer Tahoe releases and stays anonymous."""

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load():
    spec = importlib.util.spec_from_file_location("check_upstream", ROOT / "tools/check_upstream.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_latest_release_ignores_drafts_and_prereleases():
    module = load()
    releases = [
        {"tag_name": "v0.116.4", "html_url": "u4"},
        {"tag_name": "v0.117.0", "draft": True, "html_url": "u117"},
        {"tag_name": "v0.116.10", "html_url": "u10"},
        {"tag_name": "v0.118.0rc1", "prerelease": True, "html_url": "u118"},
    ]
    assert module.latest_release(releases) == {"version": "0.116.10", "url": "u10"}


def test_check_reports_outdated_and_current():
    module = load()
    releases = [{"tag_name": "v0.116.3", "html_url": "https://example.invalid/release"}]
    outdated = module.check({"version": "0.116.2"}, releases)
    assert outdated["status"] == "outdated"
    assert outdated["latest"] == "0.116.3"
    assert "upstream.json" in outdated["body"]
    current = module.check({"version": "0.116.3"}, releases)
    assert current["status"] == "current" and current["body"] == ""


def test_main_prints_json_and_handles_rate_limits(tmp_path, capsys, monkeypatch):
    module = load()
    (tmp_path / "upstream.json").write_text(json.dumps({"version": "0.116.2"}))
    monkeypatch.setattr(module, "fetch_releases", lambda: [
        {"tag_name": "v0.116.2", "html_url": "u"}])
    assert module.main(["--root", str(tmp_path), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "current"

    def limited():
        raise module.UpstreamError("GitHub API error 403: retry after 60 seconds")
    monkeypatch.setattr(module, "fetch_releases", limited)
    assert module.main(["--root", str(tmp_path), "--json"]) == 2
    assert "retry after 60 seconds" in capsys.readouterr().err
