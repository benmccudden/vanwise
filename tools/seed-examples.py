#!/usr/bin/env python3
"""Seed example jobs + repairers into the local demo database.

    python3 tools/seed-examples.py

Creates fictional-but-realistic demo data (marked by business/owner names
below) so the admin lists, job pages and follow-ups can be eyeballed.
Safe to re-run: exits if the example repairers already exist.
"""

import datetime
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "site"))
import db  # noqa: E402

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "app.db")
con = db.init(DATA)


def ago(days=0, hours=0):
    t = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=days, hours=hours)
    return t.isoformat(timespec="seconds")


REPAIRERS = [
    dict(name="Mark Thompson", business="Sunshine Coast Mobile Caravan Repairs",
         phone="0400 210 345", email="mark@scmobilevans.example",
         area="Caloundra to Noosa", categories="Fridge, 12V charging, air-conditioning",
         payments="Cash, Bank Transfer", service_type="Mobile",
         hourly_rate="120",
         notes="Example repairer. Mobile, usually same-week bookings for fridge work."),
    dict(name="Sarah Nguyen", business="Brisbane North Caravan Service",
         phone="0400 210 346", email="sarah@bncaravanservice.example",
         area="North Brisbane (workshop)", categories="All caravan faults",
         payments="Cash, EFTPOS, Bank Transfer", service_type="Workshop",
         hourly_rate="150",
         notes="Example repairer. Workshop-based, can take water and 12V jobs."),
    dict(name="Josh McAllister", business="Gold Coast Mobile Van Tech",
         phone="0400 210 347", email="josh@gcmobilevantech.example",
         area="Gold Coast and hinterland", categories="Fridge, water, 12V",
         payments="Cash, Bank Transfer", service_type="Mobile",
         hourly_rate="110",
         notes="Example repairer. Mobile, good for fridge element swaps."),
    dict(name="Karen Doyle", business="Wide Bay Caravan Repairs",
         phone="0400 210 348", email="karen@widebaycaravans.example",
         area="Hervey Bay and Bundaberg", categories="Fridge, plumbing, 12V",
         payments="Cash, EFTPOS, Bank Transfer", service_type="Workshop",
         hourly_rate="140",
         notes="Example repairer. Covers the Wide Bay parks in summer."),
    dict(name="Peter Sloane", business="Toowoomba Caravan & RV",
         phone="0400 210 349", email="peter@toowoombacaravan.example",
         area="Toowoomba and Darling Downs", categories="All caravan faults",
         payments="Cash, EFTPOS, Bank Transfer", service_type="Workshop",
         hourly_rate="155",
         notes="Example repairer. Workshop-based."),
    dict(name="Emily Hart", business="Lockyer Mobile Caravan Repairs",
         phone="0400 210 350", email="emily@lockyervans.example",
         area="Ipswich and Lockyer Valley", categories="Water pumps, 12V, fridge",
         payments="Cash, Bank Transfer", service_type="Mobile",
         hourly_rate="115",
         notes="Example repairer. Mobile."),
]

if any(r["business"] in {x["business"] for x in REPAIRERS} for r in db.repairers(con)):
    print("Example repairers already present — nothing to do.")
    sys.exit(0)

def make_logo(rid, business, idx):
    palette = ["#0d4472", "#1498dd", "#1f6b46", "#b45f12", "#6d4c9f", "#8c3a22"]
    color = palette[sum(rid.encode()) % len(palette)]
    initials = "".join(w[0] for w in business.split()[:2]).upper()
    if idx % 3 == 0:
        deco = '<circle cx="60" cy="60" r="44" fill="none" stroke="#ffffff" stroke-opacity=".45" stroke-width="4"/>'
    elif idx % 3 == 1:
        deco = '<path d="M0 96 C30 82 60 108 90 94 S118 88 120 92 L120 120 L0 120 Z" fill="#ffffff" opacity=".28"/>'
    else:
        deco = '<circle cx="94" cy="26" r="13" fill="#ffffff" opacity=".5"/>'
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120">'
           f'<rect width="120" height="120" rx="24" fill="{color}"/>{deco}'
           f'<text x="60" y="72" font-family="Arial, sans-serif" font-size="42" font-weight="bold" '
           f'fill="#ffffff" text-anchor="middle">{initials}</text></svg>')
    outdir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..",
                          "site", "static", "img", "repairer-logos")
    os.makedirs(outdir, exist_ok=True)
    fname = rid + ".svg"
    with open(os.path.join(outdir, fname), "w", encoding="utf-8") as f:
        f.write(svg)
    db.update_repairer(con, rid, logo_path=fname)


repairer_ids = {}
for i, r in enumerate(REPAIRERS):
    repairer_ids[r["business"]] = db.add_repairer(con, **r)
    make_logo(repairer_ids[r["business"]], r["business"], i)
print("repairers:", len(repairer_ids))

# Reuse the demo job's published report state shape for published examples.
demo = db.get(con, "J6EA68A82")
demo_state = db.report_state(demo) if demo else {}
demo_uploads = db.uploads(con, "J6EA68A82") if demo else []


