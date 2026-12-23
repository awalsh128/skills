"""Counts the lines in each file named on the command line."""

import sys
from pathlib import Path


def main() -> None:
    for name in sys.argv[1:]:
        lines = Path(name).read_text(encoding="utf-8").splitlines()
        print(f"{name}: {len(lines)}")


if __name__ == "__main__":
    main()
