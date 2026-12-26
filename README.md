# AI PDF Invoice Extractor & Deterministic Accounting Validation Engine (n8n + Docker + PostgreSQL)

A self-hosted finance automation pipeline that ingests vendor **PDF invoices**, extracts structured headers and line items via LLM (or deterministic fallback), **independently verifies every arithmetic calculation** (`Qty × Unit Price`, `Subtotal`, `Tax`, and `Grand Total`), **blocks duplicate double-payment submissions**, writes verified entries to a **PostgreSQL accounting ledger + CSV export**, and quarantines math anomalies with instant finance alerts.

![Cover](docs/portfolio_04_invoice_cover.png)

## Why Deterministic Math Validation Matters
LLMs are great at extracting unstructured fields from PDFs, but you should **never blindly trust an LLM's arithmetic** in accounting workflows. This pipeline pairs AI extraction with a strict deterministic JavaScript validation node inside n8n:
- Recomputes every line item (`quantity × unit_price`) and flags line-level discrepancies.
- Checks `sum(line_items) == subtotal` and `subtotal + tax == grand_total` within `±$0.02`.
- Computes the exact dollar discrepancy (`stated_total - computed_total`) and automatically quarantines any invoice with an overcharge or missing required field (`ANOMALY_FLAGGED`).
- Enforces a composite unique key `(vendor_name, invoice_number)` in PostgreSQL so duplicate vendor invoices are blocked immediately (`DUPLICATE_BLOCKED`), preventing double payments.

![Architecture & Live Proof](docs/portfolio_04_invoice_detail_en.png)

---

## Architecture

| Service | Container | Port | Purpose |
|---|---|---|---|
| **n8n** | `invops-n8n` | `5681` | 16-node PDF Invoice Extraction & Math Audit workflow + Global Error Handler |
| **PostgreSQL 16** | `invops-postgres` | `5434` | Accounting Ledger (`invoices`, `invoice_line_items`, `invoice_alerts`, `workflow_errors`) |
| **FastAPI App** | `invops-app` | `8091` | Real PDF upload & simulator console, `pypdf` extractor, `reportlab` test PDF generator, CSV export |
| **Mailpit** | `invops-mailpit` | `8027` / `1027` | Local SMTP capture inbox to inspect Finance Approval, Anomaly, and Double-Pay alerts |

---

## Quick Start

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

## Production Customization (.env)
- **Live LLM Extraction:** Set `LLM_API_KEY`, `LLM_API_URL`, and `LLM_MODEL` (OpenAI / OpenRouter / Groq / Claude proxy) to parse arbitrary real-world vendor PDF layouts.
- **Finance Alerts:** Configure `SMTP_*`, `SLACK_WEBHOOK_URL`, or `TELEGRAM_BOT_TOKEN` + `TELEGRAM_CHAT_ID`.
- **ERP / Accounting Mirror:** Set `EXTERNAL_LEDGER_WEBHOOK_URL` to push approved invoices directly to QuickBooks, Xero, Airtable, or Google Sheets.
