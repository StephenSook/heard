"""iOS App Store readiness checks -- standard library only."""
import json
import plistlib
import struct
import subprocess
import os
from pathlib import Path

import pytest

REPO = Path(__file__).parent.parent
IOS = REPO / "ios"
ASSETS = IOS / "Heard" / "Assets.xcassets"
APPICONSET = ASSETS / "AppIcon.appiconset"
PNG = APPICONSET / "AppIcon-1024.png"
APPICONSET_CONTENTS = APPICONSET / "Contents.json"
PROJECT_YML = IOS / "project.yml"
COLORSET = ASSETS / "LaunchBackground.colorset" / "Contents.json"
APP = IOS / "build" / "dd" / "Build" / "Products" / "Debug-iphonesimulator" / "Heard.app"
PRIVACY_MANIFEST = IOS / "Heard" / "PrivacyInfo.xcprivacy"
CONTENT_VIEW = IOS / "Heard" / "ContentView.swift"
FIRST_RUN_VIEW = IOS / "Heard" / "FirstRunView.swift"


def _png_ihdr(path: Path):
    """Return (width, height, bit_depth, color_type) from a PNG IHDR chunk."""
    with open(path, "rb") as f:
        f.read(8)   # PNG signature
        f.read(4)   # IHDR length
        f.read(4)   # 'IHDR'
        data = f.read(13)
    w, h = struct.unpack(">II", data[:8])
    bit_depth = data[8]
    color_type = data[9]
    return w, h, bit_depth, color_type


# ---------------------------------------------------------------------------
# App icon PNG checks
# ---------------------------------------------------------------------------

def test_appicon_png_dimensions():
    w, h, _, _ = _png_ihdr(PNG)
    assert w == 1024
    assert h == 1024


def test_appicon_png_rgb_no_alpha():
    _, _, bit_depth, color_type = _png_ihdr(PNG)
    assert bit_depth == 8
    assert color_type == 2  # RGB, no alpha


def test_appiconset_contents_names_png():
    data = json.loads(APPICONSET_CONTENTS.read_text())
    filenames = [img.get("filename") for img in data.get("images", [])]
    assert "AppIcon-1024.png" in filenames


def test_project_yml_appicon_name():
    text = PROJECT_YML.read_text()
    assert "ASSETCATALOG_COMPILER_APPICON_NAME: AppIcon" in text


# ---------------------------------------------------------------------------
# Built app checks (require a prior xcodebuild invocation)
# ---------------------------------------------------------------------------

@pytest.mark.ios_build
def test_built_app_has_assets_car():
    car = APP / "Assets.car"
    assert car.exists(), f"Assets.car not found at {car}"


@pytest.mark.ios_build
def test_built_info_plist_has_cfbundleicons():
    plist = APP / "Info.plist"
    assert plist.exists(), f"Info.plist not found at {plist}"
    result = subprocess.run(
        ["plutil", "-p", str(plist)],
        capture_output=True, text=True, check=True,
    )
    assert "CFBundleIcons" in result.stdout


# ---------------------------------------------------------------------------
# Launch screen checks
# ---------------------------------------------------------------------------

def test_project_yml_launch_screen():
    text = PROJECT_YML.read_text()
    assert "UILaunchScreen" in text
    assert "UIColorName" in text
    assert "LaunchBackground" in text


def test_launch_colorset_exists():
    assert COLORSET.exists(), f"LaunchBackground colorset not found at {COLORSET}"


def test_launch_colorset_colour_values():
    data = json.loads(COLORSET.read_text())
    colors = data.get("colors", [])
    assert len(colors) >= 1
    comp = colors[0]["color"]["components"]
    # 0x11 / 0xff = 0.06667 -- accept both hex strings and float strings
    for key in ("red", "green", "blue"):
        val = comp[key]
        if isinstance(val, str) and val.startswith("0x"):
            assert int(val, 16) == 0x11, f"{key} should be 0x11, got {val}"
        else:
            fval = float(val)
            assert abs(fval - 0x11 / 255.0) < 0.01, f"{key} should be ~0.067, got {fval}"


