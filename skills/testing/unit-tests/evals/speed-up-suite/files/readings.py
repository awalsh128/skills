"""Parses sensor readings. Strictness is chosen once per process."""

_strict: bool | None = None


def configure(strict: bool) -> None:
    """The first call wins; later calls are ignored."""
    global _strict
    if _strict is None:
        _strict = strict


def parse(text: str) -> float | None:
    try:
        return float(text)
    except ValueError:
        if _strict:
            raise
        return None