def published_state(ref, van, owner, date):
    state = dict(demo_state)
    state.update({"ref": ref, "date": date, "van": van, "owner": owner})
    return state


def intake(**kw):
    base = {"safety": "No", "name": "", "phone": "", "email": "", "suburb": "",
            "van": "", "category": "", "story": ""}
    base.update(kw)
    return json.dumps(base, ensure_ascii=False)


def make_job(fields, created, **updates):
    job_id, token = db.new_job(con, **fields)
    updates["created_at"] = created
    db.update(con, job_id, **updates)
    return job_id, token


def attach_first_upload(job_id, original):
    if demo_uploads:
        u = demo_uploads[0]
        db.add_upload(con, job_id, u["stored"], original, u["mime"], u["size"], u["kind"])


jobs = []

jid, tok = make_job(
    dict(name="Margaret Wilson", phone="0412 555 014", email="margaret.wilson@example.com",
         suburb="Caloundra", van="2019 Jayco Journey Outback", category="Fridge not cooling",
         story="The fridge cools fine on 240V at the van park, but on gas it only gets "
               "lukewarm and the freezer side stays warm too. We are heading home Sunday "
               "and hoping to keep the food cold on the drive.",
         intake_json=intake(name="Margaret Wilson", phone="0412 555 014",
                            email="margaret.wilson@example.com", suburb="Caloundra",
                            van="2019 Jayco Journey Outback", category="Fridge not cooling",
                            story="The fridge cools fine on 240V at the van park, but on gas "
                                  "it only gets lukewarm and the freezer side stays warm too.")),
    created=ago(hours=2), status="new", paid=0, amount_cents=3900)
jobs.append(("new/unpaid", jid, tok))

jid, tok = make_job(
    dict(name="David Chen", phone="0423 555 018", email="david.chen@example.com",
         suburb="Noosa Heads", van="2021 Network Highway", category="Power and battery",
         story="House battery goes flat overnight even with the van plugged in at the park. "
               "Solar shows charging during the day. Fridge is the 12V compressor type.",
         intake_json=intake(name="David Chen", phone="0423 555 018",
                            email="david.chen@example.com", suburb="Noosa Heads",
                            van="2021 Network Highway", category="Power and battery",
                            story="House battery goes flat overnight even with the van "
                                  "plugged in at the park.")),
    created=ago(days=1), status="building", paid=1, amount_cents=3900,
    payment_ref="pi_example002")
db.set_report(con, jid, {**demo_state, "ref": jid, "van": "2021 Network Highway",
                         "owner": "David Chen", "date": "14 Dec",
                         "fault": "House battery flat overnight",
                         "cause": "Battery at end of life or a parasitic draw overnight.",
                         "why": "Solar shows charging by day, but voltage collapses overnight even plugged in; that pattern fits a battery that will not hold charge or something drawing on it all night.",
                         "suspected": "Failing house battery or parasitic draw",
                         "confirmed": "Solar charging during the day; plugged in at the park overnight",
                         "checks": ["volts"], "part": "battery", "labour": "0.5\u20131 hour",
                         "band": "$400\u2013$700", "bandExact": "$350\u2013$550",
                         "higherIf": "the draw is in the fridge or charger circuit",
                         "safety": "safe", "safetyExtra": "",
                         "diy": "licensed",
                         "diyWhy": "Battery and charger work: licensed auto electrician recommended.",
                         "change": "If the battery holds 12.6V at rest in the morning, look for the parasitic draw instead.",
                         "confidence": "Possible", "located": "Noosa Heads", "moving": "",
                         "fixerType": "workshop",
                         "toldYou": "House battery goes flat overnight even with the van plugged in at the park."})
attach_first_upload(jid, "battery-box.jpg")
jobs.append(("building/paid", jid, tok))

jid, tok = make_job(
    dict(name="Julie Parker", phone="0434 555 021", email="julie.parker@example.com",
         suburb="Gympie", van="2018 Windsor Rapid", category="Fridge not cooling",
         story="Three-way fridge will not cool on 12V while driving but is fine on 240V. "
               "Freezer works. Tow plug was replaced last month, which is when it started.",
         intake_json=intake(name="Julie Parker", phone="0434 555 021",
                            email="julie.parker@example.com", suburb="Gympie",
                            van="2018 Windsor Rapid", category="Fridge not cooling",
                            story="Three-way fridge will not cool on 12V while driving "
                                  "but is fine on 240V.")),
    created=ago(days=2), status="ready", paid=1, amount_cents=3900,
    payment_ref="pi_example003", report_ready=1)
db.set_report(con, jid, published_state(jid, "2018 Windsor Rapid", "Julie Parker", "13 Dec"))
attach_first_upload(jid, "fridge-terminal.jpg")
db.log_comm(con, jid, "intake", "Intake received · Fridge not cooling · Gympie", channel="system")
db.log_comm(con, jid, "assessment", "Assessment published.", channel="admin")
jobs.append(("ready/paid", jid, tok))

