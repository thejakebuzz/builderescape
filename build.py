#!/usr/bin/env python3
"""BuilderEscape.com static site generator.

Zero dependencies.  Reads data/builders.json and data/config.json and writes
the complete static site to dist/.  Every platform fact rendered on the site
comes from data/builders.json.
"""
from __future__ import annotations

import html
import json
import os
import re
import shutil
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
DIST = ROOT / "dist"

CONFIG = json.loads((DATA / "config.json").read_text(encoding="utf-8"))
BUILDERS = {b["slug"]: b for b in json.loads((DATA / "builders.json").read_text(encoding="utf-8"))}

SITE = CONFIG["site_url"].rstrip("/")
BRAND = CONFIG["brand"]
EMAIL = CONFIG["email"]
PRICE = CONFIG["offer"]["price_display"]
STRIPE = CONFIG["offer"]["stripe_payment_link"]
AUDIT = CONFIG["escalation"]["lockinindex_audit_url"]
PROS = CONFIG["escalation"]["lockinindex_pros_url"]
CHECKER_SLUGS = CONFIG["featured_checker_slugs"]
LANDING_SLUGS = CONFIG["landing_page_slugs"]

# Countdown copy is anchored to the verified dataset date unless overridden.
TODAY = date.fromisoformat(os.environ.get("BE_TODAY", "2026-12-22"))
ROCKET_CUTOFF = "2026-12-31T23:59:59Z"
ANYTHING_CUTOFF = "2027-01-04T23:59:59Z"

SCOPE_TERMS = (
    "Scope & Terms: BuilderEscape Emergency Escape Plans are independent informational technical "
    "planning checklists only, not legal, financial, tax, or M&A advice.  Deliverables carry no "
    "migration, uptime, data-preservation, or zero-downtime guarantee; all final legal, security, and "
    "engineering execution decisions remain with the buyer.  Total liability is strictly capped at "
    "the $49.95 fee paid."
)

QUESTIONS = [
    "Will my app go down, and on what exact date?",
    "Can I get my code, database, files, and user logins/passwords out? What cannot be exported?",
    "Will my customers notice? What happens to my domain, email, and payments/subscriptions?",
    "Where should I move, what will it likely cost, and can I do it without a developer?",
    "What do I do first today?",
    "What exactly do I get for $49.95, when, and why pay instead of using a free guide or ChatGPT?",
    "What if my case is too big for this plan?",
]

# Plain-language labels for the recommended_exit keys used in builders.json.
# "benchmark" points at the A-rated open benchmark entry in builders.json.
STACKS = {
    "cloudflare-pages": {"label": "GitHub + Cloudflare Pages", "benchmark": "cloudflare-pages-github"},
    "supabase": {"label": "GitHub + Cloudflare Pages or Vercel + Supabase Postgres", "benchmark": "cloudflare-pages-github"},
    "railway": {"label": "GitHub + Railway (app server and Postgres) or Supabase", "benchmark": "cloudflare-pages-github"},
    "wordpress": {"label": "Self-hosted WordPress.org on a host you control", "benchmark": "wordpress-org"},
    "github": {"label": "Your own GitHub repository + Cloudflare Pages or Vercel", "benchmark": "cloudflare-pages-github"},
    "vercel": {"label": "GitHub + Vercel", "benchmark": "cloudflare-pages-github"},
}

COST_HONESTY = (
    "Ongoing hosting cost depends on your app size, traffic, database size, and usage tiers: many small "
    "apps start on low-cost or free tiers, while larger apps need paid plans, so check current provider "
    "pricing against your current plan."
)

CUTOVER_STEPS = [
    ("Snapshot DNS", "Copy every record in your DNS zone (A, CNAME, MX, TXT) into a file before you change anything."),
    ("Lower TTL", "24 to 48 hours ahead, lower the TTL on the web records you will switch so the cutover propagates quickly."),
    ("Protect email", "Leave MX, SPF, DKIM, and DMARC records untouched.  Email keeps flowing when only the web records move."),
    ("Stage the new host", "Deploy to the new host and test on its temporary URL with your restored database and files."),
    ("Re-point auth and payments", "Add the new domain to every OAuth provider callback list and re-point Stripe or other payment webhooks and checkout return URLs before switching off the old host."),
    ("Switch and verify", "Switch the web A or CNAME records, then verify SSL, a real login, a test payment, and email delivery."),
    ("Cancel last", "Cancel the old builder only after the new stack has served real traffic cleanly, and keep your exports archived."),
]

INTAKE = [
    ("Current Platform", "Which builder your app runs on today (for example Rocket.new, Anything, Bubble, Lovable, or Webflow)."),
    ("App URL or GitHub Repo", "Your live app URL and, if you have one, the GitHub repository it syncs to."),
    ("Hard Deadline", "The date your app must be live on its new home (a shutdown date, contract date, or launch)."),
    ("Auth, Database & Payments", "How users log in, where your data lives, and how you take payments (for example Supabase auth, built-in database, Stripe checkout)."),
]

MODULES = [
    ("01", "Trapped-Asset Risk Map", "What exports cleanly from your platform versus what breaks or disappears the moment you cancel, from our verified platform teardown."),
    ("02", "Ordered Extraction Checklist", "Step 1 today through verification, in the exact order that protects your code, database, files, and user logins."),
    ("03", "DNS, Email, Auth & Payment Cutover Sequence", "TTL, MX, SPF, DKIM, OAuth callbacks, and Stripe webhooks sequenced so the switch is as quiet as possible."),
    ("04", "Recommended A-Rated Target Stack", "An owned landing stack matched to your app, plus a clear escalation path if your case is bigger than a checklist."),
]


# --------------------------------------------------------------------------- helpers

def two_space(text: str) -> str:
    """Normalize sentence spacing to two spaces after terminal punctuation."""
    return re.sub(r"(?<=[a-z0-9)\]%\"'])([.!?]) (?=[A-Z0-9\"(])", r"\1  ", text)


def t(text: str) -> str:
    """Escape visible prose for HTML after enforcing two-space sentence spacing."""
    return html.escape(two_space(text), quote=False)


def a(text: str) -> str:
    return html.escape(text, quote=True)


def short_name(b: dict) -> str:
    return b["name"].split(" (")[0]


def long_date(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d.strftime('%B')} {d.day}, {d.year}"


def short_date(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d.strftime('%b')} {d.day}, {d.year}"


