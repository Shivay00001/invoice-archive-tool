# Invoice Archive Tool

Built by [VisionQuantech](https://visionquantech.com) — AI agents, apps & tools for small businesses.

Archive invoices by date range / party, search by number / party / date, retrieve archived records. Local storage only.

## Run

```bash
python3 app.py            # http://localhost:8000
PORT=9001 python3 app.py  # custom port
```

Stdlib only. No keys, no sign-in, nothing uploaded. Records live in `<appdir>/data/invoices.json` (max 1000).

## Tests

```bash
python3 test_sim.py    # engine tests, no server
python3 test_live.py   # live-server HTTP tests
```

## Endpoints (in addition to the standard /api/calc, /api/save, /api/items, /api/export)

- `POST /api/archive` — archive one invoice `{invoice_number, party, date, amount, status, notes?}`; status is paid / unpaid / cancelled / draft.
- `GET /api/search?q=&party=&invoice_number=&date_from=&date_to=&status=` — substring/date-range search over the archive.
- `GET /api/invoice/<id>` — retrieve one archived record; `POST /api/delete-invoice {"id"}` — delete it.
- `POST /api/calc` — summary statistics (totals by status and by party, date range) over a pasted JSON list of invoices.

## Rules

- Search is a plain substring / date match over your own records — no external lookup, no invented data.