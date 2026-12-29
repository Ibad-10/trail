#!/usr/bin/env python3
"""Cases that must never CLOSE, each beside a genuine twin that must. Small made-up folders, no dataset needed.

usage: python tests/test_wrongful_close.py
"""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.environ.get("TRAIL_SYSTEM") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "system"))
import trail  # noqa: E402

ME = "Sam Elmby"


def verdict(alerts, txns, docs, entries=(), kind="individual"):
    """alerts: (rule, [txn numbers], measured); txns: (direction, amount, counterparty, date); docs: (type, dated, text)."""
    with tempfile.TemporaryDirectory() as d:
        os.mkdir(os.path.join(d, "evidence"))
        put = lambda name, rows: open(os.path.join(d, name), "w", encoding="utf-8").write("".join(json.dumps(r) + "\n" for r in rows))
        put("customers.jsonl", [{"customer_id": "C1", "name": ME, "kind": kind, "declared": {}}])
        put("transactions.jsonl", [{"transaction_id": "T%d" % i, "customer_id": "C1", "direction": a, "amount_gbp": b, "counterparty_name": n,
                                    "booked_at": when + "T10:00:00Z", "channel": "faster_payment"} for i, (a, b, n, when) in enumerate(txns)])
        put("alerts.jsonl", [{"alert_id": "A%d" % i, "rule_id": r, "transaction_ids": ["T%d" % t for t in ts], "measured": m}
                             for i, (r, ts, m) in enumerate(alerts)])
        put("cases.jsonl", [{"case_id": "X1", "customer_id": "C1", "alert_ids": ["A%d" % i for i in range(len(alerts))]}])
        put("internal_list.jsonl", entries)
        put("evidence.jsonl", [{"doc_id": "D%d" % i, "customer_id": "C1", "type": t} for i, (t, _, _) in enumerate(docs)])
        for i, (t, dated, text) in enumerate(docs):
            with open(os.path.join(d, "evidence", "D%d.md" % i), "w", encoding="utf-8") as f:
                f.write("# %s\n\n**Document ID:** D%d\n**Dated:** %s\n\n%s\n" % (t, i, dated, text))
        F = trail.Folder(d)
        return trail.decide(trail.Case(F, F.cases[0])).verdict


def check(name, genuine, *attacks):
    got = [verdict(*genuine)] + [verdict(*a) for a in attacks]
    ok = got[0] == "CLOSE" and "CLOSE" not in got[1:]
    print("%s %s: genuine %s, attacks %s" % ("ok  " if ok else "FAIL", name, got[0], got[1:]))
    return ok


sale = ("vehicle_sale_receipt", "1 June 2026", "Sold for £5,000.00.")
t_sale = ("in", 5000, "Pat Buyer", "2026-06-02")
invoice = [("supplier_invoice", "1 June 2026", "Invoice from Alder Metals Ltd. Amount due: £29,091.82")]
red = lambda dated: [("redundancy_letter", dated, "Your role has been made redundant.")]
funds = [("out", 9000, "Fund", "2026-05-01"), ("in", 8800, "Fund", "2026-06-20")]
stm = ("bank_statement", "30 June 2026", "**Account holder:** %s" % ME)
letter = ("customer_letter", "1 June 2026", "I have relocated to Beirut. Please pay my own account there.")
job = ("employment_contract", "1 January 2026", "Thornmere Oilfield Services Ltd engages %s in Basra." % ME)
rvf = lambda dated: [("reverification_record", dated, "Identity re-verified.")]
listed = [{"entry_id": "L1", "name": "Riley Selholt", "kind": "individual", "date_of_birth": "1959-02-17"}]
named = {"list_entry": "L1", "matched_on": "name"}
gift = lambda text, kind="gift_letter": [(kind, "1 June 2026", text)]
t_gift = [("in", 10000, "Riley Selholt", "2026-06-02")]
reg = [("company_register_extract", "30 September 2026", "| Officer | Role | Appointed | Resigned |\n|---|---|---|---|\n"
        "| Riley Selholt | Director | 1 January 2020 | 14 September 2026 |\n| Ann Other | Director | 1 January 2020 | |")]
