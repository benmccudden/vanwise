#!/usr/bin/env python3
"""From an estimate to a paid, rated job: saying no, time limits, the price on
the day, receipts and ratings. Runs on a throwaway database.

    python3 tools/test-booking.py
"""

import datetime
import os
import re
import sys
import tempfile

for _k in list(os.environ):
    if re.search("SMTP|NOTIFY|STRIPE|WEBHOOK|CLERK|PAYMENT|PULSE|GEOAPIFY", _k):
        del os.environ[_k]
os.environ.update(DATA_DIR=tempfile.mkdtemp(), ADMIN_PASSWORD="test-pass", ACCOUNT_SWITCH="", PUBLIC_BASE="")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "site"))
import app as m  # noqa: E402

CON = m.db.connect(os.path.join(os.environ["DATA_DIR"], "app.db"))
failed = 0


def check(name, ok, extra=""):
    global failed
    failed += not ok
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(extra)[:300]))


def client(**s):
    c = m.app.test_client()
    with c.session_transaction() as sess:
        sess.update(s, csrf="t")
    return c


admin, owner = client(admin=True), client(owner=True, owner_email="pat@example.com")
reps = {}
for biz, callout in (("Coast Vans", "80"), ("Range Repairs", "0")):
    reps[biz] = m.db.add_repairer(CON, name="Sam", business=biz, phone="0400111222", area="Sunshine Coast", hourly_rate="120",
                                  categories="Power and battery", service_type="Mobile", service_address="1 Test St", payments="Cash", callout_fee=callout)
rep = {b: client(repairer_id=r) for b, r in reps.items()}
NOW = datetime.datetime.now(datetime.timezone.utc)


def ctx(fn, *a):
    with m.app.test_request_context():
        return fn(*a)


def today_for(biz):
    return ctx(m._repairer_now, reps[biz]).date()


def new_job():
    r = client().post("/start", data={"csrf": "t", "safety": "No", "name": "Pat Testlast", "phone": "0400 000 000", "email": "pat@example.com",
                                      "suburb": "Buderim", "van": "2019 Jayco", "category": "Power and battery", "story": "No lights.", "agree": "yes"},
                      content_type="multipart/form-data")
    job = m.db.by_token(CON, r.headers["Location"].rsplit("/", 1)[1])
    act(job, action="ready")
    return job


def act(job, **k):
    return admin.post("/concierge/jobs/" + job["id"], data=dict(csrf="t", **k), follow_redirects=True).text


def ref(job, biz="Coast Vans"):
    return dict(next(r for r in m.db.referrals(CON, job["id"]) if r["repairer_id"] == reps[biz]))


def brief(job, *biz):
    act(job, action="referral-send", repairer_id=[reps[b] for b in biz])


def estimate(job, biz="Coast Vans", price="450", days=3):
    day = datetime.date.today() + datetime.timedelta(days=days)
    rep[biz].post(f"/repairer/jobs/{ref(job, biz)['brief_token']}/respond", data={
        "csrf": "t", "action": "quote", "quote_price": price, "quote_note": "Parts and labour", "quote_date": day.isoformat(), "quote_time": "09:00"})


def own(job, what, **k):
    r = owner.post(f"/owner/jobs/{job['token']}/{what}", data=dict(csrf="t", **k), follow_redirects=True)
    return r.text.replace("&#39;", "'")


def mine(job, what, biz="Coast Vans", **k):
    r = rep[biz].post(f"/repairer/jobs/{ref(job, biz)['brief_token']}/{what}", data=dict(csrf="t", **k), follow_redirects=True)
    return r.text.replace("&#39;", "'")


def book(job, biz="Coast Vans", today=True):
    r = ref(job, biz)
    own(job, "confirm-booking", referral_id=r["id"], quote_seen=str(r["quote_amount_cents"]))
    if today:  # bring the booked day to today, so the price can be checked
        CON.execute("UPDATE appointments SET appt_date = ?, start_time = '00:00', end_time = '23:59' WHERE id = ?",
                    (today_for(biz).isoformat(), ref(job, biz)["appointment_id"]))
        CON.commit()


def said(job, to):
    return " | ".join(c["message"] for c in m.db.comms(CON, job["id"]) if c["kind"] == "notice" and c["recipient"] == to)


def texts(job):
    with m.app.test_request_context():
        return {t["kind"] for t in m._texts_due(job["id"])}


def booked_job(price="450"):
    job = new_job()
    brief(job, "Coast Vans")
    estimate(job, price=price)
    book(job)
    return job


RID = "repairer:" + reps["Coast Vans"]

