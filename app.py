"""Galilee expense claims prototype (Streamlit).
Run locally:  streamlit run app.py
"""
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd
import streamlit as st

import db
from extractor import extract, file_hash, get_api_key
import extractor as extractor_mod
from policy import POLICY, check_claim, can_submit, to_sgd

st.set_page_config(page_title="Expense Claims | Prototype", page_icon="🧾", layout="wide")

HERE = Path(__file__).parent
RECEIPT_DIR = HERE / "data" / "receipts"
RECEIPT_DIR.mkdir(parents=True, exist_ok=True)

# Fictional demo users
EMPLOYEES = {
    "Alex Lim": {"title": "Investment Analyst", "manager": "Daniel Koh"},
    "Priya Nair": {"title": "Operations Associate", "manager": "Daniel Koh"},
    "Daniel Koh": {"title": "Portfolio Manager", "manager": "Sarah Wong"},
}
APPROVERS = {"Daniel Koh": "Portfolio Manager", "Sarah Wong": "Managing Director (second approver)"}
FINANCE = "Mei Ling Chua"
MD = "Sarah Wong"
CATEGORIES = list(POLICY["categories"])
CURRENCIES = list(POLICY["fx_to_sgd"])
SEV_ICON = {"block": "⛔", "flag": "⚠️", "info": "ℹ️"}

c = db.conn()


# ---------------------------------------------------------------- sample history
def seed_history():
    """Loads fictional past claims so the dashboard and finance views have data."""
    hist = [
        ("Alex Lim", "2026-10-06", "Kopi & Co Bistro", 38.50, "SGD", "Meals (staff)", "Team lunch after IC meeting", "", False, "Paid"),
        ("Priya Nair", "2026-10-09", "LionCity Taxi", 22.10, "SGD", "Local transport", "Trip to custodian bank", "", False, "Paid"),
        ("Daniel Koh", "2026-10-14", "Marina Grill House", 312.00, "SGD", "Client entertainment", "Dinner with prospective investor", "J. Tan (Family office X)", True, "Paid"),
        ("Alex Lim", "2026-10-20", "Riverside Hotel Phnom Penh", 255.00, "USD", "Travel - accommodation", "Site visit, Phnom Penh property fund", "", False, "Paid"),
        ("Priya Nair", "2026-10-27", "Orchard Paper Co.", 48.20, "SGD", "Office supplies", "Printer paper for investor reports", "", False, "Paid"),
        ("Alex Lim", "2026-11-03", "Harbour Bar & Kitchen", 120.00, "SGD", "Meals (staff)", "Team drinks", "", True, "Rejected"),
        ("Daniel Koh", "2026-11-05", "Budget Air", 640.00, "SGD", "Travel - airfare", "Return flight SIN-PNH for fund visit", "", False, "Approved"),
        ("Priya Nair", "2026-11-10", "KL Ride", 52.00, "MYR", "Local transport", "Meeting with KL fund administrator", "", False, "Approved"),
        ("Alex Lim", "2026-11-12", "Asia REIT Summit", 780.00, "SGD", "Training & conferences", "Conference on SE Asian REITs", "", False, "Approved"),
    ]
    for i, (emp, rd, merch, amt, cur, cat, purpose, att, alc, status) in enumerate(hist):
        rdate = date.fromisoformat(rd)
        sub = datetime.combine(rdate + timedelta(days=1 + i % 3), datetime.min.time()) + timedelta(hours=10)
        appr = sub + timedelta(hours=5 + 7 * (i % 4))
        claim = dict(employee=emp, merchant=merch, receipt_date=rdate, amount=amt, currency=cur, category=cat,
                     purpose=purpose, attendees=att, has_alcohol=alc, receipt_hash=f"sample-history-{i}")
        findings, amount_sgd = check_claim(claim, [], today=rdate + timedelta(days=2))
        cid = db.next_id(c)
        approver = EMPLOYEES[emp]["manager"]
        db.insert_claim(c, {**claim, "id": cid, "submitted_at": sub.strftime("%Y-%m-%d %H:%M:%S"), "receipt_file": "",
                            "fx_rate": to_sgd(amt, cur)[1], "amount_sgd": amount_sgd, "extraction_source": "Sample history",
                            "findings": findings, "status": status, "approver": approver,
                            "approved_at": appr.strftime("%Y-%m-%d %H:%M:%S"),
                            "decision_comment": "Alcohol on staff meal - not reimbursable" if status == "Rejected" else "",
                            "paid_at": (appr + timedelta(days=3)).strftime("%Y-%m-%d %H:%M:%S") if status == "Paid" else None})
        db.log(c, cid, emp, "Submitted", f"{cur} {amt:,.2f} - {merch}", ts=sub.strftime("%Y-%m-%d %H:%M:%S"))
        db.log(c, cid, approver, "Rejected" if status == "Rejected" else "Approved", "", ts=appr.strftime("%Y-%m-%d %H:%M:%S"))
        if status == "Paid":
            db.log(c, cid, FINANCE, "Marked as paid", "", ts=(appr + timedelta(days=3)).strftime("%Y-%m-%d %H:%M:%S"))
    c.commit()


