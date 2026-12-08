"""Write the API's OpenAPI schema to a file, without starting the server.

    python -m server.openapi data/openapi.json

`npm run gen:types` uses this to generate the page's TypeScript types.
"""

import json
import sys
from pathlib import Path

from .app import app

if __name__ == "__main__":
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "data/openapi.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(app.openapi(), indent=2), encoding="utf-8")
    print(f"wrote {out}")
