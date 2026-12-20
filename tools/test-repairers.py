"""Repairers: where they work from, how far they travel, and licences for
licensed work. Runs on a throwaway database with a made-up address service.

    PYTHONUTF8=1 python tools/test-repairers.py
"""
import io
import json
import os
import re
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
tmp = tempfile.mkdtemp(prefix="vp-rep-")
os.environ.update(DATA_DIR=tmp, ADMIN_PASSWORD="x", SECRET_KEY="t", GEOAPIFY_KEY="made-up", CLERK_PUBLISHABLE_KEY="",
                  ACCOUNT_SWITCH="", SMTP_HOST="", NOTIFY_WEBHOOK_URL="", STRIPE_SECRET_KEY="")
sys.path.insert(0, os.path.join(ROOT, "site"))
import app as m  # noqa: E402

failed = 0


def want(ok, what):
    global failed
    if not ok:
        failed += 1
        print("FAIL", what)


POINTS = {"4556": (-26.69, 153.05, "Buderim"), "4551": (-26.80, 153.13, "Caloundra"), "4215": (-27.97, 153.41, "Southport"),
          "4670": (-24.87, 152.35, "Bundaberg")}
asked, up = [], [True]


def made_up(path, **p):
    asked.append((path, p["text"]))
    if not up[0]:
        return None
    code = m.areas.postcode_of(p["text"])
    if code not in POINTS:
        return []
    lat, lng, town = POINTS[code]
    x = {"lat": lat, "lon": lng, "postcode": code, "suburb": town, "state": "Queensland", "state_code": "QLD"}
    if "wattle" in p["text"].lower():
        x.update(street="Wattle Street", housenumber="12" if "12 " in p["text"] else "")
    return [x]


m._geo_get = made_up
soon = (m.datetime.date.today() + m.datetime.timedelta(days=200)).isoformat()


def client(**session):
    c = m.app.test_client()
    with c.session_transaction() as s:
        s.update(csrf="k", **session)
    return c


def licence(i, expires=soon, kind=None):
    d = {f"licfile_{i}": (io.BytesIO(b"%PDF-1.4 test"), "licence.pdf"), f"licexp_{i}": expires}
    return dict(d, **({f"lictype_{i}": kind} if kind else {}))


def apply(email, **over):
    d = {"csrf": "k", "business": "Test Vans", "abn": "51 824 753 556", "name": "Sam Tester", "phone": "0491 570 006", "email": email,
         "service_type": "Mobile", "service_address": "12 Wattle Street, Buderim QLD 4556", "radius_km": "50",
         "categories": ["Fridge"], "payments": ["Cash"], "hourly_rate": "120", "agree": "on"}
    d.update(over)
    r = client().post("/repairer/signup", data={k: v for k, v in d.items() if v is not None}, content_type="multipart/form-data")
    with m.app.app_context():
        return r, m.db.repairer_by_email(m.con, email)


# The form: service type straight after email, the rest hidden until it's picked.
page = client().get("/repairer/signup").get_data(as_text=True)
at = [page.index(x) for x in ('name="email"', 'name="service_type"', 'name="workshop_address"', 'name="service_address"', 'name="radius_km"', 'name="categories"')]
want(at == sorted(at), "sign-up field order")
want(len(re.findall(r'data-for="\w+"[^>]* hidden', page)) == 3, "address and radius start hidden")
want('<option value="">Choose a distance' in page and not re.search(r'selected>\d+ km', page), "the radius starts empty")
want('name="area"' not in page, "no separate area box")

# Addresses.
r, rep = apply("mobile@example.com")
want(r.status_code == 302 and rep, "mobile sign-up goes through")
want(rep and (rep["radius_km"], rep["address_ok"], rep["area"]) == (50, "yes", "Within 50 km of Buderim QLD 4556"), "mobile details saved")
want(rep and abs(rep["lat"] + 26.69) < .01, "map point saved")
for email, over, words in [
        ("a@example.com", {"service_address": ""}, "service address"),
        ("b@example.com", {"service_address": "12 Wattle Street"}, "suburb and postcode"),
        ("c@example.com", {"radius_km": "7"}, "how far you travel"),
        ("c@example.com", {"radius_km": "150"}, "how far you travel"),
        ("c@example.com", {"radius_km": ""}, "how far you travel"),
        ("d@example.com", {"service_type": "Workshop"}, "workshop address"),
        ("e@example.com", {"service_type": None}, "how you work")]:
    r, rep = apply(email, **over)
    want(not rep and words in r.get_data(as_text=True), "refused: " + words)
