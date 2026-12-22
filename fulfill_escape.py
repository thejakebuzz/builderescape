#!/usr/bin/env python3
"""Generate a serialized 2-to-3 page BuilderEscape Emergency Escape Plan PDF.

Example:
  python3 fulfill_escape.py --builder rocket-new --client "Acme App" \
      --url "https://acme.rocket.new" --deadline "2026-12-31" \
      --notes "Custom domain on Cloudflare, Supabase auth, Stripe checkout" \
      --out /tmp/sample-escape-plan.pdf

Requires: pip install playwright && python3 -m playwright install chromium
All platform facts come from data/builders.json via build.py.
"""
from __future__ import annotations

import argparse
import csv
import html
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import build  # noqa: E402

LEDGER = ROOT / ".fulfillment" / "ledger.csv"  # local only, gitignored (holds client names)
FIRST_SERIAL = 4813  # BE-2026-4812 is the public sample shown on the homepage

e = lambda s: html.escape(build.two_space(str(s)), quote=False)  # noqa: E731


def next_serial(year: int) -> str:
    n = FIRST_SERIAL
    if LEDGER.exists():
        with LEDGER.open(newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                m = re.match(rf"BE-{year}-(\d{{4}})$", row.get("serial", ""))
                if m:
                    n = max(n, int(m.group(1)) + 1)
    return f"BE-{year}-{n:04d}"


def record(serial: str, args, pdf: Path) -> None:
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    new = not LEDGER.exists()
    with LEDGER.open("a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["serial", "issued", "builder", "client", "url", "deadline", "pdf"])
        w.writerow([serial, date.today().isoformat(), args.builder, args.client, args.url, args.deadline, str(pdf)])


def setup_flags(notes: str) -> list[tuple[str, str]]:
    """Map intake notes to concrete cutover callouts.  Only generic, verifiable mechanics."""
    n = notes.lower()
    flags = []
    if "cloudflare" in n:
        flags.append(("DNS on Cloudflare", "Lower the TTL on the web A or CNAME records you will switch inside the Cloudflare dashboard, and leave MX, SPF, DKIM, and DMARC records untouched."))
    elif "dns" in n or "domain" in n:
        flags.append(("Custom domain", "Confirm you can log in to the registrar or DNS provider that holds your domain before you start; the cutover depends on it."))
    if "supabase" in n:
        flags.append(("Supabase auth", "If the Supabase project sits in your own account, users and their logins stay there.  Add the new domain to the Supabase Auth Site URL and Redirect URLs before switching DNS."))
    if re.search(r"\b(oauth|google login|sign in with|github login)\b", n):
        flags.append(("OAuth providers", "Add the new domain's callback URL at every OAuth provider before the switch, and remove the old one only after verification."))
    if "stripe" in n:
        flags.append(("Stripe checkout", "Update the webhook endpoint URL and checkout success and cancel URLs in your Stripe Dashboard, then run one test-mode payment on the new host before going live."))
    if re.search(r"\b(email|mx|google workspace|gmail|outlook)\b", n) and "cloudflare" not in n:
        flags.append(("Email", "Leave MX, SPF, DKIM, and DMARC records untouched so mail keeps flowing while only web records move."))
    if not flags:
        flags.append(("Your setup", "No specific auth, DNS, or payment provider was named in your intake, so follow the full cutover sequence below in order."))
    return flags


CSS = """
@page{size:Letter;margin:0.5in 0.55in 0.55in}
*{box-sizing:border-box}
body{margin:0;font-family:Inter,ui-sans-serif,system-ui,Arial,sans-serif;font-size:9.6pt;line-height:1.45;color:#334155}
h1,h2,h3{font-family:"Plus Jakarta Sans",Inter,Arial,sans-serif;color:#0F172A;margin:0;letter-spacing:-.01em}
.mono{font-family:"JetBrains Mono",ui-monospace,Menlo,Consolas,monospace;font-variant-numeric:tabular-nums}
.band{background:#0B0F17;color:#E2E8F0;border-radius:10px;padding:16px 18px;position:relative;overflow:hidden}
.band::after{content:"";position:absolute;right:-80px;top:-120px;width:300px;height:300px;background:radial-gradient(circle,rgba(249,115,22,.35),rgba(249,115,22,0) 65%)}
.band-top{display:flex;justify-content:space-between;align-items:center;font-size:7.6pt;letter-spacing:.08em}
.brand{font-family:"Plus Jakarta Sans",Arial,sans-serif;font-weight:800;font-size:11pt;letter-spacing:-.01em;color:#F8FAFC}.brand span{color:#F97316}
.id{color:#F97316;font-weight:700}
.band h1{color:#F8FAFC;font-size:17pt;margin:10px 0 4px}
.route{display:inline-block;font-size:8.2pt;font-weight:700;color:#6EE7B7;border:1px solid rgba(16,185,129,.5);border-radius:6px;padding:3px 8px}
.sec{margin-top:14px}
.sec-h{break-after:avoid}.risk,.tele,.stack,.esc,.flags{break-inside:avoid}
.sec-h{display:flex;align-items:baseline;gap:8px;border-bottom:1.5px solid #0B0F17;padding-bottom:4px;margin-bottom:8px}
.sec-h .n{font-size:7.6pt;font-weight:700;color:#fff;background:#EA580C;border-radius:4px;padding:1px 6px}
.sec-h h2{font-size:11.5pt}
.tele{display:grid;grid-template-columns:repeat(4,1fr);gap:6px;margin-bottom:8px}
.tele div{border:1px solid #E2E8F0;border-radius:7px;padding:6px 8px;background:#F8FAFC}
.tele dt{font-family:"JetBrains Mono",monospace;font-size:6.6pt;letter-spacing:.08em;color:#64748B;text-transform:uppercase}
.tele dd{margin:1px 0 0;font-family:"JetBrains Mono",monospace;font-weight:700;color:#0F172A;font-size:10pt}
.tele .hot dd{color:#EA580C}
.kv{width:100%;border-collapse:collapse;font-size:8.8pt}
.kv td{padding:4px 6px;border-bottom:1px solid #E2E8F0;vertical-align:top}.kv td:first-child{width:28%;color:#64748B;font-family:"JetBrains Mono",monospace;font-size:7.4pt;letter-spacing:.06em;text-transform:uppercase}
.verdict{background:#FFF7ED;border-left:3px solid #EA580C;padding:7px 10px;border-radius:0 6px 6px 0;margin:8px 0 0}
.verdict.safe{background:#ECFDF5;border-color:#059669}
.risk{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.risk > div{border:1px solid #E2E8F0;border-radius:8px;overflow:hidden}
.risk h3{font-family:"JetBrains Mono",monospace;font-size:7.6pt;letter-spacing:.08em;padding:6px 10px}
.risk .k h3{background:#ECFDF5;color:#059669}.risk .x h3{background:#FFF7ED;color:#EA580C}
.risk ul{margin:0;padding:6px 10px 8px 24px}.risk li{margin:2px 0}
ol.steps{list-style:none;padding:0;margin:0;counter-reset:s}
ol.steps li{counter-increment:s;position:relative;padding:5px 8px 5px 38px;border:1px solid #E2E8F0;border-radius:7px;margin-bottom:4px;break-inside:avoid}
ol.steps li::before{content:counter(s,decimal-leading-zero);position:absolute;left:8px;top:5px;font-family:"JetBrains Mono",monospace;font-weight:700;font-size:7.6pt;color:#fff;background:#0B0F17;border-radius:4px;padding:1px 4px}
ol.steps li.today{border-color:#FDBA74;background:#FFFBF5}ol.steps li.today::before{background:#EA580C}
.tag{font-family:"JetBrains Mono",monospace;font-size:6.8pt;font-weight:700;letter-spacing:.06em;color:#EA580C;margin-right:4px}
.tag.v{color:#059669}
.box{width:9px;height:9px;border:1.3px solid #94A3B8;border-radius:2px;display:inline-block;margin-right:6px;vertical-align:-1px}
.flags{display:grid;grid-template-columns:1fr 1fr;gap:6px;margin-bottom:8px}
.flags div{border:1px solid #A7F3D0;background:#F0FDF9;border-radius:7px;padding:6px 9px;font-size:8.6pt}
.flags b{display:block;color:#047857;font-family:"JetBrains Mono",monospace;font-size:7.2pt;letter-spacing:.06em;text-transform:uppercase}
.stack{background:#0B0F17;color:#CBD5E1;border-radius:9px;padding:12px 14px}
.stack .r{font-family:"JetBrains Mono",monospace;font-weight:700;color:#6EE7B7;font-size:9.4pt;margin:2px 0 6px}
.stack p{margin:4px 0}
.esc{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:8px}
.esc div{border:1px solid #E2E8F0;border-radius:8px;padding:8px 10px}
.esc b{color:#0F172A}.esc .p{font-family:"JetBrains Mono",monospace;color:#EA580C;font-weight:700}
.src{font-size:7.8pt;color:#64748B;margin-top:10px}.src a{color:#64748B}
.scope{margin-top:16px;border-top:1px solid #E2E8F0;padding-top:8px;font-size:7.2pt;color:#64748B;line-height:1.5}
.pb{break-before:page}
.foot{font-family:"JetBrains Mono",monospace;font-size:6.8pt;color:#94A3B8}
"""


def render_html(b: dict, serial: str, args, issued: date) -> str:
    name = build.short_name(b)
    st = build.stack_for(b)
    sd = build.is_shutdown(b)
    deadline = date.fromisoformat(args.deadline)
    to_deadline = (deadline - issued).days
    cutoff_txt = build.long_date(b["shutdown_date"]) if b["shutdown_date"] else "None (platform active)"
    to_cutoff = (date.fromisoformat(b["shutdown_date"]) - issued).days if b["shutdown_date"] else None

    keep = "".join(f"<li>{e(x)}</li>" for x in b["what_you_keep"])
    trap = "".join(f"<li>{e(x)}</li>" for x in b["what_stays_trapped"])
    steps = []
    for i, s in enumerate(b["escape_steps"]):
        tag = '<span class="tag">TODAY</span>' if i == 0 else f'<span class="tag">STEP {i + 1}</span>'
        steps.append(f'<li{" class=\"today\"" if i == 0 else ""}><span class="box"></span>{tag}{e(s)}</li>')
    verify_steps = [
        "Open every export on a second machine: unzip archives, open database dumps or CSVs, and confirm row counts match the live app.",
        "Store all exports (code ZIPs, database files, uploaded files, environment variables) in two places outside the builder.",
        f"Deploy to the new host on a temporary URL and click through sign-up, login, and one payment before your {build.long_date(args.deadline)} deadline.",
    ]
    for s in verify_steps:
        steps.append(f'<li><span class="box"></span><span class="tag v">VERIFY</span>{e(s)}</li>')
    cut = "".join(f'<li><span class="box"></span><b>{e(h)}.</b>  {e(p)}</li>' for h, p in build.CUTOVER_STEPS)
    flags = "".join(f"<div><b>{e(h)}</b>{e(p)}</div>" for h, p in setup_flags(args.notes))
    srcs = " | ".join(f'<a href="{html.escape(s["url"])}">{e(s["title"])}</a>' for s in b["sources"])
    status = "SHUTDOWN WATCH" if sd else "ACTIVE, NOT SHUTTING DOWN"
    deadline_cell = f"{to_deadline} days" if to_deadline >= 0 else "PASSED"
    cutoff_cell = f"{to_cutoff} days" if to_cutoff is not None and to_cutoff >= 0 else ("CLOSED" if to_cutoff is not None else "None")

    if sd:
        brief = (f"{name} is on shutdown watch with a platform cutoff of {cutoff_txt}.  Your first action today is "
                 f"Step 1 below; complete every export before you touch DNS or cancel billing.")
    else:
        brief = (f"{name} is active and not shutting down.  Your risk is what breaks when you cancel or outgrow it, "
                 f"so complete every export and staged test before you cancel billing.")
    if sd and to_cutoff is not None and to_deadline > to_cutoff:
        brief += f"  Your stated deadline falls after the platform cutoff, so treat {cutoff_txt} as your real deadline."

    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{serial} Emergency Escape Plan</title>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700&amp;family=JetBrains+Mono:wght@500;700&amp;family=Plus+Jakarta+Sans:wght@700;800&amp;display=swap">
<style>{CSS}</style></head><body>
<div class="band">
  <div class="band-top"><span class="brand">Builder<span>Escape</span></span><span class="mono">DOC ID: <span class="id">{serial}</span>  |  ISSUED {issued.isoformat()}</span></div>
  <h1>Emergency Escape Plan: {e(args.client)}</h1>
  <span class="route mono">{e(name.upper())} &rarr; {e(st['label'].upper())}</span>
</div>

<div class="sec">
  <div class="sec-h"><span class="n mono">01</span><h2>Executive Brief &amp; Deadline Telemetry</h2></div>
  <dl class="tele">
    <div class="{'hot' if sd else ''}"><dt>Platform status</dt><dd style="font-size:8pt">{status}</dd></div>
    <div class="{'hot' if sd else ''}"><dt>Platform cutoff</dt><dd>{cutoff_cell}</dd></div>
    <div class="hot"><dt>Your deadline</dt><dd>{deadline_cell}</dd></div>
    <div><dt>Lock-in grade</dt><dd>{b['grade']} / {b['score']}</dd></div>
  </dl>
  <table class="kv">
    <tr><td>Client</td><td>{e(args.client)}</td></tr>
    <tr><td>App URL</td><td>{e(args.url)}</td></tr>
    <tr><td>Hard deadline</td><td>{build.long_date(args.deadline)}</td></tr>
    <tr><td>Platform cutoff</td><td>{cutoff_txt}</td></tr>
    <tr><td>Export difficulty</td><td>{e(b['export_difficulty'])}</td></tr>
    <tr><td>Intake notes</td><td>{e(args.notes)}</td></tr>
  </table>
  <p class="verdict{'' if sd else ' safe'}"><b>Bottom line.</b>  {e(brief)}</p>
</div>

<div class="sec">
  <div class="sec-h"><span class="n mono">02</span><h2>Trapped-Asset Risk Map: What Exports vs. What Breaks on Cancel</h2></div>
  <div class="risk"><div class="k"><h3>WHAT EXPORTS (YOU KEEP)</h3><ul>{keep}</ul></div><div class="x"><h3>WHAT BREAKS OR STAYS TRAPPED</h3><ul>{trap}</ul></div></div>
  <p class="verdict{'' if sd else ' safe'}" style="margin-top:8px">{e(b['verdict'])}</p>
</div>

<div class="sec pb">
  <div class="sec-h"><span class="n mono">03</span><h2>Ordered Extraction Checklist: Step 1 Today to Verification</h2></div>
  <ol class="steps">{''.join(steps)}</ol>
</div>

<div class="sec">
  <div class="sec-h"><span class="n mono">04</span><h2>DNS, Email, Auth &amp; Payment Cutover Sequence</h2></div>
  <div class="flags">{flags}</div>
  <ol class="steps">{cut}</ol>
</div>

<div class="sec">
  <div class="sec-h"><span class="n mono">05</span><h2>Recommended A-Rated Target Stack &amp; Next-Step Escalation</h2></div>
  <div class="stack">
    <div class="foot" style="color:#94A3B8">RECOMMENDED OWNED TARGET STACK</div>
    <p class="r">{e(st['label'])}</p>
    <p>{e(f"Ownership benchmark: {st['bench_name']}, graded {st['bench_grade']} ({st['bench_score']}/100) in the BuilderEscape lock-in dataset.  Your code lives in a repository you own, and the host can be swapped without a rebuild.")}</p>
    <p>{e(build.COST_HONESTY)}</p>
  </div>
  <div class="esc">
    <div><b>LockInIndex Exit Audits</b><br>lockinindex.com/audit/<br><span class="p">$149</span> Carve-Out Report  |  <span class="p">$1,500</span> Acquisition &amp; SMB Exit Blueprint for Micro-SaaS deals and complex live revenue apps.</div>
    <div><b>LockInIndex Migration Pros</b><br>lockinindex.com/pros/<br>{e("For hands-on help, you can send a free triage request.  A request is not a promise of a match, timing, or availability.")}</div>
  </div>
  <p class="src">Verified platform sources ({build.long_date(b['verified_date'])}): {srcs}</p>
</div>

<div class="scope">{e(build.SCOPE_TERMS)}<br><span class="foot">{serial}  |  {build.BRAND}  |  {build.EMAIL}</span></div>
</body></html>"""


def main() -> int:
    ap = argparse.ArgumentParser(description="Generate a BuilderEscape Emergency Escape Plan PDF.")
    ap.add_argument("--builder", required=True, help="builder slug from data/builders.json, e.g. rocket-new")
    ap.add_argument("--client", required=True)
    ap.add_argument("--url", required=True)
    ap.add_argument("--deadline", required=True, help="YYYY-MM-DD")
    ap.add_argument("--notes", default="")
    ap.add_argument("--out", required=True, help="output path; .pdf written directly, otherwise <out>.pdf and <out>.html")
    ap.add_argument("--serial", help="override serial, e.g. BE-2026-4901")
    ap.add_argument("--issued", help="override issue date YYYY-MM-DD (default: today)")
    args = ap.parse_args()

    if args.builder not in build.BUILDERS:
        ap.error(f"unknown builder '{args.builder}'.  Known: {', '.join(sorted(build.BUILDERS))}")
    try:
        date.fromisoformat(args.deadline)
    except ValueError:
        ap.error("--deadline must be YYYY-MM-DD")

    issued = date.fromisoformat(args.issued) if args.issued else date.today()
    serial = args.serial or next_serial(issued.year)
    if not re.fullmatch(r"BE-\d{4}-\d{4}", serial):
        ap.error("--serial must look like BE-2026-1234")

    out = Path(args.out)
    if out.suffix.lower() == ".pdf":
        pdf_path, html_path = out, out.with_suffix(".html")
    else:
        pdf_path, html_path = Path(str(out) + ".pdf"), Path(str(out) + ".html")
    pdf_path.parent.mkdir(parents=True, exist_ok=True)

    doc = render_html(build.BUILDERS[args.builder], serial, args, issued)
    for ch in (chr(0x2014), chr(0x2013)):
        if ch in doc:
            print("error: dash character found in generated document", file=sys.stderr)
            return 1
    html_path.write_text(doc, encoding="utf-8")

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("error: pip install playwright && python3 -m playwright install chromium", file=sys.stderr)
        return 1
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(html_path.resolve().as_uri())
        try:
            page.wait_for_load_state("networkidle", timeout=8000)
            page.evaluate("document.fonts.ready")
        except Exception:  # offline: system font fallbacks are fine
            pass
        page.pdf(path=str(pdf_path), format="Letter", print_background=True, prefer_css_page_size=True,
                 display_header_footer=True, header_template="<span></span>",
                 footer_template=f'<div style="width:100%;font-size:7px;color:#94A3B8;font-family:monospace;padding:0 0.55in;display:flex;justify-content:space-between"><span>{serial}  |  BuilderEscape Emergency Escape Plan</span><span>Page <span class="pageNumber"></span> of <span class="totalPages"></span></span></div>',
                 margin={"top": "0.5in", "bottom": "0.55in", "left": "0.55in", "right": "0.55in"})
        browser.close()

    pages = len(re.findall(rb"/Type\s*/Page[^s]", pdf_path.read_bytes()))
    if not args.serial:
        record(serial, args, pdf_path)
    print(f"{serial}: wrote {pdf_path} ({pages} pages) and {html_path}")
    if not 2 <= pages <= 3:
        print(f"warning: expected 2 to 3 pages, got {pages}; shorten intake notes or review layout", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
