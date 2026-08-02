# Budget Detective

A [Claude Skill](https://github.com/anthropics/skills) that turns a raw bank or
credit-card CSV export into a categorized spending breakdown, a list of
recurring subscriptions you might have forgotten about, flagged unusual
charges, and a self-contained HTML dashboard — all computed locally, no
network calls, no upload anywhere.

![Budget Detective dashboard preview](screenshot.png)

## Why

"Where does my money go" is a question almost anyone with a bank account has,
and answering it well needs two things models are individually good at but
rarely combine: **deterministic, auditable categorization** (a script, not a
guess, so the same transaction always lands in the same category) and
**judgment on the merchants a script can't recognize** (Claude reading a
cryptic descriptor and figuring out it's the corner grocery store). This skill
is built as a pipeline for exactly that split — see
[`budget-detective/SKILL.md`](budget-detective/SKILL.md) for how it's wired.

## What it does

1. **Normalizes** almost any bank's CSV export — different banks name their
   date/description/amount columns differently, some use a single signed
   Amount column, others split Debit/Credit — into one canonical format.
2. **Categorizes** every transaction against an editable, human-readable
   taxonomy (groceries, dining, subscriptions, utilities, etc.), matched by
   deterministic substring rules so results are reproducible and auditable.
3. **Detects recurring charges** — same merchant, regular cadence (weekly/
   monthly/quarterly/yearly), stable amount — and estimates their annual cost.
4. **Flags unusual transactions** — expenses well above what's typical for
   their category — while correctly *not* flagging your regular recurring
   subscription just because it costs more than your other regular
   subscriptions.
5. **Builds a dashboard**: one dependency-free HTML file with a spending
   breakdown, a monthly trend line, the recurring-charges and anomalies
   tables, and a searchable/sortable transaction table. Open it in any
   browser; it never phones home.

Try it yourself: open [`examples/sample_dashboard.html`](examples/sample_dashboard.html)
directly in a browser — it's the real output of this pipeline run against
[`examples/sample_transactions.csv`](examples/sample_transactions.csv).

## Installing the skill

Copy (or symlink) the `budget-detective/` folder into your Claude Skills
directory:

- **Claude Code (per-project):** `.claude/skills/budget-detective/`
- **Claude Code (all projects):** `~/.claude/skills/budget-detective/`
- **Claude.ai / Claude Desktop:** zip the `budget-detective/` folder and
  upload it as a custom skill in Settings → Capabilities → Skills.

Requires Python 3 on the machine running the skill's scripts — everything
uses only the standard library, so there's nothing to `pip install`.

## Using it

Just hand Claude a statement export and ask a normal question:

> "Here's my checking account export for the last few months, where's my
> money actually going?"
>
> "Can you find any subscriptions I've forgotten about in this CSV?"
>
> "Build me a spending dashboard from this credit card statement."

Claude runs the pipeline (`parse_statement.py` → `categorize.py` →
`analyze.py` → `build_dashboard.py`), reviews the results, and narrates a
summary before handing you the dashboard file.

## Repository layout

```
budget-detective/
  SKILL.md                        instructions Claude follows
  scripts/
    parse_statement.py            normalize a raw CSV export
    categorize.py                 deterministic merchant -> category matching
    analyze.py                    aggregates, subscription + anomaly detection
    build_dashboard.py            renders the HTML dashboard
  references/
    category_taxonomy.json        editable merchant -> category rules
    category_taxonomy.md          how to extend the taxonomy
  assets/
    dashboard_template.html       the dashboard, before data is injected
examples/
  sample_transactions.csv         synthetic example statement
  sample_dashboard.html           the pipeline's output on that example
```

## Extending the taxonomy

`category_taxonomy.json` is US-bank-centric out of the box. If you run this
against transactions from a different country or a merchant it doesn't
recognize, `categorize.py` prints every unmatched merchant ranked by spend —
add a pattern to the taxonomy (see
[`category_taxonomy.md`](budget-detective/references/category_taxonomy.md))
and open a PR. Better merchant coverage helps everyone who uses this skill.

## Privacy

Every script runs locally and reads/writes only the files you point it at.
The generated dashboard is a static HTML file with the data inlined — opening
it makes no network requests. Don't upload your statement CSV or the
generated dashboard anywhere you wouldn't otherwise share your bank
statement.

## Disclaimer

This is automated pattern-matching, not financial advice. Recurring-charge
and anomaly detection are heuristics and will occasionally misfire (a
biannual bill can look anomalous; an irregular but genuinely recurring
payment can be missed). Verify before acting on anything — especially before
canceling something it calls a "subscription."

## License

[MIT](LICENSE)
