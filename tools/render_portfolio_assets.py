#!/usr/bin/env python3
"""Render unified Dark-Studio 4:3 (1600x1200) Upwork Portfolio cover & detail visuals for Opsi B."""

import base64
import shutil
import subprocess
from pathlib import Path

PROJ = Path(__file__).resolve().parent.parent
DOCS = PROJ / "docs"
PORTFOLIO_DIR = Path("/home/faishal-anwar/kerjaan/brand-assets/upwork-portfolio")
PORTFOLIO_DIR.mkdir(parents=True, exist_ok=True)

dash_b64 = base64.b64encode((DOCS / "live_dashboard.png").read_bytes()).decode("ascii")

COVER_HTML = f"""<!DOCTYPE html>
<html lang="en">
<head><meta charset="UTF-8"><style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    width: 1600px; height: 1200px; overflow: hidden;
    font-family: 'Inter', system-ui, -apple-system, sans-serif;
    background:
      radial-gradient(circle at 14% 12%, rgba(56,189,248,0.20), transparent 40%),
      radial-gradient(circle at 88% 16%, rgba(16,185,129,0.18), transparent 38%),
      linear-gradient(160deg, #070b14 0%, #0b1222 55%, #070c17 100%);
    color: #eef4fc;
    padding: 54px 64px 48px;
    display: flex; flex-direction: column; justify-content: space-between;
  }}
  .top {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 24px; }}
  .eyebrow {{
    display: inline-flex; align-items: center; gap: 10px;
    font-size: 14.5px; font-weight: 700; letter-spacing: 0.10em; text-transform: uppercase;
    color: #7dd3fc; background: rgba(56,189,248,0.12); border: 1px solid rgba(56,189,248,0.38);
    padding: 8px 18px; border-radius: 999px; margin-bottom: 16px;
  }}
  h1 {{ font-size: 46px; font-weight: 800; line-height: 1.10; letter-spacing: -0.03em; max-width: 1150px; }}
  h1 span {{ background: linear-gradient(90deg, #38bdf8, #34d399); -webkit-background-clip: text; -webkit-text-fill-color: transparent; }}
  .sub {{ font-size: 19.5px; color: #94a3b8; margin-top: 12px; line-height: 1.42; max-width: 1120px; }}
  .stat-pill {{
    background: rgba(15,23,42,0.88); border: 1px solid rgba(244,63,94,0.42);
    border-radius: 18px; padding: 16px 22px; text-align: right; min-width: 245px;
  }}
  .stat-pill .big {{ font-size: 34px; font-weight: 800; color: #fb7185; line-height: 1; }}
  .stat-pill .lbl {{ font-size: 13.5px; color: #94a3b8; margin-top: 6px; font-weight: 600; }}
  .frame {{
    position: relative; margin-top: 22px;
    border-radius: 22px; overflow: hidden;
    border: 1.5px solid rgba(56,189,248,0.35);
    box-shadow: 0 28px 80px rgba(0,0,0,0.65), 0 0 0 1px rgba(16,185,129,0.15);
    background: #0a101d;
    height: 760px;
  }}
  .frame-bar {{
    height: 36px; background: #101828; border-bottom: 1px solid #1e2d47;
    display: flex; align-items: center; padding: 0 16px; gap: 8px;
  }}
  .dot {{ width: 11px; height: 11px; border-radius: 50%; }}
  .dot.r {{ background: #fb7185; }} .dot.y {{ background: #fbbf24; }} .dot.g {{ background: #34d399; }}
  .url {{
    margin-left: 14px; font-size: 13px; color: #94a3b8; font-family: ui-monospace, monospace;
    background: #070b14; padding: 4px 14px; border-radius: 7px; border: 1px solid #1f2e48;
  }}
  .frame img {{ width: 100%; height: 724px; object-fit: cover; object-position: top center; display: block; }}
  .bottom {{ display: flex; justify-content: space-between; align-items: center; margin-top: 20px; }}
  .tags {{ display: flex; gap: 12px; flex-wrap: wrap; }}
  .tag {{
    font-size: 15px; font-weight: 600; color: #cbd5e1;
    background: rgba(15,23,42,0.9); border: 1px solid #24344f;
    padding: 9px 18px; border-radius: 10px;
  }}
  .tag b {{ color: #34d399; }}
  .sig {{ font-size: 15px; color: #64748b; font-weight: 600; }}
</style></head>
<body>
  <div class="top">
    <div>
      <div class="eyebrow">● Finance &amp; Accounting AI Automation · Self-Hosted Docker Stack</div>
      <h1>AI PDF Invoice Extractor &amp; <span>Math Validator</span></h1>
      <p class="sub">Real PDF Parsing &middot; Deterministic Accounting Audit &middot; Double-Payment Blocker &middot; PostgreSQL Ledger &amp; CSV Export</p>
    </div>
    <div class="stat-pill">
      <div class="big">+$250 Caught</div>
      <div class="lbl">0 Double-Payments<br/>7/7 E2E PDF Tests Passed</div>
    </div>
  </div>
  <div class="frame">
    <div class="frame-bar">
      <span class="dot r"></span><span class="dot y"></span><span class="dot g"></span>
      <span class="url">self-hosted-docker://invoiceops-engine &middot; n8n + pypdf + PostgreSQL + CSV Ledger</span>
    </div>
    <img src="data:image/png;base64,{dash_b64}" alt="Live Invoice Ops Console" />
  </div>
  <div class="bottom">
    <div class="tags">
      <span class="tag"><b>n8n</b> 16-Node + Error Handler</span>
      <span class="tag"><b>JS Math Gate</b> Qty×Unit + Tax</span>
      <span class="tag"><b>PostgreSQL</b> Double-Pay Guard</span>
      <span class="tag"><b>CSV / Slack / Email</b> Finance Alerts</span>
    </div>
    <div class="sig">Live Production Demo · 100% Client-Owned Stack</div>
  </div>
</body></html>
"""

