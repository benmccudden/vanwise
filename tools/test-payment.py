#!/usr/bin/env python3
"""Payment status and login redirect checks, on a throwaway database.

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
                  PAYMENT_URL="https://pay.example/link",
                  STRIPE_WEBHOOK_SECRET="whsec_test", PUBLIC_BASE="",
                  NOTIFY_WEBHOOK_URL="", SMTP_HOST="", EMAIL="",
                  CLERK_PUBLISHABLE_KEY="", CLERK_JWT_KEY="", ACCOUNT_SWITCH="")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "site"))
import app as site  # noqa: E402

FAILED = []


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
        "csrf": token, "safety": "No", "name": "Pat", "phone": "0400 000 000",
        "category": "Power and battery", "story": "No lights.", "agree": "yes",
        "photos": (io.BytesIO(b"x"), "a.jpg")})
    job_token = r.headers["Location"].rsplit("/", 1)[1]
    page = c.get("/thanks/" + job_token).text
    return c, job_token, re.search(r"J[0-9A-F]{8}", page).group(0), page


owner, tok, job, page = book()
check("new job is not told it is paid", "Payment is through" not in page)
check("thanks page has the pay button", "client_reference_id=" + job in page)
check("job page has the pay button", "client_reference_id=" + job in owner.get("/s/" + tok).text)

admin = site.app.test_client()
for bad in ("https://evil.example/", "//evil.example", "/\\evil.example", "/\t/evil.example", "evil"):
    r = admin.post("/admin/login", query_string={"next": bad}, data={"password": "test-pass"})
    check("login ignores next=" + repr(bad), r.headers["Location"] == "/dashboard")
r = admin.post("/admin/login", query_string={"next": "/admin"}, data={"password": "test-pass"})
check("login follows a local next", r.headers["Location"] == "/admin")

check("job list flags unpaid", "pill unpaid" in admin.get("/admin").text)
check("unpaid filter finds it", job in admin.get("/admin?status=unpaid").text)
check("unpaid job is not in the build queue", "not yet built" not in admin.get("/dashboard").text)
page = admin.get("/admin/job/" + job).text
check("job page waits for payment", "Waiting for payment" in page)


def toggle(ref=""):
    admin.post("/admin/job/" + job, data={"csrf": csrf(page), "action": "paid", "payment_ref": ref})
    return admin.get("/admin/job/" + job).text


out = toggle("by phone")
check("mark paid by hand", "Mark Unpaid" in out and "by phone" in out)
check("paid job joins the build queue", "not yet built" in admin.get("/dashboard").text)
check("pay button gone once paid", "client_reference_id" not in owner.get("/s/" + tok).text)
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
check("unpaid checkout leaves the job unpaid", "Waiting for payment" in admin.get("/admin/job/" + job).text)
check("webhook accepted", stripe("paid") == 200)
page = admin.get("/admin/job/" + job).text
check("webhook marks the job paid", "Mark Unpaid" in page and "pi_1" in page)
check("customer sees payment through", "Payment is through" in owner.get("/thanks/" + tok).text)

print()
if FAILED:
    sys.exit(f"{len(FAILED)} check(s) failed: " + ", ".join(FAILED))
print("all payment checks passed")