r, rep = apply("shop@example.com", service_type="Workshop", workshop_address="12 Wattle Street, Southport QLD 4215")
want(rep and rep["workshop_address"] and not rep["service_address"] and rep["area"] == "Southport QLD 4215", "workshop details saved")
up[0] = False
r, rep = apply("down@example.com")
want(rep and rep["lat"] is None and rep["address_ok"] == "", "still works while the address service is down")
up[0] = True

# The search box.
c = client()
got = c.post("/address/search", data={"csrf": "k", "q": "unit 3/12 wattle st 4556"}).get_json()
want(got["items"] and got["items"][0]["label"] == "unit 3/12 Wattle Street, Buderim QLD 4556", "keeps the unit number: %s" % got)
want(c.post("/address/search", data={"q": "12 wattle"}).status_code == 400, "search needs the form token")
pick = got["items"][0]
n = len(asked)
r, rep = apply("pick@example.com", service_address=pick["label"], service_address_pick=pick["pick"])
want(rep and rep["address_ok"] == "yes" and len(asked) == n, "a picked address isn't looked up again")
r, rep = apply("fake@example.com", service_address="12 Wattle Street, Southport QLD 4215", service_address_pick=pick["pick"])
want(rep and "Southport" in rep["area"], "a pick for another address is ignored")

# Licences at sign-up.
for email, cats, extra, ok in [
        ("g1@example.com", ["Gas"], {}, False), ("g2@example.com", ["Gas"], licence(0), True),
        ("g3@example.com", ["Gas"], licence(0, "2020-01-01"), False), ("v1@example.com", ["240V power"], licence(0), False),
        ("v2@example.com", ["240V power"], licence(1), True), ("ac@example.com", ["Air-conditioning"], licence(2, kind="Electrical"), True),
        ("ac2@example.com", ["Air-conditioning"], licence(2, kind="Gas"), False), ("none@example.com", ["Brakes and running gear"], {}, True)]:
    r, rep = apply(email, categories=cats, **extra)
    want(bool(rep) == ok, email + " " + str(cats))
with m.app.app_context():
    for x in m.db.repairers(m.con):
        m.db.update_repairer(m.con, x["id"], approval_status="approved", active=1)
    rid = {x["email"].split("@")[0]: x["id"] for x in m.db.repairers(m.con)}
    want([d["license_type"] for d in m._license_docs(rid["ac"])] == ["Electrical"], "the licence type picked is kept")

    # Distance.
    mob, shop, down = (m.db.get_repairer(m.con, rid[k]) for k in ("mobile", "shop", "down"))
    want(m._covers(mob, "Caloundra", "4551") is True, "17 km is inside 50 km")
    want(m._covers(mob, "Southport", "4215") is False, "146 km is outside 50 km")
    n = len(asked)
    m._covers(mob, "Caloundra", "4551")
    want(len(asked) == n, "each suburb is looked up once")
    m.db.update_repairer(m.con, mob["id"], radius_km=200)
    want(m._covers(m.db.get_repairer(m.con, mob["id"]), "Southport", "4215") is True, "a bigger radius covers it")
    want(m._covers(shop, "Southport", "4215") is True and m._covers(shop, "Bundaberg", "4670") is False, "workshops take vans near them")
    want(m._covers(down, "Caloundra", "4551") is True, "no map point: goes by region")
    gone = dict(mob, lat=None, lng=None, area="Within 50 km of Ipswich QLD 4305")
    want(m._covers(gone, "Chermside", "4032") is None, "a distance that can't be measured isn't a no")
    want(m._covers(dict(gone, service_type="Workshop", radius_km=0), "Chermside", "4032") is False, "another region is a no")

# A licensed job.
with m.app.app_context():
    cols = {"id": "JTEST1", "created_at": m.db.now(), "status": "sent", "name": "Pat Owner", "phone": "0491 570 156", "email": "pat@example.com",
            "suburb": "Buderim", "category": "Fridge not cooling", "van": "Jayco", "token": "tok", "brief_token": "btok",
            "intake_json": json.dumps({"postcode": "4556"}), "report_json": json.dumps({"branch": "fridge", "licences": ["Gas"]})}
    have = {r[1]: r for r in m.con.execute("PRAGMA table_info(jobs)")}
    for k, r in have.items():
        if r[3] and r[4] is None and k not in cols:
            cols[k] = 0 if "INT" in r[2] else ""
    cols = {k: v for k, v in cols.items() if k in have}
    m.con.execute(f"INSERT INTO jobs ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})", list(cols.values()))
    m.con.commit()
    job = m.db.get_job(m.con, "JTEST1") if hasattr(m.db, "get_job") else m.con.execute("SELECT * FROM jobs").fetchone()
    want(m._job_licences(job) == ["Gas"], "the job asks for a gas licence")
