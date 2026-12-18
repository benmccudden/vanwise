#!/usr/bin/env python3
"""Wipe the LOCAL test database and fill it with one coherent set of demo data.

    py tools/seed-demo.py

Four approved repairers across South East Queensland, and owners with jobs at
every stage: paid and waiting, being built, ready, sent, briefs out, quotes,
counter-offers, booked (past, today, future), done, reviewed, paid, fees
billed/overdue/paid/waived, cancelled and closed. Every job that needs a
payment to move on has it. Dates are relative to today, so the calendar always
has this week and next filled in.

Writes to data/app.db only and refuses any other path: never run it on the
live database. Deletes every job, repairer, referral, appointment, message and
upload in that file, plus the demo files they point to.
"""

import datetime
import json
import os
import secrets
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "site"))
import db  # noqa: E402

DATA_DIR = os.path.abspath(os.path.join(HERE, "..", "data"))
DB_PATH = os.path.join(DATA_DIR, "app.db")
UPLOADS = os.path.join(DATA_DIR, "uploads")
LICENSES = os.path.join(DATA_DIR, "licenses")
if os.environ.get("DATA_DIR") and os.path.abspath(os.environ["DATA_DIR"]) != DATA_DIR:
    sys.exit("DATA_DIR points somewhere else. This script only touches the local data/app.db.")
con = db.init(DB_PATH)
UTC = datetime.timezone.utc
TODAY = datetime.date.today()


# ------------------------------------------------------------------ wipe

def wipe():
    for table, folder in (("uploads", UPLOADS), ("repairer_licenses", LICENSES)):
        for (stored,) in con.execute(f"SELECT stored FROM {table}").fetchall():
            path = os.path.join(folder, stored or "")
            if stored and os.path.isfile(path):
                os.remove(path)
    for table in ("comms", "appointments", "referrals", "uploads",
                  "repairer_licenses", "jobs", "repairers"):
        con.execute(f"DELETE FROM {table}")
    con.commit()


# --------------------------------------------------------------- helpers

def at(days=0, hours=0):
    """ISO time `days` ago (negative = in the future)."""
    t = datetime.datetime.now(UTC) - datetime.timedelta(days=days, hours=hours)
    return t.isoformat(timespec="seconds")


def day(days_from_now):
    return (TODAY + datetime.timedelta(days=days_from_now)).isoformat()


def weekday(n_weeks, dow):
    """A date `n_weeks` from this week's Monday, on weekday `dow` (0 = Mon)."""
    monday = TODAY - datetime.timedelta(days=TODAY.weekday())
    return (monday + datetime.timedelta(weeks=n_weeks, days=dow) - TODAY).days


def log_at(job_id, kind, msg, when, channel="", recipient=""):
    db.log_comm(con, job_id, kind, msg, channel=channel, recipient=recipient,
                status="recorded")
    cid = con.execute("SELECT last_insert_rowid() AS i").fetchone()["i"]
    con.execute("UPDATE comms SET created_at = ? WHERE id = ?", (when, cid))
    con.commit()


def message(job_id, who, text, when, channel="owner page"):
    log_at(job_id, "message", who + "::" + text, when, channel=channel)


def picture(label, sub, colour, folder):
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        return None
    os.makedirs(folder, exist_ok=True)
    im = Image.new("RGB", (1200, 900), colour)
    d = ImageDraw.Draw(im)
    try:
        big, small = ImageFont.truetype("arial.ttf", 64), ImageFont.truetype("arial.ttf", 38)
    except OSError:
        big = small = ImageFont.load_default()
    d.rectangle((40, 40, 1160, 860), outline=(255, 255, 255), width=6)
    d.text((80, 360), label, fill="white", font=big)
    d.text((80, 460), sub, fill=(230, 240, 245), font=small)
    d.text((80, 780), "DEMO PHOTO", fill="white", font=small)
    name = secrets.token_hex(12) + ".jpg"
    im.save(os.path.join(folder, name), quality=82)
    return name, os.path.getsize(os.path.join(folder, name))


