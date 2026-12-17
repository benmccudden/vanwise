#!/usr/bin/env python3
"""End to end check of the local site, against a running instance.

    python3 tools/test-site.py http://127.0.0.1:8099 JF281A26D TOKEN PASSWORD

Creates nothing. Logs in, reads the builder's baked-in data, saves a report
draft, publishes it, and fetches the customer view.
"""

import hashlib
import hmac
import http.cookiejar
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = sys.argv[1].rstrip("/")
JOB = sys.argv[2]
TOKEN = sys.argv[3]
PASSWORD = sys.argv[4]

jar = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))

FAILED = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("  " + detail if detail else ""))
    if not ok:
        FAILED.append(name)


def get(path):
    with opener.open(BASE + path, timeout=20) as r:
        return r.status, r.read().decode("utf-8", "replace")


def post(path, fields):
    body = urllib.parse.urlencode(fields, doseq=True).encode()
    req = urllib.request.Request(BASE + path, data=body, method="POST")
    req.add_header("Content-Type", "application/x-www-form-urlencoded")
    with opener.open(req, timeout=20) as r:
        return r.status, r.read().decode("utf-8", "replace"), r.geturl()


status, page, _ = post("/admin/login", {"password": PASSWORD})
check("login", status == 200, "status " + str(status))
check("login reached the job list", "Jobs" in page)
status, page = get("/dashboard")
check("account dropdown shows local admin identity",
      "acct-panel" in page and "type-concierge" in page and ">Concierge<" in page)
status, page = get("/")
check("logged-in home goes to dashboard",
      "Needs your attention" in page and 'class="brand" href="/dashboard"' in page)
status, page = get("/start")
check("concierge cannot open owner intake", "Needs your attention" in page)
status, page = get("/account/me")
check("account/me reports clerk unconfigured locally",
      '"configured":false' in page)
check("account switcher hidden when disabled", "Switch Account" not in page)
try:
    status, page, _ = post("/account/switch", {"account": "admin"})
except urllib.error.HTTPError as exc:
    status, page = exc.code, ""
check("account switch endpoint disabled by default", status == 404)
status, page = get("/owner")
check("owner dashboard gates non-owners", "Your Assessments" not in page)
status, page = get("/admin")
check("jobs page tiles present", "dash-tile" in page and "dash-search" in page)
status, page = get("/dashboard")
check("dashboard page has attention summary, no tiles",
      status == 200 and "Needs your attention" in page
      and "Time per job" in page and "dash-tile" not in page)
status, page = get("/")
check("bottom nav shows on public page when logged in",
      "loggedin-bottomnav" in page)
check("logged-in top bar shows concierge links",
      "loggedin-bar" in page and "Repairers</a>" in page
      and "Concierge" in page)

status, page = get("/admin/job/" + JOB)
check("job detail", status == 200)
check("job shows the owner's story", "12V fridge does not cool" in page)
check("job shows the photo", "/admin/upload/" in page)
check("owner contact strip up top",
      "job-contact" in page and "0400 000 000" in page and "Bargara QLD" in page)
check("recommended repairer labelled", "Recommended" in page)
check("picker rows include repairer logos", "repairer-logos" in page
      and "Payments:" not in page.split("Pick a Repairer")[1].split("Send them")[0])
check("navbar user icon has tip link when logged in",
      "nav-user-wrap" in page and "nav-tip" in page and "/admin/logout" in page)

status, page = get("/admin/job/" + JOB + "/report")
check("assessment builder", status == 200)
check("builder tabs name both documents",
      ">Assessment</button>" in page and ">Repair Brief</button>" in page)
check("builder is not read only", '"readonly": false' in page)
check("builder carries the van", "2018 Jayco Silverline" in page)
check("builder carries the story", "does not cool while driving" in page)
check("builder can save to the job", "REPORT_SAVE_URL" in page)

match = re.search(r"var DATA = (\{.*?\});\n", page, re.S)
check("builder data parses", bool(match))
if match:
    data = json.loads(match.group(1))
    check("branch from category", data["defaults"]["branch"] == "12v",
          data["defaults"]["branch"])
    check("location prefilled", data["defaults"]["located"] == "Bargara",
          data["defaults"]["located"])

