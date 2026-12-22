#!/usr/bin/env python3
"""Strict verifier for the BuilderEscape static site.

Checks every generated HTML file in dist/ plus committed source files.  Exits
non-zero when any error is found.

Optional:
  --pdf PATH [PATH ...]   also scan PDFs (page count 2-3, no dashes, scope terms)
  BE_PRIVATE_DENYLIST     path to a local, uncommitted text file of private names
                          (one per line) that must never appear in the repo or dist.
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"
sys.path.insert(0, str(ROOT))
import build  # noqa: E402  (shared constants: questions, scope text, config)

CONFIG = build.CONFIG
SITE = build.SITE
STRIPE = build.STRIPE
LANDING = build.LANDING_SLUGS
TASKS = build.TASK_SLUGS
INDEXED = ["/"] + [f"/{s}/" for s in LANDING] + [f"/{s}/" for s in TASKS]
ALL_PAGES = INDEXED + ["/confirmed/", "/open/"]

# Dash characters are spelled as escapes so this file itself stays dash-free.
DASH_CHARS = [chr(0x2014), chr(0x2013)]
DASH_ENTITIES = ["&" + e + ";" for e in ("mdash", "ndash", "#8212", "#8211", "#x2014", "#x2013")]
BANNED_OUTSIDE_SCOPE = re.compile(r"\b(guarantee|guaranteed|warranty|legal advice)\b", re.I)
# Fabrication guards: social proof and invented claims we never make.
FABRICATION = re.compile(
    r"testimonial|aggregateRating|\"review\"|money[- ]back|\b\d[\d,]*\+?\s+(happy\s+)?(customers|clients|founders|apps migrated|businesses)\b"
    r"|trusted by|as seen on|\b5[- ]star|success rate|\b100% (uptime|success)",
    re.I,
)
ALLOWED_PRICES = {"$49.95", "$149", "$1,500", "$50K", "$2M"}
# Public repo hygiene: generic patterns for bylines, company suffixes, addresses, phones.
HYGIENE = [
    (re.compile(r'<meta[^>]+name="author"', re.I), "author meta tag"),
    (re.compile(r"\b(written|posted|authored)\s+by\b|\bbyline\b", re.I), "personal byline"),
    (re.compile(r"\b[A-Z][A-Za-z]+\s+(Inc\.|LLC|L\.L\.C\.|Ltd\.?|GmbH|Corp\.)", re.M), "publisher company name"),
    (re.compile(r"\b\d{2,5}\s+[A-Z][a-z]+\s+(Street|St\.|Avenue|Ave\.?|Road|Rd\.|Boulevard|Blvd|Lane|Drive|Suite)\b"), "street address"),
    (re.compile(r"\(?\b\d{3}\)?[\s.]\d{3}[\s.]\d{4}\b"), "phone number"),
]
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+]+@[A-Za-z0-9.]+\.[a-z]{2,}")
INLINE_TAGS = {"a", "strong", "em", "b", "i", "span", "code", "small", "abbr", "time", "mark", "sup", "sub", "br"}


class Report:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.checks = 0

    def check(self, ok: bool, msg: str) -> bool:
        self.checks += 1
        if not ok:
            self.errors.append(msg)
        return ok


R = Report()


# --------------------------------------------------------------------------- parsing helpers

class Collector(HTMLParser):
    """Collect visible text, links, ids, and JSON-LD blocks from a page."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.text: list[str] = []
        self.links: list[str] = []
        self.ids: set[str] = set()
        self.ld: list[str] = []
        self._skip = 0
        self._ld = False
        self._buf: list[str] = []

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if "id" in d:
            self.ids.add(d["id"])
        if tag in ("a", "link") and d.get("href"):
            self.links.append(d["href"])
        if tag in ("script", "img") and d.get("src"):
            self.links.append(d["src"])
        if tag == "script" and d.get("type") == "application/ld+json":
            self._ld = True
            self._buf = []
        if tag in ("script", "style", "title", "svg", "pre"):
            self._skip += 1
        if tag not in INLINE_TAGS:
            self.text.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "title", "svg", "pre"):
            self._skip = max(0, self._skip - 1)
            if tag == "script" and self._ld:
                self.ld.append("".join(self._buf))
                self._ld = False
        if tag not in INLINE_TAGS:
            self.text.append("\n")

    def handle_data(self, data):
        if self._ld:
            self._buf.append(data)
        elif not self._skip:
            self.text.append(data)