if not db.all_claims(c):
    seed_history()

# ---------------------------------------------------------------- sidebar
with st.sidebar:
    st.title("🧾 Expense Claims")
    st.caption("Prototype for Galilee Investment Management (fictional demo users and data)")
    page = st.radio("Go to", ["1. Submit a claim", "2. Approve claims", "3. Finance & export",
                              "4. Dashboard", "5. Audit trail", "Expense policy"])
    st.divider()
    if get_api_key():
        st.success("AI receipt reading: ON")
    else:
        st.info("AI receipt reading: DEMO MODE\n\nSample receipts use pre-recorded results. Add a GEMINI_API_KEY to read any receipt.")
    today = st.date_input("Policy date ('today')", value=date.today(),
                          help="Lets you demo the date rules (e.g. the 30-day limit) on any day.")
    with st.expander("Demo controls"):
        if st.button("Reset demo data"):
            db.reset(c)
            c.commit()
            for f in RECEIPT_DIR.glob("*"):
                f.unlink()
            seed_history()
            st.session_state.clear()
            st.rerun()


def show_findings(findings):
    if not findings:
        st.success("✅ No policy issues found.")
    for x in findings:
        msg = f"{SEV_ICON[x['severity']]} {x['message']}"
        {"block": st.error, "flag": st.warning, "info": st.info}[x["severity"]](msg)


def show_receipt(path):
    p = HERE / path if path else None
    if p and p.exists():
        if p.suffix.lower() == ".pdf":
            st.download_button("Open receipt PDF", p.read_bytes(), file_name=p.name, key=f"dl-{p.name}")
        else:
            st.image(str(p), width=280)
    else:
        st.caption("(sample history - no receipt file)")


