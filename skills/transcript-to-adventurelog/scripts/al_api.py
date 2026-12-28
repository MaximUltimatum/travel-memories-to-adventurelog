#!/usr/bin/env python3
"""Authenticated helper for the AdventureLog REST API.

Reads the API key from ADVENTURELOG_API_KEY, --key-file, or
~/.secrets/adventurelog-api-key (in that order) and never prints it.

Usage:
  python3 al_api.py --print-config
  python3 al_api.py GET /api/account/
  python3 al_api.py --all GET /api/collections/?page_size=100
  python3 al_api.py POST /api/collections/ --data '{"name": "..."}'
  python3 al_api.py POST /api/locations/ --data-file /tmp/opencode/location.json

Non-secret defaults (server origin, sharing target) come from config.sample.json
in the skill directory, optionally overridden by a local config.json.
"""

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
SAMPLE_CONFIG = SKILL_DIR / "config.sample.json"
LOCAL_CONFIG = SKILL_DIR / "config.json"


def load_config():
    """Non-secret defaults from config.sample.json, optionally overridden by config.json."""
    config = {}
    for path in (SAMPLE_CONFIG, LOCAL_CONFIG):
        if path.is_file():
            try:
                config.update(json.loads(path.read_text(encoding="utf-8")))
            except (OSError, ValueError) as exc:
                die(f"Could not read {path}: {exc}")
    return config


CONFIG = load_config()
DEFAULT_BASE = CONFIG.get("base_url", "")
DEFAULT_KEY_FILE = os.path.expanduser("~/.secrets/adventurelog-api-key")


def load_key(key_file):
    if key_file:
        path = os.path.expanduser(key_file)
        if not os.path.isfile(path):
            die(f"Key file not found: {path}")
    else:
        path = None
    key = (open(path).read().strip() if path else "") or os.environ.get("ADVENTURELOG_API_KEY", "")
    if not key:
        if os.path.isfile(DEFAULT_KEY_FILE):
            key = open(DEFAULT_KEY_FILE).read().strip()
    if not key:
        die("No API key. Set ADVENTURELOG_API_KEY or pass --key-file PATH.")
    return key


def die(message):
    print(message, file=sys.stderr)
    sys.exit(1)


def request(method, url, key, body=None):
    headers = {"X-API-Key": key, "Accept": "application/json", "User-Agent": "opencode-adventurelog-skill"}
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            status = resp.status
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        status = e.code
        try:
            parsed = json.loads(raw)
        except ValueError:
            parsed = raw
        print(f"HTTP {status}: {json.dumps(parsed, indent=2, ensure_ascii=False) if not isinstance(parsed, str) else parsed}", file=sys.stderr)
        sys.exit(1)
    except urllib.error.URLError as e:
        die(f"Request failed: {e.reason}")
    if not raw:
        return status, None
    try:
        return status, json.loads(raw)
    except ValueError:
        return status, raw


def main():
    p = argparse.ArgumentParser(description="Call the AdventureLog API with X-API-Key auth.")
    p.add_argument("method", nargs="?", help="GET, POST, PUT, PATCH, DELETE")
    p.add_argument("path", nargs="?", help="API path, e.g. /api/collections/ (trailing slash required)")
    p.add_argument("--data", help="JSON request body as a string")
    p.add_argument("--data-file", help="Path to a JSON request body file")
    p.add_argument("--key-file", help="Path to a file containing the API key")
    p.add_argument("--base-url", default=DEFAULT_BASE, help="Server origin (default: from config.sample.json)")
    p.add_argument("--all", action="store_true", help="Follow pagination (next) on GET list endpoints")
    p.add_argument("--dry-run", action="store_true", help="Print the request without sending it")
    p.add_argument("--print-config", action="store_true", help="Print non-secret defaults from the config files")
    args = p.parse_args()

    if args.print_config:
        print(json.dumps(CONFIG, indent=2, ensure_ascii=False))
        return
    if not args.method or not args.path:
        p.error("method and path are required (or use --print-config)")

    method = args.method.upper()
    body = None
    if args.data and args.data_file:
        die("Use either --data or --data-file, not both.")
    if args.data:
        try:
            body = json.loads(args.data)
        except ValueError as e:
            die(f"Invalid JSON in --data: {e}")
    elif args.data_file:
        try:
            body = json.load(open(os.path.expanduser(args.data_file)))
        except (OSError, ValueError) as e:
            die(f"Cannot read JSON from --data-file: {e}")

    key = None if args.dry_run else load_key(args.key_file)
    base = args.base_url.rstrip("/")
    url = args.path if args.path.startswith("http") else base + ("" if args.path.startswith("/") else "/") + args.path

    if args.dry_run:
        print(json.dumps({"method": method, "url": url, "body": body}, indent=2, ensure_ascii=False))
        return

    if args.all and method == "GET":
        results = []
        seen = set()
        while url and url not in seen:
            seen.add(url)
            status, payload = request(method, url, key, body)
            if not isinstance(payload, dict) or "results" not in payload:
                print(json.dumps(payload, indent=2, ensure_ascii=False))
                return
            results.extend(payload["results"])
            url = payload.get("next")
        print(json.dumps({"count": len(results), "results": results}, indent=2, ensure_ascii=False))
        return

    status, payload = request(method, url, key, body)
    if payload is None:
        print(json.dumps({"status": status, "body": None}, indent=2))
    elif isinstance(payload, str):
        print(payload)
    else:
        print(json.dumps(payload, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
