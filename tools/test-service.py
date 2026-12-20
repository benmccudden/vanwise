#!/usr/bin/env python3
"""A service request, from the owner's form to a finished job, on a throwaway database.

    python3 tools/test-service.py
"""

import datetime
import io
import json
import os
import re
import sys
import tempfile

for _k in list(os.environ):
    if re.search("SMTP|NOTIFY|STRIPE|WEBHOOK|CLERK|PAYMENT|PULSE", _k):
        del os.environ[_k]
os.environ.update(DATA_DIR=tempfile.mkdtemp(), ADMIN_PASSWORD="test-pass", ACCOUNT_SWITCH="", PUBLIC_BASE="")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "site"))
import app as site  # noqa: E402

CON = site.db.connect(os.path.join(os.environ["DATA_DIR"], "app.db"))
FAILED = []


def check(name, ok, extra=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(extra)[:300]))
    if not ok:
        FAILED.append(name)


def client():
    c = site.app.test_client()
    with c.session_transaction() as s:
        s["csrf"] = "t"
    return c


def jpeg(turn=6):
    """A tiny JPEG whose hidden details hold a direction and a made-up place."""
    tiff = (b"MM\0*\0\0\0\x08\0\x02" + b"\x01\x12\0\x03\0\0\0\x01\0" + bytes([turn]) + b"\0\0"
            + b"\x88\x25\0\x04\0\0\0\x01\0\0\0\x00" + b"\0\0\0\0GPSHERE")
    exif = b"Exif\0\0" + tiff
    return (b"\xff\xd8\xff\xe1" + (len(exif) + 2).to_bytes(2, "big") + exif + b"\xff\xdb\0\x04ab"
            + b"\xff\xda\0\x02DATA\xff\xd9" + b"\xff\xd8GPSHERE\xff\xd9")


owner = client()


def send(**k):
    f = {"csrf": "t", "safety": "No", "name": "Pat Testlast", "phone": "0400 000 000", "email": "pat@example.com",
         "suburb": "Buderim", "category": "Power and battery", "story": "No lights.", "agree": "yes"}
    f.update(k)
    return owner.post("/start", data=f, content_type="multipart/form-data")


def job_of(resp):
    tok = resp.headers["Location"].rsplit("/", 1)[1]
    return dict(site.db.by_token(CON, tok))


rid = site.db.add_repairer(CON, name="Sam", business="Coast Vans", phone="0400111222", email="sam@example.com",
                           area="Sunshine Coast", categories="Chassis servicing, House servicing", hourly_rate="120",
                           service_type="Mobile", payments="Cash")


other = site.db.add_repairer(CON, name="Al", business="Fridge Man", phone="0400111333", email="al@example.com",
                             area="Sunshine Coast", categories="Fridge, Chassis servicing", hourly_rate="100",
                             service_type="Mobile", payments="Cash")
svc = lambda **k: send(**{"need": "service", "category": "", "story": "", "service": "Chassis service",
                          "last_serviced": "Never", "wheels": "Two or more", "van_make": "Jayco", **k})

check("home links to it", "/start?need=service" in owner.get("/").text)
check("link picks service", 'value="service" checked' in owner.get("/start?need=service").text)
check("asks which service", "Still needed: which service you need." in svc(service="").text)
check("made-up service refused", "which service you need" in svc(service="Engine rebuild").text)
check("a fault still needs its answers", "what is happening" in send(story="").text)
check("danger still stops it", job_of(svc(safety=site.DANGER[0]))["stopped"] == 1)
check("uncovered place makes no job", "not in your area yet" in svc(suburb="Bundaberg", postcode="4670").text.replace("&rsquo;", "'"))

job = job_of(svc(service_notes="Left wheel squeals. Since June.", photos=[(io.BytesIO(jpeg()), "a.jpg")]))
check("goes straight to finding a repairer", (job["status"], job["report_ready"], job["paid"], job["amount_cents"],
      job["category"]) == ("sent", 0, 1, 0, "Chassis service"), job)
told = json.loads(job["intake_json"])
check("answers kept", (told["Last serviced"], told["Wheels on each side"]) == ("Never", "Two or more"))
house = job_of(svc(service="House service", last_serviced="hacked"))
told = json.loads(house["intake_json"])
check("house service has no wheels answer, odd answers dropped", not {"Wheels on each side", "Last serviced"} & set(told))
text = lambda r: re.sub(r"<(script|style).*?</\1>", "", r.text, flags=re.S).replace("&#39;", "'")
t = text(owner.get("/thanks/" + job["token"]))
check("thanks page is about estimates", "when an estimate comes in" in t and "Pulse Check is ready" not in t)
mine = lambda: text(owner.get("/owner/jobs/" + job["token"]))
main = lambda t: re.sub(r"<[^>]*>", " ", t.split("<main")[1].split("</main")[0])
check("owner's page", "Ben has your request" in mine() and "Wheel bearings" in mine() and "Pulse Check" not in main(mine()), main(mine())[:900])
check("no report page", owner.get("/owner/jobs/" + job["token"] + "/report").status_code == 302)

