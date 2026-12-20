#!/usr/bin/env python3
"""The free Pulse Check, from the owner's form to the repairer, on a throwaway database.

    python3 tools/test-pulse-check.py
"""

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
                           area="Sunshine Coast", categories="Power and battery", hourly_rate="120",
                           service_type="Mobile", payments="Cash")

# ---- the pages
home, form = owner.get("/").text, owner.get("/start").text
check("home page says free, no price", "Free" in home and "$39" not in home and "video" not in home.lower())
check("form has no payment or video", "payment" not in form.lower() and "video" not in form.lower() and "$39" not in form)
check("place is asked before the fault", form.index('data-step="place"') < form.index('data-step="category"'))
for p in ("/terms", "/privacy"):
    t = owner.get(p).text
    check(p + " has no price, payment or video", "$" not in re.sub(r"<(script|style).*?</\1>", "", t, flags=re.S)
          and "payment provider" not in t and "video" not in t.lower())

for p in ("/", "/start", "/terms", "/privacy", "/login", "/repairer/signup"):
    check(p + " has no phone number", not re.search(r"0490|tel:(?!000)", owner.get(p).text))

# ---- no repairer near them
near = lambda s, p="": owner.post("/start/area", data={"csrf": "t", "suburb": s, "postcode": p}).get_json()["near"]
check("area answers", (near("Buderim"), near("Bundaberg"), near("Nowhereville")) == (True, False, None))
r = send(suburb="Bundaberg", postcode="4670")
check("uncovered place makes no job", r.status_code == 200 and "not in your area yet" in r.text.replace("&rsquo;", "'")
      and not site.db.listing(CON))
wait = lambda **k: owner.post("/start/waiting", data={"csrf": "t", "inline": "1", "suburb": "Bundaberg", **k})
check("waiting list takes an email", wait(email="lee@example.com").get_json()["ok"])
wait(email="Lee@example.com")
check("the same email twice is one row", len(site.db.waiting(CON)) == 1)
check("a bad email is refused", not wait(email="nope").get_json()["ok"] and not wait(email="a@b.co,c@d.co").get_json()["ok"])
check("needs the form token", owner.post("/start/waiting", data={"email": "a@b.co", "suburb": "x"}).status_code == 400)

# ---- sending one, no photo
r = send()
job = job_of(r)
check("free job is ready to build", (job["amount_cents"], job["paid"], job["status"], job["stopped"]) == (0, 1, "new", 0), job)
t = owner.get("/thanks/" + job["token"]).text
check("thanks page fits a free one", " call" not in t and "$" not in re.sub(r"<(script|style).*?</\1>", "", t, flags=re.S) and "Paid" not in t)
t = owner.get("/owner/jobs/" + job["token"]).text
check("owner's page has no payment", "ayment" not in t and "To go to repairers" in t and " call " not in t)
t = send(agree="").text
check("still asks them to agree", "a tick to say you agree" in t)
stop = job_of(send(safety=site.DANGER[0]))
check("no number on the stop, thanks or job pages", not any(re.search(r"0490|tel:(?!000)", owner.get(u).text) for u in (
    "/stop/" + stop["token"], "/thanks/" + job["token"], "/owner/jobs/" + job["token"])))
check("safety stop is still a stop", stop["stopped"] == 1 and stop["status"] == "closed")

admin = client()
admin.post("/login", data={"email": "concierge", "password": "test-pass"})
with admin.session_transaction() as s:
    s["csrf"] = "t"
url = "/concierge/jobs/" + job["id"]
act = lambda **k: admin.post(url, data={"csrf": "t", **k})
page = lambda u=url: admin.get(u).text.replace("&#39;", "'")
check("it is on Concierge's list", "Build Pat's Pulse Check" in page("/concierge") and "paid and waiting" not in page("/concierge"))
check("jobs list shows it, not the safety stop", job["id"] in page("/concierge/jobs") and stop["id"] not in page("/concierge/jobs"))
check("no payment card, no brief yet", 'id="payment"' not in page() and 'id="brief-form"' not in page())