# ---- publishing, saying no, choosing one
job = new_job()
check("publishing sends it to the owner", m.db.get(CON, job["id"])["status"] == "sent" and "ready" in said(job, "owner"))
check("the text about it is waiting for Concierge", texts(job) == {"report"}, texts(job))
brief(job, "Coast Vans", "Range Repairs")
estimate(job)
estimate(job, "Range Repairs", "390")
r = ref(job)
check("estimate keeps the call-out fee", (r["status"], r["callout_cents"], ref(job, "Range Repairs")["callout_cents"]) == ("quoted", 8000, 0), r)
page = owner.get("/owner/jobs/" + job["token"]).text
check("owner sees the call-out fee and can say no", "$80 call-out fee" in page and "No thanks to this estimate" in page and "pay nothing" in page)
out = own(job, "decline-estimate", referral_id=r["id"])
check("saying no closes only that one", ref(job)["status"] == "declined" and ref(job, "Range Repairs")["status"] == "quoted" and "let Coast Vans know" in out)
check("that repairer is told", "said no to your estimate" in said(job, RID) and "lost" in texts(job))
check("their offered time is free again", not CON.execute("SELECT 1 FROM appointments WHERE job_id = ? AND repairer_id = ? AND status = 'proposed'",
                                                         (job["id"], reps["Coast Vans"])).fetchone())
mine(job, "respond", action="quote", quote_price="100", quote_note="x", quote_date="2030-01-01", quote_time="09:00")
check("a closed estimate can't be sent again", ref(job)["status"] == "declined")
own(job, "decline-estimate", referral_id=ref(job, "Range Repairs")["id"])
check("Concierge is asked for another repairer", "said no to the estimate. Pick someone else" in admin.get("/concierge").text.replace("&#39;", "'"))
brief(job, "Coast Vans")
estimate(job, price="400")
check("asked again, they start fresh", ref(job)["status"] == "quoted" and "$400" in said(job, "owner"))
check("a stranger can't answer", client().post(f"/owner/jobs/{job['token']}/decline-estimate", data={"referral_id": ref(job)["id"]}).status_code == 400)

# ---- nobody answers
job = new_job()
brief(job, "Coast Vans")


def age(job, hours, col="sent_at"):
    CON.execute(f"UPDATE referrals SET {col} = ? WHERE job_id = ?", ((NOW - datetime.timedelta(hours=hours)).isoformat(timespec="seconds"), job["id"]))
    CON.commit()


def chase():
    with m.app.test_request_context():
        m._chase_answers()


chase()
check("no reminder on the first day", not ref(job)["nudged_at"])
age(job, 200)
chase()
check("a late one is reminded before it closes", ref(job)["nudged_at"] and ref(job)["status"] == "sent" and "still waiting on you" in said(job, RID))
check("one text, the reminder", texts(job) & {"brief", "remind"} == {"remind"}, texts(job))
chase()
check("it isn't closed straight after", ref(job)["status"] == "sent")
age(job, 49, "nudged_at")
chase()
check("no reply closes it", ref(job)["outcome"] == "No reply in time" and "didn't hear from you" in said(job, RID))
brief(job, "Coast Vans")
estimate(job)
age(job, 80, "quoted_at")
chase()
check("owner is reminded about an estimate", "closes on" in said(job, "owner") and "answer" in texts(job))
age(job, 200, "quoted_at")
age(job, 100, "nudged_at")
chase()
check("an unanswered estimate closes", ref(job)["outcome"].startswith("Ran out") and "didn't answer your estimate" in said(job, RID))

# ---- the price is the same
job = booked_job()
other = new_job()
brief(other, "Coast Vans", "Range Repairs")
estimate(other)
estimate(other, "Range Repairs")
book(other, "Range Repairs")
check("the one not chosen is told, with a text", "booked another repairer" in said(other, RID) and "lost" in texts(other))
check("only one can be confirmed", "already booked" in own(other, "confirm-booking", referral_id=ref(other)["id"], quote_seen="45000"))
check("repairer is asked to check the price first", "Check the price before you start" in rep["Coast Vans"].get("/repairer").text)
mine(job, "respond", action="complete")
check("can't mark it done before that", not ref(job)["repairer_done_at"])
mine(job, "price", answer="same")
check("same price", ref(job)["check_state"] == "same")
fee = ref(job)["fee_cents"]
mine(job, "respond", action="complete")
check("owner gets a text when it's finished", "confirm" in texts(job))
own(job, "complete")
check("no second text once they've confirmed it", not texts(job) & {"confirm", "pay"}, texts(job))
check("can't rate before it's paid", "How did Coast Vans go?" not in owner.get("/owner/jobs/" + job["token"]).text)
mine(job, "respond", action="paid", final_price="450")
check("a receipt number is needed", not ref(job)["paid_at"])
mine(job, "respond", action="paid", final_price="500", receipt_no="INV-7")
check("can't charge more than agreed", not ref(job)["paid_at"])
mine(job, "respond", action="paid", final_price="420.50", receipt_no="INV-7")
r = ref(job)
check("paid with a receipt and final price", (r["final_cents"], r["receipt_no"], bool(r["paid_at"])) == (42050, "INV-7", True), r)
check("both are told, with a text each", "Receipt INV-7" in said(job, "owner") and "receipt INV-7" in said(job, RID) and "paid" in texts(job))
check("the fee stays on the estimate", r["fee_cents"] == fee and r["quote_amount_cents"] == 45000)
own(job, "rate", stars="9")
check("a rating is one to five", ref(job)["rating"] is None)
own(job, "rate", stars="5", rating_note="Great work")
check("owner can rate", (ref(job)["rating"], ref(job)["rating_note"]) == (5, "Great work"))
own(job, "rate", stars="1")
check("only once", ref(job)["rating"] == 5)
mine(job, "fitted", part_fitted="no")
check("the brief question is needed", not ref(job)["part_fitted"])
mine(job, "fitted", part_fitted="yes", part_name="Battery", brief_right="partly", brief_note="Fuse too")
page = admin.get("/concierge/jobs/" + job["id"]).text
check("Concierge sees how it went", all(x in page for x in ("partly right: Fuse too", "$420.50, receipt INV-7", "5 out of 5. Great work")))
stats = admin.get(f"/concierge/repairers/{reps['Coast Vans']}/stats").text
check("and in the repairer's stats", "5.0" in stats and "1 partly" in stats)