COLOURS = {"Fridge": (38, 84, 110), "12V / battery": (92, 70, 30), "Water": (25, 95, 120),
           "Gas": (110, 50, 35), "Air-conditioning": (40, 90, 80), "Hot water": (120, 70, 40),
           "Brakes / running gear": (60, 66, 72)}


# ------------------------------------------------------------- repairers

WEEK = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
WEEKDAYS = WEEK[:5]


def hours(days, start, end, **extra):
    out = {d: ([start, end] if d in days else None) for d in WEEK}
    out.update(extra)
    return json.dumps(out)


REPAIRERS = [
    dict(key="SC", name="Matt Kerr", business="Sunshine Coast Mobile Caravan Repairs",
         phone="0412 555 301", email="matt@scmobilecaravan.example", area="Sunshine Coast, Noosa to Caboolture",
         categories="Fridge, Gas, Water pumps and plumbing, 12V power and battery", service_type="Mobile", hourly_rate="110",
         licenses="Gas fitting (QLD), Electrical (QLD)",
         hours=hours(WEEKDAYS, "07:00", "17:00", sat=["08:00", "12:00"]),
         lic=[("Gas", 400), ("Electrical", 260)]),
    dict(key="BN", name="Sarah Doyle", business="Brisbane North Caravan Service",
         phone="0412 555 302", email="sarah@bncaravanservice.example", area="Brisbane north and Moreton Bay",
         categories="Water pumps and plumbing, Hot water, Brakes and running gear, 12V power and battery", service_type="Workshop",
         hourly_rate="105", licenses="Plumbing (QLD)",
         hours=hours(WEEKDAYS, "07:00", "17:00"), lic=[("Plumbing", 500)],
         workshop="8 Industry Pl, Brendale QLD 4500"),
    dict(key="GC", name="Josh Tan", business="Gold Coast Mobile Van Tech",
         phone="0412 555 303", email="josh@gcvantech.example", area="Gold Coast and Logan",
         categories="Air-conditioning, Fridge, 12V power and battery", service_type="Mobile", hourly_rate="120",
         licenses="Refrigeration (ARCtick), Electrical (QLD)",
         hours=hours(WEEKDAYS, "07:30", "16:30"), lic=[("Refrigeration", 330), ("Electrical", 180)]),
    dict(key="IP", name="Dean Walsh", business="Ipswich RV & Caravan Repairs",
         phone="0412 555 304", email="dean@ipswichrv.example", area="Ipswich, Springfield and Lockyer Valley",
         categories="Brakes and running gear, Gas, Hot water, Water pumps and plumbing", service_type="Workshop",
         hourly_rate="95", licenses="Gas fitting (QLD)",
         hours=hours(WEEKDAYS, "06:30", "15:30"), lic=[("Gas", 19)],
         workshop="27 Mort St, North Ipswich QLD 4305"),
]


def make_repairers():
    out = {}
    for spec in REPAIRERS:
        rid = db.add_repairer(con, **{k: v for k, v in spec.items()
                                      if k not in ("key", "hours", "lic", "workshop")},
                              approval_status="approved", agreed_at=at(120))
        con.execute("UPDATE repairers SET hours = ?, created_at = ?, workshop_address = ? WHERE id = ?",
                    (spec["hours"], at(120), spec.get("workshop", ""), rid))
        for kind, expires_in in spec["lic"]:
            made = picture(kind + " licence", spec["business"], (40, 60, 80), LICENSES)
            if made:
                db.add_repairer_license(con, rid, kind, made[0], kind.lower() + "-licence.jpg",
                                        day(expires_in))
        con.commit()
        out[spec["key"]] = db.get_repairer(con, rid)
    return out


# ------------------------------------------------------------------ jobs

