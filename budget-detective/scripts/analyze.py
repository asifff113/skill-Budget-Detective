#!/usr/bin/env python3
"""Compute spending aggregates, detect recurring subscriptions, and flag
anomalous transactions from a categorized transactions file.

Usage:
    python analyze.py categorized.json -o insights.json
"""
import argparse
import json
import re
import statistics
from collections import defaultdict
from datetime import datetime

CADENCES = {
    "weekly": (5, 9, 52),
    "monthly": (25, 35, 12),
    "quarterly": (80, 100, 4),
    "yearly": (350, 380, 1),
}


def normalize_merchant(desc):
    d = desc.upper()
    d = re.sub(r"\d{4,}", "", d)  # strip long digit runs (store #s, auth/reference codes)
    d = re.sub(r"[^A-Z0-9 &]", " ", d)
    d = re.sub(r"\s+", " ", d).strip()
    tokens = d.split()
    while tokens and tokens[-1].isdigit() and len(tokens[-1]) <= 5:
        tokens.pop()  # drop trailing store-number-style tokens
    return " ".join(tokens) or desc.upper().strip()


def month_key(date_str):
    return date_str[:7]


def detect_subscriptions(transactions):
    groups = defaultdict(list)
    for t in transactions:
        if t["amount"] < 0:
            groups[normalize_merchant(t["description"])].append(t)

    subscriptions = []
    for key, txns in groups.items():
        if len(txns) < 2:
            continue
        txns_sorted = sorted(txns, key=lambda t: t["date"])
        dates = [datetime.strptime(t["date"], "%Y-%m-%d") for t in txns_sorted]
        intervals = [(dates[i + 1] - dates[i]).days for i in range(len(dates) - 1)]
        if not intervals:
            continue
        median_interval = statistics.median(intervals)
        amounts = [abs(t["amount"]) for t in txns_sorted]
        mean_amount = statistics.mean(amounts)
        if mean_amount == 0:
            continue
        amount_spread = (max(amounts) - min(amounts)) / mean_amount

        cadence = next(
            (name for name, (lo, hi, _) in CADENCES.items() if lo <= median_interval <= hi),
            None,
        )
        if cadence and amount_spread <= 0.15:
            annual_multiplier = CADENCES[cadence][2]
            subscriptions.append({
                "merchant": key,
                "sample_description": txns_sorted[-1]["description"],
                "cadence": cadence,
                "occurrences": len(txns_sorted),
                "average_amount": round(mean_amount, 2),
                "last_charge_date": txns_sorted[-1]["date"],
                "estimated_annual_cost": round(mean_amount * annual_multiplier, 2),
            })
    subscriptions.sort(key=lambda s: -s["estimated_annual_cost"])
    return subscriptions


def detect_anomalies(transactions, recurring_merchants, threshold_multiple=2.5, min_category_samples=3, min_dollar_gap=20):
    by_category = defaultdict(list)
    for t in transactions:
        if t["amount"] < 0:
            by_category[t["category"]].append(abs(t["amount"]))

    anomalies = []
    for t in transactions:
        if t["amount"] >= 0:
            continue
        if normalize_merchant(t["description"]) in recurring_merchants:
            continue  # a regular recurring charge is expected, even if pricier than its category peers
        cat_amounts = by_category[t["category"]]
        amt = abs(t["amount"])
        if len(cat_amounts) >= min_category_samples:
            med = statistics.median(cat_amounts)
            if med > 0 and amt >= med * threshold_multiple and (amt - med) >= min_dollar_gap:
                anomalies.append({
                    "date": t["date"],
                    "description": t["description"],
                    "category": t["category"],
                    "amount": t["amount"],
                    "category_median": round(med, 2),
                    "times_above_median": round(amt / med, 1),
                })
    anomalies.sort(key=lambda a: a["amount"])
    return anomalies


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("categorized_json")
    ap.add_argument("-o", "--output", default="insights.json")
    args = ap.parse_args()

    with open(args.categorized_json, encoding="utf-8") as f:
        transactions = json.load(f)

    total_income = sum(t["amount"] for t in transactions if t["amount"] > 0)
    total_expenses = sum(-t["amount"] for t in transactions if t["amount"] < 0)

    by_category = defaultdict(float)
    by_month = defaultdict(float)
    by_month_category = defaultdict(lambda: defaultdict(float))
    by_merchant = defaultdict(float)
    for t in transactions:
        if t["amount"] < 0:
            spend = -t["amount"]
            by_category[t["category"]] += spend
            mk = month_key(t["date"])
            by_month[mk] += spend
            by_month_category[mk][t["category"]] += spend
            by_merchant[normalize_merchant(t["description"])] += spend

    top_merchants = sorted(by_merchant.items(), key=lambda kv: -kv[1])[:15]
    subscriptions = detect_subscriptions(transactions)
    recurring_merchants = {s["merchant"] for s in subscriptions}
    anomalies = detect_anomalies(transactions, recurring_merchants)

    dates = [t["date"] for t in transactions]
    insights = {
        "date_range": {"start": min(dates), "end": max(dates)} if dates else None,
        "total_income": round(total_income, 2),
        "total_expenses": round(total_expenses, 2),
        "net": round(total_income - total_expenses, 2),
        "spend_by_category": {k: round(v, 2) for k, v in sorted(by_category.items(), key=lambda kv: -kv[1])},
        "spend_by_month": {k: round(v, 2) for k, v in sorted(by_month.items())},
        "spend_by_month_category": {
            m: {c: round(v, 2) for c, v in cats.items()} for m, cats in sorted(by_month_category.items())
        },
        "top_merchants": [{"merchant": m, "total": round(v, 2)} for m, v in top_merchants],
        "subscriptions": subscriptions,
        "subscriptions_estimated_annual_total": round(sum(s["estimated_annual_cost"] for s in subscriptions), 2),
        "anomalies": anomalies,
    }

    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(insights, f, indent=2)

    print(f"Wrote insights -> {args.output}")
    print(f"Income {insights['total_income']:.2f}  Expenses {insights['total_expenses']:.2f}  Net {insights['net']:.2f}")
    if insights["spend_by_category"]:
        top_cat = next(iter(insights["spend_by_category"]))
        print(f"Top category: {top_cat} ({insights['spend_by_category'][top_cat]:.2f})")
    print(f"Detected {len(subscriptions)} likely recurring charge(s), "
          f"est. {insights['subscriptions_estimated_annual_total']:.2f}/year")
    print(f"Flagged {len(anomalies)} anomalous transaction(s)")


if __name__ == "__main__":
    main()
