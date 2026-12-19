"""Write the API contract that the frontend relies on: python scripts/openapi_contract.py

Run it after an intended API change and commit backend/openapi.json. Tests fail while the
file is out of date, and CI compares it with the target branch for breaking changes.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

CONTRACT = ROOT / "openapi.json"


def current_contract() -> str:
    from app.main import app

    schema = app.openapi()
    schema["info"]["version"] = "contract"  # releases change it without changing the API
    return json.dumps(schema, indent=2, sort_keys=True) + "\n"


if __name__ == "__main__":
    CONTRACT.write_text(current_contract())
    print(f"Wrote {CONTRACT}")