m._can_brief = lambda job: True


def sent():
    with m.app.app_context():
        return {r["repairer_id"] for r in m.db.referrals(m.con, "JTEST1")}


boss = client(admin=True)
html = boss.get("/concierge/jobs/JTEST1").get_data(as_text=True)
row = html[html.index(f'value="{rid["mobile"]}"') - 60:][:200]
want("data-locked" in row and "No current gas licence" in html, "an unlicensed repairer can't be ticked")
want("only repairers with a gas licence" in html, "the job says which licence it needs")
boss.post("/concierge/jobs/JTEST1", data={"csrf": "k", "action": "referral-send", "repairer_id": [rid["mobile"], rid["g2"]]})
want(not sent(), "nothing goes out when one isn't licensed")
with m.app.app_context():
    was = m.db.get_repairer(m.con, rid["g2"])
    m.db.update_repairer(m.con, rid["g2"], lat=None, lng=None, radius_km=0, area="Bundaberg")
html = boss.get("/concierge/jobs/JTEST1").get_data(as_text=True)
row = html[html.index(f'value="{rid["g2"]}"') - 60:][:200]
want("data-locked" in row and "cover Buderim QLD" in html, "a repairer outside the area can't be ticked")
want("None of your repairers can take this job" in html and 'id="brief-send"' not in html, "no send button when nobody can take it")
out = boss.post("/concierge/jobs/JTEST1", data={"csrf": "k", "action": "referral-send", "repairer_id": [rid["g2"]]}, follow_redirects=True).get_data(as_text=True)
want(not sent() and "cover Buderim QLD. Nothing was sent" in out, "and nothing goes out to one")
with m.app.app_context():
    m.db.update_repairer(m.con, rid["g2"], **{k: was[k] for k in ("lat", "lng", "radius_km", "area")})
boss.post("/concierge/jobs/JTEST1", data={"csrf": "k", "action": "referral-send", "repairer_id": [rid["g2"]]})
want(sent() == {rid["g2"]}, "the licensed one gets it")
with m.app.app_context():
    m.con.execute("UPDATE repairer_licenses SET expires_at = '2020-01-01' WHERE repairer_id = ?", (rid["g2"],))
    m.con.commit()
gas = client(repairer_id=rid["g2"])
want("needs-licence" in gas.get("/repairer/jobs/btok").get_data(as_text=True), "the quote form is held back once it expires")
r = gas.post("/repairer/jobs/btok/respond", data={"csrf": "k", "action": "quote", "quote_price": "200"})
want(r.headers.get("Location", "").endswith("/repairer/licences"), "no quote without a current licence")

# Profile and the Concierge forms ask for the same things.
for path, c in (("/repairer/profile", gas), ("/concierge/repairers", boss), ("/repairer", gas), ("/repairer/licences", gas)):
    want(c.get(path).status_code == 200, path + " opens")
base = {"csrf": "k", "name": "Sam", "business": "Vans", "phone": "0491 570 006", "email": "none@example.com", "hourly_rate": "130", "abn": "51 824 753 556",
        "payments": ["Cash"], "service_type": "Mobile", "service_address": "12 Wattle Street, Buderim QLD 4556", "radius_km": "100"}
me = client(repairer_id=rid["none"])
me.post("/repairer/profile", data=dict(base, categories=["Gas"]), content_type="multipart/form-data")
with m.app.app_context():
    want("Gas" not in m.db.get_repairer(m.con, rid["none"])["categories"], "profile won't add gas without a licence")
me.post("/repairer/profile", data=dict(base, categories=["Gas"], **licence(0)), content_type="multipart/form-data")
with m.app.app_context():
    x = m.db.get_repairer(m.con, rid["none"])
    want(x["categories"] == "Gas" and x["radius_km"] == 100 and x["area"].startswith("Within 100 km"), "profile saves with one")
boss.post("/concierge/repairers", data=dict(base, action="add", email="new@example.com", categories=["240V power"]), content_type="multipart/form-data")
with m.app.app_context():
    want(not m.db.repairer_by_email(m.con, "new@example.com"), "Concierge can't add 240V without a licence")
boss.post("/concierge/repairers", data=dict(base, action="add", email="new@example.com", categories=["240V power"], **licence(1)), content_type="multipart/form-data")
with m.app.app_context():
    want(m.db.repairer_by_email(m.con, "new@example.com"), "Concierge can with one")

print(f"\n{failed} check(s) failed" if failed else "\nall repairer checks passed")
sys.exit(1 if failed else 0)
