"""Expense policy engine: turns a draft claim into a list of policy findings.

Each finding has a severity:
  block - the claim cannot be submitted until fixed
  flag  - the claim can be submitted, but the approver sees the warning
  info  - for information only (e.g. currency conversion, second approval needed)
"""
import json
from datetime import date
from pathlib import Path

POLICY = json.loads((Path(__file__).parent / "policy_config.json").read_text())


def to_sgd(amount, currency):
    rate = POLICY["fx_to_sgd"].get(currency)
    if rate is None or amount is None:
        return None, None
    return round(amount * rate, 2), rate


def check_claim(claim, existing_claims, today=None):
    """claim: dict with keys merchant, receipt_date (date), amount, currency, category,
    purpose, attendees, has_alcohol, receipt_hash, ai_confidence (optional).
    existing_claims: list of dicts already in the system (for duplicate checks)."""
    today = today or date.today()
    f = []
    add = lambda sev, code, msg: f.append({"severity": sev, "code": code, "message": msg})

    # --- completeness
    if not claim.get("receipt_hash"):
        add("block", "NO_RECEIPT", "A receipt image or PDF is required.")
    if not (claim.get("purpose") or "").strip():
        add("block", "NO_PURPOSE", "Business purpose is required.")
    if not claim.get("amount") or claim["amount"] <= 0:
        add("block", "NO_AMOUNT", "Amount must be greater than zero.")
    if claim.get("currency") not in POLICY["fx_to_sgd"]:
        add("block", "CURRENCY", f"Currency {claim.get('currency')} is not supported.")

    cat = claim.get("category")
    rd = claim.get("receipt_date")
    amount_sgd, rate = to_sgd(claim.get("amount"), claim.get("currency"))

    # --- dates
    if rd:
        if rd > today:
            add("block", "FUTURE_DATE", "Receipt date is in the future.")
        age = (today - rd).days
        if age > POLICY["receipt_max_age_days"]:
            add("flag", "LATE", f"Receipt is {age} days old (policy: submit within {POLICY['receipt_max_age_days']} days).")
        if rd.weekday() >= 5:
            add("flag", "WEEKEND", f"Spent on a {rd.strftime('%A')}: approver to confirm business purpose.")

    # --- category rules
    if cat in POLICY["categories"] and amount_sgd is not None:
        limit = POLICY["categories"][cat]["limit_sgd"]
        if amount_sgd > limit:
            add("flag", "OVER_LIMIT", f"S${amount_sgd:,.2f} exceeds the {cat} limit of S${limit:,.0f}.")
    if cat in POLICY["attendees_required_for"] and not (claim.get("attendees") or "").strip():
        add("block", "NO_ATTENDEES", "Client entertainment needs the names and companies of attendees.")
    if claim.get("has_alcohol") and cat not in POLICY["alcohol_allowed_for"]:
        add("flag", "ALCOHOL", "Receipt includes alcohol, which is only reimbursable for client entertainment.")

    # --- duplicates
    for c in existing_claims:
        if c.get("status") == "Rejected":
            continue
        if claim.get("receipt_hash") and c.get("receipt_hash") == claim.get("receipt_hash"):
            add("block", "DUPLICATE", f"This exact receipt was already submitted as {c['id']}.")
            break
        if (c.get("merchant", "").lower() == (claim.get("merchant") or "").lower()
                and str(c.get("receipt_date")) == str(rd)
                and abs((c.get("amount") or 0) - (claim.get("amount") or 0)) < 0.01):
            add("flag", "POSSIBLE_DUPLICATE", f"Same merchant, date and amount as {c['id']}.")
            break

    # --- information
    if claim.get("currency") and claim["currency"] != POLICY["base_currency"] and rate:
        add("info", "FX", f"Converted {claim['currency']} {claim['amount']:,.2f} at {rate} = S${amount_sgd:,.2f} (illustrative rate).")
    if amount_sgd is not None and amount_sgd >= POLICY["second_approval_threshold_sgd"]:
        add("info", "SECOND_APPROVAL", f"S${amount_sgd:,.2f} is at or above S${POLICY['second_approval_threshold_sgd']:,} and needs a second approval (Managing Director).")
    conf = claim.get("ai_confidence")
    if conf is not None and conf < POLICY["ai_confidence_threshold"]:
        add("flag", "LOW_CONFIDENCE", f"AI confidence {conf:.0%}: please double-check the extracted fields.")

    return f, amount_sgd


def can_submit(findings):
    return not any(x["severity"] == "block" for x in findings)