def visible_text(raw: str) -> str:
    c = Collector()
    c.feed(raw)
    return "".join(c.text)


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


def strip_tags(s: str) -> str:
    return re.sub(r"<[^>]+>", "", s)


def path_to_file(p: str) -> Path:
    p = p.split("#")[0].split("?")[0]
    if p.endswith("/"):
        return DIST / p.lstrip("/") / "index.html"
    return DIST / p.lstrip("/")


def scope_split(raw: str) -> tuple[str, str]:
    """Return (html outside scope-terms block, scope-terms block)."""
    m = re.search(r'<div class="scope-terms" id="scope-terms">.*?</div></div>', raw, re.S)
    if not m:
        return raw, ""
    return raw[: m.start()] + raw[m.end():], m.group(0)


# --------------------------------------------------------------------------- checks

def check_dashes(name: str, text: str) -> None:
    for ch in DASH_CHARS:
        R.check(ch not in text, f"{name}: contains dash character U+{ord(ch):04X}")
    for ent in DASH_ENTITIES:
        R.check(ent.lower() not in text.lower(), f"{name}: contains dash entity {ent}")


def check_two_spaces(name: str, text: str) -> None:
    for line in text.split("\n"):
        for m in re.finditer(r"(?<=[a-z0-9)\]%\"'])[.!?] (?=[A-Z])", line):
            ctx = line[max(0, m.start() - 30): m.end() + 20].strip()
            R.check(False, f"{name}: single space after sentence: '...{ctx}...'")


