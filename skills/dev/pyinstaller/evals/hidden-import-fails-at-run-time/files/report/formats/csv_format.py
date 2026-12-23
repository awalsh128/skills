"""CSV output."""

import csv
import io


def render(rows: list[tuple[str, int]]) -> str:
    buffer = io.StringIO()
    csv.writer(buffer).writerows(rows)
    return buffer.getvalue()