state = {
    "ref": JOB, "date": "15 Dec", "branch": "12v",
    "van": "2018 Jayco Silverline",
    "toldYou": "The 12V fridge does not cool while driving. Works on 240V at the park.",
    "cause": "Voltage is being lost in the feed, not in the fridge.",
    "confidence": "Likely",
    "why": "Photo 2 shows the aux pin not fully seated in the 12 pin plug, and the "
           "fridge light dims when the compressor starts. That is a joint, not an element.",
    "safety": "limits",
    "safetyExtra": "Run the fridge on gas while travelling and treat 12V as unavailable.",
    "checks": ["volts", "wiggle"],
    "part": "plug12",
    "labour": "0.5\u20131 hour",
    "band": "under $200",
    "bandExact": "$120\u2013$180",
    "higherIf": "the cable has rubbed through behind the plug",
    "diy": "licensed",
    "diyWhy": "Re-pinning a tow plug is ten minutes with the right crimp tool.",
    "fault": "fridge does not cool on 12V while driving",
    "confirmed": "works on 240V and gas",
    "suspected": "high resistance at the 12 pin auxiliary pin",
    "located": "Bargara",
    "moving": "travelling Friday",
    "change": "If a re-pinned plug delivers 13.5V and it still does not cool, "
              "the element is next.",
}

req = urllib.request.Request(
    BASE + "/admin/job/" + JOB + "/report.json",
    data=json.dumps(state).encode(),
    method="POST",
)
req.add_header("Content-Type", "application/json")
with opener.open(req, timeout=20) as r:
    saved = json.loads(r.read().decode())
check("draft saves against the job", saved.get("ok") is True)
status, page = get("/admin/job/" + JOB)
check("close job button present", "Close Job" in page)

status, page = get("/admin/job/" + JOB)
csrf = re.search(r'name="csrf" value="([^"]+)"', page)
check("job page carries a form token", bool(csrf))
if csrf:
    status, page, url = post("/admin/job/" + JOB,
                             {"csrf": csrf.group(1), "action": "ready"})
    check("publish", status == 200)
    check("job is marked ready", "Assessment ready" in page or "published" in page.lower())

# Concierge ops: repairer directory, brief send gating, comms note, webhook.
status, page = get("/admin/repairers")
check("repairers page", status == 200 and "Add a Repairer" in page)
rcsrf = re.search(r'name="csrf" value="([^"]+)"', page)
repairer_id = None
if rcsrf:
    status, page, _ = post("/admin/repairers", {
        "csrf": rcsrf.group(1), "action": "add", "name": "Test Repairer",
        "business": "Test Repairer Co", "phone": "0400 111 222",
        "email": "testrep@example.com",
        "area": "Bargara", "categories": "Fridge", "notes": "suite repairer",
        "payments": ["Cash", "Bogus Method", "EFTPOS"],
        "hourly_rate": "135",
        "service_type": "Workshop",
        "licenses": ["Electrical", "Gas", "Bogus Licence"],
        "password": "testrep123"})
    idx = page.rfind(">Test Repairer Co<")
    match = re.search(r'name="repairer_id" value="([^"]+)"', page[idx:]) if idx >= 0 else None
    repairer_id = match.group(1) if match else None
check("repairer added", bool(repairer_id))
check("repairer card has call and text buttons",
      "tel:0400 111 222" in page and "sms:+61400111222" in page)
check("repairer payments saved canonically",
      "Cash, EFTPOS" in page and "Bogus Method" not in page)
check("repairer hourly rate on card", "$135/hr" in page)
_ti = page.find("Test Repairer Co")
seg = page[max(0, _ti - 400):_ti + 600] if _ti >= 0 else ""
check("declared licences without docs show no licence pills",
      "Workshop" in seg and "Not Licensed" not in seg and "Electrical" not in seg
      and "Bogus Licence" not in page)
bseg_i = page.find("Brisbane North Caravan Service")
bseg = page[bseg_i:2400 + bseg_i] if bseg_i >= 0 else ""
check("doc-backed licence shows green ticked chip",
      'rep-chip ok' in bseg and "Electrical (exp" in bseg)

status, page, _ = post("/repairer/login",
                       {"email": "testrep@example.com", "password": "wrong"})
check("repairer wrong password rejected", "not recognised" in page)
status, page = get("/repairer")
check("repairer dashboard gates anon", "Repairer Login" in page)
status, page, _ = post("/repairer/login",
                       {"email": "testrep@example.com", "password": "testrep123"})
