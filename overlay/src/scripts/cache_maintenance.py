"""Shared cleanup rules for prepared-source snapshots.

The wrapper (bootstrap.py) and the prepared Settings app (release_updates.py)
ship identical copies of this module. tests/test_local_fixes.py checks that
the two copies stay byte-identical.
"""
import fcntl
import os
import re
import shutil
from pathlib import Path

MARKER_PATTERN = r"(?:local-development|[0-9a-f]{40})\n"


def active_caches(cache: Path) -> set[Path] | None:
    """Prepared snapshots that a running process still uses.

    Returns None when /proc cannot be read, so callers skip removal.
    """
    active: set[Path] = set()
    try:
        processes = list(Path("/proc").iterdir())
    except OSError:
        return None
    for process in processes:
        if not process.name.isdecimal():
            continue
        links = []
        for name in ("cwd", "exe"):
            try:
                links.append(os.readlink(process / name))
            except OSError:
                pass
        try:
            links.extend(os.readlink(fd) for fd in (process / "fd").iterdir())
        except OSError:
            pass
        for link in links:
            try:
                relative = Path(link).resolve(strict=False).relative_to(cache)
            except (OSError, ValueError):
                continue
            if relative.parts:
                active.add(cache / relative.parts[0])
    return active


def _installed_settings_source() -> Path | None:
    state = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state")
    record = state / "mac-tahoe-liquid-kde/settings-source"
    try:
        return Path(os.fsdecode(record.read_bytes().removesuffix(b"\n")))
    except OSError:
        return None


def prune_snapshots(cache: Path, current: Path, *, active: set[Path] | None = None,
                    remove_interrupted: bool = False, close_inherited_leases: bool = False,
                    report=None) -> None:
    """Remove old prepared-source snapshots that no process uses.

    Keeps the current snapshot, the installed Settings source, snapshots in
    use by running processes, locked snapshots and markers that are symlinks
    or have an unexpected value.
    """
    if active is None:
        active = active_caches(cache)
    if active is None:
        return
    # A reopened Settings process can keep leases inherited across execv. Drop
    # the ones that point to old snapshots; the current one stays open.
    if close_inherited_leases:
        current_marker = str(current / ".golden-gate-ready")
        try:
            own_fds = list(Path("/proc/self/fd").iterdir())
        except OSError:
            own_fds = []
        for fd in own_fds:
            try:
                target = os.readlink(fd)
            except OSError:
                continue
            if target.endswith("/.golden-gate-ready") and target != current_marker:
                try:
                    os.close(int(fd.name))
                except (OSError, ValueError):
                    pass
    installed = _installed_settings_source()
    try:
        entries = list(cache.iterdir())
    except OSError:
        return
    for entry in entries:
        if entry.is_symlink() or not entry.is_dir():
            continue
        if remove_interrupted and re.fullmatch(r"\.prepare-[a-z0-9_]{8}", entry.name):
            try:
                shutil.rmtree(entry)
            except OSError as exc:
                if report:
                    report(f"could not remove interrupted download {entry}: {exc}")
            continue
        if entry.name == current.name or entry == installed:
            continue
        if not re.fullmatch(r"[0-9a-f]{20}", entry.name):
            continue
        if entry in active or any(entry == candidate for candidate in active):
            continue
        marker = entry / ".golden-gate-ready"
        try:
            fd = os.open(marker, os.O_RDONLY | os.O_NOFOLLOW)
        except OSError:
            continue
        try:
            with os.fdopen(fd) as lease:
                if not re.fullmatch(MARKER_PATTERN, lease.read()):
                    continue
                try:
                    fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    continue
                shutil.rmtree(entry)
        except OSError as exc:
            if report:
                report(f"could not remove old cache {entry}: {exc}")
            continue