# ---------------------------------------------------------------- 1. submit
if page == "1. Submit a claim":
    st.header("Submit an expense claim")
    emp = st.selectbox("Employee", list(EMPLOYEES), format_func=lambda e: f"{e} - {EMPLOYEES[e]['title']}")
    up = st.file_uploader("Upload receipt (photo or PDF)", type=["png", "jpg", "jpeg", "pdf"])
    if up:
        data = up.getvalue()
        h = file_hash(data)
        if st.session_state.get("hash") != h:  # new file -> extract once
            with st.spinner("Reading receipt..."):
                fields, source, err = extract(data, up.type or "image/png")
            st.session_state.update(hash=h, fields=fields or {}, source=source, err=err, data=data, name=up.name,
                                    tech=extractor_mod.LAST_ERROR)
        fields, source = st.session_state["fields"], st.session_state["source"]

        col1, col2 = st.columns([1, 2])
        with col1:
            if up.type == "application/pdf":
                st.caption(f"📄 {up.name}")
            else:
                st.image(data, width=280)
        with col2:
            st.caption(f"Extraction: **{source}**")
            if st.session_state.get("err"):
                st.info(st.session_state["err"], icon="ℹ️")
                if st.session_state.get("tech"):
                    with st.expander("Technical details"):
                        st.code(st.session_state["tech"], language=None)
            st.markdown("**Check the details below. Correct anything the AI got wrong.**")
            a, b = st.columns(2)
            merchant = a.text_input("Merchant", fields.get("merchant") or "", key=f"m{h}")
            try:
                d0 = date.fromisoformat(fields.get("receipt_date") or "")
            except ValueError:
                d0 = today
            rdate = b.date_input("Receipt date", d0, key=f"d{h}")
            amount = a.number_input("Amount (total paid)", min_value=0.0, value=float(fields.get("amount") or 0.0),
                                    step=0.01, format="%.2f", key=f"a{h}")
            cur0 = fields.get("currency") if fields.get("currency") in CURRENCIES else "SGD"
            currency = b.selectbox("Currency", CURRENCIES, index=CURRENCIES.index(cur0), key=f"c{h}")
            cat0 = fields.get("category") if fields.get("category") in CATEGORIES else "Other"
            category = a.selectbox("Category", CATEGORIES, index=CATEGORIES.index(cat0), key=f"k{h}")
            has_alcohol = b.checkbox("Receipt includes alcohol", bool(fields.get("has_alcohol")), key=f"al{h}")
            purpose = st.text_area("Business purpose", placeholder="e.g. Site visit for the Phnom Penh property fund", key=f"p{h}")
            attendees = ""
            if category in POLICY["attendees_required_for"]:
                attendees = st.text_input("Attendees (names and companies)", key=f"att{h}")

        claim = dict(employee=emp, merchant=merchant, receipt_date=rdate, amount=amount, currency=currency,
                     category=category, purpose=purpose, attendees=attendees, has_alcohol=has_alcohol,
                     receipt_hash=h, ai_confidence=fields.get("confidence"))
        findings, amount_sgd = check_claim(claim, db.all_claims(c), today=today)
        st.subheader("Policy check")
        show_findings(findings)

        if st.button("Submit claim", type="primary", disabled=not can_submit(findings)):
            cid = db.next_id(c)
            path = RECEIPT_DIR / f"{cid}{Path(st.session_state['name']).suffix.lower()}"
            path.write_bytes(st.session_state["data"])
            db.insert_claim(c, {**claim, "id": cid, "receipt_file": str(path.relative_to(HERE)),
                                "fx_rate": to_sgd(amount, currency)[1], "amount_sgd": amount_sgd,
                                "extraction_source": source,
                                "findings": [x for x in findings if x["severity"] != "block"],
                                "status": "Pending manager"})
            db.log(c, cid, emp, "Submitted", f"{currency} {amount:,.2f} - {merchant} ({category})")
            db.log(c, cid, "System", "Receipt read", source)
            # record any corrections the employee made to the AI's reading
            edits = [f"{k}: {fields.get(k)} -> {v}" for k, v in
                     [("merchant", merchant), ("amount", amount), ("currency", currency), ("category", category)]
                     if fields and fields.get(k) is not None and str(fields.get(k)) != str(v)]
            if fields and fields.get("receipt_date") and fields["receipt_date"] != rdate.isoformat():
                edits.append(f"receipt_date: {fields['receipt_date']} -> {rdate.isoformat()}")
            if edits:
                db.log(c, cid, emp, "Corrected AI fields", "; ".join(edits))
            flags = [x["code"] for x in findings if x["severity"] == "flag"]
            db.log(c, cid, "System", "Policy check", ", ".join(flags) if flags else "No flags")
            c.commit()
            st.session_state.pop("hash", None)
            st.success(f"Submitted as **{cid}** and sent to {EMPLOYEES[emp]['manager']} for approval.")
            st.balloons()
    else:
        st.info("Tip: try the files in the `sample_receipts` folder - each one tests a different policy rule.")

