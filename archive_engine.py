#!/usr/bin/env python3
"""Invoice Archive Tool — item #58.

Local-only archive: invoices are stored in <appdir>/data/invoices.json
(see storage.py), never uploaded. Search is a plain substring/date
match over the user's own records — no external lookup, no invented
data. /api/calc produces summary statistics over a pasted list of
invoices (same validation as an archived record); the archive
endpoints in app.py handle add/search/retrieve.
"""
import datetime

STATUSES = ("paid", "unpaid", "cancelled", "draft")
MAX_ENTRIES = 5000


def _parse_date(value, field):
    if not isinstance(value, str):
        raise ValueError("%s must be a YYYY-MM-DD date string" % field)
    try:
        return datetime.date.fromisoformat(value.strip())
    except ValueError:
        raise ValueError("%s must be a valid YYYY-MM-DD date" % field)


def _num(value, field, minimum=None):
    try:
        n = float(value)
    except (TypeError, ValueError):
        raise ValueError("%s must be a number" % field)
    if n != n or n in (float("inf"), float("-inf")):
        raise ValueError("%s must be a finite number" % field)
    if minimum is not None and n < minimum:
        raise ValueError("%s must be >= %s" % (field, minimum))
    return n


def parse_invoice(payload):
    """Validate one invoice record. Returns a clean dict."""
    if not isinstance(payload, dict):
        raise ValueError("invoice must be an object")
    number = str(payload.get("invoice_number", payload.get("number", "")) or "").strip()
    if not number:
        raise ValueError("invoice_number is required")
    if len(number) > 100:
        raise ValueError("invoice_number is too long (max 100 chars)")
    party = str(payload.get("party", payload.get("customer", "")) or "").strip()
    if not party:
        raise ValueError("party is required")
    if len(party) > 200:
        raise ValueError("party is too long (max 200 chars)")
    date = _parse_date(payload.get("date", payload.get("invoice_date", "")), "date")
    amount = _num(payload.get("amount", payload.get("total", 0)), "amount", minimum=0)
    status = str(payload.get("status", "unpaid") or "unpaid").strip().lower()
    if status not in STATUSES:
        raise ValueError("status must be one of %s" % (", ".join(STATUSES),))
    notes = str(payload.get("notes", "") or "")[:500]
    return {"invoice_number": number, "party": party,
            "date": date.isoformat(), "amount": round(amount, 2),
            "status": status, "notes": notes}


def parse_search(payload):
    if not isinstance(payload, dict):
        raise ValueError("payload must be an object")
    q = str(payload.get("q", payload.get("query", "")) or "").strip().lower()
    party = str(payload.get("party", "") or "").strip().lower()
    number = str(payload.get("invoice_number", payload.get("number", "")) or "").strip().lower()
    date_from = payload.get("date_from", payload.get("from", "")) or ""
    date_to = payload.get("date_to", payload.get("to", "")) or ""
    dfrom = _parse_date(date_from, "date_from") if str(date_from).strip() else None
    dto = _parse_date(date_to, "date_to") if str(date_to).strip() else None
    if dfrom and dto and dto < dfrom:
        raise ValueError("date_to is before date_from")
    status = str(payload.get("status", "") or "").strip().lower()
    if status and status not in STATUSES:
        raise ValueError("status must be one of %s" % (", ".join(STATUSES),))
    return {"q": q, "party": party, "invoice_number": number,
            "date_from": dfrom.isoformat() if dfrom else "",
            "date_to": dto.isoformat() if dto else "", "status": status}


def search_invoices(invoices, query):
    """Pure filter over stored records. Returns matching records."""
    out = []
    for inv in invoices:
        if not isinstance(inv, dict):
            continue
        if query["q"]:
            hay = " ".join(str(inv.get(k, "")) for k in
                           ("invoice_number", "party", "notes", "status")).lower()
            if query["q"] not in hay:
                continue
        if query["party"] and query["party"] not in str(inv.get("party", "")).lower():
            continue
        if query["invoice_number"] and query["invoice_number"] not in str(inv.get("invoice_number", "")).lower():
            continue
        if query["status"] and str(inv.get("status", "")).lower() != query["status"]:
            continue
        d = str(inv.get("date", ""))
        if query["date_from"] and d < query["date_from"]:
            continue
        if query["date_to"] and d > query["date_to"]:
            continue
        out.append(inv)
    return out


def parse_inputs(payload):
    """For /api/calc: a list of invoices to summarise."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be an object")
    raw = payload.get("invoices", payload.get("entries", []))
    if not isinstance(raw, list) or not raw:
        raise ValueError("invoices must be a non-empty list of invoice records")
    if len(raw) > MAX_ENTRIES:
        raise ValueError("too many invoices (max %d)" % MAX_ENTRIES)
    return {"invoices": [parse_invoice(item) for item in raw]}


def build(inp):
    invs = inp["invoices"]
    total = round(sum(i["amount"] for i in invs), 2)
    by_status, by_party = {}, {}
    for i in invs:
        by_status[i["status"]] = by_status.get(i["status"], 0.0) + i["amount"]
        by_party[i["party"]] = by_party.get(i["party"], 0.0) + i["amount"]
    dates = sorted(i["date"] for i in invs)
    return {
        "title": "Invoice archive summary — %d invoice(s), Rs %s total"
                 % (len(invs), _inr(total)),
        "count": len(invs),
        "total_amount": total,
        "by_status": {k: round(v, 2) for k, v in sorted(by_status.items())},
        "by_party": {k: round(v, 2) for k, v in sorted(by_party.items(), key=lambda kv: -kv[1])},
        "date_range": {"earliest": dates[0], "latest": dates[-1]},
        "summary": [
            "%d invoice(s) totalling Rs %s." % (len(invs), _inr(total)),
            "Date range %s to %s." % (dates[0], dates[-1]),
            "By status: %s." % (", ".join("%s Rs %s" % (k, _inr(v)) for k, v in sorted(by_status.items()))),
        ],
        "footnotes": [
            "Records are stored only on this machine (<appdir>/data/invoices.json). Nothing is uploaded.",
            "Archive by date range or party using the search box — the same filters work on the saved archive.",
        ],
    }


def _inr(n):
    return "{:,.2f}".format(n)


def export_text(result, fmt):
    lines = []
    if fmt == "md":
        lines.append("# " + result["title"])
        lines.append("")
        lines.append("**Invoices:** %d" % result["count"])
        lines.append("**Total:** Rs %s" % _inr(result["total_amount"]))
        lines.append("**Date range:** %s to %s" % (result["date_range"]["earliest"], result["date_range"]["latest"]))
        lines.append("")
        lines.append("## By status")
        for k, v in result["by_status"].items():
            lines.append("- %s: Rs %s" % (k, _inr(v)))
        lines.append("")
        lines.append("## By party")
        for k, v in result["by_party"].items():
            lines.append("- %s: Rs %s" % (k, _inr(v)))
    else:
        lines.append(result["title"])
        lines.append("Invoices: %d" % result["count"])
        lines.append("Total: Rs %s" % _inr(result["total_amount"]))
        lines.append("Date range: %s to %s" % (result["date_range"]["earliest"], result["date_range"]["latest"]))
        lines.append("")
        for k, v in result["by_status"].items():
            lines.append("%s: Rs %s" % (k, _inr(v)))
    lines.append("")
    for f in result["footnotes"]:
        lines.append("- " + f)
    return "\n".join(lines) + "\n"
