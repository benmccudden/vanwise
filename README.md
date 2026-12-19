# Caravan triage – working files

Everything for VanPulse, the remote caravan Pulse Check. It's free to owners:
VanPulse earns from booking fees. `PULSE_PRICE_CENTS` brings a price back. The live system is now this repo's
own website: one small Python/Flask app (`site/`) that takes the booking,
stores the photos, and builds the report. Tally and Canva are out of the
live path (see "Legacy" below). Run and deploy notes are in
`site/README.md`.

**Launch branch: 12V and charging.** It's the strongest area, the most
expensive to get wrong, and the only branch built end to end. Fridge is
second.

**Base rate, from the author's own work: 70% physical, 15% a setting, 15%
the device.** The intake and the 12V branch are built around that split –
physical faults first, device last.

---

## The two fees

- **Triage fee – $39, paid by the customer. Switched off: Pulse Checks are free now.** The revenue at launch. Not a
  deposit, not credited against a repair. Refunded if no clear next step
  can be given, or if the diagnosis was wrong.
- **Booking fee – $30, paid by the repairer.** Starts in the concierge
  phase, only in areas where the platform has at least two vetted
  repairers, and only on completed jobs. Flat, published, identical for
  everyone. The repairer is never asked to discount the triage fee; if a
  credit is given, the platform refunds its own fee.

Never a percentage of the repair. Never paid placement. The customer is
told the repairer pays a booking fee, the way a borrower knows a broker is
paid by the lender.

**Coverage.** Triage is remote and has no radius – the funnel takes all of
Australia. The 25km figure is the bench's callout radius, not the
product's boundary. What matters for routing is whether a vetted repairer
covers the customer's location, so the launch market is the bench's
footprint, not a circle around the author's house.

---

## How a job runs now

1. Customer opens the site, fills the intake at `/start` (six short parts,
   photos required) and gets a job id and their own job link. Safety
   answers are free: a danger answer goes straight to advice, no payment.
2. Payment is the next screen after photos, on the thanks page. Card via
   a Stripe Payment Link (`PAYMENT_URL`); until that is switched on, the
   page tells the customer to ring Ben.
3. Ben opens the job in the admin. Owner details, story and photos are
   already there – nothing is retyped. He ticks **paid** when the Stripe
   payment shows, with the reference.
4. **Open report builder** turns his answers into the one-page report
   (the 10-section wording in `tools/report-assemble.js`), saving a draft
   to the job automatically. He sends the video, then marks the report
   ready.
5. The customer reads the report at their job link and can print/save it
   as a PDF. They can add more photos from the same page.
6. One row per job in the admin; diary the 10-day follow-up.

The report is an opinion from photos and video, every time. Never an
inspection, never a certificate.

---

## The files

| File | What it's for |
|---|---|
| `site/app.py` | The whole app: public pages, intake, uploads, owner status page, admin, report builder serving. |
| `site/db.py` | SQLite job store: jobs, uploads, statuses, drafts. |
| `site/templates/` | The pages customers and Ben see. `base`, `index`, `intake`, `thanks`, `stop`, `status`, `terms`, `privacy`, `login`, `admin_list`, `admin_job`. |
| `site/static/style.css` | The design system: mobile-first, large tap targets. |
| `site/run.sh` | Local run command. Production uses gunicorn – see `site/README.md`. |
| `site/README.md` | Run/deploy notes, env vars, production checklist, tests. |
| `requirements.txt` | Flask and gunicorn, pinned. |
| `tools/report-assemble.js` | The report engine and the single source of report wording: 10 sections, branches, safety, DIY verdicts, parts and price bands. |
| `tools/report-page.template.html` | The A4 report builder page (editor + live preview). Embedded in the admin; also builds offline standalone pages. |
| `tools/test-report-assemble.js` | Checks on the report engine: sections, bands, warnings, no em dashes. |
| `tools/test-site.py` | End-to-end check of the running site: login, builder data, draft save, publish, customer view. |
| `tools/build-report-page.py` | Builds a standalone offline report page for one job (no server needed). |
| `content/01-caravan-12v-not-working.md` | **Page 1.** The 12V fault page – free SEO content, the state-of-charge table, the free checks, the $39 offer. |
| `content/02-caravan-fridge-not-working.md` | Page 2. Same structure, fridge content. |
| `triage/branch-12v.md` | The built decision tree: 8 questions, routing rules, price bands, what to decline. |
| `triage/component-db.md` | Model lookup: specs, error codes, settings for the gear you actually see. Batteries covered once by chemistry (section 0), not per brand. |
| `triage/parts-prices.md` | Part numbers and supply-only price bands, dated and sourced. Some rows are deliberately blank. The report only quotes a part when confidence is Likely and the cause is single – never on gas/240V parts. |
| `triage/report-template.md` | The one-page report in words, with filled 12V and fridge examples. Same wording as `tools/report-assemble.js`. |
| `triage/call-script.md` | The 5-minute call after a Pulse Check, before the brief goes out. |
| `triage/termination-library.md` | The photo record of every physical fault. Build this from job one. |
| `triage/bench-agreement.md` | Supplier terms for the repairers you route to. Sign before the first routed job. |
| `triage/intake-form.md`, `triage/report-sheet.md` | The old Tally form and report sheet, word for word. Reference only now. |
| `tools/build-tally-form.py`, `tools/build-report-sheet.py`, `tools/prefill-sheet.py`, `tools/inspect-tally-form.py`, `tools/tally_read.py`, `tools/read-submissions.py` | Legacy Tally tooling. Built and working; kept for reference, not used in the live path. |

