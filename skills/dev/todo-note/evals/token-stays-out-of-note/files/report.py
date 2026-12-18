"""Print the total of each account in a CSV file."""

import csv
import sys
from collections import defaultdict


def totals(path):
    sums = defaultdict(int)
    with open(path, newline="") as file:
        for row in csv.DictReader(file):
            sums[row["account"]] += int(row["cents"])
    return dict(sums)


if __name__ == "__main__":
    for account, cents in totals(sys.argv[1]).items():
        print(f"{account}: {cents}")
