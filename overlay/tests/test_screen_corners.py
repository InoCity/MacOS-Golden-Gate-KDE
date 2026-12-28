# SPDX-License-Identifier: GPL-3.0-or-later
"""The Liquid Glass effect rounds all four screen corners, including fullscreen."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "overlay/src/offline/kwin-effects/acrylic-glass/src"


def test_screen_corners_are_painted_after_the_scene():
    text = (SOURCE / "effect.cpp").read_text()
    assert "bool BlurEffect::paintScreen(" in text
    paint = text.split("bool BlurEffect::paintScreen(", 1)[1].split(
        "void BlurEffect::slotDisplayCorners", 1
    )[0]
    scene = paint.index("effects->paintScreen(")
    overlay = paint.index("GL_TRIANGLES, 0, cornerCount * 6")
    assert scene < overlay
    assert "width - extent, height - extent" in paint
    assert "QVector4D(14.0f / 255.0f, 17.0f / 255.0f, 23.0f / 255.0f, 1.0f)" in paint
    assert "skipTop" in paint
    assert "screenCornerFragment" in text


def test_header_declares_screen_corner_pass():
    header = (SOURCE / "effect.h").read_text()
    assert "bool paintScreen(const RenderTarget& renderTarget" in header
    assert "m_screenCornersPass" in header


def test_top_bar_does_not_draw_duplicate_screen_corners():
    qml = (
        ROOT
        / "overlay/src/offline/plasmoids/"
        "org.kde.mac.tahoe.liquid.globalmenu/qml/main.qml"
    ).read_text()
    assert 'fillColor: "#f20e1117"' not in qml
    assert "displayCorners: Qt.size(barTint.cornerExtent, barTint.cornerControlFraction)" in qml
