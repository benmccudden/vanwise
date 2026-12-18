# The site – run and deploy notes

One Python/Flask app does the whole job: public site, intake form with photo
upload, job store (SQLite, files on disk), owner status page, and the admin
with the report builder built in. No Tally, no Canva, no build step.

## Run it locally

```bash
pip install -r requirements.txt          # from the repo root
ADMIN_PASSWORD=pick-one ./site/run.sh    # serves http://127.0.0.1:8099
```

- Public site: `/`
- Intake form: `/start`
- Owner login: `/login`
- Health check: `/healthz`

`site/run.sh` defaults `ADMIN_PASSWORD` to `change-me` and `PORT` to `8099`
for local testing only. Set a real password before anything is public.

## Environment variables

| Variable | Required | What it does |
|---|---|---|
| `ADMIN_PASSWORD` | Yes, in production | Password for `/login`. Without it the admin cannot log in. |
| `SECRET_KEY` | No | Session signing key. If unset, one is generated into `data/secret_key`. Set it in production so it survives data resets. |
| `PAYMENT_URL` | For card payment | A Stripe Payment Link. Empty means the thanks page tells the customer to ring Ben and pay by phone. The job id is appended as `client_reference_id`, so the Stripe payment carries the job ref. |
| `STRIPE_WEBHOOK_SECRET` | For payment records | `whsec_...` for `POST /stripe/webhook`. Jobs start unpaid. When Stripe sends `checkout.session.completed`, the job is marked paid with the payment intent as its reference. Empty disables the endpoint (503), and Ben marks jobs paid by hand on the job page. |
| `BEN_NOTIFY_EMAIL` | No | Where new-job / safety / paid alerts are emailed. Defaults to `EMAIL`. |
| `NOTIFY_WEBHOOK_URL` | No | Alerts are also POSTed as JSON here (ntfy topic URL, a relay, etc.): `{kind, job, subject, body, link}`. |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM`, `SMTP_USE_TLS` | For email | Email sending (owner "assessment ready" mail, Ben alerts). With no `SMTP_HOST`, attempts are still recorded on the job timeline as "not configured" and everything else keeps working. |
| `PUBLIC_BASE` | In production | Public origin used in links sent to customers, e.g. `https://example.com.au`. Also switches session cookies to Secure. |
| `DATA_DIR` | No | Where the database and uploads live. Default `./data` in the repo root. Backup this directory. |
| `BRAND_NAME` | No | Business name shown on the site. Default `VanPulse`. |
| `PHONE` | No | Phone number shown everywhere. Default `0490 828 476`. |
| `EMAIL` | No | Shown in the footer/contact lines when set. |
| `ABN` | No | Shown in the footer when set. |
| `PORT` | No | Local dev server port. Default `8099`. |

## How a job moves through it

1. Customer submits the intake at `/start` with photos. A danger answer
   (gas smell, smoke, sparks, hot battery) creates a free closed job and
   lands on an advice page instead – no payment step.
2. Everyone else lands on the thanks page with their job link
   (`/owner/jobs/<token>`) and, if `PAYMENT_URL` is set, a pay-by-card button. The
   customer stays on this site. Jobs start unpaid: with
   `STRIPE_WEBHOOK_SECRET` set, Stripe's webhook marks them paid, otherwise
   Ben marks them paid on the job page. The pay button is also on the
   customer's job page.
3. Ben logs in at `/login` and works the job list / dashboard.
4. **Open report builder** builds the one-page report from the job data
   (nothing retyped), saves a draft to the job as he types, and Ben marks
   it ready when the PDF and video are sent.
5. The customer reads the report at `/owner/jobs/<token>/report` and can print or
   save it as a PDF from there. They can also add more photos from their
   status page at any time.

Statuses: `new` → `building` → `ready` → `sent` → `closed`.

## Concierge ops (Phase 1)

- **Alerts**: new jobs, safety stops, Stripe payments and published
  assessments fire `notify()`: a webhook POST (if `NOTIFY_WEBHOOK_URL` is
  set) and/or email (if SMTP is set). Every attempt lands on the job's
  Activity timeline, so a missing SMTP config shows up as "not configured"
  instead of silence.
- **Repairers**: `/concierge/repairers` is Ben's directory (business, contact,
  area, categories). On a job page, **Repair brief** sends the repairer
  page (`?tab=repairer` deep link). Sharing is covered by the purchase
  agreement (intake tick-box, terms §2/§10, privacy page; owners can
  opt out by telling Ben), so there's no per-send permission step, and
  the pre-written message is copyable.
  Each send's status/outcome (sent → accepted / quoted / booked…) is
  tracked on the job.
- **Activity timeline**: every job logs intake, photos added, payments,
  publishing, status changes, brief sends and Ben's own notes (`Add a
  note`) in one list.
- **Follow-ups**: the dashboard (`/concierge`, the post-login landing page)
  surfaces briefs sent 3+ days ago with no reply and assessments sent 7+
  days ago, to prompt a chase-up. The jobs page (`/concierge/jobs`) is tiles +
  search + list only.

## Put it on a public server

Run it behind a reverse proxy (nginx, Caddy, Cloudflare Tunnel – anything
that terminates HTTPS), because the cookies only go Secure when
`PUBLIC_BASE` starts with `https://`, and customers will not trust a bare
IP address.

```bash
# from the repo root, with the env vars exported (or in a .env the shell loads)
cd site
gunicorn -w 2 --threads 4 -b 127.0.0.1:8099 app:app
```

Production checklist:

- [ ] `ADMIN_PASSWORD` set to a real password, never the local default.
- [ ] `SECRET_KEY` set in the environment (not just the generated file).
- [ ] `PUBLIC_BASE=https://your-domain` and HTTPS in front of the app.
- [ ] `PAYMENT_URL` set to the live Stripe Payment Link, then a real
      $39 test payment and refund.
- [ ] `STRIPE_WEBHOOK_SECRET` set and the endpoint pointed at
      `https://your-domain/stripe/webhook` (event
      `checkout.session.completed`), then a test payment confirms the
      payment intent lands on the job timeline. See `site/.env.example` for the
      alert/SMTP variables.
- [ ] `deploy/backup.sh` on a daily cron (it snapshots the SQLite DB,
      uploads and secret key into timestamped tarballs, pruning after
      30 days). Example unit/proxy configs are in `deploy/`.
- [ ] Proxy upload timeout raised: a photo upload can be 14 files and up
      to 150 MB each. The app allows 600 MB per request; make sure the
      proxy does not cut it off first (nginx: `client_max_body_size` and
      longer `proxy_read_timeout`).
- [ ] `data/` backed up: it holds `app.db`, `secret_key` and every
      customer photo. Losing it loses the jobs.
- [ ] Brand, phone, ABN and email env vars set if they differ from the
      defaults.

## Tests

```bash
node tools/test-report-assemble.js        # report wording and assembly rules
python3 tools/test-payment.py            # paid/unpaid flow and login redirect, throwaway database
python3 tools/test-site.py http://127.0.0.1:8099 <job-id> <job-token> <admin-password>
```

`test-site.py` logs in, opens the report builder for a job, checks the
baked-in owner data, saves a draft, publishes, and reads the customer
report back.
