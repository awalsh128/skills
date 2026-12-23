"""Command-line entry point: python -m report --format <name>."""

import argparse
import importlib

ROWS = [("apples", 3), ("pears", 5)]


def main() -> None:
    parser = argparse.ArgumentParser(prog="report")
    parser.add_argument("--format", default="text")
    args = parser.parse_args()
    # Formats are plugins chosen by name, so each module is imported at run time.
    formatter = importlib.import_module(f"report.formats.{args.format}_format")
    print(formatter.render(ROWS))


if __name__ == "__main__":
    main()
