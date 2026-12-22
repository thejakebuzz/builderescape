# BuilderEscape.com v1 Build Specification

Build **BuilderEscape.com** (`https://builderescape.com/`) as a genuinely special, professional, razor-sharp, conversion-first **$49.95 Emergency Escape Plan** storefront built around real buyers and the exact questions they ask, funneling deeper carve-outs and acquisitions into `https://lockinindex.com/audit/` and `https://lockinindex.com/pros/`.

## Core Architecture
- Zero-dependency Python static site generator: `build.py` reads `data/builders.json` and `data/config.json` and writes the complete static site to `dist/`.
- Strict automated verification script: `verify.py` checks every generated HTML file, JSON-LD block, FAQ schema parity with visible FAQ text, internal links, dashes, meta/robots, sitemap, and Stripe URL.
- Automated PDF fulfillment script: `fulfill_escape.py` generates a serialized 2-to-3 page executive PDF (`BE-2026-XXXX`) using Python Playwright headless Chromium, plus `FULFILLMENT_PLAYBOOK.md`.
- All facts about every platform (shutdown dates, scores, grades, what_you_keep, what_stays_trapped, escape_steps, sources) MUST come directly from `data/builders.json`.  Never fabricate platform facts, dates, prices, testimonials, customer counts, or success claims.
- Where a cost or timeline is not verified (such as new hosting cost or rebuild effort), state plainly that it depends on your app size, traffic, and stack and must be checked against your current plan.
- Today's date for countdown copy: December 21, 2026 (Rocket.new closes Dec 31, 2026 = 10 days left; Anything hosting ends Jan 4, 2027 = 14 days left).  Include lightweight client-side JS that computes live days/hours remaining from `2026-12-31T23:59:59Z` and `2027-01-04T23:59:59Z` while keeping crisp SSR fallback numbers in HTML.

## Target Buyers (Homepage Must Let Each Recognize Their Situation Immediately)
Every section and navigation cue must serve these 4 real buyers:
1. **Founder with a live app on Rocket.new or Anything facing a shutdown date** (needs exact cutoff date, first step today, and fast checkout).
2. **Non-technical owner unsure what they actually own** (needs plain-English breakdown of code, database, files, and user logins).
3. **Small business that depends on one of these apps** (needs to know if customers will notice, plus what happens to domain, email, and Stripe/payments).
4. **Freelancer or agency moving a client's app** (needs a clean technical checklist, trapped-asset map, and escalation path for complex builds).

Include a sharp, scannable **"Which situation are you in?"** 4-card buyer selector band near the top of the homepage (right below the hero) so any of these 4 buyers instantly recognizes themselves and clicks straight to the right guide, interactive checker, or $49.95 checkout.

## 7 Buyer Questions (Answer Plainly, Answer-First, In Buyer Words)
Every relevant page MUST answer these 7 questions plainly, with the direct answer in the first sentence, and visible FAQ sections MUST use these exact buyer questions with `FAQPage` JSON-LD schema matching the visible FAQ text word-for-word:
1. **Will my app go down, and on what exact date?**
   - Shutdown pages (`/rocket-new/`, `/anything/`): lead immediately in the hero with the exact verified shutdown/hosting cutoff date and first action today.
   - Non-shutdown pages (`/bubble/`, `/lovable/`, `/webflow/`): state clearly that the platform is active and NOT shutting down, and lead with portability, ownership, and what breaks when you cancel or outgrow it.
2. **Can I get my code, database, files, and user logins/passwords out? What cannot be exported?**
   - Answer directly from `what_you_keep` and `what_stays_trapped` in `data/builders.json` (including password-hash and hosted-file traps where applicable).
3. **Will my customers notice? What happens to my domain, email, and payments/subscriptions?**
   - Answer plainly: DNS cutover with lowered TTL minimizes interruption, email (MX/SPF/DKIM) stays separate when handled properly, and Stripe/payment webhooks plus OAuth callbacks must be re-pointed before switching off the old host.  No zero-downtime guarantee.
4. **Where should I move, what will it likely cost, and can I do it without a developer?**
   - Name the recommended owned target stack from `data/builders.json` (e.g., GitHub + Cloudflare Pages or Vercel + Supabase).  State honestly that ongoing hosting cost depends on traffic, database size, and usage tiers (many small apps start on low-cost or free tiers, while larger apps need paid plans, so check current provider pricing).  State honestly whether a non-developer can do it: static/GitHub-synced apps can often be moved with a clear step-by-step plan, while proprietary platforms like Bubble require a rebuild or developer help.
