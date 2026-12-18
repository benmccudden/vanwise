# VanPulse launch checklist (concierge phase)

The software is built. Everything below is go-live ops and bench-building:
no feature work required. Target: first paying jobs in the Sunny Coast /
Hervey Bay corridor, then widen.

## Week 1: Go live (ops)

- [ ] Domain + HTTPS in front of the app (examples in `deploy/`):
      systemd/gunicorn unit, nginx proxy, `PUBLIC_BASE=https://…`
- [ ] Production env from `site/.env.example`: real `ADMIN_PASSWORD`,
      fixed `SECRET_KEY`, brand/phone/ABN/email
- [ ] Daily backup cron running (`deploy/backup.sh`, 30-day retention);
      one restore tested by hand
- [ ] Stripe live: $39 Payment Link as `PAYMENT_URL`, webhook endpoint
      `https://…/stripe/webhook` (`checkout.session.completed`) with
      `STRIPE_WEBHOOK_SECRET`; one real $39 payment + refund test:
      payment intent should land on the job timeline
- [ ] Repairer fees: set `STRIPE_SECRET_KEY` (restricted key, Checkout Sessions
      write only). Fees are then billed on the 1st of each month, paid by card
      from the repairer's dashboard and marked paid by the same webhook. Make
      one real fee payment to test it
- [ ] Optional alerts: `BEN_NOTIFY_EMAIL` + SMTP, or `NOTIFY_WEBHOOK_URL`
      (ntfy works well). Without them, alerts are logged on the job only.
- [ ] Public liability insurance bound; ABN on site footer/terms
- [ ] Start the live DB empty. Never run `tools/seed-demo.py` on it: it wipes the
      database and fills it with made-up repairers and jobs.
      Real repairers go in during Week 2

## Week 2: Repairer bench (a share of each booked quote)

Goal: at least one responsive repairer per category per launch area
(Fridge / Power & battery / Water / General). Suggested first areas:
Sunshine Coast, Brisbane North, Wide Bay.

- [ ] List 3–5 candidates per area (Google, caravan parks, parts suppliers)
- [ ] Call script: "I send owners a paid remote diagnosis first. You get the
      repair brief with the likely part and price band already worked out.
      If they book you, I take 12% of your quote: at least $30, never
      over $150. Get 11 to 20 bookings in a month and the next month
      is 10%, at least $25. More than 20 and it's 8%, at least $20. Invoiced monthly, no fee for quotes that don't convert. If the owner cancels before you go out, you
      don't pay. If you pull out, the fee still stands. Fair?"
- [ ] Agree terms in writing (text/email is fine): fee trigger = booked job,
      payment terms (e.g. 14 days), response-time expectation (same day)
- [ ] Enter real details on `/concierge/repairers` (start from an empty list),
      categories/areas filled in so recommendations score properly
- [ ] Each bench repairer receives one test brief link and taps through
      Accept / Quote once, so the auto-status flow is proven with them

- [ ] Clerk live keys set up (`docs/clerk-setup.md`, Going live), then sign up
      once each as Concierge, a repairer and an owner

## Week 3: Soft launch

- [ ] End-to-end test on your own phone: intake as a fake customer →
      build Pulse Check → record demo video from `triage/video-script.md` →
      text owner link + video → pass brief to a bench repairer when published
- [ ] First real jobs from word of mouth / park managers in launch areas
- [ ] Handle at the dashboard daily: Needs your attention → Follow up
      (tap Text on each one listed) → Jobs tiles
- [ ] Track the numbers in **Time per job**: build median target ≤ 20 min,
      send ≤ 5 min (it’s mostly the video), brief reply median watched
      per repairer; drop or re-brief serial non-repliers

## Week 4: Steady state + money

- [ ] Invoice repairers monthly: done for you on the 1st. Chase at 14 days.
- [ ] Replace indicative part bands with your invoice prices in
      `triage/parts-prices.md` (and `tools/report-assemble.js`) as real
      jobs teach you the true numbers
- [ ] Review: build time median, % of jobs Ben-diagnosed correctly on
      re-diagnosis (free re-looks used), repairer conversion (briefs sent →
      quoted → booked). Reprice or re-scope if build median creeps > 30 min.
- [ ] Kill/continue check (from the original strategy): 3 paid Pulse Checks
      in the first 10 days of selling = workable wedge, keep going;
      20 genuine asks with zero sales = change the offer framing, not the tech

## Daily rhythm (10 minutes, twice a day)

1. Dashboard → Needs your attention: ready-to-send [Review], not-yet-built,
   follow-ups due. Clear the list top-down.
2. New jobs: open builder, Step 1 Customer rundown, work the wizard,
   record the text video, Publish.
3. Text owner the Pulse Check link + video (Mark Texted), then Step 2 in
   Pass to a Repairer: Text the recommended repairer, Mark Texted.
4. End of day: skim Activity timelines for anything awaiting a reply.
