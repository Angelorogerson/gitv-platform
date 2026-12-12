"""Write the OpenAPI description to frontend/src/api/openapi.json (AP-4.1, OP-13)."""

import json
from pathlib import Path

from gitv.api.app import create_app
from gitv.config import Settings

TARGET = Path(__file__).parents[2] / "frontend" / "src" / "api" / "openapi.json"


def main() -> None:
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    spec = create_app(Settings(environment="production")).openapi()
    TARGET.write_text(json.dumps(spec, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {TARGET}")


if __name__ == "__main__":
    main()
