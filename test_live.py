#!/usr/bin/env python3
"""Live-server tests for invoice-archive-tool.

Run: python3 test_live.py
Starts app.py on a scratch port, exercises the real HTTP endpoints
(calc / save / list / open / export / delete / status / 400s),
then shuts the server down. No LLM key needed (rule mode).
"""
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
PORT = 8952
URL = "http://127.0.0.1:%d" % PORT

PASSED = 0
FAILED = []


def check(name, cond, extra=""):
    global PASSED
    if cond:
        PASSED += 1
    else:
        FAILED.append("%s %s" % (name, extra))


def req(method, path, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    r = urllib.request.Request(URL + path, data=data, method=method,
                               headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(r, timeout=10) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


CALC_PAYLOAD = {"invoices": [{"invoice_number": "INV-1", "party": "Acme Traders", "date": "2026-10-05", "amount": 10000, "status": "paid"}, {"invoice_number": "INV-2", "party": "Beta Stores", "date": "2026-11-02", "amount": 7500, "status": "unpaid"}]}
BAD_PAYLOAD = {"invoices": []}


def main():
    env = dict(os.environ, PORT=str(PORT))
    proc = subprocess.Popen([sys.executable, "app.py"], cwd=BASE, env=env,
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL)
    try:
        for _ in range(50):
            try:
                status, _ = req("GET", "/api/status")
                if status == 200:
                    break
            except Exception:
                time.sleep(0.1)
        else:
            check("server boots", False, "no /api/status after 5s")
            return 1
        check("status ok", status == 200)
        status, body = req("GET", "/")
        check("index serves", status == 200 and b"<form" in body)
        status, body = req("POST", "/api/calc", CALC_PAYLOAD)
        check("calc 200", status == 200, str(status) + " " + body[:200].decode(errors="replace"))
        j = json.loads(body)
        check("calc key check", j["result"]["total_amount"] == 17500)
        status, body = req("POST", "/api/calc", BAD_PAYLOAD)
        check("bad input 400s", status == 400, str(status))
        status, body = req("POST", "/api/save", {"result": j["result"]})
        check("save 200", status == 200, str(status))
        eid = json.loads(body)["id"]
        status, body = req("GET", "/api/items")
        check("list shows saved", status == 200 and eid.encode() in body)
        status, body = req("GET", "/api/item/" + eid)
        check("open saved", status == 200 and eid.encode() in body)
        status, body = req("GET", "/api/export/" + eid + "?fmt=md")
        check("export md", status == 200 and len(body) > 20)
        status, body = req("GET", "/api/export/" + eid + "?fmt=json")
        check("export json", status == 200)
        status, body = req("GET", "/api/export/" + eid + "?fmt=zzz")
        check("export bad fmt 400s", status == 400)
        status, body = req("POST", "/api/delete", {"id": eid})
        check("delete ok", status == 200)
        status, body = req("GET", "/api/item/" + eid)
        check("deleted gone", status == 404)
        status, body = req("POST", "/api/calc", "not a dict")
        check("non-dict body 400s", status == 400)
        # archive endpoints
        status, body = req("POST", "/api/archive", {"invoice_number": "INV-9", "party": "Acme Traders", "date": "2026-11-10", "amount": 9000, "status": "unpaid"})
        check("archive 200", status == 200, str(status) + " " + body[:200].decode(errors="replace"))
        aid = json.loads(body)["id"]
        status, body = req("GET", "/api/search?party=acme")
        check("search by party", status == 200 and b"INV-9" in body, str(status))
        status, body = req("GET", "/api/search?date_from=2026-11-01&date_to=2026-11-30")
        check("search by date range", status == 200 and b"INV-9" in body)
        status, body = req("GET", "/api/invoice/" + aid)
        check("retrieve archived", status == 200 and b"Acme Traders" in body)
        status, body = req("POST", "/api/archive", {"invoice_number": "", "party": "X", "date": "2026-11-10", "amount": 1})
        check("archive bad 400s", status == 400, str(status))
        status, body = req("POST", "/api/delete-invoice", {"id": aid})
        check("delete invoice ok", status == 200)
        status, body = req("GET", "/api/invoice/" + aid)
        check("archived gone", status == 404)

    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()
    print("%d passed, %d failed" % (PASSED, len(FAILED)))
    for f in FAILED:
        print("FAIL:", f)
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
