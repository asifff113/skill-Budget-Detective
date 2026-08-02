#!/usr/bin/env python3
"""Normalize a raw bank/credit-card CSV export into a canonical transactions.json.

Auto-detects the date, description, and amount columns from common header
names across banks (handles a single signed Amount column, or separate
Debit/Credit columns). Standard library only -- no pip install required.

Usage:
    python parse_statement.py statement.csv -o transactions.json
    python parse_statement.py statement.csv --date-col "Posted Date" --amount-col "Amount"
    python parse_statement.py statement.csv --invert-amount   # if expenses show as positive
"""
import argparse
import csv
import json
import sys
from datetime import datetime

DATE_FORMATS = [
    "%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y", "%d/%m/%Y", "%m-%d-%Y", "%d-%m-%Y",
    "%B %d, %Y", "%b %d, %Y", "%Y/%m/%d",
]

DATE_HEADER_HINTS = ["date", "transaction date", "posted date", "post date", "trans date"]
DESC_HEADER_HINTS = ["description", "memo", "merchant", "name", "payee", "details", "transaction", "narrative"]
AMOUNT_HEADER_HINTS = ["amount", "transaction amount", "value"]
DEBIT_HEADER_HINTS = ["debit", "withdrawal", "money out", "paid out"]
CREDIT_HEADER_HINTS = ["credit", "deposit", "money in", "paid in"]


def _score(header, hints):
    h = header.strip().lower()
    for i, hint in enumerate(hints):
        if hint == h:
            return 100 - i
    for i, hint in enumerate(hints):
        if hint in h:
            return 50 - i
    return -1


def pick_column(headers, hints, exclude=()):
    best, best_score = None, 0
    for h in headers:
        if h in exclude:
            continue
        s = _score(h, hints)
        if s > best_score:
            best, best_score = h, s
    return best


def parse_date(value):
    if not value:
        return None
    value = value.strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(value, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return None


def parse_amount(value):
    if value is None:
        return None
    v = value.strip().replace(",", "").replace("$", "")
    if not v:
        return None
    negative = False
    if v.startswith("(") and v.endswith(")"):
        negative = True
        v = v[1:-1]
    try:
        n = float(v)
    except ValueError:
        return None
    return -n if negative else n


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input_csv")
    ap.add_argument("-o", "--output", default="transactions.json")
    ap.add_argument("--date-col", help="Override auto-detected date column name")
    ap.add_argument("--description-col", help="Override auto-detected description column name")
    ap.add_argument("--amount-col", help="Override auto-detected amount column name")
    ap.add_argument("--debit-col", help="Use this column as the debit (money out) amount")
    ap.add_argument("--credit-col", help="Use this column as the credit (money in) amount")
    ap.add_argument("--invert-amount", action="store_true",
                     help="Flip sign of the Amount column -- use if expenses appear as positive numbers")
    args = ap.parse_args()

    with open(args.input_csv, newline="", encoding="utf-8-sig") as f:
        sample = f.read(4096)
        f.seek(0)
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
        except csv.Error:
            dialect = csv.excel
        reader = csv.DictReader(f, dialect=dialect)
        headers = [h for h in (reader.fieldnames or []) if h is not None]
        if not headers:
            sys.exit("No header row found in CSV.")

        date_col = args.date_col or pick_column(headers, DATE_HEADER_HINTS)
        desc_col = args.description_col or pick_column(headers, DESC_HEADER_HINTS, exclude={date_col})
        amount_col = args.amount_col or pick_column(headers, AMOUNT_HEADER_HINTS, exclude={date_col, desc_col})
        debit_col = args.debit_col
        credit_col = args.credit_col
        if not amount_col and not (debit_col or credit_col):
            debit_col = pick_column(headers, DEBIT_HEADER_HINTS, exclude={date_col, desc_col})
            credit_col = pick_column(headers, CREDIT_HEADER_HINTS, exclude={date_col, desc_col})

        if not date_col or not desc_col or not (amount_col or debit_col or credit_col):
            sys.exit(
                "Could not confidently detect columns.\n"
                f"Headers found: {headers}\n"
                f"Detected -> date: {date_col!r}, description: {desc_col!r}, "
                f"amount: {amount_col!r}, debit: {debit_col!r}, credit: {credit_col!r}\n"
                "Re-run with --date-col / --description-col / --amount-col "
                "(or --debit-col / --credit-col) to specify explicitly."
            )

        transactions = []
        skipped = []
        for line_no, row in enumerate(reader, start=2):
            raw_date = row.get(date_col, "")
            date = parse_date(raw_date)
            desc = (row.get(desc_col) or "").strip()

            if amount_col:
                amount = parse_amount(row.get(amount_col))
                if amount is not None and args.invert_amount:
                    amount = -amount
            else:
                debit = parse_amount(row.get(debit_col)) if debit_col else None
                credit = parse_amount(row.get(credit_col)) if credit_col else None
                if debit is None and credit is None:
                    amount = None
                else:
                    amount = (credit or 0.0) - (debit or 0.0)

            if date is None or not desc or amount is None:
                reasons = []
                if date is None:
                    reasons.append(f"unparseable date {raw_date!r}")
                if not desc:
                    reasons.append("empty description")
                if amount is None:
                    reasons.append("unparseable amount")
                skipped.append({"line": line_no, "reason": "; ".join(reasons)})
                continue

            transactions.append({"date": date, "description": desc, "amount": round(amount, 2)})

    transactions.sort(key=lambda t: t["date"])

    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(transactions, f, indent=2)

    print(f"Parsed {len(transactions)} transactions -> {args.output}")
    print(f"Columns used -> date: {date_col!r}, description: {desc_col!r}, "
          f"amount: {amount_col!r}, debit: {debit_col!r}, credit: {credit_col!r}")
    if transactions:
        print(f"Date range: {transactions[0]['date']} to {transactions[-1]['date']}")
        total = sum(t["amount"] for t in transactions)
        print(f"Net of all rows (income - expenses): {total:.2f}  "
              "(sanity-check this against the real statement; if expenses look "
              "positive here, re-run with --invert-amount)")
    if skipped:
        print(f"Skipped {len(skipped)} row(s) that couldn't be parsed:")
        for s in skipped[:5]:
            print(f"  line {s['line']}: {s['reason']}")
        if len(skipped) > 5:
            print(f"  ... and {len(skipped) - 5} more")


if __name__ == "__main__":
    main()
