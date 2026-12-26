#!/usr/bin/env python3
"""
Programmatic n8n Workflow Builder for the AI PDF/Invoice Extractor & Accounting Validation Pipeline.
Generates:
  1. workflows/01_ai_invoice_extractor_pipeline.json (17 nodes + 4 stage sticky notes)
  2. workflows/02_invoice_error_handler.json         (3 nodes + 1 sticky note)
"""

import json
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parent.parent / "workflows"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def sticky(uid: str, name: str, content: str, x: int, y: int, w: int, h: int, color: int):
    return {
        "parameters": {"content": content, "height": h, "width": w, "color": color},
        "id": uid,
        "name": name,
        "type": "n8n-nodes-base.stickyNote",
        "typeVersion": 1,
        "position": [x, y],
    }


def code_node(uid: str, name: str, js_code: str, x: int, y: int):
    return {
        "parameters": {"jsCode": js_code},
        "id": uid,
        "name": name,
        "type": "n8n-nodes-base.code",
        "typeVersion": 2,
        "position": [x, y],
    }


def http_post(uid: str, name: str, url: str, body_expr: str, x: int, y: int):
    return {
        "parameters": {
            "method": "POST",
            "url": url,
            "sendBody": True,
            "specifyBody": "json",
            "jsonBody": body_expr,
            "options": {"timeout": 25000},
        },
        "id": uid,
        "name": name,
        "type": "n8n-nodes-base.httpRequest",
        "typeVersion": 4.2,
        "position": [x, y],
    }


def build_error_workflow():
    nodes = [
        sticky(
            "inv-err-st",
            "Stage: Global Error Handler",
            "## Dedicated Invoice Pipeline Error Handler\nLogs failed executions to PostgreSQL `workflow_errors` and dispatches instant Finance Ops incident alerts.",
            160, 120, 900, 320, 3,
        ),
        {
            "parameters": {},
            "id": "inv-err-trig",
            "name": "Error Trigger",
            "type": "n8n-nodes-base.errorTrigger",
            "typeVersion": 1,
            "position": [220, 270],
        },
        code_node(
            "inv-err-fmt",
            "Format Error Context",
            """const d = $input.first().json || {};
const wf = d.workflow || {};
const ex = d.execution || {};
const err = ex.error || {};
return [{ json: {
  workflow_name: wf.name || 'AI Invoice Extractor Pipeline',
  execution_id: String(ex.id || 'unknown'),
  failed_node: ex.lastNodeExecuted || 'Unknown Node',
  error_message: err.message || 'Unhandled exception'
}}];""",
            480, 270,
        ),
        http_post(
            "inv-err-post",
            "Log Error & Alert Finance",
            "http://inv-app:8091/internal/log-error",
            "={{ JSON.stringify($json) }}",
            760, 270,
        ),
    ]
    return {
        "id": "invops-error-handler-v1",
        "name": "02 — Invoice Global Error Handler",
        "nodes": nodes,
        "connections": {
            "Error Trigger": {"main": [[{"node": "Format Error Context", "type": "main", "index": 0}]]},
            "Format Error Context": {"main": [[{"node": "Log Error & Alert Finance", "type": "main", "index": 0}]]},
        },
        "active": False,
        "settings": {"executionOrder": "v1"},
        "tags": [],
    }


