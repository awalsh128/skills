"""Prints the greeting stored in data/greeting.txt."""

from pathlib import Path


def main() -> None:
    print(Path("data/greeting.txt").read_text(encoding="utf-8").strip())


if __name__ == "__main__":
    main()
