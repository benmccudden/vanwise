#!/usr/bin/env python3
"""Seed a full demo flow on top of tools/seed-examples.py data.

    python3 tools/seed-examples.py   # repairers + base jobs first
    python3 tools/seed-demo-jobs.py

Creates fictional-but-realistic jobs with published assessments, briefs
sent to repairers in every status, and owner/repairer/concierge message
threads. Three jobs belong to owner@example.com so the test Owner
account switch (ACCOUNT_SWITCH=1) shows a populated dashboard.
Re-running skips jobs that already exist (matched by email + van).
"""

import datetime
import json
import os
import secrets
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "site"))
import db  # noqa: E402

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "app.db")
con = db.init(DATA)


def ago(days=0, hours=0):
    t = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=days, hours=hours)
    return t.isoformat(timespec="seconds")


def log_at(job_id, kind, msg, when, channel="", recipient="", status="recorded"):
    db.log_comm(con, job_id, kind, msg, channel=channel, recipient=recipient, status=status)
    rid = con.execute("SELECT last_insert_rowid() AS i").fetchone()["i"]
    con.execute("UPDATE comms SET created_at = ? WHERE id = ?", (when, rid))
    con.commit()


repairers = {r["business"]: r for r in db.repairers(con)}
if not repairers:
    print("No repairers yet — run tools/seed-examples.py first.")
    sys.exit(1)

demo = db.get(con, "J6EA68A82")
demo_state = db.report_state(demo) if demo else {}
demo_uploads = db.uploads(con, "J6EA68A82") if demo else []


def intake(**kw):
    base = {"safety": "No", "name": "", "phone": "", "suburb": "",
            "van": "", "category": "", "story": ""}
    base.update(kw)
    return json.dumps(base, ensure_ascii=False)


def make_job(spec):
    existing = con.execute(
        "SELECT id, token FROM jobs WHERE email = ? AND van = ?",
        (spec["email"], spec["van"])).fetchone()
    if existing:
        print("exists:", existing["id"], spec["van"])
        return existing["id"], existing["token"], False
    fields = {k: spec[k] for k in
              ("name", "phone", "email", "suburb", "van", "category", "story")}
    fields["intake_json"] = intake(name=spec["name"], phone=spec["phone"],
                                   email=spec["email"], suburb=spec["suburb"],
                                   van=spec["van"], category=spec["category"],
                                   story=spec["story"])
    job_id, token = db.new_job(con, **fields)
    updates = {"created_at": spec["created"], "paid": 1, "amount_cents": 3900,
               "payment_ref": spec.get("payment_ref", "pi_demo_" + job_id.lower()),
               "status": spec["status"]}
    if spec.get("report_ready"):
        updates["report_ready"] = 1
    if spec.get("sent_at"):
        updates["sent_at"] = spec["sent_at"]
    db.update(con, job_id, **updates)
    if spec.get("state"):
        # Never inherit diagnostic content (cause/part/band/why/checks) from
        # the demo job: each spec must supply its own coherent fields.
        content_keys = {"fault", "cause", "why", "suspected", "confirmed", "checks",
                        "checksOther", "part", "partOther", "labour", "labourNote",
                        "band", "bandExact", "higherIf", "diy", "diyWhy", "diyOther",
                        "change", "safety", "safetyExtra", "located", "moving",
                        "toldYou", "confidence", "settle", "fixerType", "rateType",
                        "rankedCauses", "rankedParts"}
        state = {k: v for k, v in demo_state.items() if k not in content_keys}
        state.update({"ref": job_id, "van": spec["van"], "owner": spec["name"],
                      "date": spec.get("date", "15 Dec")})
        state.setdefault("toldYou", spec["story"].split(".")[0] + ".")
        state.update(spec["state"])
        db.set_report(con, job_id, state)
    if spec.get("photo") and demo_uploads:
        u = demo_uploads[0]
        db.add_upload(con, job_id, u["stored"], spec["photo"], u["mime"], u["size"], u["kind"])
    log_at(job_id, "intake",
           "Intake received · " + spec["category"] + " · " + spec["suburb"],
           spec["created"], channel="system")
    log_at(job_id, "payment", "Paid via Stripe webhook · " + updates["payment_ref"],
           spec["created"], channel="stripe")
    if spec.get("report_ready"):
        log_at(job_id, "assessment", "Assessment published.",
               spec.get("published_at", spec["created"]), channel="admin")
    if spec.get("sent_at"):
        log_at(job_id, "texted", "owner: Text sent marked by Ben.",
               spec["sent_at"], channel="sms (your phone)", recipient=spec["phone"])
    print("created:", job_id, spec["van"], "/", spec["status"])
    return job_id, token, True


