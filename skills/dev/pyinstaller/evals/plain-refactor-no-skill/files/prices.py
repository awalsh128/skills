"""Prints a price list and its total."""

ROWS = [("tea", 250), ("cake", 375)]


def report(rows: list[tuple[str, int]]) -> str:
    lines = [f"{name}: {cents / 100:.2f}" for name, cents in rows]
    total = 0
    for _, cents in rows:
        total += cents
    lines.append(f"total: {total / 100:.2f}")
    return "\n".join(lines)


if __name__ == "__main__":
    print(report(ROWS))
