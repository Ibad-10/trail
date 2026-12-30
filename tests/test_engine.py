#!/usr/bin/env python3
"""Small made-up folders for single engine behaviours, no dataset needed.

usage: python tests/test_engine.py
"""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.environ.get("TRAIL_SYSTEM") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "system"))
import trail  # noqa: E402


def run(rule, txns, docs, measured=None, payer="Payer", entries=()):
    """One customer and one alert on the first transaction. txns: (id, amount, date, on alert); docs: (type, text)."""
    with tempfile.TemporaryDirectory() as d:
        os.mkdir(os.path.join(d, "evidence"))

        def put(name, rows):
            with open(os.path.join(d, name), "w", encoding="utf-8") as f:
                f.writelines(json.dumps(r) + "\n" for r in rows)
        put("customers.jsonl", [{"customer_id": "C1", "name": "Sam Elmby", "kind": "individual", "declared": {}}])
        put("transactions.jsonl", [{"transaction_id": i, "customer_id": "C1", "direction": "in", "amount_gbp": a, "counterparty_name": payer,
                                    "booked_at": when, "channel": "faster_payment"} for i, a, when, _ in txns])
        put("alerts.jsonl", [{"alert_id": "A1", "rule_id": rule, "transaction_ids": [t[0] for t in txns if t[3]], "measured": measured or {}}])
        put("cases.jsonl", [{"case_id": "X1", "customer_id": "C1", "alert_ids": ["A1"]}])
        put("internal_list.jsonl", entries)
        put("evidence.jsonl", [{"doc_id": "D%d" % i, "customer_id": "C1", "type": t} for i, (t, _) in enumerate(docs)])
        for i, (_, text) in enumerate(docs):
            with open(os.path.join(d, "evidence", "D%d.md" % i), "w", encoding="utf-8") as f:
                f.write(text)
        out = os.path.join(d, "out.jsonl")
        trail.run(d, out)
        with open(out, encoding="utf-8") as f:
            return json.loads(f.read())


JUNE = "2026-06-02T10:00:00Z"
one = [("T1", 5000, JUNE, True)]
chat = lambda s: [("support_chat", "**Customer:** %s\n" % s)]
note = lambda s: [("staff_note", s)]


def test_dissolved_payer_in_any_case():
    for status in ("Dissolved on 3 May 2026", "dissolved on 3 May 2026"):
        r = run("TM01", one, [("company_register_extract", "**Company:** Alder Ltd\n**Status:** %s\n" % status)])
        assert r["verdict"] == "ESCALATE" and "dissolved" in r["reason"], (status, r)


def test_a_dissolved_payer_is_only_blamed_for_what_the_payments_show():
    said = chat("It is a loan from a friend.")
    reg = lambda when: said + [("company_register_extract", "**Company:** Alder Ltd\n**Status:** Dissolved on %s\n" % when)]
    for when, payer, claims in (("3 May 2026", "Alder Ltd", True), ("3 October 2026", "Alder Ltd", False), ("3 May 2026", "Someone Else", False)):
        r = run("TM01", one, reg(when), payer=payer)
        assert r["verdict"] == "ESCALATE" and "as dissolved" in r["reason"] or claims, r
        assert ("dissolved before the payments" in r["reason"]) == claims, r
        assert ("came from Alder" in r["reason"]) == (payer == "Alder Ltd"), r


def test_a_bad_date_escalates_the_case():
    for bad in (None, "", "12/09/2026"):
        r = run("TM01", one + [("T2", 10, bad, False)], [])
        assert (r["case_id"], r["verdict"], r["evidence"]) == ("X1", "ESCALATE", ["T1"]), (bad, r)


def test_innocent_words_do_not_escalate():
    for docs in (chat("The money is my wages from Tesco"), note("We discussed the group structure."), note("The charity is tax exempt."),
                 note("Asked for an aggregate balance across accounts.")):
        r = run("TM01", one, docs)
        assert r["verdict"] != "ESCALATE", (docs, r)


def test_reasons_quote_the_words_they_rest_on():
    r = run("TM01", one, chat("Clients pay me and I send it on. I keep 8% as wages."))
    assert r["reason_code"] == "ESC_MULE_ACTIVITY" and '"send it on"' in r["reason"] and '"keep 8% as wages"' in r["reason"], r
    for text, words in (("Asked if payments of less than £10,000 would exempt them from invoices.", '"exempt them from invoices"'),
                        ("Asked if smaller top-ups serve to bypass identification.", '"bypass identification"'),
                        ("Asked whether payments under ten thousand are exempt from invoice checks.", '"exempt from invoice checks"'),
                        ("Asked whether the reporting rules are applied to aggregated deposits.", '"reporting rules are applied"'),
                        ("Asked about structuring payments.", '"structuring payments"')):
        r = run("TM01", one, note(text))
        assert r["reason_code"] == "ESC_STRUCTURING" and words in r["reason"], r


def test_the_deciding_transaction_is_always_cited():
    many = [("T%d" % i, 10, "2026-09-20T10:00:00Z", True) for i in range(1, 9)] + [("T9", 5000, JUNE, True)]
    reg = "| Officer | Role | Appointed | Resigned |\n|---|---|---|---|\n| Riley Selholt | Director | 1 January 2020 | 1 July 2026 |\n"
    r = run("TM22", many, [("company_register_extract", reg)], {"list_entry": "L1", "matched_on": "name"},
            entries=[{"entry_id": "L1", "name": "Riley Selholt", "kind": "individual", "date_of_birth": "1959-02-17"}])
    assert "£5,000.00" in r["reason"] and "T9" in r["evidence"], r
    F = type("F", (), {"txns": dict.fromkeys("abcdefgh"), "list_entries": {}})
    c = trail.Case.__new__(trail.Case)
    c.F = F
    assert c.ev(["h"], list("abcdefgh")) == list("abcdeh")


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_"):
            f()
            print("ok  ", name)
