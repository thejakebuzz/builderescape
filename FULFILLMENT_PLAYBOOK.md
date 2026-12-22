# BuilderEscape Fulfillment Playbook

The exact 10-minute async workflow for delivering a $49.95 Emergency Escape Plan.  The promise on the site is: a custom, serialized 2-to-3 page PDF delivered by email within 24 hours of receiving the buyer's 4 intake details.  Never promise more than that.

## One-time setup

```bash
pip install playwright
python3 -m playwright install chromium
```

Optional for checking PDFs: poppler-utils (`pdfinfo`, `pdftotext`).

## The 10-minute workflow

**Minute 0 to 1: Match the order.**
1. A Stripe payment notification arrives for the Emergency Escape Plan.
2. Find the buyer's intake email at inquiries@builderescape.com (same address as the Stripe receipt).
3. The 24-hour clock starts when the intake email arrives, not at payment.

**Minute 1 to 3: Confirm the 4 intake details.**
| Intake item | Maps to |
| --- | --- |
| Current Platform | `--builder` (slug from `data/builders.json`, for example `rocket-new`, `anything`, `bubble`, `lovable`, `webflow`, `replit`, `base44`, `wix`, `framer`, `glide`, `squarespace`, `shopify`) |
| App URL or GitHub Repo | `--url` |
| Hard Deadline | `--deadline` (YYYY-MM-DD) |
| Auth, Database & Payments setup | `--notes` (keep it to one short line) |

The buyer's name or company goes in `--client`.  If any item is missing, reply once asking for it and note that the 24-hour clock starts when all 4 arrive.

**Minute 3 to 5: Triage scope.**
Route instead of fulfilling (and refund through Stripe if the buyer prefers) when the case is clearly bigger than a checklist:
- Micro-SaaS acquisition or sale in the $50K to $2M range, or complex live revenue apps: LockInIndex Exit Audits, https://lockinindex.com/audit/ ($149 Carve-Out Report or $1,500 Acquisition & SMB Exit Blueprint).
- Buyer wants hands-on help with the move: they can send a free triage request at LockInIndex Migration Pros, https://lockinindex.com/pros/.  Never promise a match, timing, or availability; no pros are listed there yet.

**Minute 5 to 7: Generate the PDF.**
```bash
python3 fulfill_escape.py --builder rocket-new --client "Acme App" \
  --url "https://acme.rocket.new" --deadline "2026-12-31" \
  --notes "Custom domain on Cloudflare, Supabase auth, Stripe checkout" \
  --out ~/escape-plans/acme-app.pdf
```
- The serial (`BE-YYYY-XXXX`) is assigned automatically from the local ledger at `.fulfillment/ledger.csv` (gitignored because it holds client names).  Use `--serial` only to reissue an existing plan.
- Notes mentioning Cloudflare, Supabase, OAuth, Stripe, or email add tailored cutover callouts.
- The script exits with code 2 and a warning if the PDF is not 2 to 3 pages.  Shorten `--notes` and rerun.

**Minute 7 to 9: Quality check.**
```bash
python3 verify.py --pdf ~/escape-plans/acme-app.pdf
```
Then open the PDF and confirm:
- Client, URL, deadline, and platform are correct.
- Platform facts match `data/builders.json` and its `verified_date` is current.  If a platform announcement changed since then, update `data/builders.json` first, rebuild, and regenerate.
- If the stated deadline is after the platform cutoff, the Bottom Line flags it.
- Scope & Terms sits on the last page.

**Minute 9 to 10: Deliver.**
Reply to the intake email with the PDF attached.

> Subject: Your Emergency Escape Plan (BE-2026-XXXX)
>
> Your Emergency Escape Plan is attached.  Start with Step 1 today, before you touch DNS or cancel billing.  If your case turns out bigger than a checklist, LockInIndex Exit Audits (lockinindex.com/audit/) are the next step, and for hands-on help you can send a free triage request at LockInIndex Migration Pros (lockinindex.com/pros/).

## Rules

- Never add prices, timelines, costs, or claims that are not in `data/builders.json` or the published offer.
- Hosting cost and rebuild effort depend on the buyer's app size, traffic, and stack.  Say so; do not estimate.
- No zero-downtime or data-preservation promises in emails.  The Scope & Terms notice in the PDF is the only place those topics appear.
- Keep client data out of the repository.  The ledger and generated PDFs stay local.