check("repairer login and empty dashboard",
      "Test Repairer Co" in page and "No briefs yet" in page)
status, page = get("/repairer/logout")
status, page = get("/repairer")
check("repairer logout works", "Repairer Login" in page)

# --- repairer sign-up + concierge approval ---
status, page = get("/repairer/signup")
scsrf_m = re.search(r'name="csrf" value="([^"]+)"', page)
signup_fields = {
    "business": "Signup Test Repairs", "name": "Sam Tester",
    "phone": "0400 999 888", "email": "signup-test@example.com",
    "area": "Ipswich", "categories": ["Fridge", "12V power and battery"],
    "service_type": "Mobile", "payments": ["Cash", "Bank Transfer"],
    "hourly_rate": "130", "notes": "Suite applicant", "agree": "on",
}
if scsrf_m:
    bad = {k: v for k, v in signup_fields.items() if k != "hourly_rate"}
    bad["csrf"] = scsrf_m.group(1)
    status, page, _ = post("/repairer/signup", bad)
    check("sign-up requires hourly rate",
          "hourly rate" in page.lower() and "Join as a Repairer" in page)
    good = dict(signup_fields)
    good["csrf"] = scsrf_m.group(1)
    status, page, _ = post("/repairer/signup", good)
    check("sign-up creates pending application", "Application Received" in page)
    status, page, _ = post("/repairer/signup", good)
    check("duplicate pending sign-up is recognised",
          "Application already received" in page)
    status, page, _ = post("/repairer/login",
                           {"email": "signup-test@example.com",
                            "password": "whatever123"})
    check("pending repairer cannot log in", "not recognised" in page)
    status, page = get("/admin/repairers")
    acsrf_m = re.search(r'name="csrf" value="([^"]+)"', page)
    app_m = re.search(r"Signup Test Repairs.*?name=\"repairer_id\" value=\"([^\"]+)\"",
                      page, re.S)
    check("application listed for approval",
          ">Pending<" in page and bool(app_m))
    if acsrf_m and app_m:
        status, page, _ = post("/admin/repairers", {
            "csrf": acsrf_m.group(1), "action": "approve",
            "repairer_id": app_m.group(1)})
        check("approval clears the pending list",
              "Applications Awaiting Approval" not in page)
        status, page = get("/admin/repairers")
        acsrf_m = re.search(r'name="csrf" value="([^"]+)"', page)
        if acsrf_m:
            status, page, _ = post("/admin/repairers", {
                "csrf": acsrf_m.group(1), "action": "edit",
                "repairer_id": app_m.group(1), "name": "Sam Tester",
                "business": "Signup Test Repairs", "phone": "0400 999 888",
                "email": "signup-test@example.com", "area": "Ipswich",
                "categories": "Fridge, 12V power and battery",
                "payments": ["Cash", "Bank Transfer"], "hourly_rate": "130",
                "service_type": "Mobile", "notes": "Suite applicant",
                "password": "signup123"})
        status, page, _ = post("/repairer/login",
                               {"email": "signup-test@example.com",
                                "password": "signup123"})
        check("approved repairer can log in", "Signup Test Repairs" in page)
        status, page = get("/repairer/logout")
        status, page = get("/admin/repairers")
        acsrf_m = re.search(r'name="csrf" value="([^"]+)"', page)
        if acsrf_m:
            status, page, _ = post("/admin/repairers", {
                "csrf": acsrf_m.group(1), "action": "delete",
                "repairer_id": app_m.group(1)})
        check("signup test repairer cleaned up",
              "Signup Test Repairs" not in page)

