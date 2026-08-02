#!/usr/bin/env python3
"""Render the self-contained HTML dashboard from categorized transactions + insights.

Usage:
    python build_dashboard.py categorized.json insights.json -o dashboard.html
"""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_TEMPLATE = Path(__file__).resolve().parent.parent / "assets" / "dashboard_template.html"
PLACEHOLDER = "__BUDGET_DATA__"


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("categorized_json")
    ap.add_argument("insights_json")
    ap.add_argument("-o", "--output", default="dashboard.html")
    ap.add_argument("--template", default=str(DEFAULT_TEMPLATE))
    args = ap.parse_args()

    with open(args.categorized_json, encoding="utf-8") as f:
        transactions = json.load(f)
    with open(args.insights_json, encoding="utf-8") as f:
        insights = json.load(f)

    data = {
        "generatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "dateRange": insights.get("date_range"),
        "totalIncome": insights.get("total_income", 0),
        "totalExpenses": insights.get("total_expenses", 0),
        "net": insights.get("net", 0),
        "spendByCategory": insights.get("spend_by_category", {}),
        "spendByMonth": insights.get("spend_by_month", {}),
        "topMerchants": insights.get("top_merchants", []),
        "subscriptions": insights.get("subscriptions", []),
        "subscriptionsAnnualTotal": insights.get("subscriptions_estimated_annual_total", 0),
        "anomalies": insights.get("anomalies", []),
        "transactions": transactions,
    }

    template_path = Path(args.template)
    html = template_path.read_text(encoding="utf-8")
    if PLACEHOLDER not in html:
        raise SystemExit(f"Template at {template_path} is missing the {PLACEHOLDER} placeholder.")

    # Escape "</" so a transaction description can never prematurely close the
    # surrounding <script> tag when embedded as inline JSON.
    payload = json.dumps(data).replace("</", "<\\/")
    html = html.replace(PLACEHOLDER, payload)

    output_path = Path(args.output)
    output_path.write_text(html, encoding="utf-8")
    print(f"Wrote dashboard -> {output_path}")
    print("Open it directly in a browser -- it's fully self-contained, no server and no network calls.")


if __name__ == "__main__":
    main()