# ---- the brief
act(action="ready")
act(action="texted", audience="owner", sent="1")
check("brief is ready to go, no call first", "Find a repairer for Pat" in page("/concierge") and 'id="brief-form"' in page()
      and 'id="call"' not in page() and "To be called" not in page())
act(action="referral-send", repairer_id=rid)
refs = site.db.referrals(CON, job["id"])
check("brief sent", len(refs) == 1)
rep = client()
t = rep.get("/repairer/jobs/" + refs[0]["brief_token"]).text
check("repairer doesn't see who", "Testlast" not in t and "0400 000 000" not in t)

# ---- photos
job2 = job_of(send(photos=[(io.BytesIO(jpeg()), "a.jpg"), (io.BytesIO(b"v"), "b.mp4")]))
ups = site.db.uploads(CON, job2["id"])
check("photo kept, video dropped", [u["kind"] for u in ups] == ["photo"])
url = "/concierge/jobs/" + job2["id"]
act(action="ready")
act(action="referral-send", repairer_id=rid)
tok = site.db.referrals(CON, job2["id"])[0]["brief_token"]
link = f"/repairer/jobs/{tok}/photos/{ups[0]['id']}"
check("repairer's page shows the photo", link in rep.get("/repairer/jobs/" + tok).text)
got = rep.get(link).data
check("photo place is taken out", b"GPS" not in got and got[:2] == b"\xff\xd8" and got.endswith(b"DATA\xff\xd9"), got)
check("photo keeps its direction", b"\x01\x12\0\x03\0\0\0\x01\0\x06" in got and b"\xff\xdb\0\x04ab" in got, got)
check("another job's link can't open it", rep.get(f"/repairer/jobs/{refs[0]['brief_token']}/photos/{ups[0]['id']}").status_code == 404)
told = json.loads(job2["intake_json"])
told.pop("share_photos")
site.db.update(CON, job2["id"], intake_json=json.dumps(told))
check("earlier owners' photos stay private", rep.get(link).status_code == 404 and link not in rep.get("/repairer/jobs/" + tok).text)

# ---- an area gets a repairer
check("waiting area shown, nothing to do yet", "Bundaberg" in page("/concierge/repairers") and "Tell 1 owner" not in page("/concierge"))
site.db.add_repairer(CON, name="Kim", business="Bundy Vans", area="Bundaberg", categories="", hourly_rate="100",
                     service_type="Mobile", payments="Cash")
if near("Bundaberg"):
    check("told to email them", "Tell 1 owner in Bundaberg" in page("/concierge") and "bcc=lee@example.com" in page("/concierge/repairers"))
    ids = str(site.db.waiting(CON)[0]["id"])
    admin.post("/concierge/repairers", data={"csrf": "t", "action": "waiting-done", "ids": ids})
    check("done clears it", not site.db.waiting(CON) and "Tell 1 owner" not in page("/concierge"))
else:
    check("Bundaberg can be covered", False)

# ---- sending it to the owner from the job page
job3 = job_of(send(name="Sam Sendtest", email="sam@example.com"))
url3 = "/concierge/jobs/" + job3["id"]
post3 = lambda **d: admin.post(url3, data=dict(csrf="t", **d), follow_redirects=True)
post3(action="owner-send")
check("can't send before it's published", site.db.get(CON, job3["id"])["status"] != "sent" and "Send to owner" not in page(url3))
after = post3(action="ready").text
check("publishing sends it to the owner", site.db.get(CON, job3["id"])["status"] == "sent" and "Sent to owner" in after and "Send to owner" not in after)
check("text is still offered", 'data-audience="owner"' in after)
check("the text to the owner needs Concierge", "Pulse Check for" in page("/concierge") and "ready to read" in page("/concierge"))
check("owner is told in their inbox", any(c["kind"] == "notice" and c["recipient"] == "owner" for c in site.db.comms(CON, job3["id"])))

print()
if FAILED:
    sys.exit(f"{len(FAILED)} check(s) failed: " + ", ".join(FAILED))
print("all pulse check checks passed")