status, page = get("/admin/job/" + JOB)
jcsrf = re.search(r'name="csrf" value="([^"]+)"', page)
if jcsrf and repairer_id:
    csrf = jcsrf.group(1)
    status, page, _ = post("/admin/job/" + JOB, {
        "csrf": csrf, "action": "referral-send", "repairer_id": repairer_id})
    check("brief sent recorded", "Brief sent to Test Repairer Co" in page)
    status, page, _ = post("/repairer/login",
                           {"email": "testrep@example.com",
                            "password": "testrep123"})
    check("repairer dashboard lists sent brief",
          "Briefs Sent to You" in page and "View repair brief" in page)
    status, page = get("/repairer/briefs")
    check("repairer briefs page", status == 200 and "Decline" not in page
          and "Mark Booked" not in page
          and "Message about this job" not in page
          and "Likely fix" in page and "Estimated quote" in page
          and 'brief-owner">Test<' in page
          and "brief-quote-range" not in page)
    mtok = re.search(r"/brief/([A-Za-z0-9_-]+)", page)
    status, page = get("/repairer/profile")
    check("repairer profile page", status == 200 and "Your Profile" in page
          and 'id="p-hourly"' in page)
    rcsrf2 = re.search(r'name="csrf" value="([^"]+)"', page)
    status, page = get("/repairer/licences")
    check("repairer licences page", status == 200 and "Upload Licence" in page)
    status, page = get("/repairer/calendar")
    check("repairer calendar page", status == 200 and "Your Calendar" in page)
    if rcsrf2:
        status, page, _ = post("/repairer/profile",
                               {"csrf": rcsrf2.group(1), "name": "Test Repairer",
                                "business": "Test Repairer Co",
                                "phone": "0400 111 222",
                                "email": "testrep@example.com",
                                "area": "Bargara", "categories": "Fridge",
                                "payments": ["Cash"], "service_type": "Workshop",
                                "hourly_rate": "142"})
        status, page = get("/admin/repairers")
        check("repairer profile edit updates hourly rate", "$142/hr" in page)
        if mtok:
            status, page, _ = post("/brief/" + mtok.group(1) + "/messages",
                                   {"message_text": "Repairer suite hello"})
    get("/repairer/logout")
    status, page = get("/admin/job/" + JOB)
    check("repairer message shows in concierge activity",
          "Test Repairer Co: Repairer suite hello" in page)
    m = re.search(r"/brief/([A-Za-z0-9_-]+)", urllib.parse.unquote(page))
    check("brief link issued", bool(m))
    if m:
        bstatus, bpage = get("/brief/" + m.group(1))
        check("public brief page is repairer only",
              bstatus == 200 and '"only": "repairer"' in bpage)
        check("brief page carries action card without job summary",
              'id="brief-actions"' in bpage and 'id="brief-quote-range"' in bpage
              and "Job summary" not in bpage
              and "Can't do this one" in bpage and "Owner booked me in" not in bpage
              and 'id="brief-quote-date"' in bpage)
        check("brief page hides owner full name", "Test Owner" not in bpage)
    bstatus, bpage = get("/admin/job/" + JOB + "/brief")
    check("admin brief page is repairer only",
          bstatus == 200 and '"only": "repairer"' in bpage)
    if m:
        status, page, _ = post("/brief/" + m.group(1) + "/respond", {
            "action": "quote", "quote_price": "$450",
            "quote_note": "Can attend Friday"})
        status, page = get("/admin/job/" + JOB)
        check("repairer quote updates status",
              ">quoted<" in page and "Quote $450" in page)
        status, page, _ = post("/repairer/login",
                               {"email": "testrep@example.com",
                                "password": "testrep123"})
        status, page = get("/repairer")
        check("overview brief card shows my quote without reply button",
              "Your quote" in page and "$450" in page and "Reply / Quote" not in page)
        get("/repairer/logout")
        bstatus, bpage = get("/brief/" + m.group(1))
        check("brief page shows submitted quote", "Your quote: $450" in bpage)
        status, page = get("/admin/job/" + JOB)
        rid_m = re.search(r'data-referral-id="([^"]+)"', page)
        check("sent so far carries referral id", bool(rid_m))
        status, spage = get("/s/" + TOKEN)
        check("owner sees quote card", "Quote Received" in spage and "$450" in spage
              and "Change Booking" in spage and "change-booking-" in spage)
        ocsrf_c = re.search(r'name="csrf" value="([^"]+)"', spage)
        if rid_m and ocsrf_c:
            status, page, _ = post("/s/" + TOKEN + "/confirm-booking",
                                   {"csrf": ocsrf_c.group(1),
                                    "referral_id": rid_m.group(1)})
            status, page = get("/admin/job/" + JOB)
            check("owner confirmation books referral",
                  ">booked<" in page and "Owner confirmed booking" in page)
        check("no manual referral status form",
              "Update status manually" not in page
              and 'name="status"' not in page)
        status, page, final_url = post("/brief/" + m.group(1) + "/respond",
                                       {"action": "quote", "quote_price": "999"})
        check("outside-range quote without reason rejected",
              "Please add a reason why this quote is outside the estimated range" in page)
        status, page, _ = post("/brief/" + m.group(1) + "/respond",
                               {"action": "booked"})
        status, page = get("/admin/job/" + JOB)
        check("repairer booked tap updates status", ">booked<" in page)
        status, page, _ = post("/s/" + TOKEN + "/complete",
                               {"csrf": ocsrf_c.group(1)})
        check("owner cannot complete before repairer",
              "marked this job done yet" in page)
        status, page, _ = post("/brief/" + m.group(1) + "/respond",
                               {"action": "complete"})
        status, page, _ = post("/brief/" + m.group(1) + "/request-review",
                               {"review_note": "Suite proof: job finished, invoice sent"})
        status, page = get("/admin/job/" + JOB)
        check("review request shows on job page for manual completion",
              "Review requested" in page and "Complete Job Manually" in page)
        status, page, _ = post("/s/" + TOKEN + "/complete",
                               {"csrf": ocsrf_c.group(1)})
        status, page = get("/admin/job/" + JOB)
        check("both sides confirm completion", ">done<" in page)
        status, page, _ = post("/s/" + TOKEN + "/paid",
                               {"csrf": ocsrf_c.group(1)})
        status, spage = get("/s/" + TOKEN)
        check("owner marks paid", "Paid ✓" in spage)
        status, page = get("/admin/repairers")
        fcsrf_m = re.search(r'name="csrf" value="([^"]+)"', page)
        _fi = page.find("Test Repairer Co")
        fseg = page[_fi:_fi + 9000] if _fi >= 0 else ""
        check("booked job shows $30 fee due",
              "Due $30" in fseg and "Mark Billed" in fseg)
        if fcsrf_m and repairer_id:
            status, page, _ = post("/admin/repairers", {
                "csrf": fcsrf_m.group(1), "action": "fee-bill",
                "repairer_id": repairer_id})
            _fi = page.find("Test Repairer Co")
            fseg = page[_fi:_fi + 9000] if _fi >= 0 else ""
            check("fee billed once", "Billed 1 job" in page and "Mark Paid ($30)" in fseg)
            fcsrf_m = re.search(r'name="csrf" value="([^"]+)"', page)
            if fcsrf_m:
                status, page, _ = post("/admin/repairers", {
                    "csrf": fcsrf_m.group(1), "action": "fee-paid",
                    "repairer_id": repairer_id})
                _fi = page.find("Test Repairer Co")
                fseg = page[_fi:_fi + 9000] if _fi >= 0 else ""
                check("fee marked paid clears the bill",
                      "Paid 1" in fseg and "Mark Paid" not in fseg)
        status, page = get("/admin/job/" + JOB)
        check("activity timeline is simplified",
              "sent a quote: Quote $450" in page and "comm-meta" not in page
              and "repairer:R" not in page)
        status, spage = get("/s/" + TOKEN)
        ocsrf = re.search(r'name="csrf" value="([^"]+)"', spage)
        if ocsrf:
            status, page, _ = post("/s/" + TOKEN + "/messages",
                                   {"csrf": ocsrf.group(1),
                                    "message_text": "Owner suite hello"})
        status, page, _ = post("/admin/job/" + JOB,
                               {"csrf": csrf, "action": "message",
                                "message_text": "Concierge suite hello"})
        status, page = get("/admin/job/" + JOB)
        check("owner and concierge messages in activity",
              "Test Owner: Owner suite hello" in page
              and "Ben: Concierge suite hello" in page)
        status, page = get("/messages")
        check("messages inbox lists the job thread",
              "Messages" in page and ("/messages/" + JOB) in page
              and "Concierge suite hello" in page)
        status, page = get("/messages/" + JOB)
        mcsrf_m = re.search(r'name="csrf" value="([^"]+)"', page)
        check("messages thread shows both senders",
              "Owner suite hello" in page and "Concierge suite hello" in page)
        if mcsrf_m:
            status, page, _ = post("/messages/" + JOB + "/send", {
                "csrf": mcsrf_m.group(1),
                "message_text": "Concierge messages page hello"})
            check("messages page sends as concierge",
                  "Concierge messages page hello" in page)
        status, page = get("/admin/job/" + JOB)
        check("messages page reply lands in job activity",
              "Concierge messages page hello" in page)
        adate = time.strftime("%Y-%m-%d", time.localtime(time.time() + 3 * 86400))
        status, page, _ = post("/admin/job/" + JOB,
                               {"csrf": csrf, "action": "appt-create",
                                "repairer_id": repairer_id, "appt_date": adate,
                                "appt_slot": "am", "appt_notes": "Suite visit"})
        status, page = get("/admin/job/" + JOB)
        check("concierge schedules appointment",
              "Appointment scheduled" in page and "Test Repairer Co" in page)
        mics = re.search(r"/appointments/(A[0-9A-F]+)\.ics", page)
        check("appointment ics link issued", bool(mics))
        if mics:
            istatus, ipage = get("/appointments/" + mics.group(1) + ".ics")
            check("ics download", istatus == 200 and "BEGIN:VCALENDAR" in ipage)
        status, spage = get("/s/" + TOKEN)
        check("owner sees appointment", "Appointments" in spage
              and "Test Repairer Co" in spage and "Add to Calendar" in spage)
        status, page = get("/calendar")
        check("concierge calendar lists appointment",
              "Upcoming Appointments" in page and "Test Repairer Co" in page)
    status, page, _ = post("/admin/job/" + JOB, {
        "csrf": csrf, "action": "note", "note_text": "Rang owner about the plug."})
    check("comms note logged", "Rang owner about the plug." in page)
    check("owner sms link prefilled", "sms:+61400000000" in page and "body=" in page)
    status, page, _ = post("/admin/job/" + JOB, {
        "csrf": csrf, "action": "texted", "audience": "owner", "sent": "1"})
    check("texted toggle logs, sticks and sets sent",
          "Owner texted" in page and "Texted — undo" in page
          and ">sent<" in page)
    status, page, _ = post("/admin/followups/mark", {
        "csrf": csrf, "job_id": JOB, "audience": "owner", "next_status": "all"})
    check("dashboard mark texted logs", "Owner text marked sent." in page)
    status, page, _ = post("/admin/repairers", {
        "csrf": csrf, "action": "delete", "repairer_id": repairer_id})
    check("linked repairer deactivates instead of deleting",
          "deactivated instead" in page)

