#!/usr/bin/env python3
"""Sim tests for invoice-archive-tool (no server, no LLM)."""
import sys

import archive_engine

PASSED = 0
FAILED = []


def check(name, cond, extra=""):
    global PASSED
    if cond:
        PASSED += 1
    else:
        FAILED.append("%s %s" % (name, extra))


def inv(n, p, d, a, s="unpaid"):
    return {"invoice_number": n, "party": p, "date": d, "amount": a, "status": s}


def main():
    recs = [inv("INV-1", "Acme Traders", "2026-10-05", 10000, "paid"),
            inv("INV-2", "Acme Traders", "2026-10-20", 5000, "unpaid"),
            inv("INV-3", "Beta Stores", "2026-11-02", 7500, "unpaid")]
    # (a) calc summary over 3 invoices
    r = archive_engine.build(archive_engine.parse_inputs({"invoices": recs}))
    check("a: total 22500", r["total_amount"] == 22500, str(r["total_amount"]))
    check("a: count 3", r["count"] == 3)
    check("a: by party Acme 15000", r["by_party"]["Acme Traders"] == 15000, str(r["by_party"]))
    check("a: by status paid 10000", r["by_status"]["paid"] == 10000)
    check("a: range", r["date_range"] == {"earliest": "2026-10-05", "latest": "2026-11-02"}, str(r["date_range"]))
    # (b) search by party substring
    q = archive_engine.parse_search({"party": "acme"})
    check("b: party search 2", len(archive_engine.search_invoices(recs, q)) == 2)
    # (c) search by date range
    q = archive_engine.parse_search({"date_from": "2026-10-15", "date_to": "2026-11-30"})
    got = archive_engine.search_invoices(recs, q)
    check("c: date range 2", len(got) == 2, str(got))
    # (d) search by number + status
    q = archive_engine.parse_search({"invoice_number": "INV-1", "status": "paid"})
    check("d: number+status 1", len(archive_engine.search_invoices(recs, q)) == 1)
    q = archive_engine.parse_search({"invoice_number": "INV-1", "status": "unpaid"})
    check("d2: number+wrong status 0", len(archive_engine.search_invoices(recs, q)) == 0)
    # (e) free-text q matches party
    q = archive_engine.parse_search({"q": "beta"})
    check("e: q beta 1", len(archive_engine.search_invoices(recs, q)) == 1)
    # (f) empty search returns all
    q = archive_engine.parse_search({})
    check("f: empty search all", len(archive_engine.search_invoices(recs, q)) == 3)
    # validation
    for bad, why in [
            ({"invoice_number": "", "party": "X", "date": "2026-10-05", "amount": 1}, "empty number"),
            ({"invoice_number": "INV-1", "party": "", "date": "2026-10-05", "amount": 1}, "empty party"),
            ({"invoice_number": "INV-1", "party": "X", "date": "05-10-2026", "amount": 1}, "bad date"),
            ({"invoice_number": "INV-1", "party": "X", "date": "2026-10-05", "amount": -5}, "negative amount"),
            ({"invoice_number": "INV-1", "party": "X", "date": "2026-10-05", "amount": 1, "status": "maybe"}, "bad status"),
            ({"date_from": "2026-11-01", "date_to": "2026-10-01"}, "reversed range"),
            ("not a dict", "non-dict"),
    ]:
        try:
            if "date_from" in bad or "date_to" in bad:
                archive_engine.parse_search(bad)
            else:
                archive_engine.parse_invoice(bad)
            check("reject: " + why, False, "no ValueError")
        except ValueError:
            check("reject: " + why, True)
    # parse_inputs rejects empty list
    try:
        archive_engine.parse_inputs({"invoices": []})
        check("reject: empty invoices", False)
    except ValueError:
        check("reject: empty invoices", True)
    # export renders
    r = archive_engine.build(archive_engine.parse_inputs({"invoices": recs}))
    md = archive_engine.export_text(r, "md")
    check("export md has total", "22,500.00" in md, md[:200])
    txt = archive_engine.export_text(r, "txt")
    check("export txt has Acme", "Acme" in txt or "22,500.00" in txt)

    print("%d passed, %d failed" % (PASSED, len(FAILED)))
    for f in FAILED:
        print("FAIL:", f)
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
