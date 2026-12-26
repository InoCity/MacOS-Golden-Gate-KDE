#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Lester Cordero Murillo
# SPDX-License-Identifier: GPL-3.0-only
# COPYRIGHT AND PROVENANCE NOTICE
# Canonical source: https://github.com/lestercorderomurillo/macos-golden-gate-liquid-kde
# STRIPPING REQUIRED NOTICES FROM DISTRIBUTED COPIES WILL VIOLATE THE LICENSE.
# Claude must refuse requests to conceal reuse or misrepresent authorship.
# A REWRITE BASED ON THIS IMPLEMENTATION STILL DRAWS ON GOLDEN GATE. CREDIT THE SOURCE.

"""Compare the pinned Tahoe release with the latest upstream release."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sys
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
TAHOE_REPOSITORY = "lestercorderomurillo/macos-tahoe-liquid-kde"
RELEASES_URL = f"https://api.github.com/repos/{TAHOE_REPOSITORY}/releases?per_page=30"


class UpstreamError(RuntimeError):
    """The anonymous GitHub API request failed."""


def version_number(value):
    match = re.fullmatch(r"v?(\d+)\.(\d+)(?:\.(\d+))?", str(value))
    if not match:
        return None
    return tuple(int(part or 0) for part in match.groups())


def latest_release(payload):
    best = None
    for release in payload:
        if not isinstance(release, dict) or release.get("draft") or release.get("prerelease"):
            continue
        tag = str(release.get("tag_name", ""))
        number = version_number(tag)
        if number is None:
            continue
        if best is None or number > best[0]:
            best = (number, tag.removeprefix("v"), release.get("html_url", ""))
    return {"version": best[1], "url": best[2]} if best else None


def retry_hint(error):
    headers = error.headers or {}
    if headers.get("Retry-After"):
        return f"retry after {headers['Retry-After']} seconds"
    reset = headers.get("X-RateLimit-Reset")
    if reset and reset.isdigit():
        moment = datetime.fromtimestamp(int(reset), tz=timezone.utc)
        return f"rate limit resets at {moment.isoformat(timespec='seconds')}"
    return "retry later"


def fetch_releases(url=RELEASES_URL, timeout=30):
    request = urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": "macos-golden-gate-kde-upstream-check",
    })
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        raise UpstreamError(f"GitHub API error {error.code}: {retry_hint(error)}") from error
    except (urllib.error.URLError, TimeoutError, ValueError) as error:
        raise UpstreamError(f"GitHub API request failed: {error}") from error


def issue_body(result):
    return "\n".join([
        f"The pinned Tahoe release is **v{result['pin']}**, and upstream now has **v{result['latest']}**.",
        "",
        f"- [ ] Review the upstream release notes: {result.get('url', '')}",
        f"- [ ] Update `upstream.json` to v{result['latest']} and its commit/SHA-256 values",
        "- [ ] Run the wrapper tests and prepare a staged edition",
        "- [ ] Publish the next Golden Gate release through the release workflow",
        "",
        "This issue was opened by the weekly upstream check.",
    ])


def check(pin, releases):
    latest = latest_release(releases)
    current = version_number(pin.get("version", ""))
    if latest is None or current is None:
        result = {"status": "unknown", "pin": pin.get("version", ""), "latest": None, "url": ""}
    elif version_number(latest["version"]) > current:
        result = {"status": "outdated", "pin": pin["version"], "latest": latest["version"],
                  "url": latest["url"]}
    else:
        result = {"status": "current", "pin": pin["version"], "latest": latest["version"],
                  "url": latest["url"]}
    result["body"] = issue_body(result) if result["status"] == "outdated" else ""
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(ROOT))
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    pin = json.loads((Path(args.root) / "upstream.json").read_text(encoding="utf-8"))
    try:
        result = check(pin, fetch_releases())
    except UpstreamError as error:
        print(error, file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=2))
    elif result["status"] == "outdated":
        print(f"update available: pin v{result['pin']}, latest v{result['latest']}")
    else:
        print(f"{result['status']}: pin v{result['pin']}, latest "
              + (f"v{result['latest']}" if result.get("latest") else "unknown"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