def check_page(url_path: str, titles: dict, descs: dict) -> None:
    f = path_to_file(url_path)
    if not R.check(f.exists(), f"missing page {url_path}"):
        return
    raw = f.read_text(encoding="utf-8")
    name = url_path
    c = Collector()
    c.feed(raw)
    text = "".join(c.text)

    # head / meta
    R.check(raw.lstrip().lower().startswith("<!doctype html>"), f"{name}: missing doctype")
    R.check('<html lang="en">' in raw, f"{name}: missing html lang")
    R.check('name="viewport"' in raw, f"{name}: missing viewport")
    t = re.search(r"<title>(.*?)</title>", raw, re.S)
    d = re.search(r'<meta name="description" content="([^"]+)"', raw)
    if R.check(bool(t), f"{name}: missing <title>"):
        titles.setdefault(t.group(1), []).append(name)
        R.check(10 <= len(html.unescape(t.group(1))) <= 110, f"{name}: title length out of range")
    if R.check(bool(d), f"{name}: missing meta description"):
        descs.setdefault(d.group(1), []).append(name)
        R.check(50 <= len(html.unescape(d.group(1))) <= 200, f"{name}: description length out of range")
    R.check(f'<link rel="canonical" href="{SITE}{url_path}">' in raw, f"{name}: canonical missing or wrong")
    for og in ("og:title", "og:description", "og:url", "og:image", "og:type"):
        R.check(f'property="{og}"' in raw, f"{name}: missing {og}")
    R.check(f'property="og:url" content="{SITE}{url_path}"' in raw, f"{name}: og:url mismatch")
    robots = re.search(r'<meta name="robots" content="([^"]+)"', raw)
    want = "noindex, nofollow" if url_path in ("/confirmed/", "/404.html", "/open/") else "index, follow"
    R.check(bool(robots) and robots.group(1) == want, f"{name}: robots meta should be '{want}'")
    R.check('href="/favicon.svg"' in raw, f"{name}: favicon link missing")
    for fam in ("/assets/fonts/spacegrotesk.woff2", "/assets/fonts/publicsans.woff2"):
        R.check(fam in raw, f"{name}: self-hosted font {fam} not loaded")
    R.check("fonts.googleapis.com" not in raw, f"{name}: third-party Google Fonts request found")

    # dashes, banned words, fabrication, hygiene
    check_dashes(name, raw)
    outside, scope = scope_split(raw)
    R.check(bool(scope), f"{name}: scope-terms block missing")
    R.check(raw.count('class="scope-terms"') == 1, f"{name}: scope-terms block must appear exactly once")
    if scope:
        R.check(norm(strip_tags(scope)).startswith(norm(build.SCOPE_TERMS)), f"{name}: scope-terms text is not the exact notice")
        tail = raw[raw.index('<div class="scope-terms"'):]
        tail = re.sub(r"<script>.*?</script>", "", tail, flags=re.S)
        tail_text = norm(strip_tags(tail))
        R.check(tail_text.startswith(norm(build.SCOPE_TERMS)) and len(tail_text) - len(norm(build.SCOPE_TERMS)) < 40,
                f"{name}: content found after scope-terms (must sit at the very bottom)")
        R.check(raw.index('class="scope-terms"') > raw.index("</main>"), f"{name}: scope-terms must come after main content")
    for m in BANNED_OUTSIDE_SCOPE.finditer(outside):
        R.check(False, f"{name}: banned word '{m.group(0)}' outside scope-terms")
    for m in FABRICATION.finditer(raw):
        R.check(False, f"{name}: fabricated-claim pattern '{m.group(0)}'")
    for m in re.finditer(r"\$\d[\d,]*(?:\.\d+)?[KM]?", html.unescape(text)):
        R.check(m.group(0) in ALLOWED_PRICES, f"{name}: unverified price '{m.group(0)}' in visible copy")
    for rx, label in HYGIENE:
        m = rx.search(text)
        R.check(not m, f"{name}: hygiene violation ({label}): '{m.group(0) if m else ''}'")
    for m in EMAIL_RE.finditer(raw):
        R.check(m.group(0) == build.EMAIL, f"{name}: unexpected email address '{m.group(0)}'")

    # two-space sentences
    check_two_spaces(name, html.unescape(text))

    # links
    for href in c.links:
        if href.startswith(("mailto:", "tel:")):
            continue
        if href.startswith("#"):
            R.check(href[1:] in c.ids, f"{name}: broken in-page anchor {href}")
            continue
        u = urlparse(href)
        if u.scheme in ("http", "https"):
            if "buy.stripe.com" in u.netloc:
                R.check(href == STRIPE, f"{name}: wrong Stripe URL {href}")
            if u.netloc == urlparse(SITE).netloc:
                href = u.path + (f"#{u.fragment}" if u.fragment else "")
            else:
                continue
        if href.startswith("/"):
            target = path_to_file(href)
            if R.check(target.exists(), f"{name}: broken internal link {href}") and "#" in href and target.suffix == ".html":
                frag = href.split("#", 1)[1]
                tc = Collector()
                tc.feed(target.read_text(encoding="utf-8"))
                R.check(frag in tc.ids, f"{name}: broken anchor {href}")
        else:
            R.check(False, f"{name}: relative link not allowed {href}")

    # JSON-LD
    types = []
    faq = None
    for block in c.ld:
        try:
            obj = json.loads(block)
        except json.JSONDecodeError as e:
            R.check(False, f"{name}: invalid JSON-LD ({e})")
            continue
        R.check(obj.get("@context") == "https://schema.org", f"{name}: JSON-LD missing schema.org context")
        types.append(obj.get("@type"))
        if obj.get("@type") == "FAQPage":
            faq = obj

    # Stripe
    if url_path in INDEXED:
        R.check(STRIPE in raw, f"{name}: exact Stripe URL missing")
        R.check("Get My $49.95" in html.unescape(raw), f"{name}: primary $49.95 CTA copy missing")

    # FAQ parity + required questions
    vq = [norm(strip_tags(x)) for x in re.findall(r'<span class="faq-q-text">(.*?)</span>', raw, re.S)]
    va = [norm(strip_tags(x)) for x in re.findall(r'<p class="faq-a">(.*?)</p>', raw, re.S)]
    if url_path in INDEXED and url_path not in [f"/{x}/" for x in TASKS]:
        R.check(vq == [norm(q) for q in build.QUESTIONS], f"{name}: visible FAQ must use the 7 exact buyer questions in order")
        if R.check(faq is not None, f"{name}: FAQPage JSON-LD missing"):
            sq = [norm(e["name"]) for e in faq["mainEntity"]]
            sa = [norm(e["acceptedAnswer"]["text"]) for e in faq["mainEntity"]]
            R.check(sq == vq, f"{name}: FAQPage questions do not match visible FAQ")
            for i, (x, y) in enumerate(zip(sa, va), 1):
                R.check(x == y, f"{name}: FAQPage answer Q{i} does not match visible FAQ text")
            R.check(len(sa) == len(va) == 7, f"{name}: FAQ answer count mismatch")
    if url_path in [f"/{s}/" for s in LANDING]:
        for need in ("WebPage", "BreadcrumbList", "FAQPage"):
            R.check(need in types, f"{name}: JSON-LD {need} missing")

    return raw, text


