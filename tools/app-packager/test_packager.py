#!/usr/bin/env python3
"""Unit and integration tests for tools/app-packager."""

from __future__ import annotations

import json
import plistlib
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOL_DIR))

import pack  # noqa: F401
import prepare_build


class AppPackagerTests(unittest.TestCase):
    def test_url_and_host_normalization(self) -> None:
        self.assertEqual(prepare_build.normalize_server_url("192.168.88.27/"), "https://192.168.88.27")
        self.assertEqual(prepare_build.normalize_server_url("http://10.0.0.5:8080/"), "http://10.0.0.5:8080")
        self.assertEqual(prepare_build.extract_host("https://192.168.88.27:8443/app"), "192.168.88.27")
        with self.assertRaises(ValueError):
            prepare_build.normalize_server_url("ftp://example.com")

    def test_app_id_and_platforms_validation(self) -> None:
        self.assertEqual(prepare_build.validate_app_id("com.home.mediago"), "com.home.mediago")
        with self.assertRaises(ValueError):
            prepare_build.validate_app_id("invalidappid")
        self.assertEqual(
            prepare_build.parse_platforms("windows, android, ios"),
            ["windows", "android", "ios"],
        )
        self.assertEqual(
            prepare_build.parse_platforms("all"),
            ["windows", "macos", "android", "ios"],
        )
        with self.assertRaises(ValueError):
            prepare_build.parse_platforms("windows,symbian")

    def test_prepare_all_four_platforms_no_unreplaced_placeholders(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            work_dir = Path(tmp) / "staged"
            parser = prepare_build.build_parser()
            args = parser.parse_args(
                [
                    "--work-dir",
                    str(work_dir),
                    "--url",
                    "https://192.168.88.27",
                    "--name",
                    "My MediaGo",
                    "--app-id",
                    "com.custom.mediago",
                    "--version",
                    "2.62.106",
                    "--platforms",
                    "windows,macos,android,ios",
                    "--allow-insecure-tls",
                    "true",
                    "--allow-runtime-url-switch",
                    "true",
                ]
            )
            manifest = prepare_build.prepare_all(args)
            self.assertEqual(manifest["server_url"], "https://192.168.88.27")
            self.assertEqual(manifest["server_host"], "192.168.88.27")
            self.assertEqual(manifest["app_id"], "com.custom.mediago")

            # Verify zero unreplaced {{PLACEHOLDER}} tokens across all rendered text files
            for p in work_dir.rglob("*"):
                if p.is_file() and p.suffix.lower() in {
                    ".json", ".toml", ".rs", ".html", ".kt", ".kts", ".xml", ".swift", ".plist", ".yml"
                }:
                    content = p.read_text(encoding="utf-8")
                    self.assertNotIn("{{", content, f"Unreplaced placeholder in {p}")
                    self.assertNotIn("}}", content, f"Unreplaced placeholder in {p}")

            # Validate Desktop Tauri JSON & icons
            tauri_conf = json.loads((work_dir / "desktop-tauri/src-tauri/tauri.conf.json").read_text(encoding="utf-8"))
            self.assertEqual(tauri_conf["productName"], "My MediaGo")
            self.assertEqual(tauri_conf["identifier"], "com.custom.mediago")
            self.assertEqual(tauri_conf["build"]["frontendDist"], "../web")
            web_index = work_dir / "desktop-tauri/web/index.html"
            self.assertTrue(web_index.is_file(), "desktop-tauri/web/index.html must exist for Tauri frontendDist")
            self.assertIn("https://192.168.88.27", web_index.read_text(encoding="utf-8"))
            self.assertIn("--ignore-certificate-errors", tauri_conf["app"]["windows"][0]["additionalBrowserArgs"])
            self.assertTrue((work_dir / "desktop-tauri/src-tauri/icons/icon.ico").is_file())
            self.assertTrue((work_dir / "desktop-tauri/src-tauri/icons/icon.icns").is_file())

            # Validate Android relocated package path, XML & mipmaps
            android_cfg = work_dir / "android-webview/app/src/main/java/com/custom/mediago/AppConfig.kt"
            self.assertTrue(android_cfg.is_file())
            self.assertIn('DEFAULT_SERVER_URL: String = "https://192.168.88.27"', android_cfg.read_text(encoding="utf-8"))
            ET.parse(work_dir / "android-webview/app/src/main/AndroidManifest.xml")
            ET.parse(work_dir / "android-webview/app/src/main/res/values/strings.xml")
            self.assertTrue((work_dir / "android-webview/app/src/main/res/mipmap-xxxhdpi/ic_launcher.png").is_file())

            # Validate iOS Info.plist, rendered XcodeGen project.yml & AppIcon
            with (work_dir / "ios-webview/Sources/Info.plist").open("rb") as fh:
                plist_data = plistlib.load(fh)
            self.assertEqual(plist_data["CFBundleDisplayName"], "My MediaGo")
            self.assertIn("audio", plist_data["UIBackgroundModes"])
            self.assertTrue((work_dir / "ios-webview/Assets.xcassets/AppIcon.appiconset/AppIcon-1024.png").is_file())
            try:
                import yaml

                proj_yml = yaml.safe_load((work_dir / "ios-webview/project.yml").read_text(encoding="utf-8"))
                self.assertEqual(proj_yml["name"], "MyMediaGo")
                wf_yml = yaml.safe_load((prepare_build.REPO_ROOT / ".github/workflows/app-packager.yml").read_text(encoding="utf-8"))
                self.assertIn("build-windows", wf_yml["jobs"])
                self.assertIn("build-macos", wf_yml["jobs"])
                self.assertIn("build-android", wf_yml["jobs"])
                self.assertIn("build-ios", wf_yml["jobs"])
            except ImportError:
                pass

    def test_cloud_cli_dry_run(self) -> None:
        res = subprocess.run(
            [
                sys.executable,
                str(TOOL_DIR / "pack.py"),
                "cloud",
                "--repo",
                "demo/media-go",
                "--branch",
                "main",
                "--token",
                "test-token",
                "--url",
                "https://192.168.88.27",
                "--name",
                "MediaGo",
                "--platforms",
                "windows,android,macos,ios",
                "--dry-run",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("https://192.168.88.27", res.stdout)
        self.assertIn("windows,android,macos,ios", res.stdout)



    def test_repo_slug_normalization(self) -> None:
        self.assertEqual(pack.normalize_repo_slug("Samuel-0-0/media-go"), "Samuel-0-0/media-go")
        self.assertEqual(pack.normalize_repo_slug("https://github.com/Samuel-0-0/media-go"), "Samuel-0-0/media-go")
        self.assertEqual(pack.normalize_repo_slug("https://github.com/Samuel-0-0/media-go.git/"), "Samuel-0-0/media-go")
        self.assertEqual(pack.normalize_repo_slug("git@github.com:Samuel-0-0/media-go.git"), "Samuel-0-0/media-go")
        with self.assertRaises(ValueError):
            pack.normalize_repo_slug("not-a-valid-repo")



    def test_cross_host_redirect_strips_authorization_header(self) -> None:
        import urllib.request

        handler = pack._StripAuthRedirectHandler()
        orig = urllib.request.Request(
            "https://api.github.com/repos/demo/media-go/actions/artifacts/1/zip",
            headers={"Authorization": "Bearer secret-token", "User-Agent": "test"},
        )
        redirected = handler.redirect_request(
            orig,
            None,
            302,
            "Found",
            {},
            "https://pipelinesghubeus1.actions.githubusercontent.com/blob?sig=abc",
        )
        self.assertIsNotNone(redirected)
        self.assertIsNone(redirected.get_header("Authorization"))
        self.assertNotIn("Authorization", redirected.unredirected_hdrs)


if __name__ == "__main__":
    unittest.main()
