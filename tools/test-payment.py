#!/usr/bin/env python3
"""Payment status and login redirect checks, on a throwaway database. Pulse Checks
are free now, so this turns the price back on to check it still works.

    python3 tools/test-payment.py
"""

import hashlib
import hmac
import io
import json
import os
import re
import sys
import tempfile
import time

os.environ.update(DATA_DIR=tempfile.mkdtemp(), ADMIN_PASSWORD="test-pass",
                  PAYMENT_URL="https://pay.example/link", PULSE_PRICE_CENTS="3900",
                  STRIPE_WEBHOOK_SECRET="whsec_test", PUBLIC_BASE="",
                  NOTIFY_WEBHOOK_URL="", SMTP_HOST="", EMAIL="",
                  CLERK_PUBLISHABLE_KEY="", CLERK_JWT_KEY="", ACCOUNT_SWITCH="")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "site"))
import app as site  # noqa: E402

FAILED = []
# The form only takes vans a repairer covers.
site.db.add_repairer(site.db.connect(os.path.join(os.environ["DATA_DIR"], "app.db")), name="Sam", area="Sunshine Coast")


def check(name, ok):
    print(("PASS  " if ok else "FAIL  ") + name)
    if not ok:
        FAILED.append(name)


def csrf(page):
    return re.search(r'name="csrf" value="([^"]+)"', page).group(1)


def book():
    c = site.app.test_client()
    token = csrf(c.get("/start").text)
    r = c.post("/start", data={
        "csrf": token, "safety": "No", "name": "Pat", "phone": "0400 000 000", "suburb": "Buderim",
        "category": "Power and battery", "story": "No lights.", "agree": "yes",
        "photos": (io.BytesIO(b"x"), "a.jpg")})
    job_token = r.headers["Location"].rsplit("/", 1)[1]
    page = c.get("/thanks/" + job_token).text
    return c, job_token, re.search(r"J[0-9A-F]{8}", page).group(0), page


owner, tok, job, page = book()
check("new job is not told it is paid", "Payment is through" not in page)
check("thanks page has the pay button", "client_reference_id=" + job in page)
check("job page has the pay button", "client_reference_id=" + job in owner.get("/owner/jobs/" + tok).text)

admin = site.app.test_client()
for bad in ("https://evil.example/", "//evil.example", "/\\evil.example", "/\t/evil.example", "evil"):
    r = admin.post("/login", query_string={"next": bad}, data={"email": "concierge", "password": "test-pass"})
    check("login ignores next=" + repr(bad), r.headers["Location"] == "/concierge")
r = admin.post("/login", query_string={"next": "/concierge/jobs"}, data={"email": "concierge", "password": "test-pass"})
check("login follows a local next", r.headers["Location"] == "/concierge/jobs")

check("job list flags unpaid", "aiting" in admin.get("/concierge/jobs").text)
check("unpaid filter finds it", job in admin.get("/concierge/jobs?status=unpaid").text)
check("unpaid job is not in the build queue", "Build Pat" not in admin.get("/concierge").text)
page = admin.get("/concierge/jobs/" + job).text
check("job page waits for payment", "Waiting for payment" in page)


def toggle(ref=""):
    admin.post("/concierge/jobs/" + job, data={"csrf": csrf(page), "action": "paid", "payment_ref": ref})
    return admin.get("/concierge/jobs/" + job).text


out = toggle("by phone")
check("mark paid by hand", "Mark unpaid" in out and "by phone" in out)
check("paid job joins the build queue", "Build Pat" in admin.get("/concierge").text)
check("pay button gone once paid", "client_reference_id" not in owner.get("/owner/jobs/" + tok).text)
check("mark unpaid again", "Waiting for payment" in toggle())


def stripe(payment_status, secret="whsec_test"):
    raw = json.dumps({"type": "checkout.session.completed", "data": {"object": {
        "id": "cs_1", "client_reference_id": job, "payment_status": payment_status,
        "payment_intent": "pi_1"}}}).encode()
    t = str(int(time.time()))
    sig = hmac.new(secret.encode(), t.encode() + b"." + raw, hashlib.sha256).hexdigest()
    return site.app.test_client().post("/stripe/webhook", data=raw, content_type="application/json",
                                       headers={"Stripe-Signature": f"t={t},v1={sig}"}).status_code


check("forged webhook refused", stripe("paid", "wrong") == 400)
stripe("unpaid")
check("unpaid checkout leaves the job unpaid", "Waiting for payment" in admin.get("/concierge/jobs/" + job).text)
check("webhook accepted", stripe("paid") == 200)
page = admin.get("/concierge/jobs/" + job).text
check("webhook marks the job paid", "Mark unpaid" in page and "pi_1" in page)
check("customer sees payment through", "Payment is through" in owner.get("/thanks/" + tok).text)

print()
if FAILED:
    sys.exit(f"{len(FAILED)} check(s) failed: " + ", ".join(FAILED))
print("all payment checks passed")
