# BuilderEscape

Static storefront for **BuilderEscape.com**: a flat $49.95 written Emergency Escape Plan for apps on builders that are shutting down (Rocket.new, Anything) or that carry heavy lock-in (Bubble, Lovable, Webflow, and more).  Bigger cases route to LockInIndex Exit Audits and Migration Pros.

Everything is zero-dependency Python except PDF rendering, which uses Playwright.

## Quick start

```bash
python3 build.py      # writes the full site to dist/
python3 verify.py     # strict checks, exits non-zero on any error
```

Preview locally:

```bash
python3 -m http.server 8000 --directory dist
```

## Files

| Path | Purpose |
| --- | --- |
| `data/builders.json` | Verified platform dataset: status, shutdown dates, grades, what you keep, what stays trapped, escape steps, sources. |
| `data/config.json` | Brand, offer, Stripe payment link, escalation URLs, checker and landing page slugs. |
| `build.py` | Static generator: homepage, 5 platform guides, `/confirmed/`, sitemap, robots, favicon, OG image. |
| `verify.py` | Strict verifier (see below). |
| `fulfill_escape.py` | Generates the serialized 2-to-3 page PDF Emergency Escape Plan. |
| `FULFILLMENT_PLAYBOOK.md` | The 10-minute async fulfillment workflow. |
| `BUILD_SPEC.md` | The v1 build specification. |

## Pages

- `/` homepage: urgency strip, hero with the Instant Platform Escape Checker (12 platforms), "Which situation are you in?" buyer selector, 24-Hour Escape Timeline, what you get, how it works, guides grid, 7-question FAQ, LockInIndex escalation.
- `/rocket-new/`, `/anything/`: shutdown guides that lead with exact cutoff dates, a live countdown, and the first action today.
- `/bubble/`, `/lovable/`, `/webflow/`: portability and ownership guides that state plainly the platform is active and not shutting down.
- `/confirmed/`: post-payment intake page (`noindex, nofollow`, excluded from the sitemap).

Countdown copy is anchored to December 21, 2026.  Override with `BE_TODAY=YYYY-MM-DD python3 build.py`.  Client-side JS updates the live days, hours, and minutes.

## What verify.py checks

- Every page: title, description, canonical, Open Graph, robots meta, viewport, fonts, favicon, unique titles and descriptions.
- Zero em or en dashes (characters and HTML entities) in `dist/` and every committed source file.
- Two spaces after sentences in visible copy.
- The exact Scope & Terms notice, once per page, at the very bottom.
- Banned words (`guarantee`, `guaranteed`, `warranty`, `legal advice`) outside the Scope & Terms block.
- Fabrication guards: no testimonials, ratings, customer counts, or unverified prices.
- Repo hygiene: no author tags, bylines, company suffixes, street addresses, phone numbers, or unexpected emails.  For private names, point `BE_PRIVATE_DENYLIST` at a local, uncommitted file with one name per line.
- JSON-LD validity, `FAQPage` parity with the visible FAQ (word for word), and the 7 exact buyer questions.
- Internal links and anchors, the exact Stripe URL on `/` and all 5 guides, sitemap (6 URLs, no `/confirmed/`), robots.txt.
- Page-specific rules: shutdown pages lead with the cutoff date and countdown; active pages say "not shutting down" and show no shutdown telemetry.
- Optional PDF checks: `python3 verify.py --pdf /tmp/sample-escape-plan.pdf` (2 to 3 pages, serial, no dashes, Scope & Terms on the last page; needs poppler-utils).

## Fulfillment

```bash
pip install playwright && python3 -m playwright install chromium
python3 fulfill_escape.py --builder rocket-new --client "Acme App" \
  --url "https://acme.rocket.new" --deadline "2026-12-31" \
  --notes "Custom domain on Cloudflare, Supabase auth, Stripe checkout" \
  --out /tmp/sample-escape-plan.pdf
```

See `FULFILLMENT_PLAYBOOK.md` for the full workflow.

## Deploy

`dist/` is plain static files.  Deploy it to any static host (for example Cloudflare Pages with build command `python3 build.py` and output directory `dist`).  Set the Stripe payment link's post-payment redirect to `https://builderescape.com/confirmed/`.
