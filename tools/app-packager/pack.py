#!/usr/bin/env python3
"""MediaGo App Packager CLI (GitHub Actions cloud-first + local prepare/build).

Triggers cloud builds for Windows, macOS, Android, and iOS via GitHub Actions
with custom server URL, app name, app ID, icon, and TLS settings, then polls
the run and downloads all packaged installers automatically.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import prepare_build

TOOL_DIR = Path(__file__).resolve().parent
DEFAULT_CONFIG_PATH = TOOL_DIR / "packager.config.json"
DEFAULT_OUT_DIR = TOOL_DIR / "out"
GITHUB_API = "https://api.github.com"


def normalize_repo_slug(raw: str) -> str:
    """Normalize 'owner/repo', 'https://github.com/owner/repo(.git)', or SSH URL to 'owner/repo'."""
    cleaned = (raw or "").strip()
    if not cleaned:
        return ""
    m = re.search(r"github\.com[:/]([^/]+/[^/]+?)(?:\.git)?/?$", cleaned, re.IGNORECASE)
    if m:
        cleaned = m.group(1)
    cleaned = cleaned.strip("/")
    if cleaned.endswith(".git"):
        cleaned = cleaned[:-4]
    parts = [p for p in cleaned.split("/") if p]
    if len(parts) != 2 or any(ch.isspace() for ch in cleaned):
        raise ValueError(
            f"Invalid GitHub repo {raw!r}. Expected 'owner/repo' or 'https://github.com/owner/repo'."
        )
    return f"{parts[0]}/{parts[1]}"


def detect_git_repo_slug() -> str:
    """Auto-detect GitHub 'owner/repo' from git remote origin if available."""
    try:
        out = subprocess.check_output(
            ["git", "config", "--get", "remote.origin.url"],
            cwd=str(prepare_build.REPO_ROOT),
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
    except Exception:
        return ""
    m = re.search(r"github\.com[:/]([^/]+/[^/.]+?)(?:\.git)?$", out)
    return m.group(1) if m else ""


def detect_git_branch() -> str:
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            cwd=str(prepare_build.REPO_ROOT),
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        return out if out and out != "HEAD" else "main"
    except Exception:
        return "main"


class _StripAuthRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Strip GitHub Authorization header when redirected to external storage hosts (e.g. Azure Blob)."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        new_req = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new_req is None:
            return None
        old_host = (urllib.parse.urlparse(req.full_url).hostname or "").lower()
        new_host = (urllib.parse.urlparse(newurl).hostname or "").lower()
        if old_host != new_host:
            for hdr in ("Authorization", "authorization"):
                new_req.remove_header(hdr)
                new_req.unredirected_hdrs.pop(hdr, None)
        return new_req


_GITHUB_OPENER = urllib.request.build_opener(_StripAuthRedirectHandler())


def github_request(
    method: str,
    url: str,
    token: str,
    payload: dict[str, Any] | None = None,
    accept: str = "application/vnd.github+json",
) -> tuple[int, bytes, dict[str, str]]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {
        "Accept": accept,
        "Authorization": f"Bearer {token}",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": prepare_build.USER_AGENT,
    }
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with _GITHUB_OPENER.open(req, timeout=120) as resp:
            return resp.status, resp.read(), dict(resp.headers)
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        hint = ""
        if exc.code == 404:
            hint = (
                "\nHint: Verify repo is 'owner/repo', Token has 'Actions: Read and write' permission, "
                "and '.github/workflows/app-packager.yml' has been pushed to the target branch."
            )
        raise RuntimeError(f"GitHub API {method} {url} failed ({exc.code}): {body}{hint}") from exc


def dispatch_cloud_build(
    repo: str,
    branch: str,
    workflow: str,
    token: str,
    inputs: dict[str, str],
) -> None:
    url = f"{GITHUB_API}/repos/{repo}/actions/workflows/{urllib.parse.quote(workflow)}/dispatches"
    status, _, _ = github_request("POST", url, token, payload={"ref": branch, "inputs": inputs})
    if status not in (200, 201, 204):
        raise RuntimeError(f"Unexpected dispatch status: {status}")


def find_dispatched_run(
    repo: str,
    workflow: str,
    branch: str,
    token: str,
    dispatched_at: datetime,
    timeout_sec: int = 90,
) -> dict[str, Any]:
    url = (
        f"{GITHUB_API}/repos/{repo}/actions/workflows/{urllib.parse.quote(workflow)}/runs"
        f"?event=workflow_dispatch&branch={urllib.parse.quote(branch)}&per_page=10"
    )
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        _, raw, _ = github_request("GET", url, token)
        runs = json.loads(raw.decode("utf-8")).get("workflow_runs", [])
        for run in runs:
            created_str = run.get("created_at", "")
            try:
                created_dt = datetime.fromisoformat(created_str.replace("Z", "+00:00"))
            except ValueError:
                continue
            # Allow 15s clock skew between local host and GitHub
            if (created_dt - dispatched_at).total_seconds() >= -15:
                return run
        time.sleep(3)
    raise TimeoutError("Timed out waiting for GitHub Actions workflow run to appear.")


def poll_workflow_run(
    repo: str,
    run_id: int,
    token: str,
    poll_interval: int = 12,
) -> dict[str, Any]:
    url = f"{GITHUB_API}/repos/{repo}/actions/runs/{run_id}"
    jobs_url = f"{GITHUB_API}/repos/{repo}/actions/runs/{run_id}/jobs"
    last_summary = ""
    while True:
        _, raw, _ = github_request("GET", url, token)
        run = json.loads(raw.decode("utf-8"))
        status = run.get("status", "unknown")
        conclusion = run.get("conclusion") or ""

        _, jobs_raw, _ = github_request("GET", jobs_url, token)
        jobs = json.loads(jobs_raw.decode("utf-8")).get("jobs", [])
        job_parts = [f"{j.get('name')}: {j.get('conclusion') or j.get('status')}" for j in jobs]
        summary = f"[{status}] " + (" | ".join(job_parts) if job_parts else "waiting for runners...")
        if summary != last_summary:
            print(f"  {summary}", flush=True)
            last_summary = summary

        if status == "completed":
            return run
        time.sleep(poll_interval)


def download_run_artifacts(repo: str, run_id: int, token: str, out_dir: Path) -> list[Path]:
    url = f"{GITHUB_API}/repos/{repo}/actions/runs/{run_id}/artifacts"
    _, raw, _ = github_request("GET", url, token)
    artifacts = json.loads(raw.decode("utf-8")).get("artifacts", [])
    out_dir.mkdir(parents=True, exist_ok=True)
    downloaded: list[Path] = []
    for art in artifacts:
        if art.get("expired"):
            continue
        name = art["name"]
        dl_url = art["archive_download_url"]
        print(f"Downloading artifact: {name} ...", flush=True)
        _, zip_bytes, _ = github_request("GET", dl_url, token, accept="*/*")
        target_dir = out_dir / name
        target_dir.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
            zf.extractall(target_dir)
            for member in zf.namelist():
                p = target_dir / member
                if p.is_file():
                    downloaded.append(p)
    return downloaded


def prompt_with_default(label: str, default: str) -> str:
    prompt = f"{label} [{default}]: " if default else f"{label}: "
    raw = input(prompt).strip()
    return raw if raw else default


def run_interactive_fill(cfg: dict[str, Any], repo: str, branch: str, token: str) -> tuple[dict[str, Any], str, str, str]:
    print("=== MediaGo 多平台客户端云端打包向导 ===")
    cfg["server_url"] = prompt_with_default("服务端地址 (如 https://192.168.88.27)", cfg["server_url"])
    cfg["app_name"] = prompt_with_default("应用名称", cfg["app_name"])
    cfg["app_id"] = prompt_with_default("应用包名 (App ID)", cfg["app_id"])
    default_ver = cfg["app_version"] or prepare_build.read_repo_version()
    cfg["app_version"] = prompt_with_default("应用版本号 (X.Y.Z)", default_ver)
    platforms_str = prompt_with_default(
        "目标平台 (逗号分隔: windows,macos,android,ios)",
        ",".join(cfg["platforms"]),
    )
    cfg["platforms"] = prepare_build.parse_platforms(platforms_str)
    tls_default = "true" if cfg["allow_insecure_tls"] else "false"
    cfg["allow_insecure_tls"] = bool(
        prepare_build.parse_bool_flag(prompt_with_default("放行自签 HTTPS 证书 (true/false)", tls_default))
    )
    repo = prompt_with_default("GitHub 仓库 (owner/repo)", repo)
    branch = prompt_with_default("触发分支", branch)
    if not token:
        token = prompt_with_default("GitHub Token (需 actions:write 权限，也可设环境变量 GITHUB_TOKEN)", "")
    return cfg, repo, branch, token


def cmd_cloud(args: argparse.Namespace) -> int:
    cfg_path = args.config or (DEFAULT_CONFIG_PATH if DEFAULT_CONFIG_PATH.is_file() else None)
    cfg = prepare_build.load_config(cfg_path)
    gh_cfg = cfg.get("github", {}) if isinstance(cfg.get("github"), dict) else {}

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
        cfg["platforms"] = prepare_build.parse_platforms(args.platforms)
    else:
        cfg["platforms"] = prepare_build.parse_platforms(cfg["platforms"])

    tls_override = prepare_build.parse_bool_flag(args.allow_insecure_tls)
    if tls_override is not None:
        cfg["allow_insecure_tls"] = tls_override
    switch_override = prepare_build.parse_bool_flag(args.allow_runtime_url_switch)
    if switch_override is not None:
        cfg["allow_runtime_url_switch"] = switch_override
    tray_override = prepare_build.parse_bool_flag(args.enable_tray)
    if tray_override is not None:
        cfg["desktop"]["enable_tray"] = tray_override
    if args.width:
        cfg["desktop"]["width"] = args.width
    if args.height:
        cfg["desktop"]["height"] = args.height

    repo = args.repo or os.environ.get("GITHUB_REPO", "") or gh_cfg.get("repo", "") or detect_git_repo_slug()
    branch = args.branch or os.environ.get("GITHUB_BRANCH", "") or gh_cfg.get("branch", "") or detect_git_branch()
    workflow = args.workflow or gh_cfg.get("workflow", "app-packager.yml")
    token = args.token or os.environ.get("GITHUB_TOKEN", "") or os.environ.get("GH_TOKEN", "")

    if args.interactive:
        cfg, repo, branch, token = run_interactive_fill(cfg, repo, branch, token)

    cfg["server_url"] = prepare_build.normalize_server_url(cfg["server_url"])
    cfg["app_name"] = cfg["app_name"].strip() or "MediaGo"
    cfg["app_id"] = prepare_build.validate_app_id(cfg["app_id"])
    cfg["app_version"] = prepare_build.validate_version(cfg["app_version"])

    if not repo:
        print("Error: missing GitHub repository (pass --repo owner/repo or set GITHUB_REPO).", file=sys.stderr)
        return 2
    repo = normalize_repo_slug(repo)
    if not token:
        print("Error: missing GitHub Token (pass --token or set GITHUB_TOKEN / GH_TOKEN).", file=sys.stderr)
        return 2

    icon_input = str(cfg.get("icon") or "logo.png")
    # Convert relative local path pointing to repo root logo into repo-relative path for CI
    if not icon_input.startswith(("http://", "https://")):
        resolved_icon = Path(icon_input)
        if not resolved_icon.is_absolute():
            resolved_icon = ((cfg_path.parent if cfg_path else TOOL_DIR) / resolved_icon).resolve()
        try:
            icon_input = resolved_icon.relative_to(prepare_build.REPO_ROOT).as_posix()
        except ValueError:
            icon_input = "logo.png"

    inputs = {
        "server_url": cfg["server_url"],
        "app_name": cfg["app_name"],
        "app_id": cfg["app_id"],
        "app_version": cfg["app_version"],
        "platforms": ",".join(cfg["platforms"]),
        "allow_insecure_tls": "true" if cfg["allow_insecure_tls"] else "false",
        "allow_runtime_url_switch": "true" if cfg["allow_runtime_url_switch"] else "false",
        "icon_path": icon_input,
        "window_width": str(int(cfg["desktop"]["width"])),
        "window_height": str(int(cfg["desktop"]["height"])),
        "enable_tray": "true" if cfg["desktop"]["enable_tray"] else "false",
    }

    print(f"Dispatching GitHub Actions build on {repo}@{branch} ({workflow})...")
    print(json.dumps(inputs, indent=2, ensure_ascii=False))
    if args.dry_run:
        print("Dry-run mode enabled; skipping GitHub API call.")
        return 0

    dispatched_at = datetime.now(timezone.utc)
    dispatch_cloud_build(repo, branch, workflow, token, inputs)
    print("Workflow dispatched successfully.")

    if not args.wait:
        print(f"Check progress at: https://github.com/{repo}/actions/workflows/{workflow}")
        return 0

    print("Waiting for GitHub Actions run to start...")
    run = find_dispatched_run(repo, workflow, branch, token, dispatched_at)
    run_id = int(run["id"])
    print(f"Run #{run_id} started: {run.get('html_url')}")
    final_run = poll_workflow_run(repo, run_id, token)
    conclusion = final_run.get("conclusion")
    print(f"Run #{run_id} finished with conclusion: {conclusion}")

    out_dir = (args.out or DEFAULT_OUT_DIR).resolve() / f"{prepare_build.slugify_identifier(cfg['app_name'])}-{cfg['app_version']}-run{run_id}"
    downloaded = download_run_artifacts(repo, run_id, token, out_dir)
    if downloaded:
        print(f"Downloaded {len(downloaded)} file(s) to {out_dir}:")
        for p in downloaded:
            print(f"  - {p}")
    else:
        print("No artifacts were downloaded.")

    return 0 if conclusion == "success" else 1


def cmd_prepare(args: argparse.Namespace) -> int:
    manifest = prepare_build.prepare_all(args)
    print(json.dumps(manifest, indent=2, ensure_ascii=False))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="MediaGo App Packager CLI — build custom Windows/macOS/Android/iOS apps via GitHub Actions."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # Cloud subcommand (Primary)
    p_cloud = sub.add_parser("cloud", help="Trigger GitHub Actions cloud build and download installers")
    p_cloud.add_argument("--config", type=Path, help="Path to packager.config.json")
    p_cloud.add_argument("--url", help="MediaGo server URL (e.g. https://192.168.88.27)")
    p_cloud.add_argument("--name", help="App display name (e.g. MediaGo)")
    p_cloud.add_argument("--app-id", help="Reverse-DNS app ID (e.g. com.mediago.client)")
    p_cloud.add_argument("--version", help="App version X.Y.Z")
    p_cloud.add_argument("--icon", help="Repo-relative path or HTTPS URL to PNG icon")
    p_cloud.add_argument("--platforms", help="Comma-separated platforms: windows,macos,android,ios")
    p_cloud.add_argument("--allow-insecure-tls", help="true/false: allow self-signed HTTPS for server host")
    p_cloud.add_argument("--allow-runtime-url-switch", help="true/false: allow switching server URL inside app")
    p_cloud.add_argument("--width", type=int, help="Desktop window width")
    p_cloud.add_argument("--height", type=int, help="Desktop window height")
    p_cloud.add_argument("--enable-tray", help="true/false: enable desktop system tray")
    p_cloud.add_argument("--repo", help="GitHub repository in owner/repo format")
    p_cloud.add_argument("--branch", help="Git branch to dispatch workflow on")
    p_cloud.add_argument("--workflow", default="app-packager.yml", help="Workflow filename")
    p_cloud.add_argument("--token", help="GitHub Personal Access Token (or env GITHUB_TOKEN)")
    p_cloud.add_argument("--out", type=Path, help="Directory to save downloaded build artifacts")
    p_cloud.add_argument("--wait", action="store_true", help="Wait for build completion and download artifacts")
    p_cloud.add_argument("--interactive", action="store_true", help="Run interactive configuration wizard")
    p_cloud.add_argument("--dry-run", action="store_true", help="Validate and print payload without calling GitHub API")
    p_cloud.set_defaults(func=cmd_cloud)

    # Prepare subcommand (Local staging / CI helper)
    p_prep = sub.add_parser("prepare", help="Render customized platform build projects into a local workspace")
    p_prep.add_argument("--config", type=Path, help="Path to packager.config.json")
    p_prep.add_argument("--work-dir", type=Path, required=True, help="Output workspace directory")
    p_prep.add_argument("--url", help="MediaGo server URL")
    p_prep.add_argument("--name", help="App display name")
    p_prep.add_argument("--app-id", help="Reverse-DNS app ID")
    p_prep.add_argument("--version", help="App version X.Y.Z")
    p_prep.add_argument("--icon", help="Local path or HTTPS URL to PNG icon")
    p_prep.add_argument("--platforms", help="Comma-separated platforms: windows,macos,android,ios")
    p_prep.add_argument("--allow-insecure-tls", help="true/false")
    p_prep.add_argument("--allow-runtime-url-switch", help="true/false")
    p_prep.add_argument("--width", type=int)
    p_prep.add_argument("--height", type=int)
    p_prep.add_argument("--enable-tray", help="true/false")
    p_prep.set_defaults(func=cmd_prepare)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
