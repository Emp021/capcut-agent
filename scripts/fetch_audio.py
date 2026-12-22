#!/usr/bin/env python3
"""Fetch openly licensed audio candidates and prepare a CapCut asset manifest.

Only CC0, public-domain-marked, and CC BY assets are accepted by default.
No YouTube extraction is implemented. Files go straight into your media library (the other scripts read only its top level),
sources and credits into _openverse_manifest.json there. CC BY needs a credit in your video description.
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import settings

API_URL = "https://api.openverse.org/v1/audio/"
ALLOWED_LICENSES = {"cc0", "pdm", "by"}
MAX_DOWNLOAD_BYTES = 250 * 1024 * 1024
USER_AGENT = "capcut-agent-audio-fetcher/2.0 (local licensed asset preparation)"


def find_tool(env_name: str, name: str, configured: str) -> str:
    """environment variable, then ffmpeg_dir from settings.py, then PATH"""
    for c in (os.environ.get(env_name), configured):
        if c and Path(c).is_file():
            return c
    located = shutil.which(name)
    if located:
        return located
    raise FileNotFoundError(f"{name} is required: put it on PATH or set ffmpeg_dir in config.json")


def safe_slug(value: str, limit: int = 72) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", value.strip().lower()).strip("-")
    return (slug[:limit].rstrip("-") or "audio-asset")


def fetch_search(query: str, page_size: int) -> list[dict]:
    params = urllib.parse.urlencode({
        "q": query,
        "license": ",".join(sorted(ALLOWED_LICENSES)),
        "page_size": min(max(page_size, 1), 20),
    })
    req = urllib.request.Request(API_URL + "?" + params, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as response:
        if response.status != 200:
            raise RuntimeError(f"Openverse search returned HTTP {response.status}")
        payload = json.loads(response.read().decode("utf-8"))
    return payload.get("results", [])


def duration_seconds(candidate: dict) -> float | None:
    value = candidate.get("duration")
    try:
        # Openverse audio duration is expressed in milliseconds.
        return float(value) / 1000 if value is not None else None
    except (TypeError, ValueError):
        return None


def download_source(url: str, staging: Path) -> Path:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https":
        raise ValueError("Refusing a non-HTTPS audio URL")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=45) as response:
        if response.status != 200:
            raise RuntimeError(f"Source returned HTTP {response.status}")
        if urllib.parse.urlparse(response.geturl()).scheme != "https":
            raise ValueError("Refusing an insecure HTTP redirect")
        size = response.headers.get("Content-Length")
        if size and int(size) > MAX_DOWNLOAD_BYTES:
            raise ValueError("Source exceeds the 250 MiB download cap")
        suffix = Path(parsed.path).suffix.lower()
        if suffix not in {".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".opus", ".webm", ".mp4"}:
            suffix = ".audio"
        fd, name = tempfile.mkstemp(prefix="candidate-", suffix=suffix, dir=staging)
        total = 0
        try:
            with os.fdopen(fd, "wb", closefd=True) as out:
                while True:
                    chunk = response.read(1024 * 1024)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > MAX_DOWNLOAD_BYTES:
                        raise ValueError("Source exceeds the 250 MiB download cap")
                    out.write(chunk)
        except Exception:
            Path(name).unlink(missing_ok=True)
            raise
    if total < 128:
        Path(name).unlink(missing_ok=True)
        raise ValueError("Downloaded source was empty or too small to be valid audio")
    return Path(name)


def probe_duration(ffprobe: str, path: Path) -> float:
    result = subprocess.run(
        [ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)],
        capture_output=True, text=True, timeout=30, check=False,
    )
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or "ffprobe failed")
    value = json.loads(result.stdout).get("format", {}).get("duration")
    if value is None:
        raise RuntimeError("ffprobe did not return an audio duration")
    return round(float(value), 3)


def convert(ffmpeg: str, source: Path, target: Path, fmt: str) -> None:
    common = [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-i", str(source), "-vn", "-ar", "48000", "-ac", "2"]
    if fmt == "wav":
        options = ["-c:a", "pcm_s24le"]
    else:
        options = ["-c:a", "libmp3lame", "-b:a", "192k"]
    proc = subprocess.run(common + options + [str(target)], capture_output=True, text=True, timeout=600, check=False)
    if proc.returncode or not target.is_file() or target.stat().st_size < 128:
        target.unlink(missing_ok=True)
        raise RuntimeError(proc.stderr.strip() or "FFmpeg conversion failed")


def unique_path(directory: Path, stem: str, extension: str) -> Path:
    candidate = directory / f"{stem}.{extension}"
    index = 2
    while candidate.exists():
        candidate = directory / f"{stem}-{index}.{extension}"
        index += 1
    return candidate


def process_request(request: dict, args: argparse.Namespace, ffmpeg: str, ffprobe: str, root: Path) -> dict:
    name = str(request.get("name") or request.get("query") or "audio-asset").strip()
    query = str(request.get("query") or name).strip()
    kind = str(request.get("kind", "music")).lower()
    if kind not in {"music", "sfx"}:
        kind = "music"
    requested_limit = request.get("max_duration_seconds")
    default_limit = 90 if kind == "sfx" else 600
    max_duration = float(requested_limit) if requested_limit is not None else default_limit
    output_format = str(request.get("format") or ("wav" if kind == "sfx" else "mp3")).lower().lstrip(".")
    if output_format not in {"wav", "mp3"}:
        output_format = "wav" if kind == "sfx" else "mp3"

    record = {
        "requested_name": name,
        "query": query,
        "kind": kind,
        "status": "unresolved",
        "matched_title": None,
        "matched_url": None,
        "local_file": None,
        "duration_seconds": None,
        "creator": None,
        "license": None,
        "license_url": None,
        "attribution": None,
        "errors": [],
    }
    log = logging.getLogger("fetch_audio")
    query_variants = [query]
    if kind == "sfx" and "sound effect" not in query.lower():
        query_variants.append(query + " sound effect")
    elif kind == "music" and "music" not in query.lower():
        query_variants.append(query + " instrumental music")
    candidates = []
    for search_query in query_variants:
        try:
            candidates = fetch_search(search_query, args.candidates)
        except Exception as exc:
            record["errors"].append(f"Search {search_query!r} failed: {exc}")
            log.warning("Search failed for %r: %s", search_query, exc)
            continue
        if candidates:
            if search_query != query:
                record["errors"].append(f"Primary search had no results; fallback query used: {search_query}")
            break

    out_dir = root
    with tempfile.TemporaryDirectory(prefix="capcut-audio-", dir=root) as temp:
        staging = Path(temp)
        tried = 0
        for candidate in candidates:
            license_slug = str(candidate.get("license", "")).lower()
            if license_slug not in ALLOWED_LICENSES:
                continue
            duration = duration_seconds(candidate)
            if duration is not None and (duration <= 0 or duration > max_duration):
                record["errors"].append(f"Skipped {candidate.get('title')!r}: duration {duration:.1f}s outside limit")
                continue
            media_url = candidate.get("url")
            if not media_url:
                record["errors"].append(f"Skipped {candidate.get('title')!r}: no direct media URL")
                continue
            tried += 1
            stem = safe_slug(name) + "--" + safe_slug(str(candidate.get("title") or "audio"), 64)
            target = unique_path(out_dir, stem, output_format)
            try:
                source = download_source(str(media_url), staging)
                convert(ffmpeg, source, target, output_format)
                probed = probe_duration(ffprobe, target)
                record.update({
                    "status": "downloaded",
                    "matched_title": candidate.get("title"),
                    "matched_url": candidate.get("foreign_landing_url"),
                    "download_url": media_url,
                    "local_file": str(target.resolve()),
                    "duration_seconds": probed,
                    "creator": candidate.get("creator"),
                    "creator_url": candidate.get("creator_url"),
                    "license": license_slug,
                    "license_version": candidate.get("license_version"),
                    "license_url": candidate.get("license_url"),
                    "attribution": candidate.get("attribution"),
                })
                log.info("Fetched %r as %s from %s (%s)", name, target, candidate.get("foreign_landing_url"), license_slug)
                return record
            except Exception as exc:
                target.unlink(missing_ok=True)
                record["errors"].append(f"Candidate {candidate.get('title')!r} failed: {exc}")
                log.warning("Candidate %r failed for %r: %s", candidate.get("title"), name, exc)
        if tried == 0:
            record["errors"].append("No qualifying candidate found within the allowed license and duration filters")
    return record


def main() -> int:
    parser = argparse.ArgumentParser(description="Search openly licensed audio and prepare CapCut-ready files plus a manifest.")
    parser.add_argument("--requests", required=True, type=Path, help="JSON array of {name, query, kind, max_duration_seconds?, format?}")
    parser.add_argument("--output-dir", type=Path, default=settings.LIBRARY, help="Where the files go (default: your media library)")
    parser.add_argument("--candidates", type=int, default=8, help="Openverse candidates to inspect per request (1-20)")
    args = parser.parse_args()
    if not 1 <= args.candidates <= 20:
        parser.error("--candidates must be between 1 and 20")
    try:
        ffmpeg = find_tool("FFMPEG_PATH", "ffmpeg", settings.FF)
        ffprobe = find_tool("FFPROBE_PATH", "ffprobe", settings.FFPROBE)
    except FileNotFoundError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    try:
        requests_data = json.loads(args.requests.read_text(encoding="utf-8"))
        if not isinstance(requests_data, list):
            raise ValueError("requests JSON must be an array")
    except Exception as exc:
        print(f"Cannot read request list: {exc}", file=sys.stderr)
        return 2

    root = args.output_dir.resolve()
    root.mkdir(parents=True, exist_ok=True)
    log_path = root / "_openverse.log"
    logging.basicConfig(filename=log_path, encoding="utf-8", level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")
    manifest_path = root / "_openverse_manifest.json"
    previous = []
    if manifest_path.is_file():
        try:
            previous = json.loads(manifest_path.read_text(encoding="utf-8")).get("results", [])
        except (OSError, ValueError, AttributeError):
            logging.getLogger("fetch_audio").warning("Could not read prior manifest; starting a fresh one")
    previous_by_key = {
        (r.get("requested_name"), r.get("query"), r.get("kind")): r
        for r in previous if isinstance(r, dict)
    }
    results = []
    for item in requests_data:
        if not isinstance(item, dict):
            results.append({"status": "unresolved", "errors": ["Request item must be an object"]})
            continue
        key = (str(item.get("name") or item.get("query") or "audio-asset").strip(),
               str(item.get("query") or item.get("name") or "audio-asset").strip(),
               str(item.get("kind", "music")).lower())
        prior = previous_by_key.get(key)
        if prior and prior.get("status") == "downloaded" and prior.get("local_file") and Path(prior["local_file"]).is_file():
            results.append(prior)
            continue
        try:
            results.append(process_request(item, args, ffmpeg, ffprobe, root))
        except Exception as exc:
            logging.getLogger("fetch_audio").exception("Request failed for %r", item.get("name") or item.get("query"))
            results.append({
                "requested_name": str(item.get("name") or item.get("query") or "audio-asset"),
                "query": str(item.get("query") or item.get("name") or "audio-asset"),
                "kind": str(item.get("kind", "music")).lower(),
                "status": "unresolved",
                "errors": [f"Request failed: {exc}"],
            })

    current_keys = {(r.get("requested_name"), r.get("query"), r.get("kind")) for r in results if r.get("requested_name")}
    merged = [r for r in previous if not isinstance(r, dict) or
              (r.get("requested_name"), r.get("query"), r.get("kind")) not in current_keys]
    merged.extend(results)

    manifest = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "asset_root": str(root),
        "source_catalog": "Openverse (openly licensed audio)",
        "default_allowed_licenses": sorted(ALLOWED_LICENSES),
        "results": merged,
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    succeeded = sum(result.get("status") == "downloaded" for result in results)
    unresolved = len(results) - succeeded
    print(json.dumps({"downloaded": succeeded, "unresolved": unresolved, "manifest": str(manifest_path), "log": str(log_path)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