5. **What do I do first today?**
   - Give the exact Step 1 from `escape_steps` in `data/builders.json` right away (e.g., sync to GitHub + download local ZIP/DB backup before touching DNS or canceling billing).
6. **What exactly do I get for $49.95, when, and why pay instead of using a free guide or ChatGPT?**
   - Promise ONLY what `fulfill_escape.py` actually produces: a custom serialized 2-to-3 page PDF Emergency Escape Plan (`BE-2026-XXXX`) delivered by email within 24 hours of receiving your 4 intake details, covering (a) Trapped-Asset Risk Map, (b) Ordered Extraction Checklist, (c) DNS, Email, Auth & Payment Cutover Sequence, and (d) Recommended A-Rated Target Stack.  Explain plainly why pay $49.95 instead of a generic blog post or ChatGPT: generic advice misses platform-specific cancellation traps (like Bubble file URL death, non-exportable password hashes, or Anything's March 4 deletion cutoff) and gives no ordered sequence tailored to your exact domain, auth, database, and payment setup.
7. **What if my case is too big for this plan?**
   - Route directly to **LockInIndex Exit Audits** (`https://lockinindex.com/audit/`) for a **$149 Carve-Out Report** or **$1,500 Acquisition & SMB Exit Blueprint** (for Micro-SaaS deals or complex live revenue apps), or, for hands-on help, a free triage request at **LockInIndex Migration Pros** (`https://lockinindex.com/pros/`), with no promise of a match, timing, or availability (no pros are listed yet).

## Brand & Visual Identity (Distinct Sister Brand to LockInIndex - NOT a clone)
- **Palette:**
  - Carbon Obsidian hero & high-urgency bands: `#0B0F17` / `#111827` with subtle architectural grid and warm amber atmospheric glow.
  - Rescue Signal-Amber primary CTAs & urgency accents: `#F97316` / `#EA580C` (crisp white text, high contrast).
  - Electric Emerald for "Owned Stack / Safe Landing" states: `#10B981` / `#059669`.
  - Architectural White & Cool-Slate body sections & elevated cards: `#FFFFFF` / `#F8FAFC` with crisp `1px solid #E2E8F0` borders and subtle layered shadows (zero flat wireframe boxes).
- **Typography:** Load Google Fonts `Plus Jakarta Sans` (headings), `Inter` (body), and `JetBrains Mono` (countdowns, grades, price tags `$49.95`, document IDs `BE-2026-XXXX`) with clean system fallbacks and `tabular-nums`.
- **Custom SVG Favicon & Wordmark:** Clean dark-and-amber geometric `BE` / escape-arrow mark embedded inline in header/footer and saved to `dist/favicon.svg`.
- **Layout Discipline:**
  - Executive-grade vertical spacing caps (no doubled section margins, no dead space on mobile).
  - Sticky dark glassmorphic header with clean responsive mobile drawer (zero clipped nav items, zero horizontal overflow at 390x844 and 1440x900).
  - Scope & Terms sits QUIETLY at the very bottom of every page, never above the fold.

## Homepage Structure (`/`)
1. **Top Urgency Strip:** Active shutdown telemetry linking directly to `/rocket-new/` (Closes Dec 31) and `/anything/` (Hosting ends Jan 4).
2. **Hero Section (Carbon Obsidian, 2-column on desktop, stacked on mobile):**
   - Left column: Sharp hook headline (**"Your builder closes in 10 days.  Your app does not have to die with it."**), crisp subhead (**"Get a custom, written 24-hour Emergency Escape Plan for your exact platform, auth, database, and domain for $49.95 flat.  No discovery calls.  No agency retainer."**), primary Signal-Amber CTA (**"Get My $49.95 Escape Plan ->"** to `https://buy.stripe.com/8x200c7O39bqcmT3E7awo0S`), quiet secondary anchor (**"See what is inside the PDF"**), and concise proof strip (`24-hour async PDF` | `Flat $49.95, one-time` | `Verified platform teardowns`).
   - Right column: **Interactive Instant Platform Escape Checker** with clickable pills (plus synced mobile `<select>`) for all 12 platforms from `data/config.json` (`rocket-new`, `anything`, `bubble`, `lovable`, `replit`, `base44`, `webflow`, `wix`, `framer`, `glide`, `squarespace`, `shopify`).  Selecting any platform immediately updates a sharp telemetry card showing: (1) Status badge (SHUTDOWN WATCH vs Active - No Shutdown), Lock-In Grade & Score, Export Difficulty; (2) #1 Trap That Kills DIY Moves; (3) First Action Today + Recommended Owned Target Stack; (4) Direct **"Get My $49.95 [Platform] Escape Plan ->"** Stripe CTA + link to its dedicated guide if one of the 5 landing pages.
3. **"Which Situation Are You In?" 4-Buyer Routing Strip:**
   - 4 sharp elevated cards for our 4 target buyers (Shutdown Founder, Non-Technical Owner, Small Business Depending on an App, Freelancer / Agency Moving a Client) with direct answers and links to the relevant guide or checkout.
4. **Bespoke Inline SVG "24-Hour Escape Timeline" Diagram:**
   - 4 stages (`HOUR 00: FREEZE & SNAPSHOT` -> `HOUR 06: EXTRACT & VERIFY` -> `HOUR 18: AUTH, EMAIL & DNS` -> `HOUR 24: OWNED STACK LIVE`), crisp on desktop SVG and clean vertical stack on mobile.
5. **"What You Get for $49.95" (4-Module Breakdown + Visual Serialized PDF Preview Card `#whats-inside`):**
   - Left: exact 4 deliverables produced by `fulfill_escape.py` (Trapped-Asset Risk Map, Ordered Extraction Checklist, DNS/Email/Auth/Payment Cutover Sequence, Recommended A-Rated Target Stack) + honest comparison vs. free guides / ChatGPT.
   - Right: executive miniature document preview card (`DOC ID: BE-2026-4812`, `ROCKET.NEW -> CLOUDFLARE PAGES + SUPABASE`).
6. **"How It Works" (3 Steps):** Pay $49.95 on Stripe -> Email 4 intake facts to `inquiries@builderescape.com` -> Receive your custom PDF within 24 hours.
7. **Platform Escape Guides Grid (5 Dedicated Pages):**
   - Cards for `/rocket-new/`, `/anything/`, `/bubble/`, `/lovable/`, `/webflow/` clearly separating active shutdowns from portability/ownership guides.
8. **Plain-English Buyer FAQ Section (Visible FAQs + Matching `FAQPage` JSON-LD):**
   - Uses all 7 buyer questions above, with direct answer-first prose.
9. **Escalation Funnel to LockInIndex ("Case Too Big for a $49.95 Plan?"):**
   - Clean 2-card strip routing complex live SMB apps and Micro-SaaS acquisitions ($50K to $2M) to **LockInIndex Exit Audits** (`https://lockinindex.com/audit/`: $149 Carve-Out Report or $1,500 Acquisition & SMB Exit Blueprint) and a free triage request for hands-on help to **LockInIndex Migration Pros** (`https://lockinindex.com/pros/`).
10. **Quiet Scope & Terms Footer Block.**

## 5 Dedicated SEO Landing Pages
Each built from verified `data/builders.json` facts, with unique `<title>`, meta description, canonical, OG tags, valid JSON-LD (`WebPage` + `BreadcrumbList` + `FAQPage` matching visible FAQs), direct answers to all 7 buyer questions for that specific platform, side-by-side `What You Keep` vs `What Stays Trapped` matrix, numbered `What To Do First Today` steps, official source citations, prominent **$49.95 Escape Plan** Stripe CTA, LockInIndex escalation strip, and quiet Scope & Terms at the bottom:
1. `/rocket-new/`: Lead with exact Dec 31, 2026 permanent shutdown date, live countdown, and first action today.
2. `/anything/`: Lead with Dec 11 editor shutoff, Jan 4, 2027 hosting cutoff, Mar 4, 2027 permanent deletion date, live countdown, and first action today (`anything.com/migrate`).
3. `/bubble/`: Do NOT imply a shutdown.  Lead clearly with portability and ownership ("Bubble is active and not shutting down, but zero source code, workflows, or user passwords export when you leave").
4. `/lovable/`: Do NOT imply a shutdown.  Lead clearly with portability and ownership ("Lovable is active and supports two-way GitHub sync, but OAuth, secrets, and Lovable Cloud databases need a clean cutover plan").
5. `/webflow/`: Do NOT imply a shutdown.  Lead clearly with portability and ownership ("Webflow is active and exports clean static code on paid Workspace plans, but CMS collections, forms, memberships, and e-commerce stop working when you cancel").

## Post-Payment Confirmation Page (`/confirmed/`)
- `<meta name="robots" content="noindex, nofollow">` and EXCLUDED from `sitemap.xml`.
- Crisp emerald confirmation header: **"Payment Received.  Start Your 24-Hour Clock."**
- 4-item async intake instructions to email `inquiries@builderescape.com` (Current Platform, App URL or GitHub Repo, Hard Deadline, Auth/Database/Payments setup) + one-click **"Copy Intake Template"** button + `mailto:` button.
- Escalation strip to `https://lockinindex.com/audit/` and `https://lockinindex.com/pros/`.
- Quiet Scope & Terms at the bottom.

## Strict Brand, Typography, Accuracy & Legal Rules (ENFORCED BY `verify.py`)
1. **Standalone BuilderEscape brand ONLY:** Zero personal author bylines, zero publisher company names, zero street/home addresses.
2. **ZERO Em Dashes or En Dashes:** Zero U+2014, zero U+2013, zero `&mdash;`, `&ndash;`, `&#8212;`, `&#8211;`, `&#x2014;`, `&#x2013;` anywhere in source, `dist/`, or PDFs.
3. **Two spaces after sentences** in visible prose copy.
4. **Scope & Terms (quietly at the bottom of every page AND last page of every PDF):**
   - Exact notice: *"Scope & Terms: BuilderEscape Emergency Escape Plans are independent informational technical planning checklists only, not legal, financial, tax, or M&A advice.  Deliverables carry no migration, uptime, data-preservation, or zero-downtime guarantee; all final legal, security, and engineering execution decisions remain with the buyer.  Total liability is strictly capped at the $49.95 fee paid."*
   - `verify.py` MUST ban `guarantee`, `guaranteed`, `warranty`, and `legal advice` anywhere in `dist/` HTML outside the `scope-terms` block.
5. **FAQ Schema Parity:** `verify.py` MUST verify that every `FAQPage` JSON-LD question and answer matches the visible FAQ text on that page.
6. **Public Repo Hygiene:** This is a public repository.  Do NOT embed private personal, employer, or client names anywhere in `verify.py` or any committed file.
7. **Technical SEO:** `dist/sitemap.xml` (6 URLs, excluding `/confirmed/`), `dist/robots.txt`, `dist/favicon.svg`, `dist/og-image.svg`, 0 broken internal links, exact Stripe URL `https://buy.stripe.com/8x200c7O39bqcmT3E7awo0S` verified on `/` and all 5 landing pages.

## Automated PDF Fulfillment (`fulfill_escape.py` + `FULFILLMENT_PLAYBOOK.md`)
- `fulfill_escape.py` accepts: `--builder <slug> --client <name> --url <app_url> --deadline <date> --notes <text> --out <path>`.
- Uses `data/builders.json` for verified platform facts, generates serialized ID `BE-2026-XXXX`, renders a 2-to-3 page executive PDF via Python Playwright headless Chromium containing:
  1. Executive Brief & Deadline Telemetry
  2. Trapped-Asset Risk Map (What Exports vs. What Breaks on Cancel)
  3. Ordered Extraction Checklist (Step 1 Today -> Verification)
  4. DNS, Email, Auth & Payment Cutover Sequence
  5. Recommended A-Rated Target Stack & Next-Step Escalation (`lockinindex.com/audit/`, `lockinindex.com/pros/`)
  6. Quiet Scope & Terms block on the last page.
- If `--out` ends in `.pdf`, write the PDF directly to that path (and `.html` beside it); otherwise write `<out>.pdf` and `<out>.html`.
- Create `FULFILLMENT_PLAYBOOK.md` documenting the exact 10-minute async fulfillment workflow.

## Deliverables
1. Build `build.py`, `verify.py`, `fulfill_escape.py`, `FULFILLMENT_PLAYBOOK.md`, `README.md`, `.gitignore` (ignore `dist/`, `__pycache__/`, `*.pyc`).
2. Run `python3 build.py && python3 verify.py` until 0 errors.
3. Run `fulfill_escape.py` to generate `/tmp/sample-escape-plan.pdf` (`--builder rocket-new --client "Acme App" --url "https://acme.rocket.new" --deadline "2026-12-31" --notes "Custom domain on Cloudflare, Supabase auth, Stripe checkout"`) and confirm 2-3 clean pages.
4. Commit all work cleanly on branch `claude/v1-launch` (do NOT push or merge).