def send_brief(job_id, business, when, status="sent", outcome="",
               responded_at=None):
    tok = con.execute("SELECT brief_token FROM jobs WHERE id = ?",
                      (job_id,)).fetchone()["brief_token"]
    if not tok:
        con.execute("UPDATE jobs SET brief_token = ? WHERE id = ?",
                    (secrets.token_urlsafe(18), job_id))
        con.commit()
    rep = repairers[business]
    rid = rep["id"]
    fid = db.send_referral(con, job_id, rid, True)
    con.execute("UPDATE referrals SET sent_at = ?, status = ?, outcome = ? WHERE id = ?",
                (when, status, outcome, fid))
    con.commit()
    log_at(job_id, "referral",
           "Repair brief sent to " + business + " (covered by purchase agreement).",
           when, channel="manual", recipient=rep["phone"])
    log_at(job_id, "texted", "repairer:" + rid + ": Text sent marked by Ben.",
           when, channel="sms (your phone)", recipient=rep["phone"])
    if responded_at:
        log_at(job_id, "referral",
               "repairer:" + rid + ": " + business + " Brief opened by repairer.",
               responded_at, channel="brief page")
    return fid, rep


def respond(job_id, business, verb, when, outcome=""):
    rep = repairers[business]
    log_at(job_id, "referral",
           "repairer:" + rep["id"] + ": " + business + " " + verb,
           when, channel="brief page")
    if outcome:
        fid = con.execute(
            "SELECT id FROM referrals WHERE job_id = ? AND repairer_id = ?",
            (job_id, rep["id"])).fetchone()["id"]
        con.execute("UPDATE referrals SET outcome = ? WHERE id = ?", (outcome, fid))
        con.commit()


def message(job_id, stored, when, channel):
    log_at(job_id, "message", stored, when, channel=channel)


# --- A: Test Owner fridge job, sent, quoted by Sunshine Coast, thread ---
a_id, a_tok, a_new = make_job(dict(
    name="Demo Owner", phone="0400 555 011", email="owner@example.com",
    suburb="Caloundra", van="2022 Jayco Silverline", category="Fridge not cooling",
    story="The fridge cools fine on 240V at the van park, but on gas it only gets lukewarm.",
    created=ago(days=2, hours=4), status="sent", report_ready=1,
    sent_at=ago(days=1, hours=2), published_at=ago(days=1, hours=5),
    date="14 Dec", photo="fridge-back.jpg",
    state={"fault": "Fridge does not cool on gas",
           "cause": "Gas jet partly blocked, so the burner flame is too small to drive the cooling unit.",
           "why": "It lights first go and the flame stays on, but it is small and lazy at the jet. On 240V the same cooling unit pulls down fine, which points at heat input from the gas side, not the cooling unit itself.",
           "suspected": "Partially blocked gas jet or burner tube",
           "confirmed": "Works on 240V at the van park",
           "checks": [], "part": "none", "labour": "1\u20131.5 hours",
           "band": "$200\u2013$400", "bandExact": "$300\u2013$450",
           "higherIf": "the burner tube or thermocouple needs replacing",
           "safety": "limits",
           "safetyExtra": "Run the fridge on 240V until the gas side is serviced; do not travel on gas with a weak flame.",
           "diy": "licensed", "diyWhy": "Gas work: licensed gas fitter only.",
           "change": "If the flame is strong and blue at the jet, the fault is in the cooling unit, not the gas supply.",
           "confidence": "Likely", "located": "Caloundra", "moving": "",
           "fixerType": "licensed",
           "toldYou": "The fridge cools fine on 240V at the van park, but on gas it only gets lukewarm."}))