FRIDGE = {"fault": "Fridge not cooling on gas", "cause": "Gas jet partly blocked, so the burner flame is too small to drive the cooling unit.",
          "why": "It cools on 240V but not on gas, so the cooling unit itself is fine. The gas side is the weak link, and a sooted or partly blocked jet is the usual cause.",
          "suspected": "Partly blocked gas jet", "confirmed": "Cools normally on 240V",
          "part": "none", "labour": "1–1.5 hours", "higherIf": "the thermocouple also needs replacing", "diy": "licensed",
          "diyWhy": "Gas work: licensed gas fitter only.", "fixerType": "licensed",
          "change": "If cleaning the jet doesn't restore the flame, check the thermocouple next."}
WATER = {"fault": "Water pump keeps cycling", "cause": "Small leak on the pressure side, so the pump keeps topping up pressure.",
         "why": "The pump runs in short bursts with every tap shut. Water is escaping somewhere after the pump, most often at a fitting under the sink or at the hot water service.",
         "suspected": "Leaking fitting on the pressure side", "confirmed": "Pump cycles with all taps off",
         "part": "water-fittings", "labour": "1–1.5 hours", "higherIf": "the leak is inside a wall cavity", "diy": "maybe",
         "diyWhy": "Checking fittings is fine; opening wall cavities is a repairer job.", "fixerType": "mobile",
         "change": "If no leak is found, the pump's pressure switch is next."}
POWER = {"band": "$250–$450", "fault": "House battery flat by morning", "cause": "Battery at end of life or a parasitic draw overnight.",
         "why": "Solar input shows during the day, yet the battery falls away overnight. Either the battery has lost capacity or something is drawing power all night.",
         "suspected": "Failing house battery", "confirmed": "Solar charging during the day",
         "checks": ["volts"], "part": "battery", "labour": "0.5–1 hour", "higherIf": "the draw is in the charger circuit", "diy": "licensed",
         "diyWhy": "Battery and charger work: auto electrician recommended.", "fixerType": "workshop",
         "change": "If a load test passes the battery, trace the overnight draw."}
AIRCON = {"fault": "Air-conditioner blowing warm air", "cause": "Failed start capacitor on the compressor, or low refrigerant from a slow leak.",
          "why": "The fan runs but the air stays warm and the compressor clicks without starting. That pattern points to the compressor not running.",
          "suspected": "Failed compressor start capacitor", "confirmed": "Fan runs, no cold air",
          "part": "none", "labour": "1–1.5 hours", "higherIf": "it needs a regas and leak repair", "diy": "licensed",
          "diyWhy": "Refrigerant and 240V work: licensed technician only.", "fixerType": "licensed",
          "change": "If a new capacitor doesn't start it, a regas test is next."}
HOTWATER = {"fault": "Hot water service won't light on gas", "cause": "Igniter or flame sensor fault on the gas side of the heater.",
            "why": "It heats on 240V but clicks and gives up on gas. The burner is getting gas but not holding a flame, which points to the igniter or the flame sensor.",
            "suspected": "Faulty flame sensor", "confirmed": "Heats normally on 240V",
            "part": "none", "labour": "1–1.5 hours", "higherIf": "the control board needs replacing", "diy": "licensed",
            "diyWhy": "Gas appliance work: licensed gas fitter only.", "fixerType": "licensed",
            "change": "If the sensor tests fine, the control board is next."}
BRAKES = {"fault": "Electric brakes not working", "cause": "Broken earth or a corroded plug pin between the car and the van.",
          "why": "The controller shows a connection but the van doesn't brake. A bad earth or a corroded pin in the plug is the most common cause when both sides stopped at once.",
          "suspected": "Poor earth on the brake circuit", "confirmed": "Controller shows the van connected",
          "part": "none", "labour": "2–3 hours", "higherIf": "the magnets are worn and need replacing", "diy": "no",
          "diyWhy": "Brakes are a safety system: have a repairer test and sign them off.", "fixerType": "workshop",
          "change": "If the wiring is sound, the brake magnets are next."}
REPORTS = {"Fridge": FRIDGE, "Water": WATER, "12V / battery": POWER, "Air-conditioning": AIRCON,
           "Hot water": HOTWATER, "Brakes / running gear": BRAKES}
