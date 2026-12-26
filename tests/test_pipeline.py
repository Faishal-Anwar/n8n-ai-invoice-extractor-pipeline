#!/usr/bin/env python3
"""End-to-end verification suite for the AI PDF Invoice Extractor & Validation Pipeline."""

import json
import sys
import urllib.error
import urllib.request

SIM_URL = "http://127.0.0.1:8091/api/simulate"
OVERVIEW_URL = "http://127.0.0.1:8091/api/overview"
CSV_URL = "http://127.0.0.1:8091/api/export.csv"
MAILPIT_URL = "http://127.0.0.1:8027/api/v1/messages"


def post_json(url: str, payload: dict):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=25) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


def get_text(url: str):
    with urllib.request.urlopen(url, timeout=15) as resp:
        return resp.status, resp.read().decode("utf-8")


def main():
    print("Running 7 end-to-end live PDF invoice tests through n8n...")

    valid_inv = {
        "mode": "valid",
        "vendor_name": "CloudScale Infrastructure LLC",
        "invoice_number": "INV-2026-1042",
        "invoice_date": "2026-12-20",
        "due_date": "2027-01-19",
        "currency": "USD",
        "line_items": [
            {"description": "Dedicated GPU Cluster (Monthly)", "quantity": 2, "unit_price": 1800, "line_total": 3600},
            {"description": "Managed Postgres Storage", "quantity": 3, "unit_price": 300, "line_total": 900},
        ],
        "subtotal": 4500, "tax_rate": 8, "tax_amount": 360, "total_amount": 4860,
    }

    # 1. Clean Valid PDF Invoice
    _, r1 = post_json(SIM_URL, valid_inv)
    print("1. Valid PDF:      ", r1["http_status"], r1["n8n_response"])
    assert r1["http_status"] == 200 and r1["n8n_response"]["status"] == "APPROVED" and r1["n8n_response"]["verified_total"] == 4860

    # 2. Duplicate Invoice Double-Payment Block
    _, r2 = post_json(SIM_URL, {**valid_inv, "mode": "dup"})
    print("2. Double-Pay Guard:", r2["http_status"], r2["n8n_response"])
    assert r2["http_status"] == 200 and r2["n8n_response"]["status"] == "DUPLICATE_BLOCKED" and r2["n8n_response"]["submission_count"] >= 2

    # 3. Math-Mismatch Anomaly PDF (+$250 overcharge!)
    _, r3 = post_json(SIM_URL, {
        "mode": "anomaly",
        "vendor_name": "Metro Office Supply Co",
        "invoice_number": "INV-ERR-2026-88",
        "invoice_date": "2026-12-22",
        "due_date": "2027-01-21",
        "currency": "USD",
        "line_items": [
            {"description": "Ergonomic Workstations", "quantity": 4, "unit_price": 450, "line_total": 1800},
            {"description": "Express Freight Delivery", "quantity": 1, "unit_price": 200, "line_total": 200},
        ],
        "subtotal": 2000, "tax_rate": 10, "tax_amount": 200, "total_amount": 2450,
    })
    print("3. Anomaly PDF:    ", r3["http_status"], r3["n8n_response"])
    assert r3["http_status"] == 200 and r3["n8n_response"]["status"] == "ANOMALY_FLAGGED" and r3["n8n_response"]["math_discrepancy"] == 250

    # 4. Corrupted / Non-PDF Rejection (HTTP 400)
    _, r4 = post_json(SIM_URL, {"mode": "corrupt"})
    print("4. Corrupt PDF:    ", r4["http_status"], r4["n8n_response"])
    assert r4["http_status"] == 400 and r4["n8n_response"]["status"] == "rejected"

    # 5. Second Clean Vendor Invoice (for rich ledger proof)
    _, r5 = post_json(SIM_URL, {
        "mode": "valid",
        "vendor_name": "Nordic Logistics Partners",
        "invoice_number": "INV-2026-1095",
        "invoice_date": "2026-12-23",
        "due_date": "2027-01-22",
        "currency": "USD",
        "line_items": [
            {"description": "EU-US Cold Chain Freight", "quantity": 5, "unit_price": 620, "line_total": 3100},
            {"description": "Customs Brokerage Fee", "quantity": 1, "unit_price": 350, "line_total": 350},
        ],
        "subtotal": 3450, "tax_rate": 6, "tax_amount": 207, "total_amount": 3657,
    })
    print("5. Second Valid:   ", r5["http_status"], r5["n8n_response"])
    assert r5["http_status"] == 200 and r5["n8n_response"]["status"] == "APPROVED"

    # 6. Verify PostgreSQL Ledger + CSV Export
    _, ov_txt = get_text(OVERVIEW_URL)
    ov = json.loads(ov_txt)
    print("6. Ledger Stats:   ", ov["stats"])
    assert ov["stats"]["approved_count"] >= 2 and ov["stats"]["anomaly_count"] >= 1 and ov["stats"]["duplicates_blocked"] >= 1
    st_csv, csv_txt = get_text(CSV_URL)
    assert st_csv == 200 and "CloudScale Infrastructure LLC" in csv_txt and "ANOMALY_FLAGGED" in csv_txt

    # 7. Verify Mailpit Finance Alerts
    _, mp_txt = get_text(MAILPIT_URL)
    mp = json.loads(mp_txt)
    print(f"7. Mailpit Alerts:  {mp.get('total', 0)} emails captured (APPROVED + DOUBLE-PAY + ANOMALY)")
    assert mp.get("total", 0) >= 4

    print("\nALL 7 END-TO-END INVOICE ASSERTIONS PASSED!")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"TEST FAILED: {exc}", file=sys.stderr)
        sys.exit(1)
