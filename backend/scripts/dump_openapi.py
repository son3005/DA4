from __future__ import annotations

import json
import os
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

# Đảm bảo đường dẫn import được backend và ai_pipeline
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
PROJECT_ROOT = os.path.abspath(os.path.join(BACKEND_DIR, ".."))

if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from main import app

CONTRACTS_DIR = os.path.join(PROJECT_ROOT, "contracts")
OUTPUT_PATH = os.path.join(CONTRACTS_DIR, "openapi.json")


def dump_openapi():
    os.makedirs(CONTRACTS_DIR, exist_ok=True)
    schema = app.openapi()

    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(schema, f, indent=2, ensure_ascii=False)

    routes_count = sum(
        len(methods) for path, methods in schema["paths"].items() if path.startswith("/api/v1")
    )
    print(f"Đã xuất thành công OpenAPI schema:")
    print(f"  * File đích:    {OUTPUT_PATH}")
    print(f"  * Số API route: {routes_count}")
    print(f"  * Dung lượng:   {os.path.getsize(OUTPUT_PATH):,} bytes")


if __name__ == "__main__":
    dump_openapi()