def days_left(iso_ts: str) -> int:
    target = datetime.fromisoformat(iso_ts.replace("Z", "+00:00"))
    start = datetime(TODAY.year, TODAY.month, TODAY.day, tzinfo=timezone.utc)
    return max(0, int((target - start).total_seconds() // 86400))


def lower_first(item: str) -> str:
    """Lowercase the first word of a list item unless it is a proper noun or acronym."""
    first = item.split(" ", 1)[0]
    keep = {"Webflow", "Lovable", "Bubble", "Replit", "Shopify", "Wix", "Glide", "Framer",
            "Squarespace", "Base44", "Cloudflare", "OAuth", "CMS", "CSV", "Contacts,", "Beta"}
    if first in keep or first.isupper() or first[:1].isdigit() or any(c.isupper() for c in first[1:]):
        return item
    return item[0].lower() + item[1:]


def join_items(items: list[str]) -> str:
    items = [lower_first(i) for i in items]
    if len(items) == 1:
        return items[0]
    if len(items) == 2:
        return f"{items[0]}; and {items[1]}"
    return "; ".join(items[:-1]) + f"; and {items[-1]}"


def stack_for(b: dict) -> dict:
    s = STACKS.get(b["recommended_exit"], STACKS["cloudflare-pages"])
    bench = BUILDERS[s["benchmark"]]
    return {"label": s["label"], "bench_name": bench["name"], "bench_grade": bench["grade"], "bench_score": bench["score"]}


def is_shutdown(b: dict) -> bool:
    return b["status"].upper() != "ACTIVE"


def jsonld(obj: dict) -> str:
    raw = json.dumps(obj, ensure_ascii=False, indent=None)
    return '<script type="application/ld+json">' + raw.replace("</", "<\\/") + "</script>"


def faq_jsonld(qa: list[tuple[str, str]], url: str) -> dict:
    return {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "@id": url + "#faq",
        "mainEntity": [
            {"@type": "Question", "name": two_space(q), "acceptedAnswer": {"@type": "Answer", "text": two_space(ans)}}
            for q, ans in qa
        ],
    }


def faq_html(qa: list[tuple[str, str]], heading: str, intro: str) -> str:
    items = []
    for i, (q, ans) in enumerate(qa, 1):
        items.append(
            f'<article class="faq-item" id="q{i}"><h3 class="faq-q"><span class="faq-n mono">Q{i}</span>'
            f'<span class="faq-q-text">{t(q)}</span></h3><p class="faq-a">{t(ans)}</p></article>'
        )
    return f"""
<section class="section section-alt" id="faq" aria-labelledby="faq-h">
  <div class="wrap">
    <div class="section-head"><p class="eyebrow">Plain-English answers</p><h2 id="faq-h">{t(heading)}</h2><p class="lede">{t(intro)}</p></div>
    <div class="faq-grid">{''.join(items)}</div>
  </div>
</section>"""


# --------------------------------------------------------------------------- shared markup

MARK_SVG = (
    '<svg class="mark" viewBox="0 0 64 64" width="30" height="30" aria-hidden="true" focusable="false">'
    '<rect width="64" height="64" rx="14" fill="#0B0F17"/>'
    '<rect x="1" y="1" width="62" height="62" rx="13" fill="none" stroke="#1F2937" stroke-width="2"/>'
    '<path d="M34 15H20a5 5 0 0 0-5 5v24a5 5 0 0 0 5 5h24a5 5 0 0 0 5-5V30" fill="none" stroke="#E2E8F0" stroke-width="5" stroke-linecap="round"/>'
    '<path d="M29 35 49 15M36 15h13v13" fill="none" stroke="#1D4ED8" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>'
    "</svg>"
)

FAVICON_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
    '<rect width="64" height="64" rx="14" fill="#0B0F17"/>'
    '<path d="M34 15H20a5 5 0 0 0-5 5v24a5 5 0 0 0 5 5h24a5 5 0 0 0 5-5V30" fill="none" stroke="#E2E8F0" stroke-width="5" stroke-linecap="round"/>'
    '<path d="M29 35 49 15M36 15h13v13" fill="none" stroke="#1D4ED8" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>'
    "</svg>\n"
)


def og_image_svg() -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" viewBox="0 0 1200 630">
<defs>
<radialGradient id="g" cx="0.82" cy="0.18" r="0.7"><stop offset="0" stop-color="#1D4ED8" stop-opacity="0.35"/><stop offset="1" stop-color="#0B0F17" stop-opacity="0"/></radialGradient>
<pattern id="p" width="48" height="48" patternUnits="userSpaceOnUse"><path d="M48 0H0V48" fill="none" stroke="#1F2937" stroke-width="1"/></pattern>
</defs>
<rect width="1200" height="630" fill="#0B0F17"/><rect width="1200" height="630" fill="url(#p)"/><rect width="1200" height="630" fill="url(#g)"/>
<g transform="translate(80 80) scale(1.6)">
<rect width="64" height="64" rx="14" fill="#111827"/>
<path d="M34 15H20a5 5 0 0 0-5 5v24a5 5 0 0 0 5 5h24a5 5 0 0 0 5-5V30" fill="none" stroke="#E2E8F0" stroke-width="5" stroke-linecap="round"/>
<path d="M29 35 49 15M36 15h13v13" fill="none" stroke="#1D4ED8" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>
</g>
<text x="200" y="138" fill="#F8FAFC" font-family="Plus Jakarta Sans, Arial, sans-serif" font-size="44" font-weight="800">BuilderEscape</text>
<text x="80" y="300" fill="#F8FAFC" font-family="Plus Jakarta Sans, Arial, sans-serif" font-size="64" font-weight="800">Your builder is closing.</text>
<text x="80" y="380" fill="#6E9BFF" font-family="Plus Jakarta Sans, Arial, sans-serif" font-size="64" font-weight="800">Your app does not have to.</text>
<text x="80" y="470" fill="#CBD5E1" font-family="Inter, Arial, sans-serif" font-size="30">24-hour written Emergency Escape Plan  |  {PRICE} flat</text>
<text x="80" y="560" fill="#10B981" font-family="JetBrains Mono, monospace" font-size="26">ROCKET.NEW CLOSES {short_date('2026-12-31').upper()}  |  ANYTHING HOSTING ENDS {short_date('2027-01-04').upper()}</text>
</svg>
"""


def urgency_strip() -> str:
    r, an = days_left(ROCKET_CUTOFF), days_left(ANYTHING_CUTOFF)
    return f"""<div class="strip" role="region" aria-label="Active shutdown watch">
  <div class="wrap strip-in">
    <span class="strip-tag mono"><span class="pulse" aria-hidden="true"></span>SHUTDOWN WATCH</span>
    <a class="strip-link" href="/rocket-new/">Rocket.new closes <strong>Dec 31</strong> <span class="mono strip-days"><span data-cd-days="{ROCKET_CUTOFF}">{r}</span>d left</span> &rarr;</a>
    <a class="strip-link" href="/anything/">Anything hosting ends <strong>Jan 4</strong> <span class="mono strip-days"><span data-cd-days="{ANYTHING_CUTOFF}">{an}</span>d left</span> &rarr;</a>
  </div>
</div>"""


NAV = [
    ("/rocket-new/", "Rocket.new", True),
    ("/anything/", "Anything", True),
    ("/bubble/", "Bubble", False),
    ("/lovable/", "Lovable", False),
    ("/webflow/", "Webflow", False),
    ("/#whats-inside", "What You Get", False),
    ("/#faq", "FAQ", False),
]


def header(current: str) -> str:
    links = []
    for href, label, hot in NAV:
        cur = ' aria-current="page"' if href == current else ""
        dot = '<span class="hot" aria-hidden="true"></span>' if hot else ""
        links.append(f'<a href="{href}"{cur}>{dot}{label}</a>')
    nav = "".join(links)
    return f"""<header class="site-header" id="top">
  <div class="wrap hdr">
    <a class="brand" href="/" aria-label="{BRAND} home">{MARK_SVG}<span class="wordmark">Builder<span>Escape</span></span></a>
    <nav class="nav-desktop" aria-label="Primary">{nav}</nav>
    <a class="btn btn-amber btn-sm hdr-cta" href="{STRIPE}">Get My {PRICE} Plan</a>
    <button class="nav-toggle" type="button" aria-expanded="false" aria-controls="drawer" aria-label="Open menu"><span></span><span></span><span></span></button>
  </div>
  <nav class="drawer" id="drawer" aria-label="Mobile" hidden>
    <div class="wrap drawer-in">{nav}<a class="btn btn-amber" href="{STRIPE}">Get My {PRICE} Escape Plan &rarr;</a></div>
  </nav>
</header>"""


def escalation_strip() -> str:
    return f"""
<section class="section escalate" id="escalate" aria-labelledby="esc-h">
  <div class="wrap">
    <div class="section-head"><p class="eyebrow eyebrow-amber">Case too big for a {PRICE} plan?</p><h2 id="esc-h">Complex live revenue apps and acquisitions go to LockInIndex.</h2>
    <p class="lede">{t("If your app carries live revenue, many integrations, or a Micro-SaaS deal in the $50K to $2M range, a checklist is the wrong tool.  Our sister brand handles those cases directly.")}</p></div>
    <div class="esc-grid">
      <a class="esc-card" href="{AUDIT}">
        <p class="esc-kicker mono">LOCKININDEX EXIT AUDITS</p>
        <h3>{t("Carve-outs, SMB exits, and acquisition due diligence.")}</h3>
        <ul class="esc-prices"><li><span class="mono price">$149</span> Carve-Out Report</li><li><span class="mono price">$1,500</span> Acquisition &amp; SMB Exit Blueprint</li></ul>
        <p class="esc-note">{t("For Micro-SaaS deals and complex live revenue apps.")}</p>
        <span class="esc-go">lockinindex.com/audit/ &rarr;</span>
      </a>
      <a class="esc-card" href="{PROS}">
        <p class="esc-kicker mono">LOCKININDEX MIGRATION PROS</p>
        <h3>{t("Want hands-on help with the move?")}</h3>
        <p class="esc-note">{t("You can send a free triage request at lockinindex.com/pros/ for hands-on help.  A request is not a promise of a match, timing, or availability.")}</p>
        <span class="esc-go">lockinindex.com/pros/ &rarr;</span>
      </a>
    </div>
  </div>
</section>"""


def footer() -> str:
    guides = "".join(f'<li><a href="/{s}/">{a(short_name(BUILDERS[s]))} escape guide</a></li>' for s in LANDING_SLUGS)
    return f"""<footer class="site-footer">
  <div class="wrap foot">
    <div class="foot-brand"><a class="brand" href="/">{MARK_SVG}<span class="wordmark">Builder<span>Escape</span></span></a>
      <p>{t("Written 24-hour Emergency Escape Plans for apps stuck on closing or lock-in-heavy builders.")}</p>
      <p><a href="mailto:{EMAIL}">{EMAIL}</a></p></div>
    <div><p class="foot-h">Escape guides</p><ul>{guides}</ul></div>
    <div><p class="foot-h">Urgent questions</p><ul><li><a href="/export-your-code/">Export your code</a></li><li><a href="/move-your-database/">Move your database</a></li><li><a href="/keep-your-domain/">Keep your domain</a></li></ul></div>
    <div><p class="foot-h">Plan</p><ul><li><a href="{STRIPE}">Get the {PRICE} Escape Plan</a></li><li><a href="/#whats-inside">What is inside the PDF</a></li><li><a href="/#whats-inside">How it works</a></li><li><a href="/#faq">Buyer FAQ</a></li></ul></div>
    <div><p class="foot-h">Bigger cases</p><ul><li><a href="{AUDIT}">LockInIndex Exit Audits</a></li><li><a href="{PROS}">LockInIndex Migration Pros</a></li><li><a href="{CONFIG['escalation']['lockinindex_home_url']}">LockInIndex</a></li></ul></div>
  </div>
  <div class="scope-terms" id="scope-terms"><div class="wrap"><p>{t(SCOPE_TERMS)}</p><p class="foot-copy">&copy; {TODAY.year} {BRAND}</p></div></div>
</footer>"""


REDESIGN_CSS = (ROOT / "redesign.css").read_text(encoding="utf-8")

CSS = r"""
:root{--ob:#0B0F17;--ob2:#111827;--ob3:#1F2937;--amber:#F97316;--amber2:#EA580C;--em:#10B981;--em2:#059669;--white:#FFFFFF;--slate:#F8FAFC;--line:#E2E8F0;--ink:#0F172A;--body:#334155;--muted:#64748B;
--fh:"Plus Jakarta Sans",ui-sans-serif,system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif;--fb:"Inter",ui-sans-serif,system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif;--fm:"JetBrains Mono",ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;
--sh:0 1px 2px rgba(15,23,42,.04),0 4px 12px rgba(15,23,42,.05),0 16px 32px -12px rgba(15,23,42,.10);--r:14px}
*{box-sizing:border-box}html{scroll-behavior:smooth;scroll-padding-top:84px;-webkit-text-size-adjust:100%}
body{margin:0;font-family:var(--fb);color:var(--body);background:var(--white);line-height:1.6;font-size:16.5px;overflow-x:hidden}
img,svg{max-width:100%}a{color:var(--amber2)}a:hover{color:var(--amber)}
h1,h2,h3,h4{font-family:var(--fh);color:var(--ink);line-height:1.15;letter-spacing:-.02em;margin:0 0 .5em}
h1{font-size:clamp(2.05rem,4.6vw,3.5rem);font-weight:800}h2{font-size:clamp(1.6rem,3vw,2.3rem);font-weight:800}h3{font-size:1.14rem;font-weight:700}
p{margin:0 0 1em}.mono{font-family:var(--fm);font-variant-numeric:tabular-nums;letter-spacing:0}
.wrap{width:100%;max-width:1200px;margin:0 auto;padding:0 24px}
.skip{position:absolute;left:-9999px}.skip:focus{left:12px;top:12px;z-index:99;background:#fff;padding:8px 12px;border-radius:8px}
:focus-visible{outline:3px solid var(--amber);outline-offset:2px}
/* strip */
.strip{background:#06080D;color:#CBD5E1;font-size:.86rem;border-bottom:1px solid var(--ob3)}
.strip-in{display:flex;flex-wrap:wrap;align-items:center;gap:6px 22px;padding-top:8px;padding-bottom:8px}
.strip-tag{color:var(--amber);font-weight:700;font-size:.74rem;letter-spacing:.08em;display:inline-flex;align-items:center;gap:8px}
.pulse{width:8px;height:8px;border-radius:50%;background:var(--amber);box-shadow:0 0 0 0 rgba(249,115,22,.6);animation:pulse 1.8s infinite}
@keyframes pulse{70%{box-shadow:0 0 0 8px rgba(249,115,22,0)}100%{box-shadow:0 0 0 0 rgba(249,115,22,0)}}
.strip-link{color:#E2E8F0;text-decoration:none}.strip-link:hover{color:#fff}.strip-link strong{color:#fff}.strip-days{color:var(--amber);margin-left:4px}
/* header */
.site-header{position:sticky;top:0;z-index:50;background:rgba(11,15,23,.84);-webkit-backdrop-filter:saturate(160%) blur(14px);backdrop-filter:saturate(160%) blur(14px);border-bottom:1px solid rgba(148,163,184,.14)}
.hdr{display:flex;align-items:center;gap:20px;height:64px}
.brand{display:inline-flex;align-items:center;gap:10px;text-decoration:none;flex-shrink:0}
.wordmark{font-family:var(--fh);font-weight:800;color:#F8FAFC;font-size:1.12rem;letter-spacing:-.02em}.wordmark span{color:var(--amber)}
.nav-desktop{display:flex;gap:4px;margin-left:auto}
.nav-desktop a,.drawer a:not(.btn){color:#CBD5E1;text-decoration:none;font-size:.92rem;font-weight:500;padding:8px 10px;border-radius:8px;display:inline-flex;align-items:center;gap:7px;white-space:nowrap}
.nav-desktop a:hover,.nav-desktop a[aria-current]{color:#fff;background:rgba(148,163,184,.12)}
.hot{width:6px;height:6px;border-radius:50%;background:var(--amber)}
.nav-toggle{display:none;margin-left:auto;background:transparent;border:1px solid rgba(148,163,184,.3);border-radius:10px;width:44px;height:40px;padding:10px;cursor:pointer;flex-direction:column;justify-content:space-between}
.nav-toggle span{display:block;height:2px;background:#E2E8F0;border-radius:2px}
.drawer{background:rgba(11,15,23,.97);border-top:1px solid rgba(148,163,184,.14)}
.drawer-in{display:flex;flex-direction:column;gap:2px;padding-top:10px;padding-bottom:18px}
.drawer a:not(.btn){padding:12px 8px;font-size:1rem;border-bottom:1px solid rgba(148,163,184,.1)}.drawer .btn{margin-top:12px}
@media (min-width:1101px){.drawer{display:none!important}}
/* buttons */
.btn{display:inline-flex;align-items:center;justify-content:center;gap:8px;font-family:var(--fh);font-weight:700;text-decoration:none;border-radius:12px;padding:15px 24px;font-size:1.03rem;line-height:1.2;border:1px solid transparent;transition:transform .12s ease,box-shadow .12s ease,background .12s ease;text-align:center}
.btn-amber{background:linear-gradient(180deg,var(--amber),var(--amber2));color:#fff;box-shadow:0 1px 0 rgba(255,255,255,.25) inset,0 10px 24px -8px rgba(249,115,22,.55)}
.btn-amber:hover{color:#fff;transform:translateY(-1px);box-shadow:0 1px 0 rgba(255,255,255,.25) inset,0 14px 30px -8px rgba(249,115,22,.65)}
.btn-sm{padding:9px 14px;font-size:.88rem;border-radius:10px}
.btn-ghost{color:#E2E8F0;border-color:rgba(148,163,184,.35);background:transparent}.btn-ghost:hover{color:#fff;border-color:#E2E8F0}
.btn-line{color:var(--ink);border-color:var(--line);background:#fff;box-shadow:var(--sh)}.btn-line:hover{color:var(--ink);border-color:#CBD5E1}
.btn-em{background:linear-gradient(180deg,var(--em),var(--em2));color:#fff}.btn-em:hover{color:#fff}
.btn-block{width:100%}
/* dark bands */
.dark{background:var(--ob);color:#CBD5E1;position:relative;overflow:hidden;isolation:isolate}
.dark::before{content:"";position:absolute;inset:0;z-index:-1;background-image:linear-gradient(rgba(148,163,184,.07) 1px,transparent 1px),linear-gradient(90deg,rgba(148,163,184,.07) 1px,transparent 1px);background-size:44px 44px;-webkit-mask-image:radial-gradient(ellipse at 60% 0%,#000 30%,transparent 75%);mask-image:radial-gradient(ellipse at 60% 0%,#000 30%,transparent 75%)}
.dark::after{content:"";position:absolute;z-index:-1;width:720px;height:720px;right:-200px;top:-320px;background:radial-gradient(circle,rgba(249,115,22,.22),rgba(249,115,22,0) 65%)}
.dark h1,.dark h2,.dark h3{color:#F8FAFC}
.hero{padding:64px 0 72px}
.hero-grid{display:grid;grid-template-columns:minmax(0,1.04fr) minmax(0,.96fr);gap:48px;align-items:start}
.hero h1 .amber{color:var(--amber)}
.sub{font-size:1.14rem;color:#CBD5E1;max-width:40em}
.cta-row{display:flex;flex-wrap:wrap;gap:12px;margin:26px 0 22px}
.proof{display:flex;flex-wrap:wrap;gap:8px;padding:0;margin:0;list-style:none}
.proof li{font-family:var(--fm);font-size:.78rem;color:#E2E8F0;border:1px solid rgba(148,163,184,.22);background:rgba(17,24,39,.7);border-radius:999px;padding:6px 12px}
.proof li::before{content:"";display:inline-block;width:6px;height:6px;border-radius:50%;background:var(--em);margin-right:8px;vertical-align:middle}
.nf-guides{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:14px;margin-top:8px}.nf-guides .guide:nth-child(-n+2){grid-column:span 3}.nf-guides .guide:nth-child(n+3){grid-column:span 2}
@media (max-width:1020px){.nf-guides{grid-template-columns:repeat(2,minmax(0,1fr))}.nf-guides .guide:nth-child(n){grid-column:span 1}}
@media (max-width:520px){.nf-guides{grid-template-columns:minmax(0,1fr)}}
.eyebrow{font-family:var(--fm);font-size:.76rem;letter-spacing:.12em;text-transform:uppercase;color:var(--em2);font-weight:700;margin-bottom:12px}
.dark .eyebrow{color:var(--em)}.eyebrow-amber,.dark .eyebrow-amber{color:var(--amber)}
/* checker */
.checker{background:linear-gradient(180deg,rgba(17,24,39,.96),rgba(11,15,23,.96));border:1px solid rgba(148,163,184,.2);border-radius:18px;padding:22px;box-shadow:0 30px 60px -20px rgba(0,0,0,.6),0 0 0 1px rgba(249,115,22,.06)}
.checker-h{display:flex;justify-content:space-between;align-items:baseline;gap:10px;margin-bottom:12px}
.checker-h h2{font-size:1.06rem;margin:0}.checker-h span{font-family:var(--fm);font-size:.7rem;color:#94A3B8;letter-spacing:.08em}
.pills{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:14px}
.pill{font-family:var(--fb);font-size:.82rem;font-weight:600;color:#CBD5E1;background:rgba(31,41,55,.7);border:1px solid rgba(148,163,184,.22);border-radius:999px;padding:6px 11px;cursor:pointer;display:inline-flex;align-items:center;gap:6px}
.pill:hover{color:#fff;border-color:rgba(148,163,184,.5)}.pill[aria-pressed="true"]{background:var(--amber);border-color:var(--amber);color:#fff}
.pill .hot{background:var(--amber)}.pill[aria-pressed="true"] .hot{background:#fff}
.checker select{display:none;width:100%;font:600 1rem var(--fb);color:#F8FAFC;background:#0B0F17;border:1px solid rgba(148,163,184,.35);border-radius:10px;padding:12px;margin-bottom:14px}
.tele{border:1px solid rgba(148,163,184,.18);border-radius:14px;background:rgba(11,15,23,.7);overflow:hidden}
.tele-top{display:flex;flex-wrap:wrap;align-items:center;gap:10px;padding:14px 16px;border-bottom:1px solid rgba(148,163,184,.14)}
.tele-name{font-family:var(--fh);font-weight:800;color:#F8FAFC;font-size:1.12rem;margin-right:auto}
.badge{font-family:var(--fm);font-size:.7rem;font-weight:700;letter-spacing:.06em;border-radius:6px;padding:4px 8px;display:inline-block}
.badge-red{background:rgba(249,115,22,.16);color:#FDBA74;border:1px solid rgba(249,115,22,.45)}
.badge-green{background:rgba(16,185,129,.14);color:#6EE7B7;border:1px solid rgba(16,185,129,.45)}
.tele-stats{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));border-bottom:1px solid rgba(148,163,184,.14)}
.tele-stats div{padding:12px 16px;border-right:1px solid rgba(148,163,184,.14)}.tele-stats div:last-child{border-right:0}
.tele-stats dt{font-family:var(--fm);font-size:.66rem;letter-spacing:.08em;color:#94A3B8;text-transform:uppercase}
.tele-stats dd{margin:2px 0 0;font-family:var(--fm);color:#F8FAFC;font-weight:700;font-size:1.02rem}
.grade{color:var(--amber)}
.tele-row{padding:12px 16px;border-bottom:1px solid rgba(148,163,184,.14)}
.tele-row p{margin:0;color:#E2E8F0;font-size:.93rem}
.tele-row .tele-k,.tele-k{font-family:var(--fm);font-size:.68rem;letter-spacing:.08em;text-transform:uppercase;color:#94A3B8;margin-bottom:4px!important}
.tele-k.trap{color:#FDBA74}.tele-k.safe{color:#6EE7B7}
.tele-cta{padding:14px 16px;display:flex;flex-direction:column;gap:10px}
.tele-guide{color:#CBD5E1;font-size:.88rem;text-align:center}.tele-guide:hover{color:#fff}
@media (max-width:640px){.pills{display:none}.checker select{display:block}}
/* sections */
.section{padding:76px 0}.section-alt{background:var(--slate);border-top:1px solid var(--line);border-bottom:1px solid var(--line)}
.section-head{max-width:760px;margin-bottom:34px}.lede{font-size:1.08rem;color:var(--body);margin:0}
.dark .lede{color:#CBD5E1}
.card{background:#fff;border:1px solid var(--line);border-radius:var(--r);box-shadow:var(--sh);padding:24px}
/* buyers */
.buyers{padding:56px 0;background:var(--slate);border-bottom:1px solid var(--line)}
.buyer-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:16px}
.buyer{display:flex;flex-direction:column;background:#fff;border:1px solid var(--line);border-radius:var(--r);box-shadow:var(--sh);padding:22px;position:relative}
.buyer::before{content:"";position:absolute;left:0;right:0;top:0;height:3px;border-radius:14px 14px 0 0;background:var(--line)}
.buyer.urgent::before{background:var(--amber)}.buyer.safe::before{background:var(--em)}
.buyer-k{font-family:var(--fm);font-size:.7rem;letter-spacing:.04em;color:var(--muted);text-transform:uppercase;margin-bottom:8px}
.buyer h3{font-size:1.08rem}.buyer p{font-size:.93rem;margin-bottom:14px}
.buyer .links{margin-top:auto;display:flex;flex-direction:column;gap:6px}
.buyer .links a{font-weight:600;font-size:.9rem;text-decoration:none}
/* timeline */
.tl-wrap{background:var(--ob);border-radius:18px;padding:28px;border:1px solid var(--ob3);box-shadow:var(--sh)}
.tl-v{display:none}.tl-note{color:#94A3B8;font-size:.86rem;margin:14px 0 0}
@media (max-width:760px){.tl-h{display:none}.tl-v{display:block;margin:0 auto;max-width:360px}.tl-wrap{padding:20px}}
/* inside */
.inside-grid{display:grid;grid-template-columns:minmax(0,1.1fr) minmax(0,.9fr);gap:40px;align-items:start}
.modules{display:grid;gap:12px;margin-bottom:22px}
.module{display:grid;grid-template-columns:auto 1fr;gap:14px;align-items:start;background:#fff;border:1px solid var(--line);border-radius:var(--r);padding:16px 18px;box-shadow:var(--sh)}
.module .n{font-family:var(--fm);font-weight:700;color:var(--amber2);background:#FFF7ED;border:1px solid #FED7AA;border-radius:8px;padding:4px 8px;font-size:.82rem}
.module h3{margin:0 0 4px;font-size:1.02rem}.module p{margin:0;font-size:.93rem}
.compare{width:100%;border-collapse:separate;border-spacing:0;background:#fff;border:1px solid var(--line);border-radius:var(--r);overflow:hidden;box-shadow:var(--sh);font-size:.9rem}
.compare th,.compare td{padding:11px 14px;text-align:left;border-bottom:1px solid var(--line);vertical-align:top}
.compare thead th{background:var(--slate);font-family:var(--fm);font-size:.7rem;letter-spacing:.08em;text-transform:uppercase;color:var(--muted)}
.compare tr:last-child td{border-bottom:0}.compare td.yes{color:var(--em2);font-weight:600}.compare td.no{color:var(--muted)}
.doc{position:sticky;top:96px;background:#fff;border:1px solid var(--line);border-radius:12px;box-shadow:0 2px 4px rgba(15,23,42,.06),0 30px 60px -24px rgba(15,23,42,.35);padding:0;overflow:hidden;transform:rotate(-.6deg)}
.doc-top{background:var(--ob);color:#E2E8F0;padding:16px 20px;display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap;align-items:center}
.doc-top .mono{font-size:.74rem}.doc-id{color:var(--amber)}
.doc-body{padding:20px}
.doc-route{font-family:var(--fm);font-size:.82rem;font-weight:700;color:var(--ink);background:#ECFDF5;border:1px solid #A7F3D0;border-radius:8px;padding:8px 10px;margin-bottom:14px;overflow-wrap:anywhere}
.doc-h{font-family:var(--fm);font-size:.68rem;letter-spacing:.1em;color:var(--muted);margin:14px 0 6px;text-transform:uppercase}
.doc-bars span{display:block;height:7px;border-radius:4px;background:#E2E8F0;margin-bottom:6px}
.doc-risk{display:grid;grid-template-columns:1fr 1fr;gap:8px}
.doc-risk div{border-radius:8px;padding:8px 10px;font-size:.76rem;font-weight:600}
.doc-risk .k{background:#ECFDF5;color:var(--em2)}.doc-risk .x{background:#FFF7ED;color:var(--amber2)}
.doc-check{list-style:none;padding:0;margin:0;font-size:.8rem}.doc-check li{padding:4px 0;border-bottom:1px dashed var(--line)}
.doc-check li::before{content:"\25A2";margin-right:8px;color:var(--amber2)}
.doc-foot{font-family:var(--fm);font-size:.66rem;color:var(--muted);border-top:1px solid var(--line);padding:10px 20px;display:flex;justify-content:space-between}
/* how */
.steps{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px;counter-reset:s}
.step{background:#fff;border:1px solid var(--line);border-radius:var(--r);box-shadow:var(--sh);padding:22px}
.step .num{font-family:var(--fm);font-weight:700;color:#fff;background:var(--ob);border-radius:8px;padding:4px 9px;font-size:.8rem;display:inline-block;margin-bottom:12px}
.step p{margin:0;font-size:.95rem}
/* guides */
.guide-cols{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.5fr);gap:24px}
.guide-col h3{font-family:var(--fm);font-size:.76rem;letter-spacing:.1em;text-transform:uppercase;margin-bottom:12px}
.guide-col.urgent h3{color:var(--amber2)}.guide-col.safe h3{color:var(--em2)}
.guide-list{display:grid;gap:12px}.guide-col.safe .guide-list{grid-template-columns:repeat(3,minmax(0,1fr))}
.guide{display:flex;flex-direction:column;text-decoration:none;color:var(--body);background:#fff;border:1px solid var(--line);border-radius:var(--r);box-shadow:var(--sh);padding:18px;transition:transform .12s ease,border-color .12s ease}
.guide:hover{transform:translateY(-2px);border-color:#CBD5E1;color:var(--body)}
.guide strong{font-family:var(--fh);color:var(--ink);font-size:1.08rem}
.guide .g-meta{font-family:var(--fm);font-size:.76rem;margin:6px 0 8px}.guide .g-meta.u{color:var(--amber2)}.guide .g-meta.s{color:var(--em2)}
.guide p{font-size:.9rem;margin:0 0 10px}.guide .go{margin-top:auto;font-weight:700;color:var(--amber2);font-size:.9rem}
/* faq */
.faq-grid{display:grid;gap:14px}
.faq-item{background:#fff;border:1px solid var(--line);border-radius:var(--r);box-shadow:var(--sh);padding:20px 22px}
.faq-q{display:flex;gap:12px;align-items:baseline;font-size:1.06rem;margin-bottom:8px}
.faq-n{font-size:.74rem;color:var(--amber2);background:#FFF7ED;border:1px solid #FED7AA;border-radius:6px;padding:2px 7px;flex-shrink:0}
.faq-a{margin:0;padding-left:46px}
@media (max-width:640px){.faq-a{padding-left:0}}
/* escalate */
.escalate{background:var(--white)}
.esc-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}
.esc-card{display:flex;flex-direction:column;text-decoration:none;color:#CBD5E1;background:var(--ob2);border:1px solid var(--ob3);border-radius:16px;padding:26px;box-shadow:var(--sh);transition:transform .12s ease}
.esc-card:hover{transform:translateY(-2px);color:#CBD5E1}
.esc-card h3{color:#F8FAFC}.esc-kicker{color:var(--em);font-size:.74rem;letter-spacing:.1em;margin-bottom:10px}
.esc-prices{list-style:none;padding:0;margin:0 0 10px}.esc-prices li{padding:6px 0;border-bottom:1px solid rgba(148,163,184,.14);color:#E2E8F0}
.price{color:var(--amber);font-weight:700;margin-right:8px}
.esc-note{font-size:.93rem}.esc-go{margin-top:auto;font-weight:700;color:var(--amber)}
/* landing */
.crumbs{font-size:.84rem;color:#94A3B8;margin-bottom:18px}.crumbs a{color:#CBD5E1;text-decoration:none}.crumbs a:hover{color:#fff}
.crumbs ol{list-style:none;display:flex;flex-wrap:wrap;gap:6px;padding:0;margin:0}.crumbs li+li::before{content:"/";margin-right:6px;color:#475569}
.status-line{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-bottom:16px}
.answer{font-size:1.16rem;color:#E2E8F0;max-width:42em}
.first{background:rgba(17,24,39,.85);border:1px solid rgba(249,115,22,.4);border-radius:14px;padding:16px 18px;margin:22px 0 4px;max-width:44em}
.first.safe{border-color:rgba(16,185,129,.4)}
.first .tele-k{margin-bottom:6px!important}.first p{margin:0;color:#F8FAFC;font-weight:600}
.panel{background:rgba(17,24,39,.92);border:1px solid rgba(148,163,184,.2);border-radius:18px;padding:22px;box-shadow:0 30px 60px -20px rgba(0,0,0,.6)}
.panel h2{font-size:1.02rem;margin-bottom:12px}
.cd{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin-bottom:14px}
.cd div{background:#0B0F17;border:1px solid rgba(249,115,22,.35);border-radius:12px;padding:12px 6px;text-align:center}
.cd b{display:block;font-family:var(--fm);font-variant-numeric:tabular-nums;font-size:clamp(1.8rem,4vw,2.5rem);color:#fff;line-height:1.1}
.cd small{font-family:var(--fm);font-size:.66rem;letter-spacing:.1em;color:#94A3B8;text-transform:uppercase}
.dates{list-style:none;padding:0;margin:0 0 14px}
.dates li{display:grid;grid-template-columns:auto 1fr;gap:4px 12px;padding:10px 0;border-bottom:1px solid rgba(148,163,184,.14);font-size:.9rem;color:#E2E8F0}
.dates .mono{color:var(--amber);font-weight:700;font-size:.84rem}.dates li.past .mono{color:#94A3B8;text-decoration:line-through}.dates li.final .mono{color:#FCA5A5}
.kv{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin-bottom:14px}
.kv div{background:#0B0F17;border:1px solid rgba(148,163,184,.18);border-radius:10px;padding:10px 12px}
.kv dt{font-family:var(--fm);font-size:.64rem;letter-spacing:.08em;color:#94A3B8;text-transform:uppercase}.kv dd{margin:2px 0 0;font-family:var(--fm);font-weight:700;color:#fff}
.verdict{font-size:.92rem;color:#CBD5E1;margin:0 0 14px}
.matrix{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}
.mx{background:#fff;border:1px solid var(--line);border-radius:var(--r);box-shadow:var(--sh);overflow:hidden}
.mx h3{margin:0;padding:14px 20px;font-family:var(--fm);font-size:.8rem;letter-spacing:.1em;text-transform:uppercase}
.mx.keep h3{background:#ECFDF5;color:var(--em2);border-bottom:1px solid #A7F3D0}.mx.trap h3{background:#FFF7ED;color:var(--amber2);border-bottom:1px solid #FED7AA}
.mx ul{list-style:none;margin:0;padding:8px 20px 14px}.mx li{padding:10px 0 10px 28px;border-bottom:1px solid var(--line);position:relative}.mx li:last-child{border-bottom:0}
.mx.keep li::before{content:"\2713";position:absolute;left:0;color:var(--em2);font-weight:800}.mx.trap li::before{content:"\2715";position:absolute;left:0;color:var(--amber2);font-weight:800}
.two{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:24px;align-items:start}
.olist{list-style:none;counter-reset:o;padding:0;margin:0;display:grid;gap:10px}
.olist li{counter-increment:o;position:relative;background:#fff;border:1px solid var(--line);border-radius:12px;padding:14px 16px 14px 58px;box-shadow:var(--sh)}
.olist li::before{content:counter(o,decimal-leading-zero);position:absolute;left:14px;top:13px;font-family:var(--fm);font-weight:700;font-size:.8rem;color:#fff;background:var(--ob);border-radius:7px;padding:3px 7px}
.olist li.today{border-color:#FDBA74;background:#FFFBF5}.olist li.today::before{background:var(--amber2)}
.olist li strong{color:var(--ink)}
.stack{background:var(--ob);border-radius:var(--r);padding:22px;color:#CBD5E1;border:1px solid var(--ob3);box-shadow:var(--sh)}
.stack .route{font-family:var(--fm);font-weight:700;color:#6EE7B7;font-size:.95rem;margin:4px 0 12px;overflow-wrap:anywhere}
.stack h3{color:#F8FAFC}.stack p{font-size:.93rem}
.sources{list-style:none;padding:0;margin:0;display:grid;gap:8px}
.sources li{background:#fff;border:1px solid var(--line);border-radius:10px;padding:12px 16px;font-size:.93rem;overflow-wrap:anywhere}
.sources .mono{display:block;font-size:.74rem;color:var(--muted)}
.cta-band{background:var(--ob);padding:56px 0;position:relative;overflow:hidden;isolation:isolate}
.cta-band-in{display:grid;grid-template-columns:minmax(0,1.3fr) auto;gap:24px;align-items:center}
.cta-band h2{color:#fff;margin-bottom:8px}.cta-band p{color:#CBD5E1;margin:0}
.price-tag{font-family:var(--fm);color:var(--amber);font-weight:700}
.others{display:flex;flex-wrap:wrap;gap:8px;margin-top:18px}
/* confirmed */
.ok-hero{background:linear-gradient(180deg,#064E3B,#0B0F17);color:#D1FAE5;padding:64px 0}
.ok-hero h1{color:#fff}.ok-badge{display:inline-flex;align-items:center;gap:8px;font-family:var(--fm);font-size:.76rem;letter-spacing:.1em;color:#6EE7B7;border:1px solid rgba(110,231,183,.4);border-radius:999px;padding:6px 12px;margin-bottom:16px}
.intake{display:grid;gap:12px;counter-reset:i;list-style:none;padding:0;margin:0 0 22px}
.intake li{background:#fff;border:1px solid var(--line);border-radius:12px;padding:16px 18px 16px 60px;position:relative;box-shadow:var(--sh)}
.intake li::before{counter-increment:i;content:counter(i);position:absolute;left:16px;top:15px;width:28px;height:28px;border-radius:8px;background:var(--em2);color:#fff;font-family:var(--fm);font-weight:700;display:grid;place-items:center;font-size:.9rem}
.intake strong{color:var(--ink);display:block}
.tpl{background:var(--ob);color:#E2E8F0;font-family:var(--fm);font-size:.86rem;border-radius:12px;padding:18px;white-space:pre-wrap;overflow-wrap:anywhere;margin:0 0 14px;border:1px solid var(--ob3)}
.btn-row{display:flex;flex-wrap:wrap;gap:10px}
.copied{font-family:var(--fm);font-size:.8rem;color:var(--em2);align-self:center}
/* footer */
.site-footer{background:var(--ob);color:#94A3B8;font-size:.9rem;border-top:1px solid var(--ob3)}
.foot{display:grid;grid-template-columns:minmax(0,1.4fr) repeat(4,minmax(0,1fr));gap:28px;padding-top:48px;padding-bottom:36px}
.foot ul{list-style:none;padding:0;margin:0;display:grid;gap:6px}.foot a{color:#CBD5E1;text-decoration:none}.foot a:hover{color:#fff}
.foot-brand p{margin:12px 0 0}.foot-h{font-family:var(--fm);font-size:.7rem;letter-spacing:.1em;text-transform:uppercase;color:#64748B;margin-bottom:10px}
.scope-terms{border-top:1px solid var(--ob3);background:#06080D;padding:18px 0 22px;font-size:.76rem;color:#64748B;line-height:1.55}
.scope-terms p{margin:0 0 6px;max-width:980px}.foot-copy{font-family:var(--fm)}
/* responsive */
@media (max-width:1020px){.hero-grid,.inside-grid,.guide-cols{grid-template-columns:minmax(0,1fr)}.buyer-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.foot{grid-template-columns:repeat(2,minmax(0,1fr))}.doc{transform:none;max-width:520px}}
@media (max-width:760px){.section{padding:52px 0}.buyers{padding:44px 0}.hero{padding:40px 0 48px}.steps,.esc-grid,.matrix,.two,.cta-band-in{grid-template-columns:minmax(0,1fr)}.guide-col.safe .guide-list{grid-template-columns:minmax(0,1fr)}.section-head{margin-bottom:24px}.cta-band{padding:44px 0}}
@media (max-width:560px){.wrap{padding:0 18px}.buyer-grid{grid-template-columns:minmax(0,1fr)}.foot{grid-template-columns:minmax(0,1fr)}.cta-row .btn{width:100%}.tele-stats,.kv{grid-template-columns:repeat(3,minmax(0,1fr))}.tele-stats div,.kv div{padding:10px 10px}.compare{font-size:.82rem}.compare th,.compare td{padding:9px 10px}.strip-in{gap:4px 14px}body{font-size:16px}}
@media (max-width:1100px){.nav-desktop{display:none}.nav-toggle{display:flex}.hdr-cta{margin-left:auto}}
@media (max-width:560px){.hdr-cta{display:none}}
.hdr-cta{white-space:nowrap}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important;scroll-behavior:auto!important}}
"""

JS = r"""
(function(){
  var tog=document.querySelector('.nav-toggle'),dr=document.getElementById('drawer');
  if(tog&&dr){tog.addEventListener('click',function(){var o=tog.getAttribute('aria-expanded')==='true';tog.setAttribute('aria-expanded',String(!o));tog.setAttribute('aria-label',o?'Open menu':'Close menu');dr.hidden=o;});
    dr.addEventListener('click',function(e){if(e.target.tagName==='A'){dr.hidden=true;tog.setAttribute('aria-expanded','false');}});}
  function pad(n){return n<10?'0'+n:String(n);}
  function tick(){var now=Date.now();
    document.querySelectorAll('[data-cd-days]').forEach(function(el){var ms=Date.parse(el.getAttribute('data-cd-days'))-now;el.textContent=String(Math.max(0,Math.floor(ms/86400000)));});
    document.querySelectorAll('[data-cd]').forEach(function(box){var ms=Math.max(0,Date.parse(box.getAttribute('data-cd'))-now);
      var d=Math.floor(ms/86400000),h=Math.floor(ms%86400000/3600000),m=Math.floor(ms%3600000/60000);
      var q=function(u,v){var e=box.querySelector('[data-u="'+u+'"]');if(e)e.textContent=v;};q('d',String(d));q('h',pad(h));q('m',pad(m));});}
  tick();setInterval(tick,30000);
  var dataEl=document.getElementById('checker-data');
  if(dataEl){var D=JSON.parse(dataEl.textContent),root=document.getElementById('checker');
    var pills=root.querySelectorAll('.pill'),sel=root.querySelector('select');
    function set(f,v){var e=root.querySelector('[data-f="'+f+'"]');if(e)e.textContent=v;}
    function show(slug){var p=D[slug];if(!p)return;
      pills.forEach(function(b){b.setAttribute('aria-pressed',String(b.getAttribute('data-slug')===slug));});
      sel.value=slug;set('name',p.name);var bd=root.querySelector('[data-f="status"]');bd.textContent=p.status;bd.className='badge '+(p.shutdown?'badge-red':'badge-green');
      set('grade',p.grade+' / '+p.score);set('diff',p.diff);set('trap',p.trap);set('first',p.first);set('stack',p.stack);set('when',p.when);
      var c=root.querySelector('[data-f="cta"]');c.textContent='Get My $49.95 '+p.name+' Escape Plan →';
      var g=root.querySelector('[data-f="guide"]');if(p.guide){g.hidden=false;g.href=p.guide;g.textContent='Read the full '+p.name+' escape guide →';}else{g.hidden=true;}}
    pills.forEach(function(b){b.addEventListener('click',function(){show(b.getAttribute('data-slug'));});});
    sel.addEventListener('change',function(){show(sel.value);});}
  var cp=document.getElementById('copy-tpl');
  if(cp){cp.addEventListener('click',function(){var txt=document.getElementById('tpl').textContent,msg=document.getElementById('copied');
    function done(){msg.textContent='Copied.  Paste it into your email.';}
    if(navigator.clipboard&&window.isSecureContext){navigator.clipboard.writeText(txt).then(done,fallback);}else{fallback();}
    function fallback(){var ta=document.createElement('textarea');ta.value=txt;ta.setAttribute('readonly','');ta.style.position='absolute';ta.style.left='-9999px';document.body.appendChild(ta);ta.select();try{document.execCommand('copy');done();}catch(e){msg.textContent='Select the template above and copy it manually.';}document.body.removeChild(ta);}});}
})();
"""


def page(path: str, title: str, desc: str, body: str, blocks: list[dict], robots: str = "index, follow",
         current: str = "") -> str:
    url = SITE + path
    ld = "\n".join(jsonld(b) for b in blocks)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{a(title)}</title>
<meta name="description" content="{a(desc)}">
<meta name="robots" content="{robots}">
<link rel="canonical" href="{url}">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<meta name="theme-color" content="#F4F5F7">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{BRAND}">
<meta property="og:title" content="{a(title)}">
<meta property="og:description" content="{a(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{SITE}/og-image.svg">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{a(title)}">
<meta name="twitter:description" content="{a(desc)}">
<meta name="twitter:image" content="{SITE}/og-image.svg">
<link rel="preload" href="/assets/fonts/spacegrotesk.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/assets/fonts/archivo-wide.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/assets/fonts/publicsans.woff2" as="font" type="font/woff2" crossorigin>
<style>{CSS}{REDESIGN_CSS}</style>
{ld}
<script async src="https://www.googletagmanager.com/gtag/js?id=G-H0VYZK168B"></script>
<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}gtag('js',new Date());gtag('config','G-H0VYZK168B');</script>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
{urgency_strip()}
{header(current)}
<main id="main">
{body}
</main>
{footer()}
<script>{JS}</script>
</body>
</html>
"""


def org_ld() -> dict:
    return {"@context": "https://schema.org", "@type": "Organization", "@id": SITE + "/#org", "name": BRAND,
            "url": SITE + "/", "logo": SITE + "/favicon.svg", "email": EMAIL}


def breadcrumb_ld(items: list[tuple[str, str]]) -> dict:
    return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i, "name": n, "item": SITE + p} for i, (n, p) in enumerate(items, 1)]}


def webpage_ld(path: str, name: str, desc: str) -> dict:
    return {"@context": "https://schema.org", "@type": "WebPage", "@id": SITE + path + "#webpage", "url": SITE + path,
            "name": name, "description": desc, "inLanguage": "en", "isPartOf": {"@id": SITE + "/#website"},
            "publisher": {"@id": SITE + "/#org"}, "dateModified": TODAY.isoformat()}


# --------------------------------------------------------------------------- homepage

Q6_GENERIC = (
    f"You get a custom, serialized 2-to-3 page PDF Emergency Escape Plan (BE-2026-XXXX) by email within 24 hours of "
    f"receiving your 4 intake details, for {PRICE} flat and one-time.  It covers four modules: a Trapped-Asset Risk Map, "
    "an Ordered Extraction Checklist, a DNS, Email, Auth & Payment Cutover Sequence, and a Recommended A-Rated Target "
    "Stack.  A free guide or ChatGPT gives generic advice that misses platform-specific cancellation traps, like Bubble "
    "file URLs dying on cancellation, user password hashes that cannot be exported, or Anything's March 4, 2027 deletion "
    "cutoff, and it gives you no ordered sequence tailored to your exact domain, auth, database, and payment setup."
)

Q7_GENERIC = (
    "Route it to LockInIndex instead of forcing it into a checklist.  LockInIndex Exit Audits (lockinindex.com/audit/) "
    "offers a $149 Carve-Out Report or a $1,500 Acquisition & SMB Exit Blueprint for Micro-SaaS deals and complex live "
    "revenue apps.  If you want hands-on help, you can send a free triage request at LockInIndex Migration Pros "
    "(lockinindex.com/pros/), with no promise of a match, timing, or availability."
)

Q3_CORE = (
    "Interruption can be kept short if the cutover runs in the right order, but nobody can promise zero downtime.  "
    "Lower your DNS TTL a day or two ahead so the switch propagates quickly, and leave your email records (MX, SPF, "
    "and DKIM) untouched so email stays separate from the website move.  Your domain stays yours as long as you control "
    "the registrar account.  If payments run through your own Stripe account, your customers and subscriptions stay in "
    "Stripe, but Stripe webhooks, checkout return URLs, and OAuth callback URLs must be re-pointed to the new host "
    "before you switch off the old one."
)


def home_faq() -> list[tuple[str, str]]:
    r, an = BUILDERS["rocket-new"], BUILDERS["anything"]
    active = [short_name(BUILDERS[s]) for s in CHECKER_SLUGS if not is_shutdown(BUILDERS[s])]
    return [
        (QUESTIONS[0],
         f"Only if your app is on a builder that is shutting down.  Rocket.new closes permanently on "
         f"{long_date(r['shutdown_date'])}, and Anything hosting shuts off on {long_date(an['shutdown_date'])}, with "
         f"unexported Anything projects permanently deleted on March 4, 2027.  {', '.join(active[:-1])}, and {active[-1]} "
         f"are active and not shutting down as of our {long_date(r['verified_date'])} verification, so the real risk "
         "there is what breaks when you cancel or outgrow them."),
        (QUESTIONS[1],
         "Code and data usually can come out, but user password hashes, workflows, and platform-only features often "
         "cannot.  On Rocket.new and Anything, export code, database, files, and secrets before the cutoff.  On Bubble, "
         "database tables export as CSV, JSON, or NDJSON, while UI layouts, workflows, and user password hashes stay "
         "trapped.  Lovable syncs your code to GitHub, but OAuth settings and Lovable Cloud secrets need manual "
         "reconfiguration.  Webflow exports static code on paid Workspace plans, but CMS logic, forms, memberships, and "
         "e-commerce stay behind.  Pick your platform in the checker above for the exact list."),
        (QUESTIONS[2], Q3_CORE),
        (QUESTIONS[3],
         "Move to a stack you own: your code in your own GitHub repository, hosted on Cloudflare Pages or Vercel, with "
         f"Supabase Postgres when you need a database and auth.  {COST_HONESTY}  A non-developer can often move a static "
         "or GitHub-synced app with a clear step-by-step plan, while proprietary platforms like Bubble require a rebuild "
         "or developer help."),
        (QUESTIONS[4],
         "Export everything before you touch DNS or cancel billing.  On Rocket.new: "
         f"{r['escape_steps'][0]}  On Anything: {an['escape_steps'][0]}  On any other builder, use the First Action "
         "Today shown in the checker above, then store a copy of every export outside the builder."),
        (QUESTIONS[5], Q6_GENERIC),
        (QUESTIONS[6], Q7_GENERIC),
    ]


def checker_payload() -> dict:
    out = {}
    for s in CHECKER_SLUGS:
        b = BUILDERS[s]
        sd = is_shutdown(b)
        out[s] = {
            "name": short_name(b),
            "status": "SHUTDOWN WATCH" if sd else "Active - No Shutdown",
            "shutdown": sd,
            "grade": b["grade"],
            "score": b["score"],
            "diff": b["export_difficulty"],
            "trap": two_space(b["what_stays_trapped"][0]),
            "first": two_space(b["escape_steps"][0]),
            "stack": stack_for(b)["label"],
            "when": (f"Cutoff: {long_date(b['shutdown_date'])}" if sd else "No shutdown.  Risk is what breaks when you cancel."),
            "guide": f"/{s}/" if s in LANDING_SLUGS else "",
        }
    return out


def checker_html() -> str:
    data = checker_payload()
    first = CHECKER_SLUGS[0]
    p = data[first]
    pills, opts = [], []
    for s in CHECKER_SLUGS:
        d = data[s]
        hot = '<span class="hot" aria-hidden="true"></span>' if d["shutdown"] else ""
        pills.append(f'<button type="button" class="pill" data-slug="{s}" aria-pressed="{str(s == first).lower()}">{hot}{a(d["name"])}</button>')
        opts.append(f'<option value="{s}"{" selected" if s == first else ""}>{a(d["name"])}{" (shutdown watch)" if d["shutdown"] else ""}</option>')
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    return f"""<div class="checker" id="checker" aria-labelledby="checker-h">
  <div class="checker-h"><h2 id="checker-h">Instant Platform Escape Checker</h2><span>12 PLATFORMS</span></div>
  <div class="pills" role="group" aria-label="Choose your platform">{''.join(pills)}</div>
  <label class="skip" for="checker-select">Choose your platform</label>
  <select id="checker-select" aria-label="Choose your platform">{''.join(opts)}</select>
  <div class="tele" aria-live="polite">
    <div class="tele-top"><span class="tele-name" data-f="name">{a(p['name'])}</span><span class="badge {'badge-red' if p['shutdown'] else 'badge-green'}" data-f="status">{a(p['status'])}</span></div>
    <dl class="tele-stats">
      <div><dt>Lock-In Grade</dt><dd class="grade" data-f="grade">{p['grade']} / {p['score']}</dd></div>
      <div><dt>Export</dt><dd data-f="diff">{a(p['diff'])}</dd></div>
      <div><dt>Status</dt><dd data-f="when" style="font-size:.74rem;font-weight:500">{t(p['when'])}</dd></div>
    </dl>
    <div class="tele-row"><p class="tele-k trap">#1 Trap That Kills DIY Moves</p><p data-f="trap">{t(p['trap'])}</p></div>
    <div class="tele-row"><p class="tele-k">First Action Today</p><p data-f="first">{t(p['first'])}</p></div>
    <div class="tele-row"><p class="tele-k safe">Recommended Owned Target Stack</p><p data-f="stack">{a(p['stack'])}</p></div>
    <div class="tele-cta"><a class="btn btn-amber btn-block" data-f="cta" href="{STRIPE}">Get My {PRICE} {a(p['name'])} Escape Plan &rarr;</a>
      <a class="tele-guide" data-f="guide" href="{p['guide']}">Read the full {a(p['name'])} escape guide &rarr;</a></div>
  </div>
  <script type="application/json" id="checker-data">{payload}</script>
</div>"""


def timeline_svg() -> str:
    stages = [
        ("HOUR 00", "FREEZE & SNAPSHOT", "Stop edits, export code, DB, files"),
        ("HOUR 06", "EXTRACT & VERIFY", "Restore into GitHub and a new DB"),
        ("HOUR 18", "AUTH, EMAIL & DNS", "Lower TTL, re-point OAuth + webhooks"),
        ("HOUR 24", "OWNED STACK LIVE", "Switch DNS, verify, cancel last"),
    ]
    xs = [140, 420, 700, 980]
    h = ['<svg class="tl-h" viewBox="0 0 1120 166" role="img" aria-labelledby="tlh-t" xmlns="http://www.w3.org/2000/svg">',
         '<title id="tlh-t">24-Hour Escape Timeline: Freeze and snapshot, extract and verify, auth email and DNS, owned stack live</title>',
         '<defs><linearGradient id="tlg" x1="0" x2="1"><stop offset="0" stop-color="#1D4ED8"/><stop offset="0.66" stop-color="#1D4ED8"/><stop offset="1" stop-color="#10B981"/></linearGradient></defs>',
         '<line x1="140" y1="62" x2="980" y2="62" stroke="#1F2937" stroke-width="6" stroke-linecap="round"/>',
         '<line x1="140" y1="62" x2="980" y2="62" stroke="url(#tlg)" stroke-width="2" stroke-dasharray="2 8" stroke-linecap="round"/>']
    for i, (x, (hr, name, sub)) in enumerate(zip(xs, stages)):
        col = "#10B981" if i == 3 else "#1D4ED8"
        h.append(f'<circle cx="{x}" cy="62" r="22" fill="#111827" stroke="{col}" stroke-width="3"/>'
                 f'<text x="{x}" y="68" text-anchor="middle" fill="{col}" font-family="JetBrains Mono, monospace" font-size="15" font-weight="700">{i + 1:02d}</text>'
                 f'<text x="{x}" y="22" text-anchor="middle" fill="#94A3B8" font-family="JetBrains Mono, monospace" font-size="13" letter-spacing="1.5">{hr}</text>'
                 f'<text x="{x}" y="122" text-anchor="middle" fill="#F8FAFC" font-family="Plus Jakarta Sans, sans-serif" font-size="17" font-weight="800">{html.escape(name)}</text>'
                 f'<text x="{x}" y="150" text-anchor="middle" fill="#CBD5E1" font-family="Inter, sans-serif" font-size="14">{html.escape(sub)}</text>')
    h.append("</svg>")
    v = ['<svg class="tl-v" viewBox="0 0 340 420" role="img" aria-labelledby="tlv-t" xmlns="http://www.w3.org/2000/svg">',
         '<title id="tlv-t">24-Hour Escape Timeline, vertical</title>',
         '<line x1="30" y1="34" x2="30" y2="370" stroke="#1F2937" stroke-width="6" stroke-linecap="round"/>']
    for i, (hr, name, sub) in enumerate(stages):
        y = 34 + i * 112
        col = "#10B981" if i == 3 else "#1D4ED8"
        v.append(f'<circle cx="30" cy="{y}" r="18" fill="#111827" stroke="{col}" stroke-width="3"/>'
                 f'<text x="30" y="{y + 5}" text-anchor="middle" fill="{col}" font-family="JetBrains Mono, monospace" font-size="13" font-weight="700">{i + 1:02d}</text>'
                 f'<text x="64" y="{y - 6}" fill="#94A3B8" font-family="JetBrains Mono, monospace" font-size="12" letter-spacing="1.2">{hr}</text>'
                 f'<text x="64" y="{y + 16}" fill="#F8FAFC" font-family="Plus Jakarta Sans, sans-serif" font-size="17" font-weight="800">{html.escape(name)}</text>'
                 f'<text x="64" y="{y + 38}" fill="#CBD5E1" font-family="Inter, sans-serif" font-size="13.5">{html.escape(sub)}</text>')
    v.append("</svg>")
    return "".join(h) + "".join(v)


def sample_sheets() -> str:
    return f"""<figure class="sheets">
      <span class="sheet-tag">Sample plan</span>
      <a class="sheet sheet-back" href="/sample/sample-plan-p2.webp" aria-label="Open sample plan page 2"><img src="/sample/sample-plan-p2-top.webp" width="1224" height="665" alt="" loading="eager" decoding="async"></a>
      <a class="sheet sheet-front" href="/sample/sample-plan-p1.webp" aria-label="Open sample plan page 1"><img src="/sample/sample-plan-p1-top.webp" width="1224" height="792" alt="Sample Emergency Escape Plan for a Rocket.new app, page 1: deadline brief, client details and bottom line" fetchpriority="high" decoding="async"></a>
      <figcaption>A real sample from our plan template, written for a sample Rocket.new app.  <a href="#whats-inside">See all 3 pages</a></figcaption>
    </figure>"""


def sample_mobile() -> str:
    rows = [("01", "Today", "Log in to rocket.new today and sync every project to GitHub AND download local ZIP archives plus any Android APKs.", "today"),
            ("02", "Step 2", "Export any connected databases, environment variables, and API keys.", ""),
            ("03", "Step 3", "Deploy your GitHub repository to Cloudflare Pages or Vercel and update custom domain DNS records before December 31, 2026.", "")]
    lis = "".join(f'<li class="{c}"><span class="sn">{n}</span><span class="sx"><b>{k}</b> {t(x)}</span></li>' for n, k, x, c in rows)
    return f"""<figure class="sample-m">
      <figcaption><span class="sheet-tag-inline">Inside the sample plan</span> Page 2 of 3: your extraction checklist, in order.</figcaption>
      <div class="sheet excerpt"><p class="ex-h"><span>03</span> Ordered Extraction Checklist: Step 1 Today to Verification</p><ol class="ex-list">{lis}</ol><p class="ex-more">Steps 04 to 06 verify every export, store a second copy, and test the new host.</p></div>
      <p class="sample-m-more"><a href="#whats-inside">See all 3 sample pages</a> or <a href="/sample/builderescape-sample-plan.pdf">open the sample PDF</a></p>
    </figure>"""


def build_home() -> str:
    rocket, anything = BUILDERS["rocket-new"], BUILDERS["anything"]
    rd = days_left(ROCKET_CUTOFF)
    qa = home_faq()
    desc = (f"Rocket.new closes Dec 31, 2026 and Anything hosting ends Jan 4, 2027.  Get a custom written 24-hour "
            f"Emergency Escape Plan for your exact platform, auth, database, and domain for {PRICE} flat.")
    title = f"BuilderEscape: {PRICE} Emergency Escape Plan for Rocket.new, Anything, Bubble, Lovable & Webflow Apps"

    buyers = [
        ("urgent", "Shutdown founder", "My builder is shutting down and my app is live.",
         f"Rocket.new closes on {long_date(rocket['shutdown_date'])}.  Anything hosting ends on {long_date(anything['shutdown_date'])}.  "
         "Export today, before you touch DNS or billing.",
         [("/rocket-new/", "Rocket.new: cutoff + first step &rarr;"), ("/anything/", "Anything: cutoff + first step &rarr;"),
          (STRIPE, f"Get my {PRICE} Escape Plan &rarr;")]),
        ("", "Non-technical owner", "I am not sure what I actually own.",
         "You own four things that matter: code, database, uploaded files, and user logins.  The checker shows which of "
         "the four leave your platform and which stay trapped.",
         [("#checker", "Check my platform in 10 seconds &rarr;"), ("/bubble/", "Bubble: what you really own &rarr;")]),
        ("safe", "Small business on an app", "My customers depend on this app.",
         "Keep disruption short.  Your domain, email, and Stripe account stay yours, and the "
         "cutover order decides how quiet the switch is.",
         [("#q3", "Domain, email & payments answer &rarr;"), ("/keep-your-domain/", "Keep your domain &rarr;"), (STRIPE, f"Get my {PRICE} Escape Plan &rarr;")]),
        ("", "Freelancer or agency", "I am moving a client's app.",
         "You need a clean technical checklist, a trapped-asset map, and an escalation path when the build is bigger "
         "than a checklist.",
         [("/lovable/", "Lovable cutover checklist &rarr;"), ("/webflow/", "Webflow export map &rarr;"),
          (PROS, "Free triage request at LockInIndex &rarr;")]),
    ]
    sits = []
    for i, (cls, k, h3, p, links) in enumerate(buyers, 1):
        ls = "".join(f'<a href="{href}">{label}</a>' for href, label in links)
        sits.append(f'<article class="buyer sit {cls}" data-buyer="{i}"><p class="buyer-k">{i:02d} &middot; {k}</p><div><h3>{t(h3)}</h3></div><div><p>{t(p)}</p><div class="links">{ls}</div></div></article>')

    mods = "".join(f'<li><span class="n">{n}</span><div><h3>{t(h)}</h3><p>{t(p)}</p></div></li>' for n, h, p in MODULES)

    guide_cards = {"urgent": [], "safe": []}
    for s in LANDING_SLUGS:
        b = BUILDERS[s]
        if is_shutdown(b):
            meta = f'<span class="g-meta u">SHUTDOWN &middot; {short_date(b["shutdown_date"]).upper()} &middot; {days_left(b["shutdown_date"] + "T23:59:59Z")} DAYS</span>'
            guide_cards["urgent"].append(f'<a class="guide" href="/{s}/"><strong>{a(short_name(b))}</strong>{meta}<p>{t(b["summary"])}</p><span class="go">Cutoff date + first step &rarr;</span></a>')
        else:
            meta = f'<span class="g-meta s">ACTIVE &middot; NOT SHUTTING DOWN &middot; GRADE {b["grade"]}</span>'
            guide_cards["safe"].append(f'<a class="guide" href="/{s}/"><strong>{a(short_name(b))}</strong>{meta}<p>{t(b["summary"])}</p><span class="go">Portability + ownership &rarr;</span></a>')

    faq_items = []
    for i, (q, ans) in enumerate(qa, 1):
        faq_items.append(f'<article class="faq-item" id="q{i}"><details{" open" if i == 1 else ""}><summary><h3 class="faq-q"><span class="faq-n">Q{i}</span>'
                         f'<span class="faq-q-text">{t(q)}</span></h3></summary><p class="faq-a">{t(ans)}</p></details></article>')

    route = [("Hour 00", "Freeze and snapshot", "Stop edits.  Export code, database and files."),
             ("Hour 06", "Extract and verify", "Restore into GitHub and a new database."),
             ("Hour 18", "Auth, email and DNS", "Lower TTL.  Re-point OAuth and webhooks."),
             ("Hour 24", "Owned stack live", "Switch DNS, verify, cancel last.")]
    route_html = "".join(f'<li><span class="hr">{h}</span><h3>{n}</h3><p>{t(p)}</p></li>' for h, n, p in route)

    body = f"""
<section class="hero home-hero" aria-labelledby="hero-h">
  <div class="wrap hero-grid">
    <div>
      <p class="kicker">Emergency Escape Plan &middot; <span>{PRICE}</span> flat, one-time</p>
      <h1 id="hero-h">Your builder closes in <span data-cd-days="{ROCKET_CUTOFF}">{rd}</span> days.  <span class="amber">{t("Your app does not have to die with it.")}</span></h1>
      <p class="direct" data-answer-first>{t(f"You get a custom, written Emergency Escape Plan for your exact platform, auth, database, and domain: a serialized 2-to-3 page PDF, emailed within 24 hours of receiving your 4 intake details, for {PRICE} flat.  No discovery calls.  No agency retainer.")}</p>
      <div class="cta-row"><a class="btn btn-amber" href="{STRIPE}">Get My {PRICE} Escape Plan &rarr;</a><a class="btn btn-ghost" href="#whats-inside">See what is inside the PDF</a></div>
      <p class="hero-links"><a href="#checker">Check your platform</a><a href="/export-your-code/">Export your code</a><a href="/move-your-database/">Move your database</a><a href="/keep-your-domain/">Keep your domain</a></p>
    {sample_mobile()}
    </div>
    {sample_sheets()}
  </div>
</section>

<section class="ledger" aria-label="Shutdown deadlines">
  <div class="wrap ledger-in">
    <p class="ledger-k">Deadline ledger</p>
    <a class="ledger-row" href="/rocket-new/"><span class="ledger-date">Dec 31<small>2026</small></span><span class="ledger-what"><strong>Rocket.new closes</strong><span>Download your code and data by this date.  <span data-cd-days="{ROCKET_CUTOFF}">{rd}</span> days left.</span></span><span class="ledger-go">Guide &rarr;</span></a>
    <a class="ledger-row" href="/anything/"><span class="ledger-date">Jan 4<small>2027</small></span><span class="ledger-what"><strong>Anything hosting ends</strong><span>Unexported projects are deleted Mar 4, 2027.  <span data-cd-days="{ANYTHING_CUTOFF}">{days_left(ANYTHING_CUTOFF)}</span> days of hosting left.</span></span><span class="ledger-go">Guide &rarr;</span></a>
  </div>
</section>

<section class="section section-alt" id="whats-inside" aria-labelledby="in-h">
  <div class="wrap inside-grid">
    <div>
      <p class="eyebrow">What you get for <span>{PRICE}</span></p>
      <h2 id="in-h">{t("One custom PDF.  Four modules.  Delivered within 24 hours.")}</h2>
      <p class="lede">{t("A serialized 2-to-3 page Emergency Escape Plan written for your exact platform, domain, auth, database, and payments, emailed within 24 hours of receiving your 4 intake details.")}</p>
      <ol class="mod-list">{mods}</ol>
      <p class="deliver">{t("Pay once on Stripe, email your 4 intake facts to ")}<a href="mailto:{EMAIL}">{EMAIL}</a>{t(", and your plan arrives by email within 24 hours of those details.")}</p>
      <div class="cta-row" style="margin-bottom:0"><a class="btn btn-amber" href="{STRIPE}">Get My {PRICE} Escape Plan &rarr;</a></div>
    </div>
    <p class="swipe-hint">Swipe to see all 3 pages.  Tap a page to open the PDF.</p>
    <div class="plan-pages" aria-label="Sample Escape Plan pages">
      <figure><a class="sheet" href="/sample/builderescape-sample-plan.pdf"><img src="/sample/sample-plan-p1.webp" width="1224" height="1584" alt="Sample plan page 1: executive brief, deadline, and trapped-asset risk map" loading="lazy" decoding="async"></a><figcaption>Page 1.  Executive brief and trapped-asset risk map.</figcaption></figure>
      <figure><a class="sheet" href="/sample/builderescape-sample-plan.pdf"><img src="/sample/sample-plan-p2.webp" width="1224" height="1584" alt="Sample plan page 2: ordered extraction checklist and DNS, email, auth and payment cutover sequence" loading="lazy" decoding="async"></a><figcaption>Page 2.  Extraction checklist and cutover sequence.</figcaption></figure>
      <div class="wide">
        <figure><a class="sheet" href="/sample/builderescape-sample-plan.pdf"><img src="/sample/sample-plan-p3.webp" width="1224" height="1584" alt="Sample plan page 3: recommended target stack and next steps" loading="lazy" decoding="async"></a><figcaption>Page 3.  Target stack and next steps.</figcaption></figure>
        <p class="plan-note">{t("Sample for a fictional Rocket.new app, generated with the same template your plan uses.  Yours is written for your platform and setup.")}  <a href="/sample/builderescape-sample-plan.pdf">Open the sample PDF</a>.  <span class="zoom-hint">Tap any page to open the full PDF.</span></p>
      </div>
    </div>
  </div>
</section>

<section class="buyers" id="situation" aria-labelledby="sit-h">
  <div class="wrap">
    <div class="section-head"><p class="eyebrow">Start here</p><h2 id="sit-h">Which situation are you in?</h2></div>
    <div class="sit-list">{''.join(sits)}</div>
  </div>
</section>

<section class="section" id="timeline" aria-labelledby="tl-hd">
  <div class="wrap">
    <div class="section-head"><p class="eyebrow">The sequence</p><h2 id="tl-hd">The 24-Hour Escape Timeline</h2><p class="lede">{t("Every Escape Plan follows the same safe order: freeze, extract, re-point, then switch.  Skipping ahead is how apps lose data and logins.")}</p></div>
    <ol class="route">{route_html}</ol>
    <p class="tl-note">{t("Model sequence.  Your real timeline depends on your app size, data volume, and stack.")}</p>
  </div>
</section>

<section class="section section-alt" id="checker-section" aria-labelledby="chk-h">
  <div class="wrap checker-sec">
    <div class="section-head"><p class="eyebrow">12 platforms</p><h2 id="chk-h">What leaves with you, and what stays trapped?</h2><p class="lede">{t("Pick your builder to see its lock-in grade, the trap that most often breaks a do-it-yourself move, and the first action to take today.")}</p></div>
    {checker_html()}
  </div>
</section>

<section class="section" id="guides" aria-labelledby="g-h">
  <div class="wrap">
    <div class="section-head"><p class="eyebrow">Platform escape guides</p><h2 id="g-h">Shutting down, or just locked in?</h2><p class="lede">{t("Two builders have real cutoff dates.  Three are active and not shutting down, but each one keeps something behind when you leave.")}</p></div>
    <div class="guide-cols">
      <div class="guide-col urgent"><h3>Active shutdowns</h3><div class="guide-list">{''.join(guide_cards['urgent'])}</div></div>
      <div class="guide-col safe"><h3>Not shutting down: portability &amp; ownership</h3><div class="guide-list">{''.join(guide_cards['safe'])}</div></div>
    </div>
    <div class="urgent-tasks">
      <a href="/export-your-code/"><strong>Export your code</strong><span>Rocket.new ZIP and GitHub steps, and the Anything export, from the official docs.</span></a>
      <a href="/move-your-database/"><strong>Move your database</strong><span>Where the Anything database comes out, and what to check on Rocket.new's Supabase backend.</span></a>
      <a href="/keep-your-domain/"><strong>Keep your domain</strong><span>Domains bought through Anything, the Dec 28 transfer date, and DNS on your own domain.</span></a>
    </div>
  </div>
</section>

<section class="section section-alt" id="faq" aria-labelledby="faq-h">
  <div class="wrap">
    <div class="section-head"><p class="eyebrow">Plain-English answers</p><h2 id="faq-h">Buyer questions, answered plainly</h2><p class="lede">{t("The seven questions every buyer asks before moving an app, with the direct answer first.")}</p></div>
    <div class="faq-grid">{''.join(faq_items)}</div>
  </div>
</section>
{escalation_strip()}
"""
    blocks = [
        org_ld(),
        {"@context": "https://schema.org", "@type": "WebSite", "@id": SITE + "/#website", "url": SITE + "/", "name": BRAND,
         "publisher": {"@id": SITE + "/#org"}},
        webpage_ld("/", title, desc),
        {"@context": "https://schema.org", "@type": "Service", "name": "Emergency Escape Plan", "provider": {"@id": SITE + "/#org"},
         "serviceType": "App migration planning checklist",
         "description": "Custom serialized 2-to-3 page PDF Emergency Escape Plan delivered by email within 24 hours of receiving 4 intake details.",
         "offers": {"@type": "Offer", "price": "49.95", "priceCurrency": "USD", "url": STRIPE}},
        faq_jsonld(qa, SITE + "/"),
    ]
    return page("/", title, desc, body, blocks, current="/")


# --------------------------------------------------------------------------- urgent task pages

TASK_SLUGS = ["export-your-code", "move-your-database", "keep-your-domain"]

SRC = {
    "rocket_notice": ("Rocket.new app notice: \"Please download your code and data by December 31, 2026\"", "https://www.rocket.new/docs"),
    "rocket_zip": ("Rocket docs: migrate with code download", "https://docs.rocket.new/help/migrate-to-vercel/code-download"),
    "rocket_git": ("Rocket docs: migrate with GitHub Sync", "https://docs.rocket.new/help/migrate-to-vercel/github-sync"),
    "rocket_mobile": ("Rocket docs: migrate your mobile app AI functions before the shutdown", "https://docs.rocket.new/help/migrate-mobile-app"),
    "rocket_supabase": ("Rocket docs: Supabase overview", "https://docs.rocket.new/build/connectors/supabase/overview"),
    "rocket_domain": ("Rocket docs: connect a custom domain", "https://docs.rocket.new/build/launch-web/custom-domain"),
    "any_closure": ("Anything docs: Anything is closing, timeline, export, domain and Stripe steps", "https://www.anything.com/docs/closure"),
    "any_export": ("Anything docs: export your project code", "https://www.anything.com/docs/share/export"),
    "any_db": ("Anything docs: built-in PostgreSQL databases", "https://www.anything.com/docs/apps/databases"),
    "any_domains": ("Anything docs: domains bought through Anything or connected", "https://www.anything.com/docs/launch/domains"),
    "any_email": ("Anything docs: set up a domain email address", "https://www.anything.com/docs/launch/domain-email"),
}


def src_list(keys: list[str]) -> str:
    lis = "".join(f'<li><a href="{a(SRC[k][1])}" rel="noopener">{t(SRC[k][0])}</a><span class="mono">{a(SRC[k][1])}</span></li>' for k in keys)
    return f'<ul class="sources src-list">{lis}</ul>'


def steps_list(items: list[tuple[str, str, str]]) -> str:
    out = []
    for h, p, extra in items:
        ex = f"<ul>{''.join(f'<li>{t(x)}</li>' for x in extra.split('|'))}</ul>" if extra else ""
        out.append(f"<li><h3>{t(h)}</h3><p>{t(p)}</p>{ex}</li>")
    return f'<ol class="psteps">{"".join(out)}</ol>'


def dates_box(title: str, rows: list[tuple[str, str, bool]]) -> str:
    dl = "".join(f'<div{" class=\"past\"" if past else ""}><dt>{a(d)}</dt><dd>{t(x)}</dd></div>' for d, x, past in rows)
    return f'<aside class="dates-box" aria-label="{a(title)}"><h2>{t(title)}</h2><dl class="dl">{dl}</dl></aside>'


TASKS = {
    "export-your-code": {
        "title": "Export Your Code Before Rocket.new or Anything Shuts Down | BuilderEscape",
        "desc": "How to download your code from Rocket.new before December 31, 2026 and from Anything before March 4, 2027, with the official steps and sources.",
        "h1": "How do I export my code before my builder shuts down?",
        "kicker": "Urgent question: exporting your code",
        "answer": "On Rocket.new, download each project as a ZIP from Preview, the three-dot menu, then Code, or push it to GitHub, and do it by December 31, 2026.  On Anything, go to anything.com/migrate while logged in and choose Export: Anything emails you a link to one ZIP with your code, database, assets, and secrets, and projects that are not exported are permanently deleted on March 4, 2027.",
        "dates_title": "Deadlines that matter for your code",
        "dates": [
            ("Dec 31, 2026", "Rocket.new asks you to download your code and data by this date.", False),
            ("Jan 4, 2027", "Anything hosting turns off and apps go offline.  You can still export after this date.", False),
            ("Mar 4, 2027", "Anything permanently deletes projects, databases, assets and secrets that were not migrated or exported.", False),
        ],
        "cols": [
            ("Rocket.new", "", [
                ("Open the code view", "Open your project in Rocket.  Go to Preview, open the three-dot menu, then choose Code.", ""),
                ("Download the ZIP", "Click the Download icon in the top bar, then extract the ZIP on your computer.  Rocket's FAQ says code download needs a paid plan (Pro or above).", ""),
                ("Or push to GitHub", "Click the GitHub icon in the toolbar, connect GitHub, and click Push.  Rocket creates a repository for you.  GitHub sync also needs a paid plan.", ""),
                ("Save your environment file", "Copy the variables from Rocket's .env or env.json file into the same file in your repository, and set NEXT_PUBLIC_SITE_URL to your own domain.", ""),
                ("Keep a second copy", "Store the ZIP somewhere outside Rocket, such as your own computer and a private repository, and open it once to confirm the files are there.", ""),
            ]),
            ("Anything", "b", [
                ("Sign in and open the migrate page", "Go to anything.com/migrate while logged in.  Export works on free and paid accounts.", ""),
                ("Choose Export", "Select Export and click Continue to export.  Pick projects one by one or click Select all.  If you have more than one organization, choose it from the dropdown.", ""),
                ("Get the ZIP by email", "Click Export selected.  Anything emails a link to one ZIP with your code, database, assets, and secrets.", ""),
                ("Single project shortcut", "To grab one project's code only, open its Code tab and click Download Project.", ""),
                ("Put the code in your own repository", "Unzip the export, push the code to a GitHub repository you own, and keep the database, assets and secrets from the ZIP with it.", ""),
            ]),
        ],
        "note": "Moving a mobile app?  Rocket says the AI function URLs in a mobile app's env.json stop working after the Rocket shutdown, so chat, image generation and image editing features need to be hosted on your own Supabase, Netlify or Vercel account.",
        "sources": ["rocket_notice", "rocket_zip", "rocket_git", "rocket_mobile", "any_closure", "any_export"],
        "guide_links": [("/rocket-new/", "Rocket.new escape guide"), ("/anything/", "Anything escape guide")],
    },
    "move-your-database": {
        "title": "Move Your Database Off Anything or Rocket.new Before Shutdown | BuilderEscape",
        "desc": "How to get your database out of Anything before the March 4, 2027 deletion and what to check on Rocket.new before December 31, 2026.",
        "h1": "How do I move my database before my builder shuts down?",
        "kicker": "Urgent question: moving your database",
        "answer": "On Anything, your database comes out inside the export ZIP from anything.com/migrate, together with your code, assets and secrets, and Anything permanently deletes databases that were not migrated or exported on March 4, 2027.  On Rocket.new, the usual backend is Supabase, which you connect from your own Supabase account, so first confirm which Supabase project holds your data and that you can sign in to it, then download your code and data by December 31, 2026.",
        "dates_title": "Deadlines that matter for your data",
        "dates": [
            ("Dec 31, 2026", "Rocket.new asks you to download your code and data by this date.", False),
            ("Jan 4, 2027", "Anything hosting turns off and apps go offline.", False),
            ("Mar 4, 2027", "Anything permanently deletes databases that were not migrated or exported.", False),
        ],
        "cols": [
            ("Anything", "", [
                ("Export every project", "At anything.com/migrate, choose Export, select your projects, and click Export selected.  The emailed ZIP holds code, database, assets, and secrets.", ""),
                ("Know which database is live", "Anything gives each project a development and a production database.  Data stays separate, and test data from building does not appear in the live app.", ""),
                ("Large projects", "For the Replit path, a ZIP up to 200 MB goes straight into Replit.  For larger projects, Anything says to export code and secrets first, then the database and assets separately.", ""),
                ("Restore it on a host you control", "Restore the database on your own Postgres host, point the app at the new connection details from your exported secrets, and compare row counts with the live app.", ""),
                ("Keep the export archived", "Keep the ZIP in two places outside Anything until the new app has served real traffic.", ""),
            ]),
            ("Rocket.new", "b", [
                ("Find the Supabase project", "Supabase is the foundational backend for most Rocket apps.  It connects through OAuth at workspace level, so check the Connectors tab for the linked project.", ""),
                ("Confirm you control it", "Sign in to Supabase and confirm the project is in an account you own.  If it is, your tables, auth users and storage stay in that project when Rocket closes.", ""),
                ("Save schema changes", "If Rocket shows a Push to Supabase button, migration scripts for your schema and row-level security policies can be pushed from there.", ""),
                ("Download code and data", "Rocket asks you to download your code and data by December 31, 2026.  Keep the environment variables that point the app at its database.", ""),
                ("Test on the new host", "Deploy the exported code to your new host, connect it to the same database, and click through sign-up, login and one saved record.", ""),
            ]),
        ],
        "note": "User passwords are a separate question from tables.  Check what your auth provider stores and plan for users to sign in again if password hashes cannot move.",
        "sources": ["any_closure", "any_db", "rocket_notice", "rocket_supabase", "rocket_zip"],
        "guide_links": [("/anything/", "Anything escape guide"), ("/rocket-new/", "Rocket.new escape guide")],
    },
    "keep-your-domain": {
        "title": "Keep Your Domain When Anything or Rocket.new Shuts Down | BuilderEscape",
        "desc": "How to keep a domain bought through Anything, including the December 28, 2026 transfer date, and how to move a custom domain off Rocket.new hosting.",
        "h1": "How do I keep my domain when my builder shuts down?",
        "kicker": "Urgent question: keeping your domain",
        "answer": "If you bought your domain through Anything, Anything says you can take it with you.  A transfer to another registrar should be started by December 28, 2026, and the domain must be at least 60 days old.  Anything's other route, a free move into your own name.com account, had a request date of December 21, 2026, which has passed, so ask Anything support if you need it.  If you brought your own domain, it stays at your registrar, and you point its DNS at your new host before Anything hosting turns off on January 4, 2027 or Rocket.new closes on December 31, 2026.",
        "dates_title": "Domain dates to know",
        "dates": [
            ("Dec 21, 2026", "Anything's request date for the free move to your own name.com account.  This date has passed.", True),
            ("Dec 28, 2026", "Anything's start-by date for transferring a domain bought through Anything to another registrar.", False),
            ("Dec 31, 2026", "Rocket.new closes, and hosted custom-domain sites go offline.", False),
            ("Jan 4, 2027", "Anything hosting turns off.  Your .created.app address can stop working from this date.", False),
        ],
        "cols": [
            ("Domain bought through Anything", "", [
                ("Find your domains page", "Open your team's Domains page in Anything.  Domains bought through Anything are registered at name.com.", ""),
                ("Transfer to another registrar", "Click Transfer out next to the domain and open the confirmation link Anything emails you.  It works once and expires after 30 minutes, and it shows your transfer code one time.", ""),
                ("Start and approve", "Start the transfer at your new registrar with that code and approve the email they send.  Most transfers take about 5 days, and the new registrar charges for one year of registration.", ""),
                ("Recreate DNS first", "Before the transfer finishes, recreate your DNS records at the new registrar so your site and email stay up.", ""),
                ("Email stays separate", "Your email provider's MX records, plus SPF and DKIM, live in the same DNS settings.  Copy them across with the web records.", ""),
            ]),
            ("Domain you connected yourself", "b", [
                ("Confirm the registrar", "Log in to the company where you bought or renew the domain, such as GoDaddy, Namecheap or Cloudflare.  That is where DNS changes are made.", ""),
                ("Snapshot DNS", "Copy every record in the zone, including MX, SPF, DKIM and DMARC, before you change anything.", ""),
                ("Add the new host", "Add your domain on the new host and use the DNS records it gives you.  On Vercel, for example, that is Domains, then Add Existing.", ""),
                ("Remove the old records", "Remove the existing DNS records that point to the old builder so your domain points to the new host.", ""),
                ("Switch before the cutoff", "Point your domain at the new host and share the new address before hosting ends, then check the result on a DNS checker.", ""),
            ]),
        ],
        "note": "If your app takes payments, Anything says to release your Stripe account only after your new app is live, using Release Stripe account under Payments on the migrate page.",
        "sources": ["any_closure", "any_domains", "any_email", "rocket_domain", "rocket_zip", "rocket_notice"],
        "guide_links": [("/anything/", "Anything escape guide"), ("/rocket-new/", "Rocket.new escape guide")],
    },
}


def build_task(slug: str) -> str:
    T = TASKS[slug]
    path = f"/{slug}/"
    cols = []
    for name, cls, steps in T["cols"]:
        cols.append(f'<div class="plat {cls}"><p class="pk">{a(name)}</p>{steps_list(steps)}</div>')
    others = "".join(f'<a class="btn btn-line btn-sm" href="/{s}/">{a({"export-your-code": "Export your code", "move-your-database": "Move your database", "keep-your-domain": "Keep your domain"}[s])}</a>'
                     for s in TASK_SLUGS if s != slug)
    guides = "".join(f'<a class="btn btn-line btn-sm" href="{h}">{a(l)}</a>' for h, l in T["guide_links"])
    body = f"""
<section class="hero task-hero" aria-labelledby="hero-h">
  <div class="wrap hero-grid">
    <div>
      <nav class="crumbs" aria-label="Breadcrumb"><ol><li><a href="/">Home</a></li><li aria-current="page">{a(T["kicker"].split(": ")[1].capitalize())}</li></ol></nav>
      <p class="kicker">{a(T["kicker"])}</p>
      <h1 id="hero-h">{t(T["h1"])}</h1>
      <p class="task-answer" data-answer-first>{t(T["answer"])}</p>
      <div class="cta-row"><a class="btn btn-amber" href="{STRIPE}">Get My {PRICE} Escape Plan &rarr;</a><a class="btn btn-ghost" href="#steps">Read the steps</a></div>
      <ul class="proof"><li>Official sources linked</li><li>Checked {short_date(TODAY.isoformat())}</li><li>Flat {PRICE} plan, one-time</li></ul>
    </div>
    {dates_box(T["dates_title"], T["dates"])}
  </div>
</section>

<section class="section" id="steps" aria-labelledby="st-h">
  <div class="wrap">
    <div class="section-head"><p class="eyebrow">Step by step</p><h2 id="st-h">The steps, from the official docs</h2></div>
    <div class="steps-cols">{''.join(cols)}</div>
    <div class="warn-box"><p>{t(T["note"])}</p></div>
  </div>
</section>

<section class="section section-alt" id="sources" aria-labelledby="src-h">
  <div class="wrap src-two">
    <div>
      <p class="eyebrow">Official sources</p><h2 id="src-h" style="font-size:1.6rem">{t(f"Checked {long_date(TODAY.isoformat())}")}</h2>
      {src_list(T["sources"])}
    </div>
    <div class="note-box">
      <p><strong>{t(f"Want this written for your exact setup?")}</strong>  {t(f"The {PRICE} Emergency Escape Plan is a custom 2-to-3 page PDF with your trapped-asset map, extraction order and cutover sequence, emailed within 24 hours of receiving your 4 intake details.")}</p>
      <div class="cta-row" style="margin:14px 0 0"><a class="btn btn-amber btn-sm" href="{STRIPE}">Get My {PRICE} Escape Plan &rarr;</a></div>
    </div>
  </div>
</section>
{escalation_strip()}
<section class="section section-alt" aria-labelledby="ot-h" style="padding:36px 0">
  <div class="wrap"><h2 id="ot-h" style="font-size:1.3rem">More urgent questions</h2><div class="others">{others}</div>
  <h2 style="font-size:1.3rem;margin-top:26px">Platform escape guides</h2><div class="others">{guides}</div></div>
</section>
"""
    blocks = [
        org_ld(),
        webpage_ld(path, T["title"], T["desc"]),
        breadcrumb_ld([("Home", "/"), (T["h1"].rstrip("?"), path)]),
    ]
    return page(path, T["title"], T["desc"], body, blocks, current=path)


# --------------------------------------------------------------------------- landing pages

LANDING = {
    "rocket-new": {
        "h1": "Rocket.new shuts down permanently on December 31, 2026.",
        "lead": "Yes, your app goes down: all accounts, projects, data, and hosted custom-domain sites go offline on Dec 31, 2026.  Export to GitHub and a local ZIP today, then move your domain to a host you own before the cutoff.",
        "q1": "Yes.  Rocket.new closes permanently on December 31, 2026, and all accounts, projects, data, and hosted custom-domain sites go offline that day.  As of December 22, 2026 that leaves {days} days, so export today and point your domain at an owned host before the cutoff.",
        "q2_first": "Yes, but only what you pull out before December 31, 2026.",
        "q2_extra": "Connected databases, environment variables, and API keys are a separate export step, so do them yourself.",
        "q3": "On Rocket.new, hosted custom-domain sites go offline on December 31, 2026, so your new host must be serving your domain before then or customers will see the site go dark.",
        "q4_dev": "A non-developer can often do the core move with a clear step-by-step plan, because a GitHub-synced project mostly needs export, connect repo, and repoint DNS.  Databases, auth, and hosted AI features inside mobile apps usually need developer help.",
        "q6_trap": "For Rocket.new, that includes hosted AI features inside mobile apps that stop working unless re-pointed to your own API keys.",
        "title": "Rocket.new Shutdown Dec 31, 2026: Export Your App Today | BuilderEscape",
        "desc": "Rocket.new closes permanently December 31, 2026.  Exact cutoff, what you can export, what stays trapped, and the first step to take today.",
    },
    "anything": {
        "h1": "Anything hosting shuts off January 4, 2027.",
        "lead": "Yes, your app goes down: the Anything editor turned off Dec 11, 2026, live hosting ends Jan 4, 2027, and every unexported project is permanently deleted Mar 4, 2027.  Open anything.com/migrate today.",
        "q1": "Yes.  Anything hosting shuts off on January 4, 2027, the editor already turned off on December 11, 2026, and every unexported project is permanently deleted on March 4, 2027.  As of December 22, 2026 that leaves {days} days of live hosting, so export today at anything.com/migrate.",
        "q2_first": "Yes, if you export before the cutoffs: the Anything migration ZIP includes code, database, assets, and secrets.",
        "q2_extra": "Run the export on every single project, even if you also test the Replit transfer.",
        "q3": "On Anything, live hosting ends on January 4, 2027, so your new host must be serving your domain before then or customers will see the app go dark.",
        "q4_dev": "A non-developer can unzip the export and push code to GitHub with a clear step-by-step plan, but restoring the database and secrets on Supabase or Railway usually needs developer help or a very precise checklist.",
        "q6_trap": "For Anything, that includes the gap between the January 4, 2027 hosting cutoff and the March 4, 2027 permanent deletion of unexported projects.",
        "title": "Anything Shutdown: Hosting Ends Jan 4, 2027, Deletion Mar 4 | BuilderEscape",
        "desc": "Anything hosting shuts off January 4, 2027 and unexported projects are deleted March 4, 2027.  Exact dates, what exports, and your first step today.",
    },
    "bubble": {
        "h1": "Bubble is not shutting down.  Here is what you actually own.",
        "lead": "Bubble is active and not shutting down, but zero source code, workflows, or user passwords export when you leave.",
        "q1": "No.  Bubble is active and not shutting down, so your app stays up as long as your plan is paid.  The risk is leaving: zero source code, workflows, or user passwords export, and files served from Bubble file URLs can stop loading when you cancel, so plan the exit before you stop paying.",
        "q2_first": "Only your data and your domain come out of Bubble; source code, workflows, and user passwords do not.",
        "q2_extra": "Download every uploaded user file referenced by Bubble file URLs before you cancel, so links do not die.",
        "q3": "On Bubble, user password hashes cannot be exported, so customers will notice one thing: a coordinated password reset at cutover.  Plan that email before you switch.",
        "q4_dev": "Not realistically without help: Bubble requires a full rebuild of the UI and workflows, so plan on a developer or a LockInIndex Migration Pro for the rebuild, while you handle the data export yourself.",
        "q6_trap": "For Bubble, the plan also sequences the password-reset email and the UI and workflow rebuild so your users are not locked out mid-move.",
        "title": "Bubble Export: What You Own and What Stays Trapped | BuilderEscape",
        "desc": "Bubble is active and not shutting down.  What exports (data as CSV, JSON, NDJSON), what stays trapped (code, workflows, passwords), and how to leave cleanly.",
    },
    "lovable": {
        "h1": "Lovable is not shutting down.  Here is how to own your stack.",
        "lead": "Lovable is active and supports two-way GitHub sync, but OAuth, secrets, and Lovable Cloud databases need a clean cutover plan.",
        "q1": "No.  Lovable is active and not shutting down, so your app stays up while you use it.  If you outgrow it or cancel, your GitHub code keeps working, but OAuth provider settings, callback URLs, secrets stored in Lovable Cloud, and Lovable Cloud databases need a clean cutover plan.",
        "q2_first": "Yes for code and data: Lovable syncs your full React/Vite codebase to GitHub and the database can be exported, but logins need manual reconfiguration.",
        "q2_extra": "Confirm your latest commit is actually pushed to GitHub before you rely on it.",
        "q3": "On Lovable, the main customer-facing risk is sign-in: OAuth provider settings and callback URLs must be reconfigured on the new domain or logins break after the switch.",
        "q4_dev": "A non-developer can often move the frontend with a clear step-by-step plan, because the code already lives in GitHub.  Moving the database into a standalone Supabase project and reconfiguring OAuth and secrets is where developer help pays off.",
        "q6_trap": "For Lovable, that includes OAuth callback URLs and Lovable Cloud secrets that must be reconfigured by hand.",
        "title": "Lovable Export: GitHub Sync, OAuth, Secrets & Database Cutover | BuilderEscape",
        "desc": "Lovable is active and not shutting down.  What you keep (React/Vite code in GitHub, database), what needs reconfiguring (OAuth, secrets), and a clean cutover plan.",
    },
    "webflow": {
        "h1": "Webflow is not shutting down.  Here is what leaves with you.",
        "lead": "Webflow is active and exports clean static code on paid Workspace plans, but CMS collections, forms, memberships, and e-commerce stop working when you cancel.",
        "q1": "No.  Webflow is active and not shutting down, so your site stays up while your plan is paid.  If you cancel or outgrow it, the exported static code keeps working, but dynamic CMS templates, Webflow Forms, Site Search, Memberships, and E-commerce stop working.",
        "q2_first": "Your static site code and CMS content come out on a paid Workspace plan, but the dynamic parts do not.",
        "q2_extra": "Save every uploaded media URL alongside the CMS CSV exports.",
        "q3": "On Webflow, forms, site search, memberships, and e-commerce stop working when you cancel, so replace them on the new host before switching DNS.",
        "q4_dev": "A non-developer can often move a mostly static Webflow site with a clear step-by-step plan.  Rebuilding CMS collection routing, memberships, or e-commerce needs developer help.",
        "q6_trap": "For Webflow, that includes Webflow Forms, Site Search, Memberships, and E-commerce logic that stop working the moment you leave.",
        "title": "Webflow Export: Code, CMS & What Breaks When You Cancel | BuilderEscape",
        "desc": "Webflow is active and not shutting down.  What exports on paid Workspace plans, what stops working when you cancel (CMS, forms, memberships, e-commerce), and how to move.",
    },
}


def landing_faq(slug: str) -> list[tuple[str, str]]:
    b, L = BUILDERS[slug], LANDING[slug]
    days = days_left(b["shutdown_date"] + "T23:59:59Z") if b["shutdown_date"] else 0
    st = stack_for(b)
    steps = b["escape_steps"]
    nxt = steps[1][0].lower() + steps[1][1:]
    return [
        (QUESTIONS[0], L["q1"].format(days=days)),
        (QUESTIONS[1], f"{L['q2_first']}  What you keep: {join_items(b['what_you_keep'])}.  What cannot be exported: "
                       f"{join_items(b['what_stays_trapped'])}.  {L['q2_extra']}"),
        (QUESTIONS[2], f"{Q3_CORE}  {L['q3']}"),
        (QUESTIONS[3], f"Move to {st['label']}, so your code lives in a repository you own.  That follows the same "
                       f"ownership pattern as {st['bench_name']}, graded {st['bench_grade']} ({st['bench_score']}/100) in our "
                       f"lock-in dataset.  {COST_HONESTY}  {L['q4_dev']}"),
        (QUESTIONS[4], f"{steps[0]}  Do it before you touch DNS or cancel billing.  Then {nxt}"),
        (QUESTIONS[5], f"{Q6_GENERIC}  {L['q6_trap']}"),
        (QUESTIONS[6], Q7_GENERIC),
    ]


def build_landing(slug: str) -> str:
    b, L = BUILDERS[slug], LANDING[slug]
    name = short_name(b)
    sd = is_shutdown(b)
    path = f"/{slug}/"
    qa = landing_faq(slug)
    st = stack_for(b)

    if sd:
        cutoff_ts = b["shutdown_date"] + "T23:59:59Z"
        dl = days_left(cutoff_ts)
        badge = f'<span class="badge badge-red">SHUTDOWN WATCH</span><span class="badge badge-red mono">CUTOFF {short_date(b["shutdown_date"]).upper()}</span>'
        if slug == "anything":
            dates = """<ul class="dates">
<li class="past"><span class="mono">DEC 11, 2026</span><span>Editor turned off (already passed)</span></li>
<li><span class="mono">JAN 4, 2027</span><span>Live hosting shuts off permanently</span></li>
<li class="final"><span class="mono">MAR 4, 2027</span><span>Unexported projects permanently deleted</span></li></ul>"""
            label = "Hosting shuts off in"
        else:
            dates = """<ul class="dates">
<li class="final"><span class="mono">DEC 31, 2026</span><span>Rocket.new closes permanently: accounts, projects, data, and hosted custom-domain sites go offline</span></li></ul>"""
            label = "Rocket.new closes in"
        panel = f"""<aside class="panel" aria-labelledby="cd-h">
  <h2 id="cd-h">{label}</h2>
  <div class="cd" data-cd="{cutoff_ts}"><div><b data-u="d">{dl}</b><small>days</small></div><div><b data-u="h">23</b><small>hours</small></div><div><b data-u="m">59</b><small>min</small></div></div>
  {dates}
  <a class="btn btn-amber btn-block" href="{STRIPE}">Get My {PRICE} {a(name)} Escape Plan &rarr;</a>
</aside>"""
        first_cls = ""
    else:
        badge = f'<span class="badge badge-green">ACTIVE &middot; NOT SHUTTING DOWN</span><span class="badge badge-red mono">LOCK-IN GRADE {b["grade"]}</span>'
        panel = f"""<aside class="panel" aria-labelledby="own-h">
  <h2 id="own-h">{a(name)} ownership telemetry</h2>
  <dl class="kv"><div><dt>Grade</dt><dd class="grade">{b['grade']}</dd></div><div><dt>Score</dt><dd>{b['score']}/100</dd></div><div><dt>Export</dt><dd>{a(b['export_difficulty'])}</dd></div></dl>
  <p class="verdict">{t(b['verdict'])}</p>
  <a class="btn btn-amber btn-block" href="{STRIPE}">Get My {PRICE} {a(name)} Escape Plan &rarr;</a>
</aside>"""
        first_cls = " safe"

    keep = "".join(f"<li>{t(x)}</li>" for x in b["what_you_keep"])
    trap = "".join(f"<li>{t(x)}</li>" for x in b["what_stays_trapped"])
    steps = "".join(f'<li{" class=\"today\"" if i == 0 else ""}>{"<strong>Today.</strong>  " if i == 0 else ""}{t(s)}</li>' for i, s in enumerate(b["escape_steps"]))
    cut = "".join(f"<li><strong>{t(h)}.</strong>  {t(p)}</li>" for h, p in CUTOVER_STEPS)
    srcs = "".join(f'<li><a href="{a(s["url"])}" rel="noopener">{t(s["title"])}</a><span class="mono">{a(s["url"])}</span></li>' for s in b["sources"])
    others = "".join(f'<a class="btn btn-line btn-sm" href="/{s}/">{a(short_name(BUILDERS[s]))}{" (shutdown)" if is_shutdown(BUILDERS[s]) else ""}</a>' for s in LANDING_SLUGS if s != slug)

    first_label = "First action today" if sd else "First action before you cancel or outgrow it"
    body = f"""
<section class="dark hero" aria-labelledby="hero-h">
  <div class="wrap hero-grid">
    <div>
      <nav class="crumbs" aria-label="Breadcrumb"><ol><li><a href="/">Home</a></li><li><a href="/#guides">Escape guides</a></li><li aria-current="page">{a(name)}</li></ol></nav>
      <div class="status-line">{badge}</div>
      <h1 id="hero-h">{t(L['h1'])}</h1>
      <p class="answer" data-answer-first>{t(L['lead'])}</p>
      <div class="first{first_cls}"><p class="tele-k {'trap' if sd else 'safe'}">{first_label}</p><p>{t(b['escape_steps'][0])}</p></div>
      <div class="cta-row"><a class="btn btn-amber" href="{STRIPE}">Get My {PRICE} {a(name)} Escape Plan &rarr;</a><a class="btn btn-ghost" href="#q1">Read the 7 plain answers</a></div>
      <ul class="proof"><li>24-hour async PDF</li><li>Flat {PRICE}, one-time</li><li>Verified {short_date(b['verified_date'])}</li></ul>
    </div>
    {panel}
  </div>
</section>

<section class="section" id="matrix" aria-labelledby="mx-h">
  <div class="wrap">
    <div class="section-head"><p class="eyebrow">Trapped-asset map</p><h2 id="mx-h">{t(f"What you keep vs. what stays trapped on {name}")}</h2><p class="lede">{t(b['verdict'])}</p></div>
    <div class="matrix"><div class="mx keep"><h3>What You Keep</h3><ul>{keep}</ul></div><div class="mx trap"><h3>What Stays Trapped</h3><ul>{trap}</ul></div></div>
  </div>
</section>

<section class="section section-alt" id="first-steps" aria-labelledby="fs-h">
  <div class="wrap two">
    <div>
      <p class="eyebrow eyebrow-amber">What to do first today</p><h2 id="fs-h">{t(f"Your {name} extraction order")}</h2>
      <ol class="olist">{steps}</ol>
    </div>
    <div>
      <p class="eyebrow">Cutover sequence</p><h2>{t("DNS, email, auth & payments")}</h2>
      <ol class="olist">{cut}</ol>
    </div>
  </div>
</section>

<section class="section" id="stack" aria-labelledby="st-h">
  <div class="wrap two">
    <div class="stack">
      <p class="eyebrow">Recommended owned target stack</p>
      <h2 id="st-h" style="font-size:1.4rem">{t(f"Where {name} apps should land")}</h2>
      <p class="route">{a(name.upper())} &rarr; {a(st['label'].upper())}</p>
      <p>{t(f"Benchmark: {st['bench_name']}, graded {st['bench_grade']} ({st['bench_score']}/100) in our lock-in dataset.")}</p>
      <p style="margin:0">{t(COST_HONESTY)}</p>
    </div>
    <div>
      <p class="eyebrow">Official sources</p><h2 style="font-size:1.4rem">{t(f"Verified {long_date(b['verified_date'])}")}</h2>
      <ul class="sources">{srcs}</ul>
    </div>
  </div>
</section>

<section class="cta-band dark" aria-labelledby="cta-h">
  <div class="wrap cta-band-in">
    <div><h2 id="cta-h">{t(f"Get a written {name} Escape Plan within 24 hours.")}</h2><p>{t("Trapped-Asset Risk Map, Ordered Extraction Checklist, DNS, Email, Auth & Payment Cutover Sequence, and Recommended A-Rated Target Stack, for your exact setup.")}  <span class="price-tag">{PRICE}</span> flat.</p></div>
    <a class="btn btn-amber" href="{STRIPE}">Get My {PRICE} Escape Plan &rarr;</a>
  </div>
</section>
{faq_html(qa, f"{name}: the 7 buyer questions, answered plainly", f"Direct answers first, built from our verified {name} teardown.")}
{escalation_strip()}
<section class="section section-alt" aria-labelledby="ot-h" style="padding:40px 0">
  <div class="wrap"><h2 id="ot-h" style="font-size:1.2rem">Other escape guides</h2><div class="others">{others}</div>
  <h2 style="font-size:1.2rem;margin-top:24px">Urgent questions</h2><div class="others"><a class="btn btn-line btn-sm" href="/export-your-code/">Export your code</a><a class="btn btn-line btn-sm" href="/move-your-database/">Move your database</a><a class="btn btn-line btn-sm" href="/keep-your-domain/">Keep your domain</a></div></div>
</section>
"""
    blocks = [
        org_ld(),
        webpage_ld(path, L["title"], L["desc"]),
        breadcrumb_ld([("Home", "/"), (f"{name} Escape Guide", path)]),
        faq_jsonld(qa, SITE + path),
    ]
    return page(path, L["title"], L["desc"], body, blocks, current=path)


# --------------------------------------------------------------------------- confirmed

def build_confirmed() -> str:
    tpl_lines = ["Subject: Escape Plan Intake", "",
                 "1. Current Platform: ",
                 "2. App URL or GitHub Repo: ",
                 "3. Hard Deadline: ",
                 "4. Auth / Database / Payments setup: ",
                 "", "Name on Stripe receipt: "]
    tpl = "\n".join(tpl_lines)
    from urllib.parse import quote
    mail_body = "\n".join(tpl_lines[2:])
    mailto = f"mailto:{EMAIL}?subject={quote('Escape Plan Intake')}&body={quote(mail_body)}"
    items = "".join(f"<li><strong>{t(h)}</strong>{t(p)}</li>" for h, p in INTAKE)
    body = f"""
<section class="ok-hero" aria-labelledby="ok-h">
  <div class="wrap">
    <p class="ok-badge"><span aria-hidden="true">&#10003;</span> PAYMENT RECEIVED</p>
    <h1 id="ok-h">{t("Payment Received.  Start Your 24-Hour Clock.")}</h1>
    <p class="answer" style="color:#D1FAE5">{t(f"Your 24 hours start when we receive your 4 intake details at {EMAIL}.  Send them now and your serialized Emergency Escape Plan PDF arrives by email within 24 hours.")}</p>
  </div>
</section>
<section class="section" aria-labelledby="in-h">
  <div class="wrap two">
    <div>
      <p class="eyebrow">Async intake</p><h2 id="in-h">Email these 4 details</h2>
      <ol class="intake">{items}</ol>
    </div>
    <div>
      <p class="eyebrow">Intake template</p><h2>Copy, fill, send</h2>
      <pre class="tpl" id="tpl">{html.escape(tpl)}</pre>
      <div class="btn-row"><button class="btn btn-em" type="button" id="copy-tpl">Copy Intake Template</button><a class="btn btn-amber" href="{a(mailto)}">Email {EMAIL} &rarr;</a><span class="copied" id="copied" aria-live="polite"></span></div>
      <p style="margin-top:16px;font-size:.93rem">{t("Use the same email address as your Stripe receipt so we can match your order.  No calls, no meetings.")}</p>
    </div>
  </div>
</section>
{escalation_strip()}
"""
    title = "Payment Received: Start Your 24-Hour Clock | BuilderEscape"
    desc = "Payment received.  Email your 4 intake details to start your 24-hour Emergency Escape Plan."
    return page("/confirmed/", title, desc, body, [org_ld(), webpage_ld("/confirmed/", title, desc)],
                robots="noindex, nofollow")


def build_404() -> str:
    cards = []
    for s in LANDING_SLUGS:
        b = BUILDERS[s]
        if is_shutdown(b):
            meta = f'<span class="g-meta u">SHUTDOWN &middot; {short_date(b["shutdown_date"]).upper()}</span>'
            go = "Cutoff date + first step &rarr;"
        else:
            meta = f'<span class="g-meta s">ACTIVE &middot; NOT SHUTTING DOWN</span>'
            go = "Portability + ownership &rarr;"
        cards.append(f'<a class="guide" href="/{s}/"><strong>{a(short_name(b))}</strong>{meta}<p>{t(b["summary"])}</p><span class="go">{go}</span></a>')
    body = f"""
<section class="hero" aria-labelledby="nf-h">
  <div class="wrap">
    <p class="eyebrow eyebrow-amber mono">Error 404</p>
    <h1 id="nf-h">This page is not here.</h1>
    <p class="lede">{t("The address may be mistyped, or the page may have moved.  Your escape route is one click away: start at the homepage, or open the guide for your platform.")}</p>
    <div class="btn-row" style="margin:20px 0 0"><a class="btn btn-amber" href="/">Back to the homepage &rarr;</a><a class="btn btn-line" href="{STRIPE}">Get the {PRICE} Escape Plan</a></div>
  </div>
</section>
<section class="section section-alt" aria-labelledby="nf-g">
  <div class="wrap">
    <div class="section-head"><p class="eyebrow">Platform escape guides</p><h2 id="nf-g">Pick your platform</h2></div>
    <div class="nf-guides">{''.join(cards)}</div>
  </div>
</section>
"""
    title = "Page Not Found | BuilderEscape"
    desc = "This page is not here.  Go back to the BuilderEscape homepage or open the Rocket.new, Anything, Bubble, Lovable, or Webflow escape guide."
    return page("/404.html", title, desc, body, [], robots="noindex, nofollow")


# --------------------------------------------------------------------------- write

def build_open() -> str:
    body = """
<section class="hero" aria-labelledby="open-h">
  <div class="wrap">
    <h1 id="open-h">Opening BuilderEscape.</h1>
    <p class="lede"><a href="/?v=3">Open BuilderEscape</a></p>
  </div>
</section>
<script>
(function(){
  var go=function(){location.replace('/');};
  try{fetch('/',{cache:'reload',credentials:'same-origin'}).then(go,go);}catch(e){go();}
  setTimeout(go,4000);
})();
</script>
"""
    return page("/open/", "Opening BuilderEscape", "Opens the BuilderEscape homepage fresh, for browsers that still hold an old saved redirect.", body, [], robots="noindex, nofollow")


def main() -> None:
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir()

    def write(rel: str, content: str) -> None:
        p = DIST / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")

    write("index.html", build_home())
    for s in LANDING_SLUGS:
        write(f"{s}/index.html", build_landing(s))
    for s in TASK_SLUGS:
        write(f"{s}/index.html", build_task(s))
    write("confirmed/index.html", build_confirmed())
    write("404.html", build_404())
    write("open/index.html", build_open())
    write("favicon.svg", FAVICON_SVG)
    shutil.copytree(ROOT / "assets" / "fonts", DIST / "assets" / "fonts", dirs_exist_ok=True)
    (DIST / "sample").mkdir(exist_ok=True)
    for f in sorted((ROOT / "assets" / "sample").iterdir()):
        shutil.copy2(f, DIST / "sample" / f.name)
    llms = ["# BuilderEscape", "", "> Written 24-hour Emergency Escape Plans for apps stuck on closing or lock-in-heavy builders.  The Emergency Escape Plan is " + PRICE + " flat, one-time.", "",
            "Rocket.new closes December 31, 2026.  Anything hosting ends January 4, 2027, and unexported Anything projects are permanently deleted March 4, 2027.  Facts checked " + long_date(TODAY.isoformat()) + ".", "",
            "## Pages", "", f"- [Home]({SITE}/): the {PRICE} Emergency Escape Plan, sample plan, platform checker and buyer FAQ."]
    llms += [f"- [{short_name(BUILDERS[x])} escape guide]({SITE}/{x}/): {BUILDERS[x]['summary']}" for x in LANDING_SLUGS]
    llms += [f"- [{TASKS[x]['h1']}]({SITE}/{x}/)" for x in TASK_SLUGS]
    llms += ["", "## Contact", "", f"- {EMAIL}", ""]
    write("llms.txt", chr(10).join(llms))
    write("_headers", "/assets/fonts/*" + chr(10) + "  Cache-Control: public, max-age=31536000, immutable" + chr(10) + "/sample/*" + chr(10) + "  Cache-Control: public, max-age=86400" + chr(10) + "/open/" + chr(10) + '  Clear-Site-Data: "cache"' + chr(10) + "  Cache-Control: no-store" + chr(10))
    write("og-image.svg", og_image_svg())
    urls = ["/"] + [f"/{s}/" for s in LANDING_SLUGS] + [f"/{s}/" for s in TASK_SLUGS]
    sm = "".join(f"  <url><loc>{SITE}{u}</loc><lastmod>{TODAY.isoformat()}</lastmod></url>\n" for u in urls)
    write("sitemap.xml", f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{sm}</urlset>\n')
    write("robots.txt", f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n")
    n = len(list(DIST.rglob("*")))
    print(f"Built {BRAND} into {DIST.relative_to(ROOT)}/ ({n} paths, today={TODAY.isoformat()})")


if __name__ == "__main__":
    main()
