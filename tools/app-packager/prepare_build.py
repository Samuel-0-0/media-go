#!/usr/bin/env python3
"""Prepare customized platform build workspaces for MediaGo App Packager.

This script renders the desktop (Tauri v2 for Windows/macOS) and mobile
(native Android Kotlin WebView / iOS SwiftUI WKWebView) templates with user-
provided server URL, app name, bundle identifier, version, TLS settings, and
application icons. Both GitHub Actions and local builds share this script.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

TOOL_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOL_DIR.parent.parent
TEMPLATES_DIR = TOOL_DIR / "templates"
VALID_PLATFORMS = ("windows", "macos", "android", "ios")
USER_AGENT = "MediaGo-App-Packager/1.0"


def read_repo_version() -> str:
    version_file = REPO_ROOT / "VERSION"
    if version_file.is_file():
        raw = version_file.read_text(encoding="utf-8").strip()
        if re.match(r"^\d+\.\d+\.\d+$", raw):
            return raw
    return "1.0.0"


def normalize_server_url(raw_url: str) -> str:
    url = raw_url.strip()
    if not url:
        raise ValueError("server_url cannot be empty")
    if "://" not in url:
        url = "https://" + url
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError(f"Invalid server_url: {raw_url!r} (expected http:// or https:// URL)")
    return url.rstrip("/")


def extract_host(server_url: str) -> str:
    parsed = urllib.parse.urlparse(server_url)
    return (parsed.hostname or "").strip().lower()


def validate_app_id(app_id: str) -> str:
    cleaned = app_id.strip()
    if not re.match(r"^[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z][A-Za-z0-9_]*)+$", cleaned):
        raise ValueError(
            f"Invalid app_id: {app_id!r}. Use reverse-DNS format like 'com.mediago.client'."
        )
    return cleaned


def validate_version(version: str) -> str:
    cleaned = version.strip()
    if not cleaned:
        return read_repo_version()
    if not re.match(r"^\d+\.\d+\.\d+$", cleaned):
        raise ValueError(f"Invalid app_version: {version!r}. Expected SemVer X.Y.Z.")
    return cleaned


def version_to_android_code(version: str) -> int:
    major, minor, patch = (int(part) for part in version.split("."))
    return max(1, major * 10000 + minor * 100 + patch)


def slugify_identifier(name: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9]+", "-", name.strip()).strip("-").lower()
    return slug or "mediago-client"


def parse_platforms(raw: str | list[str]) -> list[str]:
    if isinstance(raw, list):
        items = [str(p).strip().lower() for p in raw if str(p).strip()]
    else:
        items = [p.strip().lower() for p in raw.split(",") if p.strip()]
    if not items or "all" in items:
        return list(VALID_PLATFORMS)
    invalid = [p for p in items if p not in VALID_PLATFORMS]
    if invalid:
        raise ValueError(f"Unsupported platforms: {', '.join(invalid)}. Valid: {', '.join(VALID_PLATFORMS)}")
    deduped: list[str] = []
    for item in items:
        if item not in deduped:
            deduped.append(item)
    return deduped


def load_config(config_path: Path | None) -> dict[str, Any]:
    defaults: dict[str, Any] = {
        "app_name": "MediaGo",
        "app_id": "com.mediago.client",
        "app_version": "",
        "server_url": "https://192.168.88.27",
        "allow_insecure_tls": True,
        "allow_runtime_url_switch": True,
        "icon": str(REPO_ROOT / "logo.png"),
        "platforms": list(VALID_PLATFORMS),
        "desktop": {
            "width": 1280,
            "height": 800,
            "min_width": 960,
            "min_height": 640,
            "resizable": True,
            "fullscreen": False,
            "enable_tray": True,
        },
        "mobile": {
            "android_keep_audio_alive": True,
            "android_fullscreen_video": True,
            "ios_allows_inline_media": True,
            "ios_background_audio": True,
        },
    }
    if config_path and config_path.is_file():
        loaded = json.loads(config_path.read_text(encoding="utf-8"))
        for key, value in loaded.items():
            if isinstance(value, dict) and isinstance(defaults.get(key), dict):
                defaults[key].update(value)
            else:
                defaults[key] = value
    return defaults


def resolve_icon_source(icon_spec: str, config_dir: Path, work_dir: Path) -> Path:
    spec = (icon_spec or "").strip()
    if spec.startswith(("http://", "https://")):
        dest = work_dir / "_source_icon.png"
        req = urllib.request.Request(spec, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=30) as resp:
            dest.write_bytes(resp.read())
        return dest

    candidates: list[Path] = []
    if spec:
        p = Path(spec)
        if p.is_absolute():
            candidates.append(p)
        else:
            candidates.append((config_dir / p).resolve())
            candidates.append((REPO_ROOT / p).resolve())
            candidates.append((TOOL_DIR / p).resolve())
    candidates.append(REPO_ROOT / "logo.png")

    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(f"Icon file not found (tried: {', '.join(str(c) for c in candidates)})")


def _try_import_pil():
    try:
        from PIL import Image  # type: ignore

        return Image
    except Exception:
        return None


def _write_png_resized(src_png: Path, dst_png: Path, size: int) -> None:
    dst_png.parent.mkdir(parents=True, exist_ok=True)
    Image = _try_import_pil()
    if Image is not None:
        with Image.open(src_png) as img:
            rgba = img.convert("RGBA")
            resized = rgba.resize((size, size), Image.Resampling.LANCZOS)
            resized.save(dst_png, format="PNG")
            return
    shutil.copy2(src_png, dst_png)


def _write_ico(src_png: Path, dst_ico: Path) -> None:
    dst_ico.parent.mkdir(parents=True, exist_ok=True)
    Image = _try_import_pil()
    if Image is not None:
        with Image.open(src_png) as img:
            rgba = img.convert("RGBA")
            rgba.save(
                dst_ico,
                format="ICO",
                sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
            )
            return
    # Minimal single-PNG ICO wrapper fallback (valid on Windows Vista+)
    png_bytes = src_png.read_bytes()
    header = struct.pack("<HHH", 0, 1, 1)
    entry = struct.pack("<BBBBHHII", 0, 0, 0, 0, 1, 32, len(png_bytes), 6 + 16)
    dst_ico.write_bytes(header + entry + png_bytes)


def _write_icns(src_png: Path, dst_icns: Path) -> None:
    dst_icns.parent.mkdir(parents=True, exist_ok=True)
    if sys.platform == "darwin" and shutil.which("iconutil"):
        iconset_dir = dst_icns.parent / "_tmp.iconset"
        if iconset_dir.exists():
            shutil.rmtree(iconset_dir)
        iconset_dir.mkdir(parents=True, exist_ok=True)
        for sz in (16, 32, 128, 256, 512):
            _write_png_resized(src_png, iconset_dir / f"icon_{sz}x{sz}.png", sz)
            _write_png_resized(src_png, iconset_dir / f"icon_{sz}x{sz}@2x.png", sz * 2)
        subprocess.run(
            ["iconutil", "-c", "icns", str(iconset_dir), "-o", str(dst_icns)],
            check=True,
        )
        shutil.rmtree(iconset_dir, ignore_errors=True)
        return
    Image = _try_import_pil()
    if Image is not None:
        with Image.open(src_png) as img:
            rgba = img.convert("RGBA").resize((512, 512), Image.Resampling.LANCZOS)
            try:
                rgba.save(dst_icns, format="ICNS")
                return
            except Exception:
                pass
    shutil.copy2(src_png, dst_icns)


def render_text_tree(root: Path, replacements: dict[str, str]) -> None:
    text_exts = {
        ".json", ".toml", ".rs", ".html", ".css", ".js", ".kt", ".kts",
        ".xml", ".properties", ".swift", ".plist", ".yml", ".yaml", ".md",
    }
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        if path.suffix.lower() not in text_exts:
            continue
        original = path.read_text(encoding="utf-8")
        updated = original
        for key, value in replacements.items():
            updated = updated.replace(f"{{{{{key}}}}}", value)
        if updated != original:
            path.write_text(updated, encoding="utf-8", newline="\n")


def xml_escape(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&apos;")
    )


def json_escape(text: str) -> str:
    return json.dumps(text, ensure_ascii=False)[1:-1]


def prepare_desktop(cfg: dict[str, Any], icon_src: Path, work_dir: Path) -> Path:
    dest = work_dir / "desktop-tauri"
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(TEMPLATES_DIR / "desktop-tauri", dest)

    desktop = cfg["desktop"]
    browser_args = ["--autoplay-policy=no-user-gesture-required"]
    if cfg["allow_insecure_tls"]:
        browser_args.append("--ignore-certificate-errors")

    replacements = {
        "APP_NAME": cfg["app_name"],
        "APP_NAME_JSON": json_escape(cfg["app_name"]),
        "APP_SLUG": slugify_identifier(cfg["app_name"]),
        "APP_ID": cfg["app_id"],
        "APP_VERSION": cfg["app_version"],
        "SERVER_URL": cfg["server_url"],
        "SERVER_URL_JSON": json_escape(cfg["server_url"]),
        "SERVER_HOST": extract_host(cfg["server_url"]),
        "ALLOW_INSECURE_TLS_BOOL": "true" if cfg["allow_insecure_tls"] else "false",
        "ALLOW_RUNTIME_URL_SWITCH_BOOL": "true" if cfg["allow_runtime_url_switch"] else "false",
        "WINDOW_WIDTH": str(int(desktop["width"])),
        "WINDOW_HEIGHT": str(int(desktop["height"])),
        "WINDOW_MIN_WIDTH": str(int(desktop["min_width"])),
        "WINDOW_MIN_HEIGHT": str(int(desktop["min_height"])),
        "WINDOW_RESIZABLE_BOOL": "true" if desktop["resizable"] else "false",
        "WINDOW_FULLSCREEN_BOOL": "true" if desktop["fullscreen"] else "false",
        "ENABLE_TRAY_BOOL": "true" if desktop["enable_tray"] else "false",
        "WEBVIEW2_BROWSER_ARGS_JSON": json_escape(" ".join(browser_args)),
    }
    render_text_tree(dest, replacements)

    icons_dir = dest / "src-tauri" / "icons"
    icons_dir.mkdir(parents=True, exist_ok=True)
    _write_png_resized(icon_src, icons_dir / "32x32.png", 32)
    _write_png_resized(icon_src, icons_dir / "128x128.png", 128)
    _write_png_resized(icon_src, icons_dir / "128x128@2x.png", 256)
    _write_png_resized(icon_src, icons_dir / "icon.png", 512)
    _write_ico(icon_src, icons_dir / "icon.ico")
    _write_icns(icon_src, icons_dir / "icon.icns")
    return dest


def prepare_android(cfg: dict[str, Any], icon_src: Path, work_dir: Path) -> Path:
    dest = work_dir / "android-webview"
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(TEMPLATES_DIR / "android-webview", dest)

    mobile = cfg["mobile"]
    replacements = {
        "APP_NAME": cfg["app_name"],
        "APP_NAME_XML": xml_escape(cfg["app_name"]),
        "APP_NAME_JSON": json_escape(cfg["app_name"]),
        "APP_ID": cfg["app_id"],
        "APP_VERSION": cfg["app_version"],
        "ANDROID_VERSION_CODE": str(version_to_android_code(cfg["app_version"])),
        "SERVER_URL": cfg["server_url"],
        "SERVER_URL_JSON": json_escape(cfg["server_url"]),
        "SERVER_HOST": extract_host(cfg["server_url"]),
        "ALLOW_INSECURE_TLS_BOOL": "true" if cfg["allow_insecure_tls"] else "false",
        "ALLOW_RUNTIME_URL_SWITCH_BOOL": "true" if cfg["allow_runtime_url_switch"] else "false",
        "ANDROID_KEEP_AUDIO_ALIVE_BOOL": "true" if mobile["android_keep_audio_alive"] else "false",
        "ANDROID_FULLSCREEN_VIDEO_BOOL": "true" if mobile["android_fullscreen_video"] else "false",
    }
    render_text_tree(dest, replacements)

    # Relocate Kotlin source directory to match custom app_id cleanly
    src_pkg_dir = dest / "app" / "src" / "main" / "java" / "com" / "mediago" / "client"
    dst_pkg_dir = dest / "app" / "src" / "main" / "java" / Path(*cfg["app_id"].split("."))
    if src_pkg_dir.resolve() != dst_pkg_dir.resolve():
        dst_pkg_dir.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src_pkg_dir), str(dst_pkg_dir))
        # Clean up empty parent directories under java/
        java_root = dest / "app" / "src" / "main" / "java"
        for parent in [src_pkg_dir.parent, src_pkg_dir.parent.parent]:
            if parent != java_root and parent.exists():
                try:
                    parent.rmdir()
                except OSError:
                    pass

    res_dir = dest / "app" / "src" / "main" / "res"
    for bucket, sz in (
        ("mipmap-mdpi", 48),
        ("mipmap-hdpi", 72),
        ("mipmap-xhdpi", 96),
        ("mipmap-xxhdpi", 144),
        ("mipmap-xxxhdpi", 192),
    ):
        _write_png_resized(icon_src, res_dir / bucket / "ic_launcher.png", sz)
        _write_png_resized(icon_src, res_dir / bucket / "ic_launcher_round.png", sz)
    return dest


def prepare_ios(cfg: dict[str, Any], icon_src: Path, work_dir: Path) -> Path:
    dest = work_dir / "ios-webview"
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(TEMPLATES_DIR / "ios-webview", dest)

    mobile = cfg["mobile"]
    target_name = re.sub(r"[^A-Za-z0-9]", "", cfg["app_name"]) or "MediaGoClient"
    replacements = {
        "APP_NAME": cfg["app_name"],
        "APP_NAME_XML": xml_escape(cfg["app_name"]),
        "APP_NAME_JSON": json_escape(cfg["app_name"]),
        "IOS_TARGET_NAME": target_name,
        "APP_ID": cfg["app_id"],
        "APP_VERSION": cfg["app_version"],
        "IOS_BUILD_NUMBER": str(version_to_android_code(cfg["app_version"])),
        "SERVER_URL": cfg["server_url"],
        "SERVER_URL_JSON": json_escape(cfg["server_url"]),
        "SERVER_HOST": extract_host(cfg["server_url"]),
        "ALLOW_INSECURE_TLS_BOOL": "true" if cfg["allow_insecure_tls"] else "false",
        "ALLOW_RUNTIME_URL_SWITCH_BOOL": "true" if cfg["allow_runtime_url_switch"] else "false",
        "IOS_ALLOWS_INLINE_MEDIA_BOOL": "true" if mobile["ios_allows_inline_media"] else "false",
        "IOS_BACKGROUND_AUDIO_BOOL": "true" if mobile["ios_background_audio"] else "false",
    }
    render_text_tree(dest, replacements)

    iconset_dir = dest / "Assets.xcassets" / "AppIcon.appiconset"
    iconset_dir.mkdir(parents=True, exist_ok=True)
    _write_png_resized(icon_src, iconset_dir / "AppIcon-1024.png", 1024)
    (dest / "Assets.xcassets" / "Contents.json").write_text(
        json.dumps({"info": {"author": "xcode", "version": 1}}, indent=2) + "\n",
        encoding="utf-8",
    )
    (iconset_dir / "Contents.json").write_text(
        json.dumps(
            {
                "images": [
                    {
                        "filename": "AppIcon-1024.png",
                        "idiom": "universal",
                        "platform": "ios",
                        "size": "1024x1024",
                    }
                ],
                "info": {"author": "xcode", "version": 1},
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return dest


def parse_bool_flag(raw: str | None) -> bool | None:
    if raw is None:
        return None
    val = raw.strip().lower()
    if val in ("1", "true", "yes", "y", "on"):
        return True
    if val in ("0", "false", "no", "n", "off"):
        return False
    raise ValueError(f"Invalid boolean value: {raw!r}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Render platform build projects for MediaGo App Packager.")
    parser.add_argument("--config", type=Path, help="Path to packager.config.json")
    parser.add_argument("--work-dir", type=Path, required=True, help="Output staging workspace directory")
    parser.add_argument("--url", help="MediaGo server URL (e.g. https://192.168.88.27)")
    parser.add_argument("--name", help="Display name of the packaged application")
    parser.add_argument("--app-id", help="Reverse-DNS app identifier (e.g. com.mediago.client)")
    parser.add_argument("--version", help="App version (SemVer X.Y.Z)")
    parser.add_argument("--icon", help="Path or HTTPS URL to PNG icon")
    parser.add_argument("--platforms", help="Comma-separated platforms: windows,macos,android,ios")
    parser.add_argument("--allow-insecure-tls", help="true/false: allow self-signed HTTPS for server host")
    parser.add_argument("--allow-runtime-url-switch", help="true/false: allow switching server URL inside app")
    parser.add_argument("--width", type=int, help="Desktop initial window width")
    parser.add_argument("--height", type=int, help="Desktop initial window height")
    parser.add_argument("--enable-tray", help="true/false: enable desktop system tray icon")
    return parser


def prepare_all(args: argparse.Namespace) -> dict[str, Any]:
    cfg_path = args.config.resolve() if args.config else None
    cfg = load_config(cfg_path)

    if args.url:
        cfg["server_url"] = args.url
    if args.name:
        cfg["app_name"] = args.name
    if args.app_id:
        cfg["app_id"] = args.app_id
    if args.version:
        cfg["app_version"] = args.version
    if args.icon:
        cfg["icon"] = args.icon
    if args.platforms:
        cfg["platforms"] = parse_platforms(args.platforms)
    else:
        cfg["platforms"] = parse_platforms(cfg["platforms"])

    tls_override = parse_bool_flag(args.allow_insecure_tls)
    if tls_override is not None:
        cfg["allow_insecure_tls"] = tls_override
    switch_override = parse_bool_flag(args.allow_runtime_url_switch)
    if switch_override is not None:
        cfg["allow_runtime_url_switch"] = switch_override
    tray_override = parse_bool_flag(args.enable_tray)
    if tray_override is not None:
        cfg["desktop"]["enable_tray"] = tray_override
    if args.width:
        cfg["desktop"]["width"] = args.width
    if args.height:
        cfg["desktop"]["height"] = args.height

    cfg["server_url"] = normalize_server_url(cfg["server_url"])
    cfg["app_name"] = cfg["app_name"].strip() or "MediaGo"
    cfg["app_id"] = validate_app_id(cfg["app_id"])
    cfg["app_version"] = validate_version(cfg["app_version"])

    work_dir = args.work_dir.resolve()
    work_dir.mkdir(parents=True, exist_ok=True)
    config_dir = cfg_path.parent if cfg_path else TOOL_DIR
    icon_src = resolve_icon_source(cfg["icon"], config_dir, work_dir)

    generated: dict[str, str] = {}
    platforms = cfg["platforms"]
    if "windows" in platforms or "macos" in platforms:
        generated["desktop"] = str(prepare_desktop(cfg, icon_src, work_dir))
    if "android" in platforms:
        generated["android"] = str(prepare_android(cfg, icon_src, work_dir))
    if "ios" in platforms:
        generated["ios"] = str(prepare_ios(cfg, icon_src, work_dir))

    manifest = {
        "app_name": cfg["app_name"],
        "app_slug": slugify_identifier(cfg["app_name"]),
        "app_id": cfg["app_id"],
        "app_version": cfg["app_version"],
        "server_url": cfg["server_url"],
        "server_host": extract_host(cfg["server_url"]),
        "allow_insecure_tls": cfg["allow_insecure_tls"],
        "allow_runtime_url_switch": cfg["allow_runtime_url_switch"],
        "platforms": platforms,
        "generated": generated,
    }
    (work_dir / "build-manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return manifest


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    manifest = prepare_all(args)
    print(json.dumps(manifest, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