if a_new:
    send_brief(a_id, "Sunshine Coast Mobile Caravan Repairs", ago(days=1, hours=1),
               status="quoted", outcome="Quote $450 — can attend Friday",
               responded_at=ago(hours=20))
    respond(a_id, "Sunshine Coast Mobile Caravan Repairs",
            "sent a quote: Quote $450 — can attend Friday.", ago(hours=19),
            outcome="Quote $450 — can attend Friday")
    _aid = db.add_appointment(con, a_id,
                              repairers["Sunshine Coast Mobile Caravan Repairs"]["id"],
                              ago(days=-1)[:10], "am", notes="Service burner jet if checks out",
                              created_by="repairer", status="proposed",
                              start_time="09:00", end_time="10:30", duration_mins=90)
    con.execute("UPDATE referrals SET quote_amount_cents = 45000, quote_date = ?,"
                " quote_slot = 'am', quote_time = '09:00', quote_end_time = '10:30',"
                " quote_duration_mins = 90, appointment_id = ?"
                " WHERE job_id = ? AND repairer_id = ?",
                (ago(days=-1)[:10], _aid, a_id,
                 repairers["Sunshine Coast Mobile Caravan Repairs"]["id"]))
    con.commit()
    message(a_id, "admin::Hi, I have passed your brief to Sunshine Coast Mobile for a quote.",
            ago(hours=22), channel="admin")
    message(a_id, "repairer:" + repairers["Sunshine Coast Mobile Caravan Repairs"]["id"]
            + "::We can service the burner jet Friday morning if the fault checks out.",
            ago(hours=18), channel="repairer dashboard")
    message(a_id, "owner::Thanks both — Friday works, fridge is empty and ready.",
            ago(hours=3), channel="owner page")

# --- B: Test Owner power job, building (draft started) ---
b_id, b_tok, b_new = make_job(dict(
    name="Demo Owner", phone="0400 555 011", email="owner@example.com",
    suburb="Noosa Heads", van="2019 Network Highway", category="Power and battery",
    story="House battery goes flat overnight even with the van plugged in at the park.",
    created=ago(hours=5), status="building", photo="battery-box.jpg",
    state={"fault": "House battery flat overnight",
           "cause": "Battery at end of life or a parasitic draw overnight.",
           "why": "Solar shows charging by day, but voltage collapses overnight even plugged in; that pattern fits a battery that will not hold charge or something drawing on it all night.",
           "suspected": "Failing house battery or parasitic draw",
           "confirmed": "Solar charging during the day; plugged in at the park overnight",
           "checks": ["volts"], "part": "battery", "labour": "0.5\u20131 hour",
           "band": "$400\u2013$700", "bandExact": "$350\u2013$550",
           "higherIf": "the draw is in the fridge or charger circuit",
           "safety": "safe", "safetyExtra": "",
           "diy": "licensed", "diyWhy": "Battery and charger work: licensed auto electrician recommended.",
           "change": "If the battery holds 12.6V at rest in the morning, look for the parasitic draw instead.",
           "confidence": "Possible", "located": "Noosa Heads", "moving": "",
           "fixerType": "workshop",
           "toldYou": "House battery goes flat overnight even with the van plugged in at the park."}))

# --- C: Test Owner water job, just arrived ---
c_id, c_tok, c_new = make_job(dict(
    name="Demo Owner", phone="0400 555 011", email="owner@example.com",
    suburb="Hervey Bay", van="2020 Essential Meridian",
    category="Water, pumps and plumbing",
    story="Water pump runs constantly and the tank empties overnight.",
    created=ago(hours=1), status="new", photo="water-pump.jpg"))

# --- D: ready, brief sent to Brisbane North (waiting for reply) ---
d_id, d_tok, d_new = make_job(dict(
    name="Alison Parker", phone="0411 555 014", email="alison.parker@example.com",
    suburb="Gympie", van="2018 Windsor Rapid", category="Fridge not cooling",
    story="Three-way fridge will not cool on 12V while driving but is fine on 240V.",
    created=ago(days=1, hours=6), status="ready", report_ready=1,
    published_at=ago(hours=4), photo="fridge-terminal.jpg",
    state={"fault": "Fridge does not cool on 12V while travelling",
           "cause": "Voltage is being lost in the feed, not in the fridge.",
           "why": "Photo 2 shows the aux pin not fully seated in the 12 pin plug, and the fridge light dims when the compressor starts. That is a joint, not an element.",
           "suspected": "High resistance at the 12 pin auxiliary pin",
           "confirmed": "Works on 240V at the van park",
           "checks": ["volts", "wiggle", "drop-pos", "drop-earth"],
           "part": "plug12", "labour": "0.5\u20131 hour",
           "band": "under $200", "bandExact": "$120\u2013$180",
           "higherIf": "the cable has rubbed through behind the plug",
           "safety": "safe", "safetyExtra": "",
           "diy": "licensed", "diyWhy": "Re-pinning a tow plug is ten minutes with the right crimp tool.",
           "change": "If 13.5V or more arrives at the fridge terminals on 12V, the fault is in the fridge, not the feed.",
           "confidence": "Likely", "located": "Gympie", "moving": "",
           "fixerType": "mobile",
           "toldYou": "Three-way fridge will not cool on 12V while driving but is fine on 240V."}))