DETAIL_HTML = f"""<!DOCTYPE html>
<html lang="en">
<head><meta charset="UTF-8"><style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    width: 1600px; height: 1200px; overflow: hidden;
    font-family: 'Inter', system-ui, -apple-system, sans-serif;
    background:
      radial-gradient(circle at 12% 10%, rgba(16,185,129,0.14), transparent 36%),
      radial-gradient(circle at 88% 88%, rgba(56,189,248,0.15), transparent 40%),
      #070b14;
    color: #e8f0fa;
    padding: 44px 54px;
    display: flex; flex-direction: column; justify-content: space-between;
  }}
  .hdr {{ display: flex; justify-content: space-between; align-items: flex-end; padding-bottom: 18px; border-bottom: 1px solid #1c2a42; }}
  .hdr h1 {{ font-size: 33px; font-weight: 800; letter-spacing: -0.02em; }}
  .hdr p {{ font-size: 15px; color: #94a3b8; margin-top: 5px; }}
  .chips {{ display: flex; gap: 10px; }}
  .chip {{ font-size: 13px; font-weight: 700; padding: 6px 14px; border-radius: 999px; background: rgba(56,189,248,0.13); border: 1px solid rgba(56,189,248,0.38); color: #7dd3fc; }}
  .chip.g {{ background: rgba(16,185,129,0.13); border-color: rgba(16,185,129,0.38); color: #6ee7b7; }}

  .arch {{
    margin-top: 18px; background: #0c1322; border: 1px solid #1e2d48; border-radius: 18px; padding: 20px 22px;
  }}
  .arch-title {{ font-size: 13px; font-weight: 700; text-transform: uppercase; letter-spacing: .09em; color: #38bdf8; margin-bottom: 14px; display: flex; justify-content: space-between; }}
  .stages {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; }}
  .stage {{ background: #10192c; border: 1px solid #223454; border-radius: 14px; padding: 15px 16px; }}
  .stage.s1 {{ border-top: 3px solid #38bdf8; }}
  .stage.s2 {{ border-top: 3px solid #a855f7; }}
  .stage.s3 {{ border-top: 3px solid #f43f5e; }}
  .stage.s4 {{ border-top: 3px solid #10b981; }}
  .st-num {{ font-size: 11.5px; font-weight: 800; letter-spacing: .08em; text-transform: uppercase; color: #94a3b8; margin-bottom: 6px; }}
  .st-name {{ font-size: 16.5px; font-weight: 700; margin-bottom: 10px; color: #f8fafc; }}
  .nodes {{ display: flex; flex-direction: column; gap: 7px; }}
  .node {{
    font-size: 12.5px; background: #09101d; border: 1px solid #1f304d; border-radius: 8px;
    padding: 7px 10px; color: #cbd5e1; display: flex; justify-content: space-between; align-items: center;
  }}
  .node span.b {{ font-size: 10.5px; font-weight: 700; padding: 2px 7px; border-radius: 5px; background: rgba(56,189,248,0.14); color: #7dd3fc; }}
  .node span.b.g {{ background: rgba(16,185,129,0.16); color: #34d399; }}
  .node span.b.a {{ background: rgba(245,158,11,0.16); color: #fbbf24; }}
  .node span.b.r {{ background: rgba(244,63,94,0.16); color: #fda4af; }}

  .err-bar {{
    margin-top: 12px; background: rgba(244,63,94,0.08); border: 1px dashed rgba(244,63,94,0.42);
    border-radius: 10px; padding: 9px 14px; font-size: 13px; color: #fecdd3;
    display: flex; justify-content: space-between; align-items: center;
  }}
  .err-bar strong {{ color: #fb7185; }}

  .lower {{ display: grid; grid-template-columns: 1.55fr 1fr; gap: 18px; margin-top: 18px; flex: 1; }}
  .shot-box {{ background: #0c1322; border: 1px solid #223454; border-radius: 16px; overflow: hidden; display: flex; flex-direction: column; }}
  .shot-hdr {{
    padding: 10px 16px; background: #111b2e; border-bottom: 1px solid #1f2f4c;
    font-size: 12.5px; font-weight: 700; color: #93c5fd; display: flex; justify-content: space-between;
  }}
  .shot-box img {{ width: 100%; height: 472px; object-fit: cover; object-position: top center; display: block; }}

  .proof-col {{ display: flex; flex-direction: column; gap: 14px; }}
  .pcard {{ background: #0c1322; border: 1px solid #1e2d48; border-radius: 16px; padding: 18px 20px; flex: 1; }}
  .pcard h3 {{ font-size: 14px; text-transform: uppercase; letter-spacing: .07em; color: #38bdf8; margin-bottom: 12px; }}
  .plist {{ list-style: none; display: flex; flex-direction: column; gap: 9px; font-size: 13.5px; color: #cbd5e1; line-height: 1.38; }}
  .plist li::before {{ content: "✓ "; color: #34d399; font-weight: 800; }}
  .metrics {{ display: grid; grid-template-columns: repeat(2, 1fr); gap: 10px; }}
  .m {{ background: #101a2d; border: 1px solid #223454; border-radius: 11px; padding: 12px 14px; }}
  .m .v {{ font-size: 24px; font-weight: 800; color: #34d399; }}
  .m .v.r {{ color: #fb7185; }}
  .m .v.c {{ color: #38bdf8; }}
  .m .l {{ font-size: 12px; color: #94a3b8; margin-top: 3px; }}
</style></head>
<body>
  <div class="hdr">
    <div>
      <h1>AI PDF Invoice Extractor &amp; Accounting Audit — Architecture &amp; Proof</h1>
      <p>Automated vendor PDF ingestion with deterministic arithmetic verification, double-payment prevention &amp; CSV/Postgres ledger sync</p>
    </div>
    <div class="chips">
      <span class="chip">Deterministic Math Audit</span>
      <span class="chip g">Real PDF Binary Pipeline</span>
    </div>
  </div>

  <div class="arch">
    <div class="arch-title">
      <span>Production n8n Workflow Topology (01_ai_invoice_extractor_pipeline.json + 02_invoice_error_handler.json)</span>
      <span style="color:#64748b">Never Blindly Trusts LLM Numbers</span>
    </div>
    <div class="stages">
      <div class="stage s1">
        <div class="st-num">Stage 01</div>
        <div class="st-name">PDF Binary Gate</div>
        <div class="nodes">
          <div class="node"><span>Webhook: PDF Intake</span><span class="b">POST</span></div>
          <div class="node"><span>Validate %PDF Header</span><span class="b">pypdf</span></div>
          <div class="node"><span>Extract Full Text</span><span class="b g">OCR/Txt</span></div>
          <div class="node"><span>Reject Corrupt Files</span><span class="b r">400</span></div>
        </div>
      </div>
      <div class="stage s2">
        <div class="st-num">Stage 02</div>
        <div class="st-name">Extract &amp; Math Audit</div>
        <div class="nodes">
          <div class="node"><span>OpenAI / Claude Extract</span><span class="b">JSON</span></div>
          <div class="node"><span>Verify Qty × Unit Price</span><span class="b g">JS</span></div>
          <div class="node"><span>Verify Subtotal + Tax</span><span class="b a">±$0.02</span></div>
          <div class="node"><span>Compute Exact Diff</span><span class="b r">Audit</span></div>
        </div>
      </div>
      <div class="stage s3">
        <div class="st-num">Stage 03</div>
        <div class="st-name">Double-Pay &amp; Ledger</div>
        <div class="nodes">
          <div class="node"><span>Check (Vendor, Inv #)</span><span class="b r">SQL</span></div>
          <div class="node"><span>Block Duplicate Pay</span><span class="b r">Alert</span></div>
          <div class="node"><span>Save Header + Lines</span><span class="b g">ACID</span></div>
          <div class="node"><span>Export Ledger CSV</span><span class="b">Sheets</span></div>
        </div>
      </div>
      <div class="stage s4">
        <div class="st-num">Stage 04</div>
        <div class="st-name">Finance Routing</div>
        <div class="nodes">
          <div class="node"><span>APPROVED → Confirm</span><span class="b g">Email</span></div>
          <div class="node"><span>ANOMALY → Quarantine</span><span class="b r">Hold</span></div>
          <div class="node"><span>Slack / Telegram Alert</span><span class="b a">Push</span></div>
          <div class="node"><span>Structured JSON Reply</span><span class="b g">200</span></div>
        </div>
      </div>
    </div>
    <div class="err-bar">
      <span><strong>Workflow 02 — Global Error Trigger:</strong> Captures unhandled pipeline faults &rarr; logs to PostgreSQL <code>workflow_errors</code> &rarr; dispatches Finance Ops incident email.</span>
      <span style="font-weight:700;color:#fda4af">Zero Lost Invoices</span>
    </div>
  </div>

  <div class="lower">
    <div class="shot-box">
      <div class="shot-hdr">
        <span>Live Execution Proof — Accounting Ledger &amp; Anomaly Alerts</span>
        <span style="color:#34d399">● Live Container Capture</span>
      </div>
      <img src="data:image/png;base64,{dash_b64}" alt="Live Console" />
    </div>
    <div class="proof-col">
      <div class="pcard">
        <h3>Verified E2E Audit Results</h3>
        <div class="metrics">
          <div class="m"><div class="v">7 / 7</div><div class="l">PDF Pipeline Checks Passed</div></div>
          <div class="m"><div class="v r">+$250.00</div><div class="l">Vendor Overcharge Caught</div></div>
          <div class="m"><div class="v c">100%</div><div class="l">Double-Payments Blocked</div></div>
          <div class="m"><div class="v">CSV + SQL</div><div class="l">Audit-Ready Ledger Output</div></div>
        </div>
      </div>
      <div class="pcard">
        <h3>Why Finance Teams Hire This</h3>
        <ul class="plist">
          <li>Eliminates manual re-typing of vendor PDF invoices into Google Sheets, Excel, or QuickBooks.</li>
          <li>Deterministic JS math check catches hidden overcharges &amp; tax errors AI models often overlook.</li>
          <li>Composite unique key <code>(vendor, invoice_number)</code> blocks duplicate invoice double-billing.</li>
          <li>Runs 100% self-hosted in Docker so sensitive financial PDFs never leave client infrastructure.</li>
        </ul>
      </div>
    </div>
  </div>
</body></html>
"""


def render_html(html: str, out_png: Path):
    tmp = DOCS / f"_tmp_{out_png.stem}.html"
    tmp.write_text(html, encoding="utf-8")
    subprocess.run(
        [
            "google-chrome",
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--window-size=1600,1200",
            "--hide-scrollbars",
            f"--screenshot={out_png}",
            tmp.as_uri(),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    tmp.unlink(missing_ok=True)


def main():
    cover = DOCS / "portfolio_04_invoice_cover.png"
    detail = DOCS / "portfolio_04_invoice_detail_en.png"
    render_html(COVER_HTML, cover)
    render_html(DETAIL_HTML, detail)
    shutil.copy2(cover, PORTFOLIO_DIR / cover.name)
    shutil.copy2(detail, PORTFOLIO_DIR / detail.name)
    print(f"Rendered: {cover} ({cover.stat().st_size // 1024} KB)")
    print(f"Rendered: {detail} ({detail.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
