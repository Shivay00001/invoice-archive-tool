#!/usr/bin/env python3
"""Local storage for invoice-archive-tool. Stdlib only.

File under <appdir>/data/:
  items.json — saved computed results, newest last; capped at 100.
Entry: {"id","created","title","meta","result"}
Nothing is uploaded anywhere. Delete any entry any time.
"""
import json
import os
import time
import uuid

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
FILE = os.path.join(DATA, "items.json")
INV_FILE = os.path.join(DATA, "invoices.json")
MAX_INVOICES = 1000
MAX_ITEMS = 100


def _load():
    try:
        with open(FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, list) else []
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def _save(items):
    os.makedirs(DATA, exist_ok=True)
    tmp = FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=1)
    os.replace(tmp, FILE)


def save_doc(result, meta=None):
    items = _load()
    meta = meta if isinstance(meta, dict) else {}
    entry = {
        "id": uuid.uuid4().hex[:10],
        "created": int(time.time()),
        "title": str((result or {}).get("title", "invoice-archive-tool"))[:200],
        "meta": {k: str(v)[:500] for k, v in meta.items()},
        "result": result if isinstance(result, dict) else {},
    }
    items.append(entry)
    while len(items) > MAX_ITEMS:
        items.pop(0)
    _save(items)
    return entry


def list_docs():
    out = []
    for e in sorted(_load(), key=lambda x: -x.get("created", 0)):
        out.append({
            "id": e["id"],
            "created": e.get("created", 0),
            "title": e.get("title", ""),
        })
    return out


def get_doc(entry_id):
    for e in _load():
        if e.get("id") == entry_id:
            return e
    return None


def delete_doc(entry_id):
    items = _load()
    kept = [e for e in items if e.get("id") != entry_id]
    if len(kept) == len(items):
        return False
    _save(kept)
    return True


def _load_inv():
    try:
        with open(INV_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, list) else []
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def _save_inv(items):
    os.makedirs(DATA, exist_ok=True)
    tmp = INV_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=1)
    os.replace(tmp, INV_FILE)


def add_invoice(inv):
    items = _load_inv()
    entry = dict(inv)
    entry["id"] = uuid.uuid4().hex[:10]
    entry["created"] = int(time.time())
    items.append(entry)
    while len(items) > MAX_INVOICES:
        items.pop(0)
    _save_inv(items)
    return entry


def list_invoices():
    return sorted(_load_inv(), key=lambda x: (x.get("date", ""), x.get("invoice_number", "")))


def get_invoice(entry_id):
    for e in _load_inv():
        if e.get("id") == entry_id:
            return e
    return None


def delete_invoice(entry_id):
    items = _load_inv()
    kept = [e for e in items if e.get("id") != entry_id]
    if len(kept) == len(items):
        return False
    _save_inv(kept)
    return True
