"""The Vercel CLI reads .vercelignore with gitignore rules: a pattern with no
slash except a trailing one (for example "ios/") matches a folder of that name
at any depth. A bare "ios/" once dropped web/app/get/ios from the upload, so
the live route answered 404. Unanchored folder patterns must not match any
web route folder."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _unanchored_dir_patterns():
    out = []
    for line in (ROOT / ".vercelignore").read_text().splitlines():
        p = line.strip()
        if not p or p.startswith("#") or p.startswith("!"):
            continue
        body = p.rstrip("/")
        if "/" in body or any(c in body for c in "*?["):
            continue  # anchored or a glob: not this check
        out.append(body)
    return out


def test_no_unanchored_pattern_drops_a_web_route_folder():
    route_dirs = {d.name for d in (ROOT / "web" / "app").rglob("*") if d.is_dir()}
    clashes = sorted(set(_unanchored_dir_patterns()) & route_dirs)
    assert clashes == [], f"unanchored .vercelignore patterns hide web routes: {clashes}"


def test_native_app_folders_stay_out_of_the_upload():
    lines = [l.strip() for l in (ROOT / ".vercelignore").read_text().splitlines()]
    assert "/ios/" in lines
    assert "/android/" in lines


def test_the_check_sees_the_old_bug():
    route_dirs = {d.name for d in (ROOT / "web" / "app").rglob("*") if d.is_dir()}
    assert "ios" in route_dirs  # web/app/get/ios exists, so a bare "ios/" would clash
