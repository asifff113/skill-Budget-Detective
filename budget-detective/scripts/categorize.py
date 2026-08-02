#!/usr/bin/env python3
"""Assign a spending category to each transaction using deterministic
substring matching against a taxonomy file -- no guessing, same input
always gives the same output.

Usage:
    python categorize.py transactions.json -t ../references/category_taxonomy.json -o categorized.json
    python categorize.py transactions.json -t ../references/category_taxonomy.json --overrides overrides.json -o categorized.json

After running, review the "Uncategorized" merchants printed to stdout. For
ones that are common and reusable, add a pattern to category_taxonomy.json.
For one-off cryptic descriptors, write a small overrides.json
({"description substring": "Category Name"}) and re-run with --overrides.
"""
import argparse
import json
import sys
from collections import defaultdict


def load_taxonomy(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    return data["categories"]


def categorize_one(description, overrides, categories):
    desc_upper = description.upper()
    for pattern, category in overrides.items():
        if pattern.upper() in desc_upper:
            return category
    for entry in categories:
        for pattern in entry["patterns"]:
            if pattern.upper() in desc_upper:
                return entry["name"]
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("transactions_json")
    ap.add_argument("-t", "--taxonomy", required=True, help="Path to category_taxonomy.json")
    ap.add_argument("--overrides", help="Path to a {description substring: category} JSON file, checked first")
    ap.add_argument("-o", "--output", default="categorized.json")
    args = ap.parse_args()

    with open(args.transactions_json, encoding="utf-8") as f:
        transactions = json.load(f)

    categories = load_taxonomy(args.taxonomy)
    overrides = {}
    if args.overrides:
        with open(args.overrides, encoding="utf-8") as f:
            overrides = json.load(f)

    uncategorized_totals = defaultdict(float)
    uncategorized_counts = defaultdict(int)

    for t in transactions:
        category = categorize_one(t["description"], overrides, categories)
        if category is None:
            category = "Income" if t["amount"] > 0 else "Uncategorized"
        t["category"] = category
        if category == "Uncategorized":
            uncategorized_totals[t["description"]] += abs(t["amount"])
            uncategorized_counts[t["description"]] += 1

    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(transactions, f, indent=2)

    by_category = defaultdict(float)
    for t in transactions:
        if t["amount"] < 0:
            by_category[t["category"]] += abs(t["amount"])

    print(f"Categorized {len(transactions)} transactions -> {args.output}")
    print("\nSpend by category:")
    for cat, total in sorted(by_category.items(), key=lambda kv: -kv[1]):
        print(f"  {cat:<28} {total:>10.2f}")

    if uncategorized_totals:
        print(f"\n{len(uncategorized_totals)} distinct merchant(s) left Uncategorized "
              f"({sum(uncategorized_counts.values())} transaction(s), "
              f"{sum(uncategorized_totals.values()):.2f} total). By spend:")
        for desc, total in sorted(uncategorized_totals.items(), key=lambda kv: -kv[1])[:20]:
            print(f"  {total:>9.2f}  x{uncategorized_counts[desc]:<3} {desc}")
        print("\nUse judgment on these descriptions, then either add a reusable pattern "
              "to category_taxonomy.json or write an overrides.json and re-run with --overrides.")
    else:
        print("\nEvery transaction was categorized.")


if __name__ == "__main__":
    main()