def build_main_workflow():
    math_validator_js = r"""const ex = $input.first().json || {};
const round2 = (v) => Math.round((Number(v) || 0) * 100) / 100;

const vendor = String(ex.vendor_name || '').trim();
const invNo = String(ex.invoice_number || '').trim();
const rawItems = Array.isArray(ex.line_items) ? ex.line_items : [];

const findings = [];
if (!vendor) findings.push('Missing vendor_name');
if (!invNo) findings.push('Missing invoice_number');
if (rawItems.length === 0) findings.push('No line_items extracted');

let computedSubtotal = 0;
const validatedItems = rawItems.map((it) => {
  const qty = Number(it.quantity) || 0;
  const unit = round2(it.unit_price);
  const stated = round2(it.line_total);
  const computed = round2(qty * unit);
  const lineOk = Math.abs(stated - computed) <= 0.02;
  if (!lineOk) {
    findings.push(`Line '${it.description}': stated $${stated.toFixed(2)} != ${qty} x $${unit.toFixed(2)} ($${computed.toFixed(2)})`);
  }
  computedSubtotal = round2(computedSubtotal + computed);
  return {
    description: String(it.description || 'Item'),
    quantity: qty,
    unit_price: unit,
    stated_line_total: stated,
    computed_line_total: computed,
    line_math_ok: lineOk,
  };
});

const statedSubtotal = round2(ex.subtotal);
const taxRate = round2(ex.tax_rate);
const statedTax = round2(ex.tax_amount);
const computedTax = taxRate > 0 ? round2(computedSubtotal * (taxRate / 100)) : statedTax;
const statedTotal = round2(ex.total_amount);
const computedTotal = round2(computedSubtotal + computedTax);

if (Math.abs(statedSubtotal - computedSubtotal) > 0.02) {
  findings.push(`Subtotal mismatch: stated $${statedSubtotal.toFixed(2)} vs line sum $${computedSubtotal.toFixed(2)}`);
}
if (taxRate > 0 && Math.abs(statedTax - computedTax) > 0.02) {
  findings.push(`Tax mismatch (${taxRate}%): stated $${statedTax.toFixed(2)} vs computed $${computedTax.toFixed(2)}`);
}
const discrepancy = round2(statedTotal - computedTotal);
if (Math.abs(discrepancy) > 0.02) {
  findings.push(`Grand Total mismatch: stated $${statedTotal.toFixed(2)} vs computed $${computedTotal.toFixed(2)} (diff ${discrepancy >= 0 ? '+' : ''}$${discrepancy.toFixed(2)})`);
}

const mathValid = findings.length === 0;

return [{
  json: {
    vendor_name: vendor || 'UNKNOWN_VENDOR',
    invoice_number: invNo || 'MISSING_NUMBER',
    invoice_date: String(ex.invoice_date || ''),
    due_date: String(ex.due_date || ''),
    currency: String(ex.currency || 'USD'),
    stated_subtotal: statedSubtotal,
    computed_subtotal: computedSubtotal,
    tax_rate: taxRate,
    stated_tax: statedTax,
    computed_tax: computedTax,
    stated_total: statedTotal,
    computed_total: computedTotal,
    math_discrepancy: discrepancy,
    math_valid: mathValid,
    validation_status: mathValid ? 'APPROVED' : 'ANOMALY_FLAGGED',
    anomaly_notes: findings.join(' | '),
    extraction_mode: String(ex.extraction_mode || 'deterministic_parser'),
    source_filename: String(ex.source_filename || 'invoice.pdf'),
    validated_items: validatedItems,
  }
}];"""

    nodes = [
        sticky("st-1", "Stage 1: PDF Intake & Parse",
               "## 1. PDF Upload & Binary Validation\nAccepts real PDF files via webhook, extracts text with pypdf, and rejects corrupted/empty files with HTTP 400.",
               120, 80, 980, 520, 5),
        sticky("st-2", "Stage 2: AI Extract & Math Audit",
               "## 2. AI Extraction & Deterministic Math Audit\nExtracts structured line items via LLM (or local parser), then verifies every Qty×Unit, Subtotal, Tax & Grand Total deterministically in JS.",
               1140, 80, 860, 520, 4),
        sticky("st-3", "Stage 3: Double-Pay Guard & Ledger",
               "## 3. Double-Payment Guard & Postgres Ledger\nBlocks duplicate (Vendor + Invoice #) submissions to prevent double-billing; saves clean & quarantined invoices with full line items.",
               2040, 80, 740, 520, 6),
        sticky("st-4", "Stage 4: Finance Alerts & Response",
               "## 4. Finance Routing, Alerts & JSON Response\nRoutes APPROVED invoices to confirmation email and ANOMALY_FLAGGED invoices to immediate Finance quarantine alerts with exact $ discrepancy.",
               2820, 80, 820, 520, 2),

        {
            "parameters": {"httpMethod": "POST", "path": "invoice-intake", "responseMode": "responseNode", "options": {}},
            "id": "i-webhook",
            "name": "Webhook: Invoice PDF Intake",
            "type": "n8n-nodes-base.webhook",
            "typeVersion": 2,
            "webhookId": "invoice-intake-v1",
            "position": [180, 290],
        },
        http_post(
            "i-parse",
            "Parse & Validate PDF Binary",
            "http://inv-app:8091/internal/parse-pdf",
            "={{ JSON.stringify({ filename: ($json.body || $json).filename || 'invoice.pdf', pdf_base64: ($json.body || $json).pdf_base64 || '' }) }}",
            440, 290,
        ),
        {
            "parameters": {
                "conditions": {
                    "options": {"caseSensitive": True, "leftValue": "", "typeValidation": "strict"},
                    "conditions": [{
                        "id": "c-pdf", "leftValue": "={{ $json.valid_pdf }}", "rightValue": True,
                        "operator": {"type": "boolean", "operation": "equals"}
                    }],
                    "combinator": "and",
                },
                "options": {},
            },
            "id": "i-if-pdf",
            "name": "Valid PDF?",
            "type": "n8n-nodes-base.if",
            "typeVersion": 2,
            "position": [700, 290],
        },
        {
            "parameters": {
                "respondWith": "json",
                "responseBody": "={{ JSON.stringify({ status: 'rejected', error: $json.error, filename: $json.filename }) }}",
                "options": {"responseCode": 400},
            },
            "id": "i-resp-400",
            "name": "Respond 400 Invalid PDF",
            "type": "n8n-nodes-base.respondToWebhook",
            "typeVersion": 1.1,
            "position": [920, 450],
        },
        http_post(
            "i-extract",
            "AI Structured Invoice Extraction",
            "http://inv-app:8091/internal/extract-invoice",
            "={{ JSON.stringify({ filename: $json.filename, text: $json.text }) }}",
            1200, 240,
        ),
        code_node("i-math", "Deterministic Accounting Math Audit", math_validator_js, 1500, 240),
        http_post(
            "i-dup-check",
            "Double-Payment Duplicate Check",
            "http://inv-app:8091/internal/check-duplicate",
            "={{ JSON.stringify({ vendor_name: $json.vendor_name, invoice_number: $json.invoice_number }) }}",
            1800, 240,
        ),
        {
            "parameters": {
                "conditions": {
                    "options": {"caseSensitive": True, "leftValue": "", "typeValidation": "strict"},
                    "conditions": [{
                        "id": "c-dup", "leftValue": "={{ $json.is_duplicate }}", "rightValue": True,
                        "operator": {"type": "boolean", "operation": "equals"}
                    }],
                    "combinator": "and",
                },
                "options": {},
            },
            "id": "i-if-dup",
            "name": "Duplicate Invoice?",
            "type": "n8n-nodes-base.if",
            "typeVersion": 2,
            "position": [2100, 240],
        },
        http_post(
            "i-dup-alert",
            "Alert: Double-Pay Blocked",
            "http://inv-app:8091/internal/notify",
            "={{ JSON.stringify({ alert_type: 'DUPLICATE_BLOCKED', invoice_id: $json.existing.id, vendor_name: $json.existing.vendor_name, invoice_number: $json.existing.invoice_number, stated_total: $json.existing.stated_total, submission_count: $json.existing.submission_count }) }}",
            2380, 430,
        ),
        {
            "parameters": {
                "respondWith": "json",
                "responseBody": "={{ JSON.stringify({ status: 'DUPLICATE_BLOCKED', duplicate: true, invoice_id: $('Double-Payment Duplicate Check').first().json.existing.id, vendor_name: $('Double-Payment Duplicate Check').first().json.existing.vendor_name, invoice_number: $('Double-Payment Duplicate Check').first().json.existing.invoice_number, submission_count: $('Double-Payment Duplicate Check').first().json.existing.submission_count, message: 'Duplicate invoice blocked to prevent double payment.' }) }}",
                "options": {"responseCode": 200},
            },
            "id": "i-resp-dup",
            "name": "Respond 200 Duplicate Blocked",
            "type": "n8n-nodes-base.respondToWebhook",
            "typeVersion": 1.1,
            "position": [2640, 430],
        },
        http_post(
            "i-save",
            "Save to PostgreSQL Ledger",
            "http://inv-app:8091/internal/save-invoice",
            "={{ JSON.stringify($('Deterministic Accounting Math Audit').first().json) }}",
            2420, 200,
        ),
        {
            "parameters": {
                "conditions": {
                    "options": {"caseSensitive": True, "leftValue": "", "typeValidation": "strict"},
                    "conditions": [{
                        "id": "c-ok", "leftValue": "={{ $json.invoice.validation_status }}", "rightValue": "APPROVED",
                        "operator": {"type": "string", "operation": "equals"}
                    }],
                    "combinator": "and",
                },
                "options": {},
            },
            "id": "i-if-ok",
            "name": "Math Verified?",
            "type": "n8n-nodes-base.if",
            "typeVersion": 2,
            "position": [2880, 200],
        },
        http_post(
            "i-notify-ok",
            "Notify: Invoice Approved",
            "http://inv-app:8091/internal/notify",
            "={{ JSON.stringify({ alert_type: 'APPROVED', invoice_id: $json.invoice.id, vendor_name: $json.invoice.vendor_name, invoice_number: $json.invoice.invoice_number, stated_total: $json.invoice.stated_total, computed_total: $json.invoice.computed_total, math_discrepancy: $json.invoice.math_discrepancy }) }}",
            3140, 150,
        ),
        {
            "parameters": {
                "respondWith": "json",
                "responseBody": "={{ JSON.stringify({ status: 'APPROVED', duplicate: false, invoice_id: $('Save to PostgreSQL Ledger').first().json.invoice.id, vendor_name: $('Save to PostgreSQL Ledger').first().json.invoice.vendor_name, invoice_number: $('Save to PostgreSQL Ledger').first().json.invoice.invoice_number, verified_total: Number($('Save to PostgreSQL Ledger').first().json.invoice.computed_total), math_discrepancy: 0 }) }}",
                "options": {"responseCode": 200},
            },
            "id": "i-resp-ok",
            "name": "Respond 200 Approved",
            "type": "n8n-nodes-base.respondToWebhook",
            "typeVersion": 1.1,
            "position": [3400, 150],
        },
        http_post(
            "i-notify-anom",
            "Alert: Finance Anomaly Quarantine",
            "http://inv-app:8091/internal/notify",
            "={{ JSON.stringify({ alert_type: 'ANOMALY_FLAGGED', invoice_id: $json.invoice.id, vendor_name: $json.invoice.vendor_name, invoice_number: $json.invoice.invoice_number, stated_total: $json.invoice.stated_total, computed_total: $json.invoice.computed_total, math_discrepancy: $json.invoice.math_discrepancy, anomaly_notes: $('Deterministic Accounting Math Audit').first().json.anomaly_notes }) }}",
            3140, 320,
        ),
        {
            "parameters": {
                "respondWith": "json",
                "responseBody": "={{ JSON.stringify({ status: 'ANOMALY_FLAGGED', duplicate: false, invoice_id: $('Save to PostgreSQL Ledger').first().json.invoice.id, vendor_name: $('Save to PostgreSQL Ledger').first().json.invoice.vendor_name, invoice_number: $('Save to PostgreSQL Ledger').first().json.invoice.invoice_number, stated_total: Number($('Save to PostgreSQL Ledger').first().json.invoice.stated_total), computed_total: Number($('Save to PostgreSQL Ledger').first().json.invoice.computed_total), math_discrepancy: Number($('Save to PostgreSQL Ledger').first().json.invoice.math_discrepancy), anomaly_notes: $('Deterministic Accounting Math Audit').first().json.anomaly_notes }) }}",
                "options": {"responseCode": 200},
            },
            "id": "i-resp-anom",
            "name": "Respond 200 Anomaly Flagged",
            "type": "n8n-nodes-base.respondToWebhook",
            "typeVersion": 1.1,
            "position": [3400, 320],
        },
    ]

    connections = {
        "Webhook: Invoice PDF Intake": {"main": [[{"node": "Parse & Validate PDF Binary", "type": "main", "index": 0}]]},
        "Parse & Validate PDF Binary": {"main": [[{"node": "Valid PDF?", "type": "main", "index": 0}]]},
        "Valid PDF?": {
            "main": [
                [{"node": "AI Structured Invoice Extraction", "type": "main", "index": 0}],
                [{"node": "Respond 400 Invalid PDF", "type": "main", "index": 0}],
            ]
        },
        "AI Structured Invoice Extraction": {"main": [[{"node": "Deterministic Accounting Math Audit", "type": "main", "index": 0}]]},
        "Deterministic Accounting Math Audit": {"main": [[{"node": "Double-Payment Duplicate Check", "type": "main", "index": 0}]]},
        "Double-Payment Duplicate Check": {"main": [[{"node": "Duplicate Invoice?", "type": "main", "index": 0}]]},
        "Duplicate Invoice?": {
            "main": [
                [{"node": "Alert: Double-Pay Blocked", "type": "main", "index": 0}],
                [{"node": "Save to PostgreSQL Ledger", "type": "main", "index": 0}],
            ]
        },
        "Alert: Double-Pay Blocked": {"main": [[{"node": "Respond 200 Duplicate Blocked", "type": "main", "index": 0}]]},
        "Save to PostgreSQL Ledger": {"main": [[{"node": "Math Verified?", "type": "main", "index": 0}]]},
        "Math Verified?": {
            "main": [
                [{"node": "Notify: Invoice Approved", "type": "main", "index": 0}],
                [{"node": "Alert: Finance Anomaly Quarantine", "type": "main", "index": 0}],
            ]
        },
        "Notify: Invoice Approved": {"main": [[{"node": "Respond 200 Approved", "type": "main", "index": 0}]]},
        "Alert: Finance Anomaly Quarantine": {"main": [[{"node": "Respond 200 Anomaly Flagged", "type": "main", "index": 0}]]},
    }

    return {
        "id": "invops-main-pipeline-v1",
        "name": "01 — AI PDF Invoice Extractor & Math Validator",
        "nodes": nodes,
        "connections": connections,
        "active": False,
        "settings": {"executionOrder": "v1", "errorWorkflow": "invops-error-handler-v1"},
        "tags": [],
    }


def main():
    wf1 = build_main_workflow()
    wf2 = build_error_workflow()
    p1 = OUT_DIR / "01_ai_invoice_extractor_pipeline.json"
    p2 = OUT_DIR / "02_invoice_error_handler.json"
    p1.write_text(json.dumps(wf1, indent=2), encoding="utf-8")
    p2.write_text(json.dumps(wf2, indent=2), encoding="utf-8")
    print(f"Generated {p1} ({len(wf1['nodes'])} nodes including sticky notes)")
    print(f"Generated {p2} ({len(wf2['nodes'])} nodes including sticky notes)")


if __name__ == "__main__":
    main()
