# Category taxonomy

`category_taxonomy.json` is the merchant-matching table `scripts/categorize.py` uses to
assign a category to each transaction deterministically — no model call needed for the
common case. It is a list of `{"name": ..., "patterns": [...]}` objects, checked **in
order**; the first pattern that appears as a case-insensitive substring of the
transaction description wins. That's why more specific categories (e.g. "Subscriptions &
Streaming" catching `NETFLIX`) are listed before broad catch-alls (e.g. "Shopping &
Retail" catching `AMAZON`).

## Editing it

- Patterns are plain substrings, not regex — `"UBER"` matches `UBER TRIP 8842` and
  `UBER EATS`. If a merchant needs to be split across two categories (e.g. Uber rides
  vs. Uber Eats), put the more specific pattern (`"UBER EATS"`, `"UBER *TRIP"`) in an
  earlier category than the generic one.
- Add a new category by appending a new `{"name": ..., "patterns": [...]}` object
  anywhere in the list — position controls priority, not alphabetical or anything else.
- This starter taxonomy is US-bank-centric. For other regions, add local grocery
  chains, transit systems, and utility providers — `categorize.py` prints every
  unmatched merchant with its total spend after each run, which is the fastest way to
  see what's missing.

## What happens when nothing matches

`categorize.py` labels unmatched expenses `"Uncategorized"` and prints them sorted by
total spend. Don't try to out-guess every merchant in this file — for the handful that
remain uncategorized, use judgment on the transaction description (a person, not a
script, is often the only one who knows "TST* CORNER MKT 4471" is the corner grocery
store) and write the mapping to an overrides file:

```json
{ "TST* CORNER MKT": "Groceries", "SQ *JANES BAKE": "Dining & Coffee" }
```

then re-run `categorize.py --overrides overrides.json`. Overrides are checked before
the taxonomy, so they win on conflicts. Keep genuinely reusable ones (a recurring
merchant with a cryptic descriptor) — fold one-off matches back into
`category_taxonomy.json` instead if they're a common merchant others would hit too.
