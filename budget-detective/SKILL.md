---
name: budget-detective
description: Analyzes a bank or credit-card statement export (CSV, or a PDF/screenshot transcribed to CSV) to categorize every transaction, detect recurring subscriptions, flag unusually large charges, and build a self-contained HTML spending dashboard. Use this skill whenever the user shares transaction data and wants to understand their spending, asks "where does my money go", wants to find forgotten or duplicate subscriptions, wants a budget breakdown, or asks for a spending summary/report -- even if they never say the word "budget" or "dashboard". Also trigger on mentions of bank statements, credit card exports, Mint/YNAB-style category breakdowns, or personal/business expense analysis.
---

# Budget Detective

Turn a raw transaction export into a categorized spending picture: totals by
category and month, likely subscriptions, unusually large charges, and an
HTML dashboard the user can open in any browser. Nothing here calls a
network service -- all of it runs locally with the Python standard library.

## Why this is a script pipeline, not just reasoning about the CSV

Categorizing 500 transactions by eye, correctly and the same way every time,
is exactly the kind of repetitive, deterministic work a script does better
than a model reading row by row. The taxonomy match in `categorize.py` is
reproducible and auditable -- the user can see *why* a transaction landed in
a category. Reserve your own judgment for the parts that genuinely need it:
picking category names for weird merchant strings the taxonomy missed, and
narrating the results.

## Pipeline

Run these from `scripts/` in order, each command's output feeding the next.
Do the work in a scratch directory (or wherever the user's file already
lives) -- these are intermediate files, not deliverables.

1. **Normalize the export.**
   ```
   python parse_statement.py /path/to/export.csv -o transactions.json
   ```
   Handles the common column-naming variance across banks automatically
   (`Date`/`Posted Date`, `Description`/`Memo`/`Payee`, a single signed
   `Amount` column or separate `Debit`/`Credit` columns). Read its printed
   summary: it reports which columns it picked and the date range. **Sanity
   check the printed net total against what the user expects** -- if
   expenses are coming through as positive numbers instead of negative, rerun
   with `--invert-amount`. If column detection fails outright, it lists the
   headers it saw so you can pass `--date-col` / `--description-col` /
   `--amount-col` explicitly.

   If the user's statement is a PDF or a screenshot instead of a CSV: read it
   yourself (you can read PDFs and images directly), transcribe the
   transactions into a CSV with `date,description,amount` columns, then feed
   that into this same step. Don't try to build a PDF parser -- transcription
   by reading is more reliable across the wide variety of statement layouts.

2. **Categorize.**
   ```
   python categorize.py transactions.json -t ../references/category_taxonomy.json -o categorized.json
   ```
   Matches each description against `references/category_taxonomy.json`
   (deterministic substring matching, documented in
   `references/category_taxonomy.md`). It prints every merchant left
   "Uncategorized" ranked by total spend. For any that are obviously a
   real category (use judgment on the merchant string), write a small
   `overrides.json` like `{"TST* CORNER MKT": "Groceries"}` and rerun with
   `--overrides overrides.json`. Don't hand-categorize silently in your head
   and skip this step -- the override file is what makes the dashboard's
   categories match what you tell the user.

3. **Analyze.**
   ```
   python analyze.py categorized.json -o insights.json
   ```
   Computes category/month totals, top merchants, detects recurring charges
   (same normalized merchant, regular cadence, stable amount), and flags
   transactions well above their category's typical amount. Read the printed
   summary before moving on -- it's your source for the numbers you'll
   narrate to the user.

4. **Build the dashboard.**
   ```
   python build_dashboard.py categorized.json insights.json -o dashboard.html
   ```
   Produces one self-contained HTML file (`assets/dashboard_template.html`
   is the source template -- don't edit it per-run, the script just injects
   data into it). Tell the user to open it directly in a browser; there's no
   server involved and it makes no network requests.

## After the pipeline runs

Don't just hand over the dashboard file and stop. Read `insights.json` and
give a short narrated summary in the chat: total spend, the 2-3 biggest
categories, the most expensive or most surprising recurring charge, and any
anomalies worth a second look. The dashboard is for exploring; the chat
summary is what most users will actually read first.

If the user asks follow-up questions ("why is dining so high", "which
subscriptions could I cut") answer from `insights.json` and `categorized.json`
directly rather than re-deriving totals by hand.

## Handling edge cases

- **Multiple accounts / statements**: parse each export separately, then
  concatenate the resulting `transactions.json` arrays (a plain JSON list
  merge) before running `categorize.py`. Watch for the same real-world
  transaction appearing twice (e.g. a credit card payment on both the
  checking and the card statement) -- ask the user rather than guessing
  whether to exclude transfers between their own accounts.
- **Shared/business expenses mixed with personal**: the taxonomy has no
  concept of this; if it matters to the user, filter `categorized.json` by
  category or description before the analyze step, or run two passes.
- **Non-US bank formats / currencies**: the taxonomy
  (`category_taxonomy.json`) is US-merchant-centric and the dashboard labels
  amounts with `$`. For other currencies, tell the user the dollar sign is
  cosmetic (the numbers are whatever unit the statement used); for other
  regions, expect more "Uncategorized" merchants and build out
  `category_taxonomy.json` with local chains as they show up.
- **A category taxonomy edit should be reusable**: if a merchant pattern is
  generic (a chain, a common subscription), add it to
  `references/category_taxonomy.json` directly instead of an overrides file,
  so the next run -- and the next user of this skill -- benefits too.

## Privacy

Everything runs locally and the dashboard makes no network calls. Still,
transaction data is sensitive -- don't paste raw statement contents into
anything other than the working files this pipeline creates, and don't
suggest uploading the CSV or the dashboard anywhere.

## Disclaimer to pass along

This is pattern-matching, not financial advice. Recurring-charge detection
and anomaly flags are heuristics and will occasionally mislabel something
(a biannual insurance payment can look like an anomaly; a landscaper billed
every 4 weeks can look like a subscription). Tell the user to verify before
acting on anything, especially before canceling a "subscription" it found.