---

## What's left to do

0. **Get three quotes per category** before any price goes online – one
   re-terminate, one fridge element, one DC-DC install, one tow-plug
   re-pin, from three different repairers. That turns every band from an
   estimate into a market rate, and it's your first bench conversation.
1. **Stripe live test.** Create the $39 Payment Link, set `PAYMENT_URL`,
   run one real payment against a real job, refund it. Until this is done
   the thanks page falls back to "ring Ben".
2. **Go public properly.** Domain, HTTPS in front of the app, real
   `ADMIN_PASSWORD` and `SECRET_KEY`, proxy upload limits raised – the
   checklist is in `site/README.md`.
3. **The call** – practise it once with `call-script.md`. Now
   you know what twenty minutes feels like.
4. **Real-phone test.** Submit a job from a phone with real photos, watch
   the upload land in the admin, and run the safety path (pick a danger
   answer) end to end.
5. **Sell three** – 20 past customers, two SEQ caravan groups, one
   Facebook post. The site link is the only thing you're sharing.

Kill criterion: 3 paid reviews in 10 days → continue. 20 asks, zero
sales → change the offer framing.

---

## Placeholders to replace before this goes public

- [ ] **Every price.** They're estimates. Replace them with market rates –
      three quotes per category (re-terminate, fridge element, DC-DC
      install, tow-plug re-pin) before publish.
- [ ] **Booking fee amount** – $30 is drafted in the bench agreement.
      Confirm before signing.
- [x] **The Redarc AU manual** – AU BCDC fault tables added from REDARC
      Australia support; R-12-3000RS AU output specs confirmed from the AU
      listing (LED detail still from the RS manual).
- [ ] **Brand name and phone number.** The site takes them from env vars
      (`BRAND_NAME`, default "VanPulse"; no phone number: owners only get Ben's
      once he contacts them). Set the real ones for production, along with `ABN`
      and `EMAIL`.

---

## Legacy: Tally

The Tally intake (`tally.so/forms/1WrpWQ`) and report sheet
(`tally.so/r/NqAjJl`) were built and published, and `tools/` still holds
the scripts that built them. They are not the live path any more: the
website replaced them because a third-party form page does not look like a
business to an older customer, and the job data now flows straight into
the report builder with no retyping. Nothing in `site/` depends on Tally.
Reopen this section only if the site is ever rolled back.

---

## What not to do yet

- Don't write content pages 3–8. One page sells three jobs; eight pages
  eat three weeks.
- Don't redesign the site or commission a logo. It exists now; make it
  earn first.
- Don't add AI. The branched form with fixed wording is the product; AI
  is what you add when you're bored of the same questions, which is about
  six months away.
- Don't hold repair money. You introduce; the repairer invoices.

The one admin item on the critical path is **public liability insurance**
before the first paid job.
