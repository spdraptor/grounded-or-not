# Grounded or Not

A small, deterministic Python checker that compares an AI support answer against a reference policy document and returns a verdict for each claim (`supported`, `partial`, `unsupported`, `contradicted`, or `off_topic`), plus any required policy facts the answer left out.

Zero external dependencies and no paid API keys required (Python 3.9+ standard library only).

## Run in one command

Run the 5 built-in example cases:

```bash
python3 -m grounded_checker --demo
```

Run the test suite:

```bash
python3 -m unittest discover -s tests -v
```

Check your own reference and answer text:

```bash
python3 -m grounded_checker \
  --ref-text "Customers may return unopened items within 30 days of delivery. Original receipt required." \
  --ans-text "You can return unopened items within 30 days of delivery, and we include a free gift card." \
  --require "original receipt"
```

Add `--json` to any command for structured JSON output.

## How it works

1. **Claim splitting:** Breaks the AI answer into sentences and compound clauses (splitting on `; `, `, and `, `, but `, `, plus `) so mixed answers get per-claim verdicts instead of one blurry score.
2. **Content & numeric extraction:** Normalizes common support terms (`refunded` -> `refund`, `working` -> `business`, plurals) and extracts numbers with units (`30 days`, `5-7 business days`, `$25`, `100%`).
3. **Verdict rules:**
   - `off_topic`: Claim shares almost no terms (<15% overlap) with the reference document.
   - `contradicted`: High topical overlap with a reference sentence, plus either an antonym pair (`refundable` vs `non-refundable`), a negation flip, or a conflicting number/timeframe (`60 days` vs `30 days`).
   - `supported`: Strong token overlap against the matched reference sentence(s), consistent polarity, and every number/unit in the claim exists in the reference.
   - `partial`: Moderate overlap with the reference, but adds unstated details.
   - `unsupported`: Policy-domain claim or invented number not backed by the reference.
4. **Missing required facts:** Optionally checks a list of mandatory policy conditions (such as `original receipt`) and flags anything the answer omitted.

## Example cases included (`examples/cases.py`)

1. **Fully supported** — 30-day return window, original packaging/receipt, 5-7 business day refund.
2. **Unsupported** — Invents a `$25` loyalty voucher and 24/7 VIP concierge hotline.
3. **In-between (`partial`)** — Gets the 30-day return window right, adds an unstated free overnight courier pickup, and omits required `original receipt` and `original packaging` conditions.
4. **Contradicted** — Claims digital gift cards are refundable within 60 days when the policy says non-refundable and 30 days.
5. **Off-topic** — Unrelated weather commentary.

## Where this checker gets it wrong

Because it is purely lexical and rule-based:

- **Paraphrases without shared words:** If the policy says *"items must be sealed"* and the answer says *"the box cannot have been opened"*, token overlap is low and it will under-score a valid claim as `partial` or `unsupported`.
- **Cross-sentence reasoning:** Checking against the single best-matching sentence misses claims that combine conditions spread across two different paragraphs.
- **Double negatives and conditional exceptions:** Sentences like *"We do not disallow returns unless the seal is broken"* can trip simple negation-count parity.
- **Implicit domain math:** It treats `2 weeks` and `14 days` as different units unless converted to a common base unit.

## What I would change with more time

I would turn this into a two-stage hybrid checker: keep these fast deterministic rules as a first pass for hard failures (numbers, timeframes, negations, and required-fact checklists), and route only ambiguous `partial` / low-overlap claims to a small NLI cross-encoder (or a structured-output LLM verifier) that handles paraphrasing and multi-sentence entailment. For live call-checking workflows like frty2 Assure, I would also run the required-fact checklist incrementally over streaming transcript chunks so missing disclosures get flagged before the call ends.