# ---------------------------------------------------------------- 2. approve
elif page == "2. Approve claims":
    st.header("Approve claims")
    approver = st.selectbox("Approver", list(APPROVERS), format_func=lambda a: f"{a} - {APPROVERS[a]}")
    claims = db.all_claims(c)
    queue = [x for x in claims if
             (x["status"] == "Pending manager" and EMPLOYEES[x["employee"]]["manager"] == approver)
             or (x["status"] == "Pending MD" and approver == MD)]
    st.caption(f"{len(queue)} claim(s) waiting for {approver}.")
    for x in queue:
        flags = [f for f in x["findings"] if f["severity"] == "flag"]
        label = f"{x['id']} | {x['employee']} | {x['merchant']} | S${x['amount_sgd']:,.2f} | {x['category']}" + (f" | ⚠️ {len(flags)} flag(s)" if flags else " | ✅ clean")
        with st.expander(label, expanded=bool(flags)):
            l, r = st.columns([1, 2])
            with l:
                show_receipt(x["receipt_file"])
            with r:
                st.markdown(f"**Purpose:** {x['purpose']}  \n**Receipt date:** {x['receipt_date']}  \n"
                            f"**Amount:** {x['currency']} {x['amount']:,.2f} (S${x['amount_sgd']:,.2f})  \n"
                            f"**Read by:** {x['extraction_source']}" + (f"  \n**Attendees:** {x['attendees']}" if x["attendees"] else ""))
                if x["status"] == "Pending MD":
                    st.info(f"Already approved by {x['approver']} on {x['approved_at']}. Second approval needed (≥ S${POLICY['second_approval_threshold_sgd']:,}).")
                show_findings(x["findings"])
                if x["employee"] == approver:
                    st.error("You cannot approve your own claim (segregation of duties).")
                    continue
                comment = st.text_input("Comment" + (" (required: claim has flags)" if flags else ""), key=f"cm{x['id']}")
                b1, b2 = st.columns(2)
                if b1.button("Approve", key=f"ap{x['id']}", type="primary"):
                    if flags and not comment.strip():
                        st.warning("Please add a comment explaining why you're approving a flagged claim.")
                    else:
                        needs_md = (x["amount_sgd"] or 0) >= POLICY["second_approval_threshold_sgd"]
                        if x["status"] == "Pending MD":
                            db.update(c, x["id"], status="Approved", second_approver=approver, second_approved_at=db.now())
                            db.log(c, x["id"], approver, "Second approval", comment)
                        elif needs_md and approver != MD:
                            db.update(c, x["id"], status="Pending MD", approver=approver, approved_at=db.now(), decision_comment=comment)
                            db.log(c, x["id"], approver, "Approved (first)", (comment + " | " if comment else "") + "Sent to MD for second approval")
                        else:
                            db.update(c, x["id"], status="Approved", approver=approver, approved_at=db.now(), decision_comment=comment)
                            db.log(c, x["id"], approver, "Approved", comment)
                        c.commit()
                        st.rerun()
                if b2.button("Reject", key=f"rj{x['id']}"):
                    if not comment.strip():
                        st.warning("Please give a reason for rejecting.")
                    else:
                        db.update(c, x["id"], status="Rejected", approver=approver, approved_at=db.now(), decision_comment=comment)
                        db.log(c, x["id"], approver, "Rejected", comment)
                        c.commit()
                        st.rerun()
    if not queue:
        st.success("Nothing waiting. 🎉")

# ---------------------------------------------------------------- 3. finance
elif page == "3. Finance & export":
    st.header("Finance: pay and export")
    st.caption(f"Acting as {FINANCE} (Finance)")
    claims = db.all_claims(c)
    approved = [x for x in claims if x["status"] == "Approved"]
    st.subheader(f"Approved, awaiting payment ({len(approved)})")
    if approved:
        df = pd.DataFrame(approved)[["id", "employee", "merchant", "category", "currency", "amount", "amount_sgd", "approver", "second_approver"]]
        df.insert(0, "pay", True)
        edited = st.data_editor(df, hide_index=True, disabled=[col for col in df.columns if col != "pay"],
                                column_config={"pay": st.column_config.CheckboxColumn("Pay?"),
                                               "amount_sgd": st.column_config.NumberColumn("S$", format="%.2f")})
        to_pay = edited[edited["pay"]]
        st.markdown("**Reimbursement per employee (one bank transfer each):**")
        st.dataframe(to_pay.groupby("employee", as_index=False)["amount_sgd"].sum().rename(columns={"amount_sgd": "Total S$"}),
                     hide_index=True, column_config={"Total S$": st.column_config.NumberColumn(format="%.2f")})
        if st.button(f"Mark {len(to_pay)} claim(s) as paid", type="primary", disabled=to_pay.empty):
            for cid in to_pay["id"]:
                db.update(c, cid, status="Paid", paid_at=db.now())
                db.log(c, cid, FINANCE, "Marked as paid", "")
            c.commit()
            st.rerun()
    else:
        st.info("No approved claims waiting for payment.")

    st.subheader("Accounting export")
    done = [x for x in claims if x["status"] in ("Approved", "Paid")]
    if done:
        exp = pd.DataFrame([{
            "Claim ID": x["id"], "Employee": x["employee"], "Receipt date": x["receipt_date"], "Merchant": x["merchant"],
            "Category": x["category"], "Account code": POLICY["categories"][x["category"]]["account_code"],
            "Description": x["purpose"], "Currency": x["currency"], "Amount (original)": x["amount"],
            "FX rate": x["fx_rate"], "Amount (SGD)": x["amount_sgd"], "Approved by": x["approver"],
            "Second approver": x["second_approver"] or "", "Approved at": x["approved_at"], "Status": x["status"],
            "Paid at": x["paid_at"] or ""} for x in done])
        st.dataframe(exp, hide_index=True)
        st.download_button("⬇️ Download accounting CSV (map to Xero/QuickBooks import)", exp.to_csv(index=False).encode(),
                           file_name=f"expense_claims_export_{date.today().isoformat()}.csv", mime="text/csv")

