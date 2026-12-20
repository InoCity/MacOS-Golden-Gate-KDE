# SPDX-FileCopyrightText: 2026 Lester Cordero Murillo
# SPDX-License-Identifier: GPL-3.0-only
from pathlib import Path

import pytest

yaml = pytest.importorskip("yaml")

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize(
    "path", sorted((ROOT / ".github/workflows").glob("*.yml")),
    ids=lambda path: path.name,
)
def test_workflow_is_valid_yaml(path):
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    assert isinstance(data.get("jobs"), dict) and data["jobs"]
