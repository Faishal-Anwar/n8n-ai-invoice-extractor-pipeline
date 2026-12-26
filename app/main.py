import base64
import csv
import io
import json
import os
import re
import smtplib
import time
from datetime import datetime, timezone
from email.message import EmailMessage
from pathlib import Path
from typing import Any

import httpx
import psycopg
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import HTMLResponse, StreamingResponse
from psycopg.rows import dict_row
from pypdf import PdfReader
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://invoice_ops_user:invoice_ops_secure_pass@postgres:5432/invoice_ops",
)
N8N_WEBHOOK_URL = os.getenv("N8N_WEBHOOK_URL", "http://n8n:5678/webhook/invoice-intake")

LLM_API_URL = os.getenv("LLM_API_URL", "https://api.openai.com/v1/chat/completions")
LLM_API_KEY = os.getenv("LLM_API_KEY", "").strip()
LLM_MODEL = os.getenv("LLM_MODEL", "gpt-4o-mini")
LLM_TIMEOUT_SECONDS = float(os.getenv("LLM_TIMEOUT_SECONDS", "25"))

SMTP_HOST = os.getenv("SMTP_HOST", "mailpit")
SMTP_PORT = int(os.getenv("SMTP_PORT", "1025"))
SMTP_USER = os.getenv("SMTP_USER", "").strip()
SMTP_PASS = os.getenv("SMTP_PASS", "").strip()
SMTP_FROM = os.getenv("SMTP_FROM", "finance-bot@faishal-invoiceops.local")
FINANCE_ALERT_EMAIL = os.getenv(
    "FINANCE_ALERT_EMAIL", "finance-alerts@faishal-invoiceops.local"
)

SLACK_WEBHOOK_URL = os.getenv("SLACK_WEBHOOK_URL", "").strip()
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "").strip()
EXTERNAL_LEDGER_WEBHOOK_URL = os.getenv("EXTERNAL_LEDGER_WEBHOOK_URL", "").strip()

app = FastAPI(title="AI PDF Invoice Extractor & Validation Engine", version="1.0.0")
TEMPLATE_PATH = Path(__file__).parent / "templates" / "dashboard.html"


def get_conn():
    return psycopg.connect(DATABASE_URL, row_factory=dict_row)


def send_smtp_email(to_email: str, subject: str, body: str) -> bool:
    msg = EmailMessage()
    msg["From"] = SMTP_FROM
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(body)
    with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=10) as server:
        if SMTP_USER and SMTP_PASS:
            server.starttls()
            server.login(SMTP_USER, SMTP_PASS)
        server.send_message(msg)
    return True


