"""Plain text output."""


def render(rows: list[tuple[str, int]]) -> str:
    return "\n".join(f"{name}: {count}" for name, count in rows)
