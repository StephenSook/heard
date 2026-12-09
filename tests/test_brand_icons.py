"""
Brand icon checks (B51) -- standard library only.
Reads PNG IHDR chunks to verify dimensions and colour type.
Reads ICO magic bytes to verify favicon.
"""
import struct
import os
import xml.etree.ElementTree as ET
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _png_ihdr(path):
    """Return (width, height, bit_depth, colour_type) from a PNG IHDR chunk."""
    with open(path, "rb") as f:
        sig = f.read(8)
        assert sig == b"\x89PNG\r\n\x1a\n", f"not a PNG: {path}"
        f.read(4)  # chunk length
        chunk_type = f.read(4)
        assert chunk_type == b"IHDR", f"expected IHDR, got {chunk_type!r}: {path}"
        data = f.read(13)
    w, h, bit_depth, colour_type = struct.unpack(">IIBB", data[:10])
    return w, h, bit_depth, colour_type


def _ico_magic(path):
    with open(path, "rb") as f:
        return f.read(4)


# ---------------------------------------------------------------------------
# iOS
# ---------------------------------------------------------------------------

def test_ios_appicon_1024():
    p = os.path.join(ROOT, "ios/Heard/Assets.xcassets/AppIcon.appiconset/AppIcon-1024.png")
    w, h, _, ct = _png_ihdr(p)
    assert (w, h) == (1024, 1024), f"expected 1024x1024, got {w}x{h}"
    assert ct == 2, f"expected colour type 2 (RGB), got {ct}"


# ---------------------------------------------------------------------------
# Android
# ---------------------------------------------------------------------------

DENSITIES = {
    "mdpi": 1,
    "hdpi": 1.5,
    "xhdpi": 2,
    "xxhdpi": 3,
    "xxxhdpi": 4,
}


@pytest.mark.parametrize("density,factor", list(DENSITIES.items()))
def test_android_launcher_icons(density, factor):
    base = os.path.join(ROOT, f"android/app/src/main/res/mipmap-{density}")
    side_48 = round(48 * factor)
    side_108 = round(108 * factor)

    for name in ("ic_launcher.png", "ic_launcher_round.png"):
        p = os.path.join(base, name)
        w, h, _, _ = _png_ihdr(p)
        assert (w, h) == (side_48, side_48), (
            f"{density}/{name}: expected {side_48}x{side_48}, got {w}x{h}"
        )

    for name in ("ic_launcher_foreground.png", "ic_launcher_background.png",
                 "ic_launcher_monochrome.png"):
        p = os.path.join(base, name)
        w, h, _, _ = _png_ihdr(p)
        assert (w, h) == (side_108, side_108), (
            f"{density}/{name}: expected {side_108}x{side_108}, got {w}x{h}"
        )


def test_android_anydpi_xml_references():
    anydpi = os.path.join(ROOT, "android/app/src/main/res/mipmap-anydpi-v26")
    for xml_name in ("ic_launcher.xml", "ic_launcher_round.xml"):
        tree = ET.parse(os.path.join(anydpi, xml_name))
        root = tree.getroot()
        drawables = {child.get("{http://schemas.android.com/apk/res/android}drawable")
                     for child in root}
        assert "@mipmap/ic_launcher_background" in drawables, xml_name
        assert "@mipmap/ic_launcher_foreground" in drawables, xml_name
        assert "@mipmap/ic_launcher_monochrome" in drawables, xml_name


def test_android_manifest_icon_attributes():
    path = os.path.join(ROOT, "android/app/src/main/AndroidManifest.xml")
    tree = ET.parse(path)
    ns = "http://schemas.android.com/apk/res/android"
    app = tree.getroot().find("application")
    assert app is not None
    assert app.get(f"{{{ns}}}icon") == "@mipmap/ic_launcher"
    assert app.get(f"{{{ns}}}roundIcon") == "@mipmap/ic_launcher_round"


# ---------------------------------------------------------------------------
# Web
# ---------------------------------------------------------------------------

def test_web_icon_png():
    p = os.path.join(ROOT, "web/app/icon.png")
    w, h, _, _ = _png_ihdr(p)
    assert (w, h) == (512, 512), f"expected 512x512, got {w}x{h}"


def test_web_apple_icon():
    p = os.path.join(ROOT, "web/app/apple-icon.png")
    w, h, _, ct = _png_ihdr(p)
    assert (w, h) == (180, 180), f"expected 180x180, got {w}x{h}"
    assert ct == 2, f"expected colour type 2 (RGB), got {ct}"


def test_web_opengraph_image():
    p = os.path.join(ROOT, "web/app/opengraph-image.png")
    w, h, _, _ = _png_ihdr(p)
    assert (w, h) == (1200, 630), f"expected 1200x630, got {w}x{h}"


def test_web_twitter_image():
    p = os.path.join(ROOT, "web/app/twitter-image.png")
    w, h, _, _ = _png_ihdr(p)
    assert (w, h) == (1200, 630), f"expected 1200x630, got {w}x{h}"


def test_web_favicon_ico():
    p = os.path.join(ROOT, "web/app/favicon.ico")
    magic = _ico_magic(p)
    assert magic == b"\x00\x00\x01\x00", f"unexpected ICO magic: {magic!r}"


def test_old_svgs_deleted():
    assert not os.path.exists(os.path.join(ROOT, "web/app/icon.svg")), \
        "web/app/icon.svg should have been deleted"
    assert not os.path.exists(os.path.join(ROOT, "ios/art/app-icon.svg")), \
        "ios/art/app-icon.svg should have been deleted"


def test_layout_tsx_metadata():
    p = os.path.join(ROOT, "web/app/layout.tsx")
    text = open(p).read()
    assert "heard-voices.vercel.app" in text, "metadataBase URL missing"
    assert "summary_large_image" in text, "twitter card type missing"