# ---------------------------------------------------------------- 4. dashboard
elif page == "4. Dashboard":
    st.header("Dashboard")
    claims = db.all_claims(c)
    df = pd.DataFrame(claims)
    if df.empty:
        st.info("No claims yet.")
    else:
        df["has_flags"] = df["findings"].apply(lambda f: any(x["severity"] == "flag" for x in f))
        df["hours_to_decision"] = (pd.to_datetime(df["approved_at"]) - pd.to_datetime(df["submitted_at"])).dt.total_seconds() / 3600
        m = st.columns(4)
        m[0].metric("Claims", len(df))
        m[1].metric("Approved / paid (S$)", f"{df[df.status.isin(['Approved', 'Paid'])].amount_sgd.sum():,.0f}")
        m[2].metric("Passed with no flags", f"{(~df.has_flags).mean():.0%}")
        m[3].metric("Avg hours to decision", f"{df.hours_to_decision.mean():.1f}" if df.hours_to_decision.notna().any() else "-")
        l, r = st.columns(2)
        with l:
            st.markdown("**Spend by category (S$, approved + paid)**")
            st.bar_chart(df[df.status.isin(["Approved", "Paid"])].groupby("category")["amount_sgd"].sum(), color="#8C6D1F")
        with r:
            st.markdown("**Claims by status**")
            st.bar_chart(df.groupby("status")["id"].count(), color="#1B2A2F")
        st.markdown("**Most common policy flags**")
        flags = pd.Series([x["code"] for f in df.findings for x in f if x["severity"] == "flag"])
        if flags.empty:
            st.caption("None yet.")
        else:
            st.dataframe(flags.value_counts().rename_axis("Flag").reset_index(name="Count"), hide_index=True)
        st.markdown("**Spend by employee (S$)**")
        st.dataframe(df.groupby("employee", as_index=False)["amount_sgd"].sum().rename(columns={"amount_sgd": "S$"}),
                     hide_index=True, column_config={"S$": st.column_config.NumberColumn(format="%.2f")})

# ---------------------------------------------------------------- 5. audit
elif page == "5. Audit trail":
    st.header("Audit trail")
    st.caption("Every action is time-stamped with who did it. Records cannot be edited from the app.")
    rows = pd.DataFrame(db.audit_rows(c))
    cid = st.selectbox("Filter by claim", ["All"] + sorted(rows["claim_id"].unique().tolist()))
    st.dataframe(rows if cid == "All" else rows[rows.claim_id == cid], hide_index=True, width="stretch")

# ---------------------------------------------------------------- policy
else:
    st.header("Expense policy (sample)")
    st.markdown(f"""
- Submit within **{POLICY['receipt_max_age_days']} days** of the receipt date.
- Claims of **S${POLICY['second_approval_threshold_sgd']:,} or more** need a second approval from the Managing Director.
- **Alcohol** is only reimbursable for client entertainment, which must list **attendees**.
- Weekend spending is flagged for the approver to confirm the business purpose.
- Duplicate receipts are blocked automatically. Nobody can approve their own claim.
- Foreign currency is converted to SGD (illustrative rates; production would use MAS daily rates).
""")
    st.dataframe(pd.DataFrame([{"Category": k, "Limit per claim (S$)": v["limit_sgd"], "Account code": v["account_code"]}
                               for k, v in POLICY["categories"].items()]), hide_index=True)
    st.caption("Edit policy_config.json to change limits - no code changes needed.")