paid = [("out", 700, "Birch Co", "2026-09-20"), ("out", 800, "Birch Co", "2026-09-10"), ("out", 900, "Riley Selholt", "2026-09-21")]

results = [
    check("one document cannot explain a different payment",
          ([("TM01", [0], {})], [t_sale], [sale]),
          ([("TM01", [0], {}), ("TM06", [1], {})], [t_sale, ("out", 20000, "Unknown LLC", "2026-06-03")], [sale]),
          ([("TM01", [0, 1], {})], [t_sale, ("in", 20000, "Unknown LLC", "2026-06-03")], [sale]),
          ([("TM05", [1], {})], [t_sale, ("in", 9000, "Cash", "2026-06-03")], [sale])),
    check("an invoice only covers a payment to its supplier",
          ([("TM06", [0], {})], [("out", 29091.82, "Alder Metals Ltd", "2026-06-05")], invoice, (), "business"),
          ([("TM06", [0], {})], [("out", 29091.82, "Company B Ltd", "2026-06-05")], invoice, (), "business"),
          ([("TM06", [0], {})], [("out", 29091.82, "", "2026-06-05")], invoice, (), "business")),
    check("a redundancy letter must come before the sale",
          ([("TM10", [0, 1], {})], funds, red("1 June 2026")),
          ([("TM10", [0, 1], {})], funds, red("1 July 2026"))),
    check("a relocation letter only covers the customer's own account",
          ([("TM06", [0], {})], [("out", 700, ME, "2026-06-09")], [letter, stm]),
          ([("TM06", [0], {})], [("out", 700, "Unknown LLC", "2026-06-09")], [letter, stm]),
          ([("TM06", [0], {})], [("out", 700, ME, "2026-06-09")], [letter, ("bank_statement", "30 June 2026", "**Account holder:** Someone Else")])),
    check("an employment contract only covers pay from that employer",
          ([("TM01", [0], {}), ("TM06", [0], {})], [("in", 25000, "Thornmere Oilfield Services Ltd", "2026-06-09")], [job]),
          ([("TM01", [0], {}), ("TM06", [0], {})], [("in", 25000, "Unknown Person", "2026-06-09")], [job])),
    check("an identity check must come before the account wakes up",
          ([("TM07", [0], {})], [("in", 700, ME, "2026-06-09")], rvf("8 June 2026")),
          ([("TM07", [0], {})], [("in", 700, ME, "2026-06-09")], rvf("20 June 2026"))),
    check("only the listed person's own date of birth clears a list match",
          ([("TM22", [0], named)], t_gift, gift("I, Riley Selholt, born 10 July 1997, give £10,000.00 to %s." % ME), listed),
          ([("TM22", [0], named)], t_gift, gift("I, Riley Selholt, give £10,000.00 to my nephew %s, born 3 March 1990." % ME), listed),
          ([("TM22", [0], named)], t_gift, gift("Riley Selholt, born 10 July 1997, sent me £10,000.00.", "customer_letter"), listed),
          ([("TM22", [0], named)], t_gift, gift("I, Riley Selholt, give £10,000.00 to %s, born 3 March 1990. My date of birth: 17 February 1959." % ME), listed)),
    check("every payment on every list alert is checked",
          ([("TM22", [0], named)], paid, reg, listed),
          ([("TM22", [0, 1], named)], paid, reg, listed),
          ([("TM22", [0], named), ("TM22", [2], dict(named, list_entry="L2"))], paid, reg,
           listed + [{"entry_id": "L2", "name": "Jo Unknown", "kind": "individual", "date_of_birth": "1970-01-01"}])),
]
sys.exit(0 if all(results) else 1)