def generate_sample_pdf(spec: dict[str, Any]) -> bytes:
    """Generate a real, standards-compliant PDF invoice with line items & totals using ReportLab."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    y = 750
    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, y, "INVOICE")
    y -= 26
    c.setFont("Helvetica", 11)
    c.drawString(50, y, f"Vendor: {spec['vendor_name']}")
    y -= 18
    c.drawString(50, y, f"Invoice Number: {spec['invoice_number']}")
    y -= 18
    c.drawString(50, y, f"Invoice Date: {spec['invoice_date']}")
    y -= 18
    c.drawString(50, y, f"Due Date: {spec['due_date']}")
    y -= 18
    c.drawString(50, y, f"Currency: {spec.get('currency', 'USD')}")
    y -= 30

    c.setFont("Helvetica-Bold", 11)
    c.drawString(50, y, "LINE ITEMS")
    y -= 20
    c.setFont("Helvetica", 10)
    for item in spec["line_items"]:
        line = (
            f"ITEM | {item['description']} | QTY: {item['quantity']} | "
            f"UNIT: ${item['unit_price']:.2f} | TOTAL: ${item['line_total']:.2f}"
        )
        c.drawString(50, y, line)
        y -= 18

    y -= 16
    c.setFont("Helvetica-Bold", 11)
    c.drawString(50, y, f"Subtotal: ${spec['subtotal']:.2f}")
    y -= 18
    c.drawString(50, y, f"Tax ({spec['tax_rate']}%): ${spec['tax_amount']:.2f}")
    y -= 18
    c.drawString(50, y, f"Grand Total: ${spec['total_amount']:.2f}")

    c.showPage()
    c.save()
    return buf.getvalue()


def deterministic_parse_invoice(text: str) -> dict[str, Any]:
    """Structured invoice text parser used when LLM_API_KEY is empty or as a deterministic fallback."""

    def find(pattern: str, default: str = "") -> str:
        m = re.search(pattern, text, re.IGNORECASE)
        return m.group(1).strip() if m else default

    def find_num(pattern: str, default: float = 0.0) -> float:
        m = re.search(pattern, text, re.IGNORECASE | re.MULTILINE)
        if not m:
            return default
        return float(m.group(1).replace(",", "").strip())

    vendor = find(r"Vendor:\s*(.+)")
    inv_no = find(r"Invoice\s*(?:Number|No\.?|#):\s*([A-Z0-9\-_/]+)")
    inv_date = find(r"Invoice\s*Date:\s*([0-9\-/]+)")
    due_date = find(r"Due\s*Date:\s*([0-9\-/]+)")
    currency = find(r"Currency:\s*([A-Z]{3})", "USD")

    items = []
    for m in re.finditer(
        r"ITEM\s*\|\s*([^|]+)\|\s*QTY:\s*([0-9.]+)\s*\|\s*UNIT:\s*\$?([0-9.,]+)\s*\|\s*TOTAL:\s*\$?([0-9.,]+)",
        text,
        re.IGNORECASE,
    ):
        items.append(
            {
                "description": m.group(1).strip(),
                "quantity": float(m.group(2)),
                "unit_price": float(m.group(3).replace(",", "")),
                "line_total": float(m.group(4).replace(",", "")),
            }
        )

    subtotal = find_num(r"^\s*Subtotal:\s*\$?([0-9.,]+)")
    tax_rate = find_num(r"^\s*Tax\s*\(([0-9.]+)%?\):")
    tax_amount = find_num(r"^\s*Tax(?:\s*\([^)]*\))?:\s*\$?([0-9.,]+)")
    total_amount = find_num(r"^\s*(?:Grand\s+)?Total:\s*\$?([0-9.,]+)")

    return {
        "vendor_name": vendor,
        "invoice_number": inv_no,
        "invoice_date": inv_date,
        "due_date": due_date,
        "currency": currency,
        "line_items": items,
        "subtotal": subtotal,
        "tax_rate": tax_rate,
        "tax_amount": tax_amount,
        "total_amount": total_amount,
        "extraction_mode": "deterministic_parser",
    }


async def llm_extract_invoice(raw_text: str) -> dict[str, Any]:
    if not LLM_API_KEY:
        return deterministic_parse_invoice(raw_text)

    system_prompt = (
        "You are an accounting document extraction engine. Extract invoice fields from the provided PDF text "
        "and return ONLY valid JSON with exact keys: vendor_name (str), invoice_number (str), invoice_date (str), "
        "due_date (str), currency (str), line_items (array of {description, quantity, unit_price, line_total}), "
        "subtotal (float), tax_rate (float percent), tax_amount (float), total_amount (float). "
        "Copy the exact numbers printed on the invoice—do NOT silently fix arithmetic errors."
    )
    payload = {
        "model": LLM_MODEL,
        "temperature": 0.0,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": raw_text[:12000]},
        ],
    }
    headers = {"Authorization": f"Bearer {LLM_API_KEY}", "Content-Type": "application/json"}
    try:
        async with httpx.AsyncClient(timeout=LLM_TIMEOUT_SECONDS) as client:
            resp = await client.post(LLM_API_URL, headers=headers, json=payload)
            resp.raise_for_status()
            parsed = json.loads(resp.json()["choices"][0]["message"]["content"])
            parsed["extraction_mode"] = f"llm:{LLM_MODEL}"
            return parsed
    except Exception:
        fb = deterministic_parse_invoice(raw_text)
        fb["extraction_mode"] = "llm_error_fallback"
        return fb


@app.get("/health")
def health():
    with get_conn() as conn:
        conn.execute("SELECT 1")
    return {"status": "ok", "service": "invops-app"}


@app.get("/", response_class=HTMLResponse)
def dashboard():
    return TEMPLATE_PATH.read_text(encoding="utf-8")


@app.get("/api/overview")
def api_overview():
    with get_conn() as conn:
        stats = conn.execute(
            """
            SELECT
                COUNT(*)::int AS total_invoices,
                COUNT(*) FILTER (WHERE validation_status = 'APPROVED')::int AS approved_count,
                COUNT(*) FILTER (WHERE validation_status = 'ANOMALY_FLAGGED')::int AS anomaly_count,
                COALESCE(SUM(GREATEST(submission_count - 1, 0)), 0)::int AS duplicates_blocked,
                COALESCE(SUM(computed_total) FILTER (WHERE validation_status = 'APPROVED'), 0)::float AS verified_spend,
                COALESCE(SUM(ABS(math_discrepancy)) FILTER (WHERE validation_status = 'ANOMALY_FLAGGED'), 0)::float AS discrepancies_caught
            FROM invoices
            """
        ).fetchone()
        err_count = conn.execute("SELECT COUNT(*)::int AS c FROM workflow_errors").fetchone()["c"]
        invoices = conn.execute(
            """
            SELECT id, vendor_name, invoice_number, invoice_date, due_date, currency,
                   stated_subtotal, computed_subtotal, stated_tax, computed_tax,
                   stated_total, computed_total, math_discrepancy, math_valid,
                   validation_status, anomaly_notes, extraction_mode, source_filename,
                   submission_count, last_seen_at
            FROM invoices
            ORDER BY last_seen_at DESC
            LIMIT 25
            """
        ).fetchall()
        alerts = conn.execute(
            """
            SELECT id, alert_type, vendor_name, invoice_number, subject, channels, created_at
            FROM invoice_alerts
            ORDER BY created_at DESC
            LIMIT 15
            """
        ).fetchall()
        errors = conn.execute(
            """
            SELECT id, workflow_name, execution_id, failed_node, error_message, alert_sent, created_at
            FROM workflow_errors
            ORDER BY created_at DESC
            LIMIT 10
            """
        ).fetchall()

    stats["error_count"] = err_count
    return {
        "stats": stats,
        "invoices": invoices,
        "alerts": alerts,
        "errors": errors,
        "llm_mode": f"live ({LLM_MODEL})" if LLM_API_KEY else "local deterministic parser ($0 demo mode)",
    }


@app.get("/api/export.csv")
def export_csv():
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT id, vendor_name, invoice_number, invoice_date, due_date, currency,
                   stated_subtotal, computed_subtotal, stated_tax, stated_total,
                   computed_total, math_discrepancy, validation_status, submission_count, anomaly_notes
            FROM invoices
            ORDER BY id ASC
            """
        ).fetchall()

    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(
        [
            "id", "vendor_name", "invoice_number", "invoice_date", "due_date", "currency",
            "stated_subtotal", "computed_subtotal", "stated_tax", "stated_total",
            "computed_total", "math_discrepancy", "validation_status", "submission_count", "anomaly_notes",
        ]
    )
    for r in rows:
        writer.writerow([r[k] for k in r.keys()])

    out.seek(0)
    return StreamingResponse(
        iter([out.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=accounting_ledger.csv"},
    )


async def forward_pdf_to_n8n(filename: str, pdf_bytes: bytes) -> dict[str, Any]:
    t0 = time.perf_counter()
    payload = {
        "filename": filename,
        "pdf_base64": base64.b64encode(pdf_bytes).decode("ascii"),
    }
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(N8N_WEBHOOK_URL, json=payload)
            elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)
            try:
                body = resp.json()
            except Exception:
                body = {"raw": resp.text}
            return {"http_status": resp.status_code, "elapsed_ms": elapsed_ms, "n8n_response": body}
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Failed to reach n8n webhook: {exc}")


@app.post("/api/upload-pdf")
async def api_upload_pdf(file: UploadFile = File(...)):
    data = await file.read()
    return await forward_pdf_to_n8n(file.filename or "uploaded.pdf", data)


@app.post("/api/simulate")
async def api_simulate(spec: dict[str, Any]):
    mode = spec.get("mode", "valid")
    if mode == "corrupt":
        return await forward_pdf_to_n8n("broken_scan.pdf", b"NOT-A-VALID-PDF-STREAM")
    pdf_bytes = generate_sample_pdf(spec)
    filename = f"{spec.get('invoice_number', 'INV')}.pdf"
    return await forward_pdf_to_n8n(filename, pdf_bytes)


# ==============================================================================
# Internal Microservice Endpoints Called by n8n Workflows
# ==============================================================================


@app.post("/internal/parse-pdf")
def internal_parse_pdf(payload: dict[str, Any]):
    filename = str(payload.get("filename") or "invoice.pdf")
    b64 = str(payload.get("pdf_base64") or "").strip()
    if not b64:
        return {"valid_pdf": False, "error": "Missing pdf_base64 payload", "filename": filename, "text": ""}
    try:
        raw_bytes = base64.b64decode(b64, validate=True)
        if not raw_bytes.startswith(b"%PDF"):
            return {"valid_pdf": False, "error": "Invalid PDF binary header", "filename": filename, "text": ""}
        reader = PdfReader(io.BytesIO(raw_bytes))
        pages_text = [(p.extract_text() or "") for p in reader.pages]
        full_text = "\n".join(pages_text).strip()
        if len(full_text) < 20:
            return {"valid_pdf": False, "error": "PDF contains no extractable text", "filename": filename, "text": ""}
        return {
            "valid_pdf": True,
            "error": None,
            "filename": filename,
            "page_count": len(reader.pages),
            "text": full_text,
        }
    except Exception as exc:
        return {"valid_pdf": False, "error": f"PDF decode/parse failed: {exc}", "filename": filename, "text": ""}


@app.post("/internal/extract-invoice")
async def internal_extract_invoice(payload: dict[str, Any]):
    text = str(payload.get("text") or "")
    extracted = await llm_extract_invoice(text)
    extracted["source_filename"] = payload.get("filename", "invoice.pdf")
    return extracted


@app.post("/internal/check-duplicate")
def internal_check_duplicate(payload: dict[str, Any]):
    vendor = str(payload.get("vendor_name") or "").strip()
    inv_no = str(payload.get("invoice_number") or "").strip()
    if not vendor or not inv_no:
        return {"is_duplicate": False, "existing": None}

    with get_conn() as conn:
        existing = conn.execute(
            """
            SELECT id, vendor_name, invoice_number, stated_total, validation_status, submission_count
            FROM invoices
            WHERE LOWER(vendor_name) = LOWER(%s) AND LOWER(invoice_number) = LOWER(%s)
            """,
            (vendor, inv_no),
        ).fetchone()
        if existing:
            updated = conn.execute(
                """
                UPDATE invoices
                SET submission_count = submission_count + 1,
                    last_seen_at = NOW()
                WHERE id = %s
                RETURNING id, vendor_name, invoice_number, stated_total, validation_status, submission_count
                """,
                (existing["id"],),
            ).fetchone()
            conn.commit()
            return {"is_duplicate": True, "existing": updated}

    return {"is_duplicate": False, "existing": None}


@app.post("/internal/save-invoice")
async def internal_save_invoice(payload: dict[str, Any]):
    with get_conn() as conn:
        row = conn.execute(
            """
            INSERT INTO invoices (
                vendor_name, invoice_number, invoice_date, due_date, currency,
                stated_subtotal, computed_subtotal, tax_rate, stated_tax, computed_tax,
                stated_total, computed_total, math_discrepancy, math_valid,
                validation_status, anomaly_notes, extraction_mode, source_filename
            ) VALUES (
                %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s,
                %s, %s, %s, %s,
                %s, %s, %s, %s
            )
            RETURNING id, vendor_name, invoice_number, stated_total, computed_total,
                      math_discrepancy, validation_status, submission_count
            """,
            (
                payload["vendor_name"],
                payload["invoice_number"],
                payload.get("invoice_date", ""),
                payload.get("due_date", ""),
                payload.get("currency", "USD"),
                payload["stated_subtotal"],
                payload["computed_subtotal"],
                payload.get("tax_rate", 0),
                payload["stated_tax"],
                payload["computed_tax"],
                payload["stated_total"],
                payload["computed_total"],
                payload["math_discrepancy"],
                payload["math_valid"],
                payload["validation_status"],
                payload.get("anomaly_notes", ""),
                payload.get("extraction_mode", "deterministic_parser"),
                payload.get("source_filename", "invoice.pdf"),
            ),
        ).fetchone()

        for item in payload.get("validated_items", []):
            conn.execute(
                """
                INSERT INTO invoice_line_items (
                    invoice_id, description, quantity, unit_price,
                    stated_line_total, computed_line_total, line_math_ok
                ) VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    row["id"],
                    item["description"],
                    item["quantity"],
                    item["unit_price"],
                    item["stated_line_total"],
                    item["computed_line_total"],
                    item["line_math_ok"],
                ),
            )
        conn.commit()

    mirrored = False
    if EXTERNAL_LEDGER_WEBHOOK_URL:
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                await client.post(EXTERNAL_LEDGER_WEBHOOK_URL, json=dict(row))
            mirrored = True
        except Exception:
            mirrored = False

    return {"invoice": row, "external_ledger_mirrored": mirrored}


@app.post("/internal/notify")
async def internal_notify(payload: dict[str, Any]):
    alert_type = str(payload.get("alert_type", "APPROVED"))
    invoice_id = payload.get("invoice_id")
    vendor = str(payload.get("vendor_name", "Unknown Vendor"))
    inv_no = str(payload.get("invoice_number", "N/A"))
    stated_total = float(payload.get("stated_total", 0))
    computed_total = float(payload.get("computed_total", 0))
    diff = float(payload.get("math_discrepancy", 0))
    notes = str(payload.get("anomaly_notes", ""))

    if alert_type == "ANOMALY_FLAGGED":
        subject = f"[FINANCE ANOMALY] {vendor} #{inv_no} — Discrepancy ${diff:+.2f}"
        body = (
            f"INVOICE QUARANTINED — ARITHMETIC / VALIDATION ANOMALY\n"
            f"=====================================================\n"
            f"Vendor:         {vendor}\n"
            f"Invoice #:      {inv_no}\n"
            f"Stated Total:   ${stated_total:,.2f}\n"
            f"Computed Total: ${computed_total:,.2f}\n"
            f"Discrepancy:    ${diff:+,.2f}\n"
            f"Audit Findings: {notes}\n\n"
            f"Action Required: Hold payment and request corrected invoice from vendor.\n"
        )
    elif alert_type == "DUPLICATE_BLOCKED":
        count = payload.get("submission_count", 2)
        subject = f"[DOUBLE-PAY BLOCKED] Duplicate Invoice {vendor} #{inv_no} ({count}x)"
        body = (
            f"DUPLICATE INVOICE SUBMISSION BLOCKED\n"
            f"====================================\n"
            f"Vendor:           {vendor}\n"
            f"Invoice #:        {inv_no}\n"
            f"Stated Total:     ${stated_total:,.2f}\n"
            f"Submission Count: {count}x\n\n"
            f"Action Taken: Automatically blocked duplicate ledger entry to prevent double payment.\n"
        )
    else:
        subject = f"[INVOICE APPROVED] {vendor} #{inv_no} — ${computed_total:,.2f} Synced to Ledger"
        body = (
            f"INVOICE VERIFIED & SYNCED TO ACCOUNTING LEDGER\n"
            f"==============================================\n"
            f"Vendor:         {vendor}\n"
            f"Invoice #:      {inv_no}\n"
            f"Verified Total: ${computed_total:,.2f} (100% math match)\n"
            f"Status:         APPROVED & READY FOR PAYMENT SCHEDULE\n"
        )

    channels = ["smtp_mailpit"]
    send_smtp_email(FINANCE_ALERT_EMAIL, subject, body)

    if SLACK_WEBHOOK_URL:
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                await client.post(SLACK_WEBHOOK_URL, json={"text": body})
            channels.append("slack")
        except Exception:
            pass

    if TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID:
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                await client.post(
                    f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage",
                    json={"chat_id": TELEGRAM_CHAT_ID, "text": body},
                )
            channels.append("telegram")
        except Exception:
            pass

    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO invoice_alerts (invoice_id, alert_type, vendor_name, invoice_number, subject, details, channels)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (invoice_id, alert_type, vendor, inv_no, subject, body, ",".join(channels)),
        )
        conn.commit()

    return {"notified": True, "channels": channels, "subject": subject}


@app.post("/internal/log-error")
async def internal_log_error(payload: dict[str, Any]):
    wf_name = str(payload.get("workflow_name", "AI Invoice Extractor Pipeline"))
    exec_id = str(payload.get("execution_id", "n/a"))
    failed_node = str(payload.get("failed_node", "Unknown Node"))
    err_msg = str(payload.get("error_message", "Unhandled error"))

    subject = f"[n8n WORKFLOW ERROR] {wf_name} — {failed_node}"
    body = f"Workflow: {wf_name}\nExecution ID: {exec_id}\nNode: {failed_node}\nError: {err_msg}\nTime: {datetime.now(timezone.utc).isoformat()}\n"
    alert_sent = False
    try:
        send_smtp_email(FINANCE_ALERT_EMAIL, subject, body)
        alert_sent = True
    except Exception:
        pass

    with get_conn() as conn:
        row = conn.execute(
            """
            INSERT INTO workflow_errors (workflow_name, execution_id, failed_node, error_message, raw_payload, alert_sent)
            VALUES (%s, %s, %s, %s, %s::jsonb, %s)
            RETURNING id
            """,
            (wf_name, exec_id, failed_node, err_msg, json.dumps(payload), alert_sent),
        ).fetchone()
        conn.commit()
    return {"logged": True, "error_id": row["id"], "alert_sent": alert_sent}