PHOTOS = {"Fridge": ["Fridge vent", "Burner flame"], "Water": ["Water pump", "Under the sink"],
          "12V / battery": ["Battery box", "Solar controller"], "Air-conditioning": ["Aircon unit", "Control panel"],
          "Hot water": ["Hot water service", "Gas burner"], "Brakes / running gear": ["Brake plug", "Wheel hub"]}

phone_n = [100]


def job(name, email, suburb, van, category, story, age, status="sent", built=True):
    """A paid Pulse Check. status: new, building, ready, sent or closed."""
    phone_n[0] += 1
    phone = f"0412 555 {phone_n[0]:03d}"
    fields = dict(name=name, phone=phone, email=email, suburb=suburb, van=van,
                  category=category, story=story)
    fields["intake_json"] = json.dumps(dict(fields, safety="No"), ensure_ascii=False)
    job_id, token = db.new_job(con, **fields)
    created = at(age)
    ready = status in ("ready", "sent", "closed")
    upd = dict(created_at=created, paid=1, amount_cents=3900,
               payment_ref="pi_demo_" + job_id.lower(), status=status,
               report_ready=1 if ready else 0, brief_token=secrets.token_urlsafe(18))
    if status in ("sent", "closed"):
        upd["sent_at"] = at(max(age - 1, 0.1))
    db.update(con, job_id, **upd)
    if built or ready:
        state = {"ref": job_id, "van": van, "owner": name,
                 "date": datetime.datetime.fromisoformat(created).strftime("%d %b").lstrip("0"),
                 "toldYou": story.split(".")[0] + ".", "safety": "safe", "safetyExtra": "",
                 "confidence": "Likely", "located": suburb, "moving": "", "checks": []}
        state.update(REPORTS[category])
        db.set_report(con, job_id, state)
    for label in PHOTOS[category]:
        made = picture(label, van, COLOURS[category], UPLOADS)
        if made:
            db.add_upload(con, job_id, made[0], label.lower().replace(" ", "-") + ".jpg",
                          "image/jpeg", made[1], "photo")
    log_at(job_id, "intake", f"Intake received · {category} · {suburb}", created, channel="system")
    log_at(job_id, "payment", "Paid via Stripe webhook · pi_demo_" + job_id.lower(), created, channel="stripe")
    if ready:
        log_at(job_id, "assessment", "Pulse Check published.", at(max(age - 0.8, 0.05)), channel="admin")
    if status in ("sent", "closed"):
        log_at(job_id, "texted", "owner: Text sent marked by Ben.", upd["sent_at"],
               channel="sms (your phone)", recipient=phone)
    print(f"  {job_id}  {status:8}  {name:18} {van}")
    return job_id


def brief(job_id, rep, sent_days, status="sent", outcome="", **fields):
    fid = db.send_referral(con, job_id, rep["id"], True)
    con.execute("UPDATE referrals SET sent_at = ? WHERE id = ?", (at(sent_days), fid))
    con.commit()
    if status != "sent" or outcome or fields:
        db.update_referral(con, fid, status, outcome, **fields)
    log_at(job_id, "referral", f"Repair brief sent to {rep['business']} (covered by purchase agreement).",
           at(sent_days), channel="manual", recipient=rep["phone"])
    return fid


def end_of(start, mins):
    m = int(start[:2]) * 60 + int(start[3:]) + mins
    return f"{m // 60:02d}:{m % 60:02d}"


def quote(job_id, rep, sent_days, dollars, visit_day, start="09:00", mins=120,
          note="", status="quoted", replied_days=None, **fields):
    outcome = f"Quote ${dollars:,}" + (f": {note}" if note else "")
    fid = brief(job_id, rep, sent_days, status, outcome,
                quote_amount_cents=dollars * 100, quote_date=day(visit_day),
                quote_slot=db.slot_for_start(int(start[:2]) * 60), quote_time=start,
                quote_end_time=end_of(start, mins), quote_duration_mins=mins, **fields)
    log_at(job_id, "referral", f"repairer:{rep['id']}: {rep['business']} sent a quote: {outcome}",
           at(replied_days if replied_days is not None else sent_days - 0.5), channel="brief page")
    return fid