admin = client()
admin.post("/login", data={"email": "concierge", "password": "test-pass"})
with admin.session_transaction() as s:
    s["csrf"] = "t"
url = "/concierge/jobs/" + job["id"]
page = lambda u=url: text(admin.get(u))
check("on Concierge's list", "Chassis service for Jayco" in page("/concierge") and "Build Pat" not in page("/concierge") and "Call Pat" not in page("/concierge"))
check("jobs list says what it is", "Chassis service: Left wheel squeals." in page("/concierge/jobs"))
check("no Pulse Check card or call", 'id="pulse-check"' not in page() and 'id="call"' not in page() and 'id="brief-form"' in page())
check("builder sends you back", admin.get(url + "/report").status_code == 302 and admin.get(url + "/brief").status_code == 302)
rec = lambda u: page(u).count("Recommended</span>")
check("matched on servicing", (rec(url), rec("/concierge/jobs/" + house["id"])) == (2, 1))
both = job_of(svc(service="Chassis and house service"))
check("both needs both", rec("/concierge/jobs/" + both["id"]) == 1)
admin.post(url, data={"csrf": "t", "action": "referral-send", "repairer_id": rid})
ref = site.db.referrals(CON, job["id"])[0]
with site.app.test_request_context():
    t = site._brief_text(job, ref)
check("text to the repairer", "chassis service for you to price" in t and "fault" not in t)

rep = client()
with rep.session_transaction() as s:
    s["repairer_id"] = rid
rurl = "/repairer/jobs/" + ref["brief_token"]
t = text(rep.get(rurl))
check("repairer sees the request", "Service request" in t and "Left wheel squeals" in t and "Wheel bearings" in t and "Repair brief" not in t)
check("repairer can't see who", "Testlast" not in t and "0400 000 000" not in t and "pat@example" not in t)
check("their inbox says service", any("New service brief" in c["message"] for c in site.db.comms(CON, job["id"]) if c["kind"] == "notice"))
check("a photo is shared", "/photos/" in t)

check("asks what the price includes", "What's included in your price?" in rep.get(rurl).text)
day = (datetime.date.today() + datetime.timedelta(days=9)).isoformat()
rep.post(rurl + "/respond", data={"csrf": "t", "action": "quote", "quote_price": "450", "quote_note": "Grease and seals included",
                                  "quote_date": day, "quote_time": "08:00", "quote_duration": "180"})
ref = site.db.referrals(CON, job["id"])[0]
check("quote saved with three hours set aside", (ref["status"], ref["quote_amount_cents"], ref["quote_duration_mins"]) == ("quoted", 45000, 180), dict(ref))
check("owner sees the quote", "$450" in mine() and "Grease and seals included" in mine())
# ---- to the end, on every page that words it
CON.execute("UPDATE referrals SET status='booked', quote_amount_cents=45000, booked_at=?, repairer_done_at=? WHERE id=?",
            (site.db.now(), site.db.now(), ref["id"]))
CON.commit()
t = main(mine())
check("owner confirms a service", "Is the service done?" in t and "Confirm service done" in t and not re.search(r"\b[Rr]epair(ed)?\b", t),
      re.findall(r".{0,60}\b[Rr]epair(?:ed)?\b.{0,30}", t))
for who, t in (("Concierge", main(page())), ("repairer", main(text(rep.get(rurl))))):
    check(who + " page says service", not re.search(r"\b[Rr]epair(ed)?\b", t), re.findall(r".{0,60}\b[Rr]epair(?:ed)?\b.{0,30}", t))
for u in ("/concierge", "/concierge/jobs", "/concierge/repairers"):
    check(u + " loads", admin.get(u).status_code == 200)
for u in ("/repairer", "/repairer/jobs", "/repairer/jobs?view=calendar", "/repairer/profile"):
    check(u + " loads", rep.get(u).status_code == 200)
check("profile offers servicing", 'value="Chassis servicing" checked' in rep.get("/repairer/profile").text)

print("\n" + ("all service checks passed" if not FAILED else f"{len(FAILED)} failed: " + ", ".join(FAILED)))
sys.exit(bool(FAILED))