if d_new:
    send_brief(d_id, "Brisbane North Caravan Service", ago(hours=3))
    message(d_id, "admin::Hi Alison, your brief is with Brisbane North Caravan Service for a quote.",
            ago(hours=2), channel="admin")

# --- E: sent, Brisbane quoted + Toowoomba done (second referral) ---
e_id, e_tok, e_new = make_job(dict(
    name="Peter Nguyen", phone="0422 555 018", email="peter.nguyen@example.com",
    suburb="Caboolture", van="2021 Jayco Journey Outback", category="Power and battery",
    story="Solar shows charging but the house battery still drops overnight.",
    created=ago(days=3), status="sent", report_ready=1, sent_at=ago(days=2),
    published_at=ago(days=2, hours=3), photo="battery-box.jpg",
    state={"fault": "House battery not holding charge",
           "cause": "Battery at end of life or a parasitic draw overnight.",
           "why": "Solar input is visible during the day, yet the house battery still drops away overnight. That is either a battery that has reached end of life or a constant draw the solar cannot outrun.",
           "suspected": "Failing house battery or parasitic draw",
           "confirmed": "Solar charging during the day",
           "checks": ["volts"], "part": "battery", "labour": "0.5\u20131 hour",
           "band": "$400\u2013$700", "bandExact": "$350\u2013$550",
           "higherIf": "the draw is in the fridge or charger circuit",
           "safety": "safe", "safetyExtra": "",
           "diy": "licensed", "diyWhy": "Battery and charger work: licensed auto electrician recommended.",
           "change": "If a load test passes the battery, trace the overnight draw circuit by circuit.",
           "confidence": "Likely", "located": "Caboolture", "moving": "",
           "fixerType": "workshop",
           "toldYou": "Solar shows charging but the house battery still drops overnight."}))
if e_new:
    send_brief(e_id, "Brisbane North Caravan Service", ago(days=2, hours=1),
               status="quoted", outcome="Quote $380 — new battery in stock",
               responded_at=ago(days=1, hours=20))
    respond(e_id, "Brisbane North Caravan Service",
            "sent a quote: Quote $380 — new battery in stock.", ago(days=1, hours=19),
            outcome="Quote $380 — new battery in stock")
    _aid = db.add_appointment(con, e_id, repairers["Brisbane North Caravan Service"]["id"],
                              ago(days=-2)[:10], "pm", notes="New battery in stock",
                              created_by="repairer", status="proposed",
                              start_time="13:00", end_time="15:00", duration_mins=120)
    con.execute("UPDATE referrals SET quote_amount_cents = 38000, quote_date = ?,"
                " quote_slot = 'pm', quote_time = '13:00', quote_end_time = '15:00',"
                " quote_duration_mins = 120, appointment_id = ?"
                " WHERE job_id = ? AND repairer_id = ?",
                (ago(days=-2)[:10], _aid, e_id,
                 repairers["Brisbane North Caravan Service"]["id"]))
    con.commit()
    send_brief(e_id, "Toowoomba Caravan & RV", ago(days=2),
               status="done", outcome="Quote $520 — repair completed",
               responded_at=ago(days=1, hours=10))
    respond(e_id, "Toowoomba Caravan & RV",
            "marked the job as booked.", ago(days=1, hours=9))
    respond(e_id, "Toowoomba Caravan & RV",
            "marked the job as done.", ago(hours=6),
            outcome="Quote $520 — repair completed")

