# SPDX-FileCopyrightText: 2026 Lester Cordero Murillo
# SPDX-License-Identifier: GPL-3.0-only
import importlib.util
import json
import os
import shutil
import signal
import subprocess
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load_overlay_module(monkeypatch, name, filename, extra=None, directory="scripts"):
    scripts = ROOT / "overlay/src" / directory
    monkeypatch.syspath_prepend(str(scripts))
    for module_name, attrs in (extra or {}).items():
        module = types.ModuleType(module_name)
        for key, value in attrs.items():
            setattr(module, key, value)
        monkeypatch.setitem(sys.modules, module_name, module)
    spec = importlib.util.spec_from_file_location(name, scripts / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_cache_maintenance_copies_match():
    root_copy = ROOT / "cache_maintenance.py"
    overlay_copy = ROOT / "overlay/src/scripts/cache_maintenance.py"
    assert root_copy.read_bytes() == overlay_copy.read_bytes()


def test_update_summary_translated_to_brazilian_portuguese(monkeypatch):
    module = _load_overlay_module(
        monkeypatch, "wizard_translations_fork", "wizard_translations.py",
        {"localization": {"effective_language": lambda code: code,
                         "translate": lambda message, code: message}},
        directory="installer",
    )
    english = ('Shows "Preparing…" instead of "Updating…" on the Software Update screen '
               'while the selected release is prepared, before the actual update runs.')
    assert module.wizard_translate(english, "pt_BR").startswith("Mostra “Preparando…”")
    assert module.wizard_translate(english, "en") == english
    release_1166 = ('Restarts the update watcher with the new launcher after an install, '
                    'shares one cache cleanup module, runs the fork overlay tests in CI, '
                    'and translates the recent update summaries.')
    assert module.wizard_translate(release_1166, "pt_BR").startswith("Reinicia o monitor de atualizações")


def test_test_launcher_forces_c_locale_and_forwards_arguments(tmp_path):
    shutil.copy2(ROOT / "test", tmp_path / "test")
    (tmp_path / "bootstrap.py").write_text(
        "import json, os\n"
        "def main(mode, args):\n"
        "    print(json.dumps({'mode': mode, 'args': list(args), "
        "'lc_all': os.environ.get('LC_ALL'), 'lang': os.environ.get('LANG')}))\n"
        "    return 0\n",
        encoding="utf-8",
    )
    env = {**os.environ, "LC_ALL": "pt_BR.UTF-8", "LANG": "pt_BR.UTF-8"}
    result = subprocess.run(
        [sys.executable, str(tmp_path / "test"), "tests/test_x.py", "-q"],
        env=env, capture_output=True, text=True, check=True,
    )
    payload = json.loads(result.stdout.strip().splitlines()[-1])
    assert payload == {"mode": "test", "args": ["tests/test_x.py", "-q"], "lc_all": "C", "lang": "C"}


def test_prune_old_caches_keeps_current_and_unmanaged_entries(monkeypatch, tmp_path):
    module = _load_overlay_module(
        monkeypatch, "release_updates_fork", "release_updates.py",
        {"glass_surface_settings": {"atomic_write": lambda *a, **k: None},
         "paths": {"REPO_ROOT": tmp_path}},
    )
    cache = tmp_path / "build"
    current = cache / ("a" * 20)
    old = cache / ("b" * 20)
    foreign = cache / ("c" * 20)
    other = cache / "not-a-cache"
    for entry, marker in ((current, "local-development\n"), (old, "local-development\n"), (other, "local-development\n")):
        entry.mkdir(parents=True)
        (entry / ".golden-gate-ready").write_text(marker, encoding="utf-8")
    foreign.mkdir(parents=True)

    module.prune_old_caches(current)

    assert current.is_dir()
    assert not old.exists()
    assert foreign.is_dir()
    assert other.is_dir()

    # A checkout that is not a prepared cache is left alone.
    module.prune_old_caches(other)
    assert foreign.is_dir()


def test_update_watcher_restarts_with_the_new_launcher(monkeypatch, tmp_path):
    module = _load_overlay_module(
        monkeypatch, "settings_launcher_fork", "settings_launcher.py",
        {"glass_surface_settings": {"atomic_write": lambda *a, **k: None}},
    )
    source = tmp_path / "source"
    source.mkdir()
    (source / ".golden-gate-ready").write_text("local-development\n", encoding="utf-8")
    binary = tmp_path / "mac-tahoe-settings"
    binary.write_text("#!/bin/sh\n", encoding="utf-8")

    killed, spawned = [], []
    monkeypatch.setattr(module, "_watch_processes", lambda: [111, 222])
    monkeypatch.setattr(module, "_paths", lambda: (binary, tmp_path / "settings.desktop"))
    monkeypatch.setattr(module.os, "kill", lambda pid, sig: killed.append((pid, sig)))
    monkeypatch.setattr(module.subprocess, "Popen", lambda cmd, **kw: spawned.append((cmd, kw)))

    module._restart_update_watcher(source)

    assert killed == [(111, signal.SIGTERM), (222, signal.SIGTERM)]
    assert len(spawned) == 1
    cmd, kwargs = spawned[0]
    assert cmd == [str(binary), "--watch-updates"]
    assert kwargs["start_new_session"] is True


def test_update_watcher_skips_sources_without_ready_marker(monkeypatch, tmp_path):
    module = _load_overlay_module(
        monkeypatch, "settings_launcher_fork_skip", "settings_launcher.py",
        {"glass_surface_settings": {"atomic_write": lambda *a, **k: None}},
    )

    def fail():
        raise AssertionError("watcher processes must not be read")

    monkeypatch.setattr(module, "_watch_processes", fail)
    module._restart_update_watcher(tmp_path)