def check_home(raw: str, text: str) -> None:
    n = "/"
    t = norm(text)
    R.check(raw.count('data-buyer="') == 4, f"{n}: need exactly 4 buyer cards")
    R.check("Which situation are you in?" in t, f"{n}: buyer selector heading missing")
    R.check(raw.index('id="situation"') < raw.index('id="timeline"'), f"{n}: buyer selector must sit right below the hero")
    for slug in CONFIG["featured_checker_slugs"]:
        R.check(f'data-slug="{slug}"' in raw and f'<option value="{slug}"' in raw, f"{n}: checker missing platform {slug}")
    R.check(raw.count('class="pill"') == 12, f"{n}: checker must have 12 pills")
    for stage in ("Hour 00", "Freeze and snapshot", "Hour 06", "Extract and verify", "Hour 18", "Auth, email and DNS", "Hour 24", "Owned stack live"):
        R.check(stage in raw, f"{n}: timeline stage '{stage}' missing")
        R.check(stage in raw, f"{n}: timeline stage '{stage}' missing")
    R.check('id="whats-inside"' in raw and '/sample/sample-plan-p1.webp' in raw and '/sample/sample-plan-p2.webp' in raw, f"{n}: sample plan pages missing")
    R.check('/sample/sample-plan-p1-top.webp' in raw[raw.index('<section class="hero home-hero"'):raw.index('</section>', raw.index('<section class="hero home-hero"'))], f"{n}: hero must show the sample plan")
    R.check(raw.index('id="whats-inside"') < raw.index('id="checker"'), f"{n}: the plan and sample must come before the checker")
    R.check("Your builder closes in" in t and "Your app does not have to die with it." in t, f"{n}: hero headline missing")
    R.check("No discovery calls.  No agency retainer." in html.unescape("".join(text)), f"{n}: hero subhead missing")
    for p in ("within 24 hours of receiving your 4 intake details", "flat, one-time"):
        R.check(p in t, f"{n}: proof strip item '{p}' missing")
    R.check(build.AUDIT in raw and build.PROS in raw, f"{n}: LockInIndex escalation links missing")
    R.check(build.EMAIL in raw, f"{n}: intake email missing")
    R.check(re.search(r'data-cd-days="2026-12-31T23:59:59Z"', raw) and re.search(r'data-cd-days="2027-01-04T23:59:59Z"', raw),
            f"{n}: urgency strip countdown targets missing")