# --- F: sent, Gold Coast booked ---
f_id, f_tok, f_new = make_job(dict(
    name="Helen Marsh", phone="0433 555 021", email="helen.marsh@example.com",
    suburb="Burleigh Heads", van="2017 Avida Espalande",
    category="Water, pumps and plumbing",
    story="Water pump runs constantly and the tank empties overnight.",
    created=ago(days=4), status="sent", report_ready=1, sent_at=ago(days=3),
    published_at=ago(days=3, hours=4), photo="water-pump.jpg",
    state={"fault": "Water pump runs constantly",
           "cause": "Pump internal bypass or pressure switch not cutting out, so pressure never settles.",
           "why": "The pump keeps running after the tap is closed and the lines are primed, which means cut-out pressure is never reached. A worn pump diaphragm/bypass or a switch that never clicks off both fit; replacing the pump covers both.",
           "suspected": "Worn pump diaphragm/bypass or faulty pressure switch",
           "confirmed": "Tank full, lines primed, tap closed",
           "checks": [], "part": "water-pump", "labour": "0.5\u20131 hour",
           "band": "$200\u2013$400", "bandExact": "$200\u2013$350",
           "higherIf": "the leak is in a run of pipe behind fixed panels",
           "safety": "safe", "safetyExtra": "",
           "diy": "licensed", "diyWhy": "12V pump and wiring work: licensed repairer recommended.",
           "change": "If the pump holds pressure with the outlet clamped, the fault is a leak downstream instead.",
           "confidence": "Likely", "located": "Burleigh Heads", "moving": "",
           "fixerType": "mobile",
           "toldYou": "Water pump runs constantly and the tank empties overnight."}))
if f_new:
    send_brief(f_id, "Gold Coast Mobile Van Tech", ago(days=3, hours=2),
               status="booked", outcome="Quote $320 — booked for Tuesday",
               responded_at=ago(days=3, hours=1))
    respond(f_id, "Gold Coast Mobile Van Tech",
            "marked the job as booked.", ago(days=2, hours=20),
            outcome="Quote $320 — booked for Tuesday")
    _aid = db.add_appointment(con, f_id, repairers["Gold Coast Mobile Van Tech"]["id"],
                              ago(days=-2)[:10], "am", notes="Pump already in the van",
                              created_by="repairer", start_time="09:00",
                              end_time="10:00", duration_mins=60)
    con.execute("UPDATE referrals SET quote_amount_cents = 32000, quote_date = ?,"
                " quote_slot = 'am', quote_time = '09:00', quote_end_time = '10:00',"
                " quote_duration_mins = 60, booked_at = ?, booked_by = 'repairer',"
                " appointment_id = ? WHERE job_id = ? AND repairer_id = ?",
                (ago(days=-2)[:10], ago(days=2, hours=20), _aid, f_id,
                 repairers["Gold Coast Mobile Van Tech"]["id"]))
    con.commit()
    message(f_id, "repairer:" + repairers["Gold Coast Mobile Van Tech"]["id"]
            + "::Booked in for Tuesday 9am, pump is in the van already.",
            ago(days=2, hours=19), channel="repairer dashboard")

# --- H: sent, Lockyer declined ---
h_id, h_tok, h_new = make_job(dict(
    name="Ross Taylor", phone="0444 555 027", email="ross.taylor@example.com",
    suburb="Ipswich", van="2016 Jayco Sterling", category="Fridge not cooling",
    story="Fridge stopped cooling on gas a couple of weeks ago. Works on 240V.",
    created=ago(days=5), status="sent", report_ready=1, sent_at=ago(days=4),
    published_at=ago(days=4, hours=3), photo="fridge-back.jpg",
    state={"fault": "Fridge does not cool on gas",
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
           "confidence": "Likely", "located": "Ipswich", "moving": "",
           "fixerType": "licensed",
           "toldYou": "Fridge stopped cooling on gas a couple of weeks ago. Works on 240V."}))
if h_new:
    send_brief(h_id, "Lockyer Mobile Caravan Repairs", ago(days=4, hours=2),
               status="declined", responded_at=ago(days=4, hours=1))
    respond(h_id, "Lockyer Mobile Caravan Repairs", "declined the brief.",
            ago(days=4), outcome="")

# Seeded Wide Bay job (Tom Becker) gets a concierge-scheduled visit.
_wb = repairers["Wide Bay Caravan Repairs"]
_tom = con.execute("SELECT id FROM jobs WHERE name = 'Tom Becker'").fetchone()
if _tom and not con.execute(
        "SELECT id FROM appointments WHERE job_id = ? AND repairer_id = ?",
        (_tom["id"], _wb["id"])).fetchone():
    db.add_appointment(con, _tom["id"], _wb["id"], ago(days=-3)[:10], "allday",
                       notes="Cooling unit check on arrival", created_by="concierge")
    print("appointment created for Tom Becker job:", _tom["id"])

print("owner demo jobs:", a_id, b_id, c_id)
print("owner token (job A):", a_tok)
print("done")