# ---- a new price the owner agrees to
job = booked_job()
mine(job, "price", answer="new", new_price="600")
check("a new price needs a reason", ref(job)["check_state"] == "")
mine(job, "price", answer="new", new_price="600", new_price_why="Regulator too")
check("owner has to answer", ref(job)["check_state"] == "asked" and "now $600, not $450" in said(job, "owner") and "price" in texts(job))
check("it's the first thing on their page", "Answer a new price" in owner.get("/owner").text or "has a new price" in owner.get("/owner/jobs/" + job["token"]).text)
CON.execute("UPDATE appointments SET appt_date = '2026-01-05' WHERE id = ?", (ref(job)["appointment_id"],))
CON.commit()
with m.app.test_request_context():
    m._finish_past_bookings()
check("it doesn't finish by itself while they decide", ref(job)["status"] == "booked")
own(job, "new-price", answer="yes", price_seen="1")
check("they only agree to the price they saw", ref(job)["check_state"] == "asked")
own(job, "new-price", answer="yes", price_seen="60000")
r = ref(job)
check("yes sets the new price", r["check_state"] == "ok" and m._job_price(r) == 60000 and "You can start" in said(job, RID) and r["fee_cents"] == fee)

# ---- a new price they refuse
job = booked_job()
mine(job, "price", answer="new", new_price="900", new_price_why="Rewire")
page = owner.get("/owner/jobs/" + job["token"]).text
check("they see what no costs them", "$80 call-out fee" in page and "Yes, go ahead for $900" in page)
out = own(job, "new-price", answer="no", price_seen="90000")
r = ref(job)
check("no cancels the booking and credits the fee", ctx(m._booking_cancelled, r) and r["cancelled_by"] == "price" and r["fee_waived_at"] and not r["fee_billed_at"], r)
check("both know about the call-out fee", "$80 call-out fee" in out and "charge your $80 call-out fee" in said(job, RID))
check("repairer's page says so", "said no to the new price" in rep["Coast Vans"].get("/repairer/jobs/" + r["brief_token"]).text)

# ---- going back to the estimate, and a lower price
job = booked_job()
mine(job, "price", answer="new", new_price="700", new_price_why="Rewire")
mine(job, "price", answer="same")
check("repairer can go back to the estimate", (ref(job)["check_state"], m._job_price(ref(job))) == ("same", 45000))
job = booked_job()
mine(job, "price", answer="new", new_price="300", new_price_why="Just a fuse")
check("a lower price needs no yes", ref(job)["check_state"] == "less" and m._job_price(ref(job)) == 30000 and "dropped the price" in said(job, "owner"))

# ---- the day before
job = new_job()
brief(job, "Coast Vans")
estimate(job)
book(job, today=False)
check("no price check before the day", "Check the price" not in rep["Coast Vans"].get("/repairer/jobs/" + ref(job)["brief_token"]).text)
CON.execute("UPDATE appointments SET appt_date = ? WHERE id = ?", (
    (today_for("Coast Vans") + datetime.timedelta(days=1)).isoformat(), ref(job)["appointment_id"]))
CON.commit()
with m.app.test_request_context():
    m._remind_tomorrow()
check("both are reminded the day before", "tomorrow" in said(job, "owner") and "booked with Pat" in said(job, RID))

# ---- wording
for who, paths in ((client(), ["/"]), (owner, ["/start", "/terms", "/privacy", "/owner", "/owner/jobs/" + job["token"]]),
                   (rep["Coast Vans"], ["/repairer", "/repairer/jobs", "/repairer/profile", "/repairer/jobs/" + ref(job)["brief_token"]]),
                   (admin, ["/concierge", "/concierge/jobs", "/concierge/repairers", "/concierge/jobs/" + job["id"]]), (client(), ["/repairer/signup"])):
    for p in paths:
        t = who.get(p)
        words = re.sub(r"<[^>]+>", " ", re.sub(r"<(script|style).*?</\1>|<!--.*?-->", "", t.text, flags=re.S))
        hit = re.search(r".{30}\b(quot(e|es|ed|ing)|\u2014)\b.{20}", words, flags=re.S | re.I)
        check(f"{p} opens and says estimate, not quote", t.status_code == 200 and not hit, (t.status_code, hit and hit[0]))

print(f"\n{failed} check(s) failed" if failed else "\nall booking checks passed")
sys.exit(1 if failed else 0)
