# AI PDF Invoice Extractor & Deterministic Math Validator

![Self-Hosted n8n](https://img.shields.io/badge/n8n-Self--Hosted%20Docker-ea4b71?style=flat-square&logo=n8n&logoColor=white)
![PostgreSQL 16](https://img.shields.io/badge/PostgreSQL-16-4169e1?style=flat-square&logo=postgresql&logoColor=white)
![FastAPI + pypdf](https://img.shields.io/badge/Python%203.12-FastAPI%20%2B%20pypdf-009688?style=flat-square&logo=python&logoColor=white)
![E2E Verified](https://img.shields.io/badge/E2E%20PDF%20Tests-7%2F7%20Passing-10b981?style=flat-square)
![License: MIT](https://img.shields.io/badge/License-MIT-38bdf8?style=flat-square)

A self-hosted finance automation pipeline that ingests real vendor **PDF invoices**, extracts structured headers and line items via LLM (or deterministic fallback), **independently audits every arithmetic calculation** (`Qty × Unit Price`, `Subtotal`, `Tax`, and `Grand Total`), **blocks duplicate double-payment submissions**, writes verified entries to a **PostgreSQL accounting ledger + CSV export**, and quarantines math anomalies with instant finance alerts.

![Cover](docs/portfolio_04_invoice_cover.png)

---

## Why Deterministic Math Validation Matters
LLMs excel at extracting unstructured fields from varied vendor PDFs, but finance teams should **never blindly trust LLM arithmetic**. This pipeline separates AI extraction from deterministic accounting verification inside n8n:
- **PDF Binary Integrity Gate (`HTTP 400`):** Validates `%PDF` headers and extractable text via `pypdf` before touching LLM APIs.
- **Line-by-Line Arithmetic Verification:** Recomputes every `quantity × unit_price`, checks `sum(line_items) == subtotal`, and verifies `subtotal + tax == grand_total` within `±$0.02`.
- **Exact Overcharge Quarantine (`ANOMALY_FLAGGED`):** Computes exact dollar discrepancies (e.g., `+$250.00` overcharge) and dispatches immediate Finance quarantine alerts instead of approving bad totals.
- **Double-Payment Prevention (`DUPLICATE_BLOCKED`):** Composite unique key `(vendor_name, invoice_number)` in PostgreSQL blocks duplicate vendor invoices and alerts Finance.
- **Audit-Ready Ledger & CSV Export:** Stores invoice headers + line items in PostgreSQL with one-click CSV export (`GET /api/export.csv`) ready for Google Sheets, Excel, QuickBooks, or Xero.

![Architecture & Live Proof](docs/portfolio_04_invoice_detail_en.png)

---

## Architecture

| Service | Container | Local Port | Responsibility |
|---|---|---|---|
| **n8n** | `invops-n8n` | `5681` | 16-node PDF Invoice Extraction & Math Audit workflow + Global Error Handler |
| **PostgreSQL 16** | `invops-postgres` | `5434` | Accounting Ledger (`invoices`, `invoice_line_items`, `invoice_alerts`, `workflow_errors`) |
| **FastAPI App** | `invops-app` | `8091` | Real PDF upload & simulator console, `pypdf` extractor, `reportlab` test PDF generator, CSV export |
| **Mailpit** | `invops-mailpit` | `8027` / `1027` | Local SMTP capture inbox to verify Finance Approval, Anomaly, and Double-Pay alerts |

---

## Quick Start (One-Command Local Stack)

```bash
cp .env.example .env
python3 tools/build_workflows.py
docker compose up -d --build
```

Import and publish both workflows in n8n:

```bash
docker exec invops-n8n n8n import:workflow --input=/workflows/02_invoice_error_handler.json
docker exec invops-n8n n8n import:workflow --input=/workflows/01_ai_invoice_extractor_pipeline.json
docker exec invops-n8n n8n publish:workflow --id=invops-error-handler-v1
docker exec invops-n8n n8n publish:workflow --id=invops-main-pipeline-v1
docker restart invops-n8n
```

Run the 7-assertion end-to-end PDF verification suite:

```bash
python3 tests/test_pipeline.py
```

Open live interfaces:
- **Invoice Ops & Ledger Console:** `http://localhost:8091`
- **Accounting Ledger CSV Export:** `http://localhost:8091/api/export.csv`
- **n8n Canvas:** `http://localhost:5681`
- **Mailpit Finance Alerts Inbox:** `http://localhost:8027`

---

## Sample Webhook Response (Anomaly Caught)

When a vendor PDF states `$2,450.00` while `line_items ($2,000.00) + 10% tax ($200.00) = $2,200.00`:

```json
{
  "status": "ANOMALY_FLAGGED",
  "duplicate": false,
  "invoice_id": 2,
  "vendor_name": "Metro Office Supply Co",
  "invoice_number": "INV-ERR-2026-88",
  "stated_total": 2450,
  "computed_total": 2200,
  "math_discrepancy": 250,
  "anomaly_notes": "Grand Total mismatch: stated $2450.00 vs computed $2200.00 (diff +$250.00)"
}
```

---

## Production Deployment & Client Handover Checklist
- [ ] Run on client-owned VPS in Docker so confidential financial PDFs stay inside client infrastructure.
- [ ] Set `LLM_API_KEY`, `LLM_API_URL`, and `LLM_MODEL` in `.env` (OpenAI / OpenRouter / Groq / Claude proxy) for arbitrary real-world vendor invoice layouts.
- [ ] Wire `SMTP_*`, `SLACK_WEBHOOK_URL`, or `TELEGRAM_BOT_TOKEN` for live Finance alerts, and `EXTERNAL_LEDGER_WEBHOOK_URL` for QuickBooks / Xero / Google Sheets sync.
- [ ] Add an Email IMAP/Gmail Attachment Trigger or Google Drive Watch Trigger in front of Stage 1 for zero-touch invoice ingestion.