def check_landing(slug: str, raw: str, text: str) -> None:
    n = f"/{slug}/"
    b = build.BUILDERS[slug]
    hero = re.search(r'<section class="dark hero".*?</section>', raw, re.S)
    hero_t = norm(strip_tags(hero.group(0))) if hero else ""
    step1 = norm(build.two_space(b["escape_steps"][0]))
    R.check(step1 in hero_t, f"{n}: hero must show Step 1 from builders.json")
    for item in b["what_you_keep"] + b["what_stays_trapped"]:
        R.check(norm(item) in norm(html.unescape(text)), f"{n}: matrix item missing: {item}")
    for s in b["sources"]:
        R.check(html.escape(s["url"]) in raw or s["url"] in raw, f"{n}: source link missing {s['url']}")
    R.check(build.AUDIT in raw and build.PROS in raw, f"{n}: escalation strip missing")
    first_answer = norm(re.findall(r'<p class="faq-a">(.*?)</p>', raw, re.S)[0])
    if build.is_shutdown(b):
        R.check(build.long_date(b["shutdown_date"]) in hero_t or build.short_date(b["shutdown_date"]) in hero_t,
                f"{n}: hero must lead with exact cutoff date")
        R.check("data-cd=" in hero.group(0), f"{n}: live countdown missing")
        R.check(first_answer.startswith("Yes."), f"{n}: Q1 must answer Yes first")
        R.check("SHUTDOWN WATCH" in hero_t, f"{n}: shutdown badge missing")
    else:
        R.check("not shutting down" in hero_t.lower(), f"{n}: hero must state platform is NOT shutting down")
        R.check("SHUTDOWN WATCH" not in hero_t and "data-cd=" not in hero.group(0), f"{n}: active platform must not show shutdown telemetry")
        R.check(first_answer.startswith("No."), f"{n}: Q1 must answer No first")
        lead = norm(re.search(r'data-answer-first>(.*?)</p>', hero.group(0), re.S).group(1))
        R.check(lead.startswith(f"{build.short_name(b)} is active"), f"{n}: lead must open with portability and ownership")
    if slug == "anything":
        for dt in ("DEC 11, 2026", "JAN 4, 2027", "MAR 4, 2027", "anything.com/migrate"):
            R.check(dt in hero_t, f"{n}: hero missing {dt}")


def check_confirmed(raw: str, text: str) -> None:
    n = "/confirmed/"
    t = norm(html.unescape(text))
    R.check("Payment Received.  Start Your 24-Hour Clock." in html.unescape(text), f"{n}: header copy missing")
    for h, _ in build.INTAKE:
        R.check(h in t, f"{n}: intake item '{h}' missing")
    R.check('id="copy-tpl"' in raw and "Copy Intake Template" in t, f"{n}: copy template button missing")
    R.check(f"mailto:{build.EMAIL}" in raw, f"{n}: mailto button missing")
    R.check(build.AUDIT in raw and build.PROS in raw, f"{n}: escalation strip missing")


def check_404() -> None:
    n = "/404.html"
    f = DIST / "404.html"
    if not R.check(f.exists(), "dist/404.html missing (Cloudflare Pages needs it to return HTTP 404)"):
        return
    raw = f.read_text(encoding="utf-8")
    check_dashes(n, raw)
    R.check(raw.lstrip().lower().startswith("<!doctype html>"), f"{n}: missing doctype")
    R.check('<meta name="robots" content="noindex, nofollow">' in raw, f"{n}: must be noindex, nofollow")
    R.check("<title>Page Not Found | BuilderEscape</title>" in raw, f"{n}: title missing")
    R.check("This page is not here." in raw, f"{n}: 404 heading missing")
    R.check('class="brand" href="/"' in raw and 'href="/">Back to the homepage' in raw, f"{n}: link to homepage missing")
    for slug in LANDING:
        R.check(f'class="guide" href="/{slug}/"' in raw, f"{n}: link to /{slug}/ guide missing")
    R.check("site-footer" in raw and "scope-terms" in raw, f"{n}: brand footer or scope terms missing")
    R.check(build.BRAND in raw, f"{n}: BuilderEscape brand missing")
    R.check("vetted" not in raw.lower(), f"{n}: contains 'vetted'")
    home = (DIST / "index.html").read_text(encoding="utf-8")
    R.check(raw != home, f"{n}: must not be a copy of the homepage")