jid, tok = make_job(
    dict(name="Tom Becker", phone="0445 555 027", email="tom.becker@example.com",
         suburb="Hervey Bay", van="2020 Essential Meridian", category="Fridge not cooling",
         story="Fridge stopped cooling on gas a couple of weeks ago. Works on 240V. "
               "Lit it three times, it lights but the cooling unit on the back barely "
               "gets warm.",
         intake_json=intake(name="Tom Becker", phone="0445 555 027",
                            email="tom.becker@example.com", suburb="Hervey Bay",
                            van="2020 Essential Meridian", category="Fridge not cooling",
                            story="Fridge stopped cooling on gas. Works on 240V.")),
    created=ago(days=9), status="sent", paid=1, amount_cents=3900,
    payment_ref="pi_example004", report_ready=1, sent_at=ago(days=8))
db.set_report(con, jid, {**published_state(jid, "2020 Essential Meridian", "Tom Becker", "7 Dec"),
                         "fault": "Fridge does not cool on gas",
                         "cause": "Gas jet partly blocked, so burner heat output is too low to drive the cooling unit.",
                         "why": "It lights each time and stays lit, but the back of the fridge barely gets warm and the temperature does not pull down. On 240V it cools, so the cooling unit itself is working; the gas side is not putting enough heat in.",
                         "suspected": "Partially blocked gas jet or burner tube",
                         "confirmed": "Works on 240V; lights on gas but barely warms the cooling unit",
                         "checks": [], "part": "none", "labour": "1\u20131.5 hours",
                         "band": "$200\u2013$400", "bandExact": "$300\u2013$450",
                         "higherIf": "the burner tube or thermocouple needs replacing",
                         "safety": "limits",
                         "safetyExtra": "Run the fridge on 240V until the gas side is serviced; do not travel on gas with a weak flame.",
                         "diy": "licensed", "diyWhy": "Gas work: licensed gas fitter only.",
                         "change": "If the flame is strong and blue, run a thermometer test on gas before condemning the cooling unit.",
                         "confidence": "Likely", "located": "Hervey Bay", "moving": "",
                         "fixerType": "licensed",
                         "toldYou": "Fridge stopped cooling on gas a couple of weeks ago. Works on 240V."})
attach_first_upload(jid, "fridge-back.jpg")
db.log_comm(con, jid, "intake", "Intake received · Fridge not cooling · Hervey Bay", channel="system")
db.log_comm(con, jid, "assessment", "Assessment published.", channel="admin")
db.log_comm(con, jid, "texted", "owner: Text sent marked by Ben.",
            channel="sms (your phone)", recipient="0445 555 027")
db.log_comm(con, jid, "status", "Status ready -> sent (owner texted).", channel="system")
rid = repairer_ids["Wide Bay Caravan Repairs"]
fid = db.send_referral(con, jid, rid, True)
con.execute("UPDATE referrals SET sent_at = ? WHERE id = ?", (ago(days=5), fid))
con.commit()
db.log_comm(con, jid, "referral",
            "Repair brief sent to Wide Bay Caravan Repairs (covered by purchase agreement).",
            channel="manual", recipient="0400 210 348")
jobs.append(("sent/paid + referral", jid, tok))

jid, tok = make_job(
    dict(name="Sandra O'Brien", phone="0456 555 033", email="sandra.obrien@example.com",
         suburb="Toowoomba", van="2017 Avida Espalande", category="Water, pumps and plumbing",
         story="Water pump runs constantly and the tank empties overnight. No obvious "
               "leak under the van. Pump only stops when I switch it off at the panel.",
         intake_json=intake(name="Sandra O'Brien", phone="0456 555 033",
                            email="sandra.obrien@example.com", suburb="Toowoomba",
                            van="2017 Avida Espalande", category="Water, pumps and plumbing",
                            story="Water pump runs constantly and the tank empties overnight.")),
    created=ago(days=3), status="new", paid=0, amount_cents=3900)
jobs.append(("new/unpaid water", jid, tok))

jid, tok = make_job(
    dict(name="Kenji Watanabe", phone="0467 555 039", email="",
         suburb="Caboolture", van="2016 Jayco Sterling", category="Something else",
         story="Strong gas smell near the fridge vent after lighting it.",
         safety="Smell of gas", amount_cents=0,
         intake_json=intake(name="Kenji Watanabe", phone="0467 555 039", suburb="Caboolture",
                            van="2016 Jayco Sterling", category="Something else",
                            safety="Smell of gas",
                            story="Strong gas smell near the fridge vent after lighting it.")),
    created=ago(days=4), status="closed", paid=0, amount_cents=0)
db.log_comm(con, jid, "intake", "Safety stop job created (free, closed): Smell of gas",
            channel="system")
jobs.append(("closed safety", jid, tok))

for label, jid, tok in jobs:
    print(f"{label:22} {jid}  /s/{tok}")
print("done")