def book(job_id, fid, rep, visit_day, start="09:00", mins=120, booked_days=1, appt_status="scheduled"):
    appt = db.add_appointment(con, job_id, rep["id"], day(visit_day),
                              slot=db.slot_for_start(int(start[:2]) * 60), created_by="owner",
                              status=appt_status, start_time=start,
                              end_time=end_of(start, mins), duration_mins=mins)
    appt_id = appt if isinstance(appt, str) else appt["id"]
    ref = con.execute("SELECT outcome FROM referrals WHERE id = ?", (fid,)).fetchone()
    db.update_referral(con, fid, "booked", ref["outcome"], booked_at=at(booked_days),
                       booked_by="owner", appointment_id=appt_id)
    log_at(job_id, "booking", f"Owner confirmed the booking with {rep['business']}.",
           at(booked_days), channel="owner page")
    return appt_id


def set_ref(fid, status=None, **fields):
    ref = con.execute("SELECT status, outcome FROM referrals WHERE id = ?", (fid,)).fetchone()
    db.update_referral(con, fid, status or ref["status"], ref["outcome"], **fields)


def finish(job_id, fid, rep, done_days, owner_days=None, paid=True):
    """Repairer marks done; owner confirms and pays the repairer directly."""
    set_ref(fid, repairer_done_at=at(done_days))
    log_at(job_id, "booking", f"repairer:{rep['id']}: {rep['business']} marked the job done.",
           at(done_days), channel="brief page")
    if owner_days is not None:
        set_ref(fid, "done", owner_done_at=at(owner_days), paid_at=at(owner_days) if paid else "")
        con.execute("UPDATE appointments SET status = 'done' WHERE job_id = ? AND repairer_id = ?",
                    (job_id, rep["id"]))
        con.commit()
        log_at(job_id, "booking", "Owner confirmed the job is done and paid the repairer.",
               at(owner_days), channel="owner page")


# ------------------------------------------------------------------ build

