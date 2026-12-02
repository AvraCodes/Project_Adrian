"""
Print the API's OpenAPI schema as JSON.

Big picture: `make types` runs `python -m adrian.api.export_openapi`, saves the output,
and feeds it to openapi-typescript so the web app's TypeScript types always match
`api/schemas.py`. Building the schema does not start a server or touch the database.
"""

import json

from adrian.api.main import app


def main() -> None:
    """Write the schema to stdout so callers can redirect it into a file."""
    print(json.dumps(app.openapi(), indent=2))


if __name__ == "__main__":
    main()
