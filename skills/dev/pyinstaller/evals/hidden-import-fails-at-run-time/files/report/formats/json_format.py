"""JSON output."""

import json


def render(rows: list[tuple[str, int]]) -> str:
    return json.dumps(dict(rows))
