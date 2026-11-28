# Expense Claims Automation – Prototype

Galilee Internship Programme 2027 · Pre-Interview Assignment, Task 2 · Kenzie Aveline

A working prototype that automates the expense-claim process end to end:

1. **Submit**: the employee uploads a receipt photo or PDF.
2. **Read**: AI (Google Gemini) extracts merchant, date, amount, currency, category and whether alcohol is on the bill. The employee confirms or corrects these fields, and any corrections are logged.
3. **Check**: the policy engine checks the claim against the expense policy:
   - **blocks** duplicates, missing receipts or purpose, and client entertainment without attendees
   - **flags** late receipts, over-limit spend, alcohol and weekend spend
   - converts foreign currency to SGD
4. **Approve**: the claim goes to the employee's manager. Claims of S$1,000 or more also need the Managing Director. Nobody can approve their own claim, and approving a flagged claim requires a comment.
5. **Pay and export**: Finance pays in batches, with one transfer per employee, and exports an accounting-ready CSV (account codes, FX rate, approvers).
6. **Monitor**: a dashboard shows spend and flags, and an audit trail records every action with who did it and when.

All people, merchants and receipts are fictional.

## Run it on your computer

```bash
pip install -r requirements.txt
streamlit run app.py
```

The app opens in your browser. It works **without an AI key** in demo mode: the sample receipts in `sample_receipts/` use pre-recorded extraction results. For any other receipt you type the fields in, and every other step still works.

## Turn on AI receipt reading (optional)

1. Get a free Gemini API key at Google AI Studio (aistudio.google.com) → "Get API key".
2. Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and paste your key in.
3. Restart the app. The sidebar will show "AI receipt reading: ON".

Never share or commit `secrets.toml`; it's already excluded in `.gitignore`.

## Test cases

`sample_receipts/TEST_CASES.md` lists the nine sample receipts and the policy rule each one tests (clean claim, duplicate, late receipt, alcohol, weekend, over-limit, foreign currency, second approval, attendees required).

## Changing the policy

Edit `policy_config.json` to change spending limits, account codes, the 30-day rule, the second-approval threshold or FX rates. No code changes are needed.

## Files

| File | What it does |
|---|---|
| `app.py` | The Streamlit app (all screens) |
| `extractor.py` | Receipt reading: Gemini AI, demo mode or manual entry |
| `policy.py` | Policy rules engine |
| `policy_config.json` | The expense policy as editable settings |
| `db.py` | SQLite storage for claims and the audit trail |
| `tools/make_sample_receipts.py` | Generates the fictional sample receipts |

## What I'd build next

- Single sign-on with Google Workspace or Microsoft 365, so roles come from company accounts.
- Live MAS exchange rates instead of illustrative ones.
- Direct posting to Xero or QuickBooks, and bank payment files (FAST/GIRO).
- Card-feed matching for corporate cards.
- Email or Slack notifications for approvers.
