-- =============================================================================
-- AI PDF/Invoice Extractor & Validation Pipeline — PostgreSQL Accounting Schema
-- =============================================================================

CREATE TABLE IF NOT EXISTS invoices (
    id SERIAL PRIMARY KEY,
    vendor_name VARCHAR(255) NOT NULL,
    invoice_number VARCHAR(128) NOT NULL,
    invoice_date VARCHAR(32),
    due_date VARCHAR(32),
    currency VARCHAR(16) NOT NULL DEFAULT 'USD',
    stated_subtotal NUMERIC(12, 2) NOT NULL DEFAULT 0,
    computed_subtotal NUMERIC(12, 2) NOT NULL DEFAULT 0,
    tax_rate NUMERIC(6, 2) NOT NULL DEFAULT 0,
    stated_tax NUMERIC(12, 2) NOT NULL DEFAULT 0,
    computed_tax NUMERIC(12, 2) NOT NULL DEFAULT 0,
    stated_total NUMERIC(12, 2) NOT NULL DEFAULT 0,
    computed_total NUMERIC(12, 2) NOT NULL DEFAULT 0,
    math_discrepancy NUMERIC(12, 2) NOT NULL DEFAULT 0,
    math_valid BOOLEAN NOT NULL DEFAULT TRUE,
    validation_status VARCHAR(32) NOT NULL DEFAULT 'APPROVED'
        CHECK (validation_status IN ('APPROVED', 'ANOMALY_FLAGGED')),
    anomaly_notes TEXT,
    extraction_mode VARCHAR(32) NOT NULL DEFAULT 'deterministic_parser',
    source_filename VARCHAR(255),
    submission_count INTEGER NOT NULL DEFAULT 1,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    last_seen_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_vendor_invoice UNIQUE (vendor_name, invoice_number)
);

CREATE TABLE IF NOT EXISTS invoice_line_items (
    id SERIAL PRIMARY KEY,
    invoice_id INTEGER NOT NULL REFERENCES invoices(id) ON DELETE CASCADE,
    description TEXT NOT NULL,
    quantity NUMERIC(10, 2) NOT NULL DEFAULT 1,
    unit_price NUMERIC(12, 2) NOT NULL DEFAULT 0,
    stated_line_total NUMERIC(12, 2) NOT NULL DEFAULT 0,
    computed_line_total NUMERIC(12, 2) NOT NULL DEFAULT 0,
    line_math_ok BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS invoice_alerts (
    id SERIAL PRIMARY KEY,
    invoice_id INTEGER REFERENCES invoices(id) ON DELETE SET NULL,
    alert_type VARCHAR(64) NOT NULL,
    vendor_name VARCHAR(255),
    invoice_number VARCHAR(128),
    subject VARCHAR(255),
    details TEXT,
    channels VARCHAR(128) NOT NULL DEFAULT 'smtp_mailpit',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS workflow_errors (
    id SERIAL PRIMARY KEY,
    workflow_name VARCHAR(255) NOT NULL,
    execution_id VARCHAR(128),
    failed_node VARCHAR(255),
    error_message TEXT NOT NULL,
    raw_payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    alert_sent BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
