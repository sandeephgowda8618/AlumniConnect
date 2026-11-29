"""Verify that every HTTP request in the Bruno collection maps to FastAPI OpenAPI."""

from __future__ import annotations

import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

import yaml

BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_ROOT.parent
COLLECTION_ROOT = REPO_ROOT / "qa" / "bruno" / "AlumniConnect Professional QA"
sys.path.insert(0, str(BACKEND_ROOT))

from app.main import app  # noqa: E402


def _path_pattern(openapi_path: str) -> re.Pattern[str]:
    escaped = re.escape(openapi_path)
    escaped = re.sub(r"\\\{[^/]+?\\\}", r"[^/]+", escaped)
    return re.compile(rf"^{escaped}/?$")


def main() -> int:
    if not COLLECTION_ROOT.is_dir():
        print(f"Bruno collection directory is missing: {COLLECTION_ROOT}", file=sys.stderr)
        return 2

    openapi = app.openapi()
    route_methods = {
        path: {method.lower() for method in operations}
        for path, operations in openapi.get("paths", {}).items()
    }
    route_patterns = [
        (path, methods, _path_pattern(path)) for path, methods in route_methods.items()
    ]

    checked = 0
    failures: list[str] = []
    for request_file in sorted(COLLECTION_ROOT.rglob("*.yml")):
        try:
            document = yaml.safe_load(request_file.read_text(encoding="utf-8")) or {}
        except yaml.YAMLError as error:
            failures.append(f"{request_file.relative_to(COLLECTION_ROOT)}: invalid YAML: {error}")
            continue

        request = document.get("http")
        if not isinstance(request, dict):
            continue

        method = str(request.get("method", "")).lower()
        raw_url = str(request.get("url", "")).replace("{{baseUrl}}", "http://localhost")
        raw_url = re.sub(r"\{\{[^}]+\}\}", "1", raw_url)
        path = urlsplit(raw_url).path or "/"
        checked += 1

        matching_methods = [
            methods for _, methods, pattern in route_patterns if pattern.fullmatch(path)
        ]
        if not any(method in methods for methods in matching_methods):
            relative = request_file.relative_to(COLLECTION_ROOT)
            failures.append(f"{relative}: {method.upper()} {path} is absent from FastAPI OpenAPI")

    if failures:
        print(
            f"Bruno/OpenAPI contract validation failed ({len(failures)} issue(s), {checked} requests checked):"
        )
        for failure in failures:
            print(f"- {failure}")
        return 1

    print(f"Validated {checked} Bruno HTTP requests against {len(route_methods)} OpenAPI paths.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