event = {"id": "evt_test", "type": "checkout.session.completed",
         "data": {"object": {"id": "cs_test", "client_reference_id": JOB,
                             "payment_status": "paid",
                             "payment_intent": "pi_test123"}}}
raw = json.dumps(event).encode()
secret = os.environ.get("STRIPE_WEBHOOK_SECRET", "")
headers = {"Content-Type": "application/json"}
if secret:
    stamp = str(int(time.time()))
    sig = hmac.new(secret.encode(), stamp.encode() + b"." + raw,
                   hashlib.sha256).hexdigest()
    headers["Stripe-Signature"] = "t=" + stamp + ",v1=" + sig
req = urllib.request.Request(BASE + "/stripe/webhook", data=raw,
                             headers=headers, method="POST")
try:
    with opener.open(req, timeout=20) as r:
        webhook_status = r.status
except urllib.error.HTTPError as exc:
    webhook_status = exc.code
if secret:
    check("stripe webhook accepted", webhook_status == 200, str(webhook_status))
    status, page = get("/admin/job/" + JOB)
    check("webhook marked paid", "pi_test123" in page)
else:
    check("stripe webhook disabled without secret", webhook_status == 503,
          str(webhook_status))

status, page = get("/s/" + TOKEN)
check("customer page", status == 200)
check("customer sees the assessment button", "Open the Assessment" in page)

status, page = get("/s/" + TOKEN + "/report")
check("customer assessment", status == 200)
check("customer view is read only", '"readonly": true' in page)
check("no editor pane for the customer", "body.readonly .pane" in page)
check("customer assessment carries the diagnosis", "Voltage is being lost" in page)
check("customer assessment carries the price band", "$120\u2013$180" in page)
check("no em dash in the assessment", "\u2014" not in page)
check("no placeholders left", "__DATA__" not in page and "__ASSEMBLE__" not in page)
check("customer report is assessment only", '"only": "owner"' in page)

status, page = get("/admin/job/" + JOB + "/preview")
check("builder preview page opens both tabs",
      status == 200 and '"only": ""' in page)

print()
if FAILED:
    print(str(len(FAILED)) + " check(s) failed: " + ", ".join(FAILED))
    sys.exit(1)
print("all checks passed")