def build(R):
    SC, BN, GC, IP = R["SC"], R["BN"], R["GC"], R["IP"]
    rep = lambda r: "repairer:" + r["id"]  # noqa: E731
    print("Jobs:")

    # --- Pulse Check stages, before any repairer
    job("Olivia Grant", "olivia.grant@example.com", "Maroochydore", "2021 Jayco Journey",
        "Fridge", "Fridge is only cool, not cold, on 12V while we drive. Fine on 240V at camp.",
        age=0.08, status="new", built=False)
    job("Raj Patel", "raj.patel@example.com", "Springfield Lakes", "2018 Avan Cruiseliner",
        "Brakes / running gear", "The van's brakes stopped working on the way home. Controller still lights up.",
        age=0.4, status="building", built=False)
    job("Chloe Bennett", "chloe.bennett@example.com", "Coomera", "2020 Lotus Freelander",
        "Air-conditioning", "Aircon fan works but blows warm air. Clicks every minute or so.",
        age=1.0, status="ready")
    j = job("Tom Whitaker", "tom.whitaker@example.com", "Redcliffe", "2016 Coromal Element",
            "Water", "Water pump keeps kicking on every few minutes with every tap shut.",
            age=1.5, status="sent")
    message(j, "owner", "Thanks Ben, that makes sense. Happy for you to find someone.", at(1))

    # --- Briefs out
    j = job("Fiona Murray", "fiona.murray@example.com", "Caloundra", "2019 Jayco Crossover",
            "Hot water", "Hot water heats on 240V but won't light on gas. Just clicks and stops.", age=3)
    brief(j, SC, 1.2)
    brief(j, IP, 1.2, "declined", "Outside our area this week.")
    log_at(j, "referral", f"repairer:{IP['id']}: {IP['business']} passed on the brief", at(1), channel="brief page")

    j = job("Grace Holloway", "grace.holloway@example.com", "Noosaville", "2019 Coromal Princeton",
            "Fridge", "The fridge stopped cooling on gas last weekend. Fine on 240V.", age=4)
    brief(j, SC, 2.5)
    message(j, rep(SC), "Got it Grace. I'll have a price to you by tomorrow.", at(2), channel="brief page")

    # --- Quotes waiting on the owner
    j = job("Dennis Kowalski", "dennis.kowalski@example.com", "Bribie Island", "2015 Jayco Starcraft",
            "Water", "Pump runs every few minutes overnight, even with the taps off.", age=5)
    quote(j, BN, 3.5, 240, weekday(1, 1), start="08:30", mins=90)
    quote(j, SC, 3.5, 215, weekday(1, 3), start="13:00", mins=120)
    message(j, "owner", "Thanks both, I'll pick one tonight.", at(0.5))

    # --- Owner counter-offer waiting on the repairer
    j = job("Priya Raman", "priya.raman@example.com", "Southport", "2020 Lotus Trooper",
            "Air-conditioning", "Aircon fan runs but the air is warm. You can hear a click every minute.", age=6)
    fid = quote(j, GC, 4, 560, weekday(1, 0), start="10:00", mins=150, note="includes regas if needed")
    set_ref(fid, "countered", counter_amount_cents=46000, counter_date=day(weekday(1, 0)),
            counter_slot="am", counter_time="10:00", counter_end_time="12:30", counter_duration_mins=150,
            counter_note="The estimate was for the capacitor. Could you do $460 and only regas if it's needed?")
    log_at(j, "counter", f"Owner offered $460 to {GC['business']}.", at(1), channel="owner page")

    # --- Booked: today, this week and next week (calendar)
    bookings = [
        ("Helen Marsh", "helen.marsh@example.com", "Mooloolaba", "2017 Avida Esplanade", "12V / battery",
         "House battery is flat every morning even after a sunny day.", SC, 320, 0, "09:00", 90),
        ("Steve Collins", "steve.collins@example.com", "Albany Creek", "2014 Windsor Rapid", "Hot water",
         "Hot water won't light on gas, works on 240V.", BN, 260, 0, "13:00", 120),
        ("Amy Nguyen", "amy.nguyen@example.com", "Burleigh Heads", "2022 New Age Manta Ray", "Fridge",
         "Fridge warm on gas, fine on mains.", GC, 290, 1, "08:00", 90),
        ("Craig Hughes", "craig.hughes@example.com", "Goodna", "2015 Crusader Excalibur",
         "Brakes / running gear", "Brakes feel weak and the controller beeps when I plug in.", IP, 480, 1, "07:00", 180),
        ("Leanne Ford", "leanne.ford@example.com", "Kallangur", "2018 Zone RV Weekender", "Water",
         "Water pump cycles at night and wakes us up.", BN, 190, weekday(1, 0) , "07:30", 90),
        ("Peter Shaw", "peter.shaw@example.com", "Coolangatta", "2019 Avan Aspire", "Air-conditioning",
         "Aircon trips the power after ten minutes.", GC, 380, weekday(1, 2), "11:00", 120),
        ("Margaret Hill", "margaret.hill@example.com", "Rosewood", "2013 Jayco Expanda", "Hot water",
         "Hot water service clicks but won't stay lit on gas.", IP, 240, weekday(1, 3), "09:30", 90),
        ("Ben Arnold", "ben.arnold@example.com", "Nambour", "2020 Jayco Silverline", "Fridge",
         "Fridge won't light on gas at all.", SC, 230, weekday(1, 5), "08:00", 120),
    ]
    for name, email, sub, van, cat, story, r, dollars, when, start, mins in bookings:
        if when < 0:
            continue
        j = job(name, email, sub, van, cat, story, age=6 + abs(when) % 4)
        where = {"Steve Collins": "workshop", "Leanne Ford": "workshop"}.get(name, "")
        fid = quote(j, r, 4, dollars, when, start=start, mins=mins,
                    **({"quote_where": where} if where else {}))
        book(j, fid, r, when, start=start, mins=mins, booked_days=2)
        set_ref(fid, fee_billed_at="")
        if r is IP and when == 1:
            message(j, rep(IP), "See you at 7. I'll need the van hitched so I can test the brakes on the car.",
                    at(0.3), channel="brief page")
    j = con.execute("SELECT id FROM jobs WHERE name = 'Helen Marsh'").fetchone()["id"]
    message(j, "owner", "We're at site 14, the gate code is 2580.", at(0.6))
    db.update(con, j, van_location_at=at(0.6), van_location=json.dumps({
        "kind": "park", "park": "Mooloolaba Beach Holiday Park", "site": "14",
        "address": "Parkyn Parade, Mooloolaba QLD 4557", "note": "Gate code 2580. Van is the white Avida by the amenities."}))

    # --- Repairer done, waiting on the owner to confirm
    j = job("Malcolm Reid", "malcolm.reid@example.com", "Caboolture", "2018 Jayco Starcraft",
            "Fridge", "Fridge won't light on gas. It cools fine on mains.", age=10)
    fid = quote(j, SC, 8, 220, -2)
    book(j, fid, SC, -2, booked_days=7)
    finish(j, fid, SC, 1.8)

    # --- Repairer asked Ben to review (owner gone quiet)
    j = job("Karen O'Brien", "karen.obrien@example.com", "Beenleigh", "2017 Crusader Excalibur",
            "Water", "Pump keeps cycling overnight and wakes us up.", age=18)
    fid = quote(j, GC, 16, 190, -9, start="12:00", mins=90)
    book(j, fid, GC, -9, start="12:00", mins=90, booked_days=14)
    finish(j, fid, GC, 8.8)
    set_ref(fid, review_at=at(2), review_by="repairer",
            review_note="Replaced the leaking fitting at the hot water service and tested for an hour. Owner hasn't replied to two texts.")
    message(j, rep(GC), "All done Karen, photo of the new fitting is on my side.", at(8.8), channel="brief page")

    # --- Complete: fee billed recently (not yet due); a second repairer not chosen
    j = job("Dennis Kowalski", "dennis.kowalski@example.com", "Bribie Island", "2015 Jayco Starcraft",
            "12V / battery", "Van battery not charging from the car while towing.", age=30)
    fid = quote(j, BN, 28, 340, -21, start="08:00", mins=120)
    quote(j, IP, 28, 395, -19, start="09:00", mins=120)
    book(j, fid, BN, -21, start="08:00", booked_days=26)
    finish(j, fid, BN, 21, owner_days=20)
    set_ref(fid, fee_billed_at=at(4))
    message(j, "owner", "Charging fine on the trip up to Hervey Bay. Thanks Sarah.", at(19))

    # --- Complete: fee overdue
    j = job("Sandra Lim", "sandra.lim@example.com", "Laidley", "2019 Zone RV Weekender",
            "Brakes / running gear", "Brakes lock up on one side when I use the manual lever.", age=45)
    fid = quote(j, IP, 43, 410, -38, start="07:00", mins=180)
    book(j, fid, IP, -38, start="07:00", mins=180, booked_days=41)
    finish(j, fid, IP, 38, owner_days=37)
    set_ref(fid, fee_billed_at=at(20))

    # --- Complete: fee paid, owner said thanks
    j = job("Bruce Whitfield", "bruce.whitfield@example.com", "Gympie", "2014 Jayco Expanda",
            "12V / battery", "Battery is flat every morning even after a sunny day.", age=60)
    fid = quote(j, SC, 58, 520, -52, start="08:00", mins=60, note="new 120Ah lithium")
    book(j, fid, SC, -52, start="08:00", mins=60, booked_days=55)
    finish(j, fid, SC, 52, owner_days=51)
    set_ref(fid, fee_billed_at=at(48), fee_paid_at=at(40))
    message(j, "owner", "All good now, battery holding overnight. Thanks!", at(51))

    j = job("Helen Marsh", "helen.marsh@example.com", "Mooloolaba", "2017 Avida Esplanade",
            "Water", "Water leaking under the bathroom vanity.", age=90)
    fid = quote(j, BN, 88, 180, -84, start="10:00", mins=90)
    book(j, fid, BN, -84, start="10:00", mins=90, booked_days=86)
    finish(j, fid, BN, 84, owner_days=84)
    set_ref(fid, fee_billed_at=at(80), fee_paid_at=at(70))

    # --- Cancelled: booked, then the owner cancelled; fee waived
    j = job("Leo Fischer", "leo.fischer@example.com", "Robina", "2016 Avan Aspire",
            "Air-conditioning", "Aircon trips the power after about ten minutes.", age=22)
    fid = quote(j, GC, 20, 380, -12)
    book(j, fid, GC, -12, booked_days=18, appt_status="cancelled")
    set_ref(fid, fee_waived_at=at(14))
    message(j, "owner", "Sorry, we've sold the van, need to cancel.", at(15))
    message(j, "admin", "No worries Leo, I've cancelled it with Josh. Good luck with the sale.", at(14.8))

    # --- Closed: owner fixed it themselves after the Pulse Check
    j = job("Nina Brooks", "nina.brooks@example.com", "Ipswich", "2012 Windsor Genesis",
            "Fridge", "Fridge flame keeps going out on gas.", age=35, status="closed")
    message(j, "owner", "Cleaned the vent like you said and it's been fine all week. Thanks!", at(30))

    # Ben has already checked in with most owners; Malcolm's is still due
    # (his repairer marked the job done and he hasn't confirmed).
    for row in con.execute("SELECT id, phone FROM jobs WHERE status = 'sent' AND sent_at <= ?"
                           " AND name != 'Malcolm Reid'", (at(7),)).fetchall():
        log_at(row["id"], "texted", "owner: Text sent marked by Ben.", at(3),
               channel="sms (your phone)", recipient=row["phone"])


