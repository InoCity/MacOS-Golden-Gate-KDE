# SPDX-License-Identifier: GPL-3.0-or-later
"""The Plasma glass components share the Control Center optics."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PRESETS = json.loads((ROOT / "overlay/src/offline/kwin-effects/acrylic-glass/src/presets.json").read_text())
KEYS = (
    "BlurStrength", "Brightness", "Contrast", "Saturation", "NoiseStrength",
    "HighlightWidth", "HighlightStrength", "MagnifyGlassStrength",
    "RefractionWidth", "RgbDriftStrength", "SurfaceTransparencyLight",
    "SurfaceTransparencyDark", "DarkGradientOverlay",
    "GradientTopOpacity", "GradientCenterOpacity", "GradientBottomOpacity",
)


def test_plasma_components_match_control_center():
    for preset in PRESETS:
        components = preset["components"]
        values = preset["values"]
        control = dict(values, **components["control-center"])
        for name in ("menus", "popups", "apps", "search", "dock", "panel", "about"):
            component = dict(values, **components[name])
            for key in KEYS:
                assert component[key] == control[key], (preset["title"], name, key)
        assert components["popups"] == components["control-center"]
        assert control["SurfaceTransparencyLight"] == 94
        assert control["SurfaceTransparencyDark"] == 99
        assert "dark_shell_menu" not in preset
        assert "other_status_panels" not in preset


def test_overlay_bumps_material_template_revision():
    text = (ROOT / "overlay/src/scripts/material_templates.py").read_text()
    assert 'TEMPLATE_REVISION = "7"' in text