def check_honest_pros() -> None:
    files = sorted(DIST.rglob("*.html"))
    for f in files:
        s = f.read_text(encoding="utf-8")
        rel = f"dist/{f.relative_to(DIST)}"
        R.check("vetted" not in s.lower(), f"{rel}: contains 'vetted' (no Migration Pros are listed yet)")
        if "LOCKININDEX MIGRATION PROS" in s:
            R.check("free triage request" in s, f"{rel}: LockInIndex pros link without free triage request wording")
    for src in ("build.py", "fulfill_escape.py", "FULFILLMENT_PLAYBOOK.md", "BUILD_SPEC.md"):
        p = ROOT / src
        if p.exists():
            R.check("vetted" not in p.read_text(encoding="utf-8").lower(), f"{src}: contains 'vetted'")


def check_assets() -> None:
    sm = DIST / "sitemap.xml"
    if R.check(sm.exists(), "sitemap.xml missing"):
        locs = re.findall(r"<loc>(.*?)</loc>", sm.read_text())
        R.check(sorted(locs) == sorted(SITE + p for p in INDEXED), f"sitemap.xml must list exactly the 6 indexable URLs, got {len(locs)}")
        R.check(not any("confirmed" in l for l in locs), "sitemap.xml must exclude /confirmed/")
        R.check(not any("404" in l for l in locs), "sitemap.xml must exclude 404.html")
    rb = DIST / "robots.txt"
    if R.check(rb.exists(), "robots.txt missing"):
        R.check(f"Sitemap: {SITE}/sitemap.xml" in rb.read_text(), "robots.txt missing Sitemap line")
    for svg in ("favicon.svg", "og-image.svg"):
        p = DIST / svg
        if R.check(p.exists(), f"{svg} missing"):
            s = p.read_text()
            R.check(s.lstrip().startswith("<svg") and s.rstrip().endswith("</svg>"), f"{svg} is not a valid svg")
            check_dashes(svg, s)


def check_sources(deny: list[str]) -> None:
    tracked = []
    try:
        out = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"], cwd=ROOT,
                             capture_output=True, text=True, check=True).stdout.split("\n")
        tracked = [ROOT / p for p in out if p]
    except (subprocess.CalledProcessError, FileNotFoundError):
        tracked = [p for p in ROOT.rglob("*") if p.is_file() and ".git" not in p.parts and "dist" not in p.parts]
    for p in tracked:
        if not p.exists() or p.suffix.lower() in (".pdf", ".png", ".jpg"):
            continue
        s = p.read_text(encoding="utf-8", errors="ignore")
        rel = str(p.relative_to(ROOT))
        if p.suffix.lower() == ".md":
            # Inline code spans render literally, so documented entity names are allowed there.
            for ch in DASH_CHARS:
                R.check(ch not in s, f"{rel}: contains dash character U+{ord(ch):04X}")
            check_dashes(rel, re.sub(r"`[^`\n]*`", "", s))
        else:
            check_dashes(rel, s)
        for name in deny:
            R.check(name.lower() not in s.lower(), f"{rel}: contains a private denylisted name")
    gi = ROOT / ".gitignore"
    if R.check(gi.exists(), ".gitignore missing"):
        g = gi.read_text()
        for pat in ("dist/", "__pycache__/", "*.pyc"):
            R.check(pat in g, f".gitignore missing {pat}")
    for need in ("build.py", "verify.py", "fulfill_escape.py", "FULFILLMENT_PLAYBOOK.md", "README.md"):
        R.check((ROOT / need).exists(), f"{need} missing")