@pytest.mark.ios_build
def test_built_info_plist_has_uilaunchscreen():
    plist = APP / "Info.plist"
    assert plist.exists(), f"Info.plist not found at {plist}"
    result = subprocess.run(
        ["plutil", "-p", str(plist)],
        capture_output=True, text=True, check=True,
    )
    assert "UILaunchScreen" in result.stdout


# ---------------------------------------------------------------------------
# Privacy manifest (PrivacyInfo.xcprivacy) checks
# ---------------------------------------------------------------------------

def test_privacy_manifest_exists():
    assert PRIVACY_MANIFEST.exists(), f"PrivacyInfo.xcprivacy not found at {PRIVACY_MANIFEST}"


def test_privacy_manifest_is_a_valid_plist():
    # plistlib parses the same XML plist format plutil -lint checks, and
    # runs on the Linux CI runner too.
    with open(PRIVACY_MANIFEST, "rb") as f:
        data = plistlib.load(f)
    assert isinstance(data, dict)


def test_privacy_manifest_tracking_false():
    with open(PRIVACY_MANIFEST, "rb") as f:
        data = plistlib.load(f)
    assert data["NSPrivacyTracking"] is False
    assert data["NSPrivacyTrackingDomains"] == []


def test_privacy_manifest_userdefaults_ca92():
    text = PRIVACY_MANIFEST.read_text()
    assert "NSPrivacyAccessedAPICategoryUserDefaults" in text
    assert "CA92.1" in text


def test_project_yml_no_exempt_encryption():
    text = PROJECT_YML.read_text()
    assert "ITSAppUsesNonExemptEncryption: false" in text


@pytest.mark.ios_build
def test_built_info_plist_no_exempt_encryption():
    plist = APP / "Info.plist"
    assert plist.exists(), f"Info.plist not found at {plist}"
    result = subprocess.run(
        ["plutil", "-p", str(plist)],
        capture_output=True, text=True, check=True,
    )
    assert "ITSAppUsesNonExemptEncryption" in result.stdout
    # plutil -p renders false as 0
    lines = result.stdout.splitlines()
    for line in lines:
        if "ITSAppUsesNonExemptEncryption" in line:
            assert "=> 0" in line or "false" in line.lower(), f"Expected false, got: {line}"
            break


@pytest.mark.ios_build
def test_built_info_plist_bundle_version():
    plist = APP / "Info.plist"
    assert plist.exists(), f"Info.plist not found at {plist}"
    result = subprocess.run(
        ["plutil", "-p", str(plist)],
        capture_output=True, text=True, check=True,
    )
    # The built app carries the build number project.yml sets (3 since the
    # App Review resubmission of 2026-12-10; uploads 1 and 2 were earlier builds).
    import re
    m = re.search(r'CURRENT_PROJECT_VERSION:\s*"(\d+)"', PROJECT_YML.read_text())
    assert m, "CURRENT_PROJECT_VERSION not found in project.yml"
    expected = m.group(1)
    assert int(expected) >= 3, f"project.yml build number went backwards: {expected}"
    lines = result.stdout.splitlines()
    for line in lines:
        if "CFBundleVersion" in line:
            assert f'"{expected}"' in line, f"Expected CFBundleVersion {expected}, got: {line}"
            break
    else:
        raise AssertionError("CFBundleVersion not found in Info.plist")


@pytest.mark.ios_build
def test_built_app_has_privacy_manifest():
    privacy = APP / "PrivacyInfo.xcprivacy"
    assert privacy.exists(), f"PrivacyInfo.xcprivacy not found in .app bundle at {privacy}"


# ---------------------------------------------------------------------------
# Consent UI checks
# ---------------------------------------------------------------------------

def test_content_view_has_withdraw_consent():
    text = CONTENT_VIEW.read_text()
    assert "Withdraw consent" in text


def test_content_view_withdraw_sets_agreed_key():
    text = CONTENT_VIEW.read_text()
    assert "heard.agreed.v1" in text


def test_first_run_view_has_youtube_api_sentence():
    text = FIRST_RUN_VIEW.read_text()
    assert "Heard uses YouTube API Services." in text


def test_first_run_view_still_names_openrouter():
    text = FIRST_RUN_VIEW.read_text()
    assert "OpenRouter" in text


def test_first_run_view_still_names_ibm_granite():
    text = FIRST_RUN_VIEW.read_text()
    assert "IBM Granite" in text