def settle():
    """Every past booking is completed, and owners have paid for every completed one."""
    n = 0
    for r in con.execute(
            "SELECT r.id, r.job_id, r.status, r.repairer_done_at, r.owner_done_at, r.quote_amount_cents,"
            " a.id AS appt, a.appt_date, a.end_time, p.business FROM referrals r"
            " JOIN appointments a ON a.id = r.appointment_id JOIN repairers p ON p.id = r.repairer_id"
            " WHERE a.status != 'cancelled' AND (r.status = 'done' AND r.paid_at = ''"
            " OR r.status = 'booked' AND a.appt_date < ?)", (TODAY.isoformat(),)).fetchall():
        ended = datetime.datetime.fromisoformat(f"{r['appt_date']}T{r['end_time'] or '12:00'}:00+10:00")
        done = r["repairer_done_at"] or ended.astimezone(UTC).isoformat(timespec="seconds")
        owner = r["owner_done_at"] or done
        paid = min(datetime.datetime.fromisoformat(owner) + datetime.timedelta(hours=3), datetime.datetime.now(UTC))
        paid = paid.astimezone(UTC).isoformat(timespec="seconds")
        set_ref(r["id"], "done", repairer_done_at=done, owner_done_at=owner, paid_at=paid)
        con.execute("UPDATE appointments SET status = 'done' WHERE id = ?", (r["appt"],))
        con.commit()
        log_at(r["job_id"], "booking", f"{r['business']} marked the job paid: ${(r['quote_amount_cents'] or 0) // 100:,}.",
               paid, channel="job page")
        n += 1
    return n


def main():
    real = os.path.abspath(con.execute("PRAGMA database_list").fetchone()["file"])
    if real != DB_PATH:
        sys.exit(f"Refusing to seed {real}: only {DB_PATH}")
    wipe()
    print("Repairers:")
    R = make_repairers()
    for r in R.values():
        print("  ", r["business"])
    build(R)
    settle()
    counts = {t: con.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
              for t in ("repairers", "jobs", "referrals", "appointments", "comms", "uploads")}
    print("done:", counts)


if __name__ == "__main__":
    main()