def check_dist_denylist(deny: list[str]) -> None:
    for p in DIST.rglob("*"):
        if p.is_file():
            s = p.read_text(encoding="utf-8", errors="ignore").lower()
            for name in deny:
                R.check(name.lower() not in s, f"dist/{p.relative_to(DIST)}: contains a private denylisted name")


def check_pdf(path: Path) -> None:
    if not R.check(path.exists(), f"PDF missing: {path}"):
        return
    if not (shutil.which("pdftotext") and shutil.which("pdfinfo")):
        R.check(False, "pdftotext/pdfinfo (poppler-utils) required for --pdf checks")
        return
    info = subprocess.run(["pdfinfo", str(path)], capture_output=True, text=True).stdout
    pages = int(re.search(r"Pages:\s+(\d+)", info).group(1))
    R.check(2 <= pages <= 3, f"{path.name}: PDF must be 2 to 3 pages, got {pages}")
    txt = subprocess.run(["pdftotext", "-layout", str(path), "-"], capture_output=True, text=True).stdout
    check_dashes(path.name, txt)
    R.check(re.search(r"BE-\d{4}-\d{4}", txt) is not None, f"{path.name}: serial ID BE-YYYY-XXXX missing")
    last = txt.split("\f")[pages - 1] if "\f" in txt else txt
    R.check("Scope & Terms:" in last and "capped at the $49.95 fee paid" in norm(last), f"{path.name}: Scope & Terms must be on the last page")
    for m in BANNED_OUTSIDE_SCOPE.finditer(txt.split("Scope & Terms:")[0]):
        R.check(False, f"{path.name}: banned word '{m.group(0)}' outside scope terms")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pdf", nargs="*", default=[], help="PDF files to verify")
    args = ap.parse_args()

    deny: list[str] = []
    dl = os.environ.get("BE_PRIVATE_DENYLIST")
    if dl and Path(dl).exists():
        deny = [x.strip() for x in Path(dl).read_text().splitlines() if x.strip() and not x.startswith("#")]

    if not DIST.exists():
        print("dist/ not found.  Run: python3 build.py")
        return 1

    titles: dict = {}
    descs: dict = {}
    pages = {}
    for p in ALL_PAGES:
        res = check_page(p, titles, descs)
        if res:
            pages[p] = res
    for t, where in titles.items():
        R.check(len(where) == 1, f"duplicate <title> on {where}")
    for d, where in descs.items():
        R.check(len(where) == 1, f"duplicate meta description on {where}")
    html_files = sorted(str(p.relative_to(DIST)) for p in DIST.rglob("*.html"))
    expected = sorted([p.lstrip("/") + "index.html" for p in ALL_PAGES] + ["404.html"])
    R.check(html_files == expected, f"unexpected HTML files in dist: {html_files}")

    if "/" in pages:
        check_home(*pages["/"])
    for s in LANDING:
        if f"/{s}/" in pages:
            check_landing(s, *pages[f"/{s}/"])
    if "/confirmed/" in pages:
        check_confirmed(*pages["/confirmed/"])
    check_404()
    check_honest_pros()
    check_assets()
    check_sources(deny)
    check_dist_denylist(deny)
    for pdf in args.pdf:
        check_pdf(Path(pdf))

    if R.errors:
        print(f"verify.py: {len(R.errors)} error(s) across {R.checks} checks\n")
        for e in R.errors:
            print(f"  ERROR  {e}")
        return 1
    print(f"verify.py: 0 errors ({R.checks} checks, {len(pages)} pages{', ' + str(len(args.pdf)) + ' PDF(s)' if args.pdf else ''})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
