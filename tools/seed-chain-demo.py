#!/usr/bin/env python3
"""Fill in every stage of the Pulse Check > Concierge > repairer quote >
owner confirm > done > fee chain, on top of the other two seed scripts.

    python3 tools/seed-examples.py
    python3 tools/seed-demo-jobs.py
    python3 tools/seed-chain-demo.py

Adds the stages those two leave out: brief accepted, two competing quotes,
owner counter-offer, repairer done waiting on owner, repairer asked for a
review, fully done and paid, fees billed / overdue / paid / waived, and a
repairer application waiting for approval. Also gives every job without
photos a labelled demo photo. Writes to data/app.db only (like the other
seed scripts): never run it on the live database. Re-running skips jobs
that already exist (matched by email + van).
"""

import datetime
import json
import os
import secrets
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "site"))
import db  # noqa: E402

DATA_DIR = os.path.join(HERE, "..", "data")
UPLOADS = os.path.join(DATA_DIR, "uploads")
con = db.init(os.path.join(DATA_DIR, "app.db"))
UTC = datetime.timezone.utc


def at(days=0, hours=0):
    """ISO time `days` ago (negative = in the future)."""
    t = datetime.datetime.now(UTC) - datetime.timedelta(days=days, hours=hours)
    return t.isoformat(timespec="seconds")


def day(days):
    return (datetime.datetime.now(UTC) - datetime.timedelta(days=days)).date().isoformat()


def log_at(job_id, kind, msg, when, channel="", recipient=""):
    db.log_comm(con, job_id, kind, msg, channel=channel, recipient=recipient,
                status="recorded")
    rid = con.execute("SELECT last_insert_rowid() AS i").fetchone()["i"]
    con.execute("UPDATE comms SET created_at = ? WHERE id = ?", (when, rid))
    con.commit()


def message(job_id, who, text, when, channel="owner page"):
    log_at(job_id, "message", who + "::" + text, when, channel=channel)


# ------------------------------------------------------------- demo photos

def demo_photo(label, sub, colour):
    """A plain labelled placeholder so pages show a real image."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        return None
    os.makedirs(UPLOADS, exist_ok=True)
    im = Image.new("RGB", (1200, 900), colour)
    d = ImageDraw.Draw(im)
    try:
        big = ImageFont.truetype("arial.ttf", 64)
        small = ImageFont.truetype("arial.ttf", 38)
    except OSError:
        big = small = ImageFont.load_default()
    d.rectangle((40, 40, 1160, 860), outline=(255, 255, 255), width=6)
    d.text((80, 360), label, fill="white", font=big)
    d.text((80, 460), sub, fill=(230, 240, 245), font=small)
    d.text((80, 780), "DEMO PHOTO", fill=(255, 255, 255), font=small)
    name = secrets.token_hex(12) + ".jpg"
    path = os.path.join(UPLOADS, name)
    im.save(path, quality=82)
    return name, os.path.getsize(path)


COLOURS = {"fridge": (38, 84, 110), "power": (92, 70, 30), "water": (25, 95, 120),
           "gas": (110, 50, 35), "other": (60, 66, 72)}


def colour_for(category):
    c = (category or "").lower()
    for k, v in COLOURS.items():
        if k in c:
            return v
    if "12v" in c or "battery" in c or "solar" in c:
        return COLOURS["power"]
    return COLOURS["other"]


def add_photos(job_id, van, category, labels):
    for label in labels:
        made = demo_photo(label, van, colour_for(category))
        if made:
            db.add_upload(con, job_id, made[0], label.lower().replace(" ", "-") + ".jpg",
                          "image/jpeg", made[1], "photo")


# ------------------------------------------------------------------- jobs

repairers = {r["business"]: r for r in db.repairers(con)}
if not repairers:
    print("No repairers yet: run tools/seed-examples.py first.")
    sys.exit(1)


def make_job(spec):
    existing = con.execute("SELECT id, token FROM jobs WHERE email = ? AND van = ?",
                           (spec["email"], spec["van"])).fetchone()
    if existing:
        print("exists:", existing["id"], spec["van"])
        return existing["id"], existing["token"], False
    fields = {k: spec[k] for k in ("name", "phone", "email", "suburb", "van", "category", "story")}
    fields["intake_json"] = json.dumps(dict(fields, safety="No"), ensure_ascii=False)
    job_id, token = db.new_job(con, **fields)
    created = at(spec["age"])
    db.update(con, job_id, created_at=created, paid=1, amount_cents=3900,
              payment_ref="pi_demo_" + job_id.lower(), status="sent",
              report_ready=1, sent_at=at(spec["age"] - 1),
              brief_token=secrets.token_urlsafe(18))
    state = {"ref": job_id, "van": spec["van"], "owner": spec["name"],
             "date": datetime.datetime.fromisoformat(created).strftime("%d %b").lstrip("0"),
             "toldYou": spec["story"].split(".")[0] + ".", "safety": "safe",
             "safetyExtra": "", "confidence": "Likely", "located": spec["suburb"],
             "moving": "", "checks": []}
    state.update(spec["report"])
    db.set_report(con, job_id, state)
    add_photos(job_id, spec["van"], spec["category"], spec["photos"])
    log_at(job_id, "intake", "Intake received · " + spec["category"] + " · " + spec["suburb"],
           created, channel="system")
    log_at(job_id, "payment", "Paid via Stripe webhook · pi_demo_" + job_id.lower(),
           created, channel="stripe")
    log_at(job_id, "assessment", "Assessment published.", at(spec["age"] - 1), channel="admin")
    log_at(job_id, "texted", "owner: Text sent marked by Ben.", at(spec["age"] - 1),
           channel="sms (your phone)", recipient=spec["phone"])
    print("created:", job_id, spec["van"], "-", spec["stage"])
    return job_id, token, True


def brief(job_id, business, sent_days, status="sent", outcome="", **fields):
    rep = repairers[business]
    fid = db.send_referral(con, job_id, rep["id"], True)
    con.execute("UPDATE referrals SET sent_at = ? WHERE id = ?", (at(sent_days), fid))
    con.commit()
    db.update_referral(con, fid, status, outcome, **fields)
    log_at(job_id, "referral", "Repair brief sent to " + business
           + " (covered by purchase agreement).", at(sent_days), channel="manual",
           recipient=rep["phone"])
    return fid, rep


def quote(job_id, business, sent_days, dollars, quote_in_days, note="",
          start="09:00", mins=120, status="quoted", **fields):
    end_m = int(start[:2]) * 60 + int(start[3:]) + mins
    outcome = "Quote $" + f"{dollars:,}" + ((" — " + note) if note else "")
    fid, rep = brief(job_id, business, sent_days, status, outcome,
                     quote_amount_cents=dollars * 100, quote_date=day(-quote_in_days),
                     quote_slot=db.slot_for_start(int(start[:2]) * 60),
                     quote_time=start, quote_end_time=f"{end_m // 60:02d}:{end_m % 60:02d}",
                     quote_duration_mins=mins, **fields)
    log_at(job_id, "referral", "repairer:" + rep["id"] + ": " + business
           + " sent a quote: " + outcome, at(sent_days - 1), channel="brief page")
    return fid, rep


def book(job_id, fid, rep, appt_days,  # appt_days: days from now, negative = past
         start="09:00", mins=120, booked_days=1,
         appt_status="scheduled"):
    end_m = int(start[:2]) * 60 + int(start[3:]) + mins
    appt = db.add_appointment(con, job_id, rep["id"], day(-appt_days),
                              slot=db.slot_for_start(int(start[:2]) * 60),
                              created_by="owner", status=appt_status, start_time=start,
                              end_time=f"{end_m // 60:02d}:{end_m % 60:02d}",
                              duration_mins=mins)
    appt_id = appt if isinstance(appt, str) else appt["id"]
    ref = next(r for r in db.referrals(con, job_id) if r["id"] == fid)
    db.update_referral(con, fid, "booked", ref["outcome"], booked_at=at(booked_days),
                       booked_by="owner", appointment_id=appt_id)
    log_at(job_id, "booking", "Owner confirmed the booking with "
           + rep["business"] + ".", at(booked_days), channel="owner page")
    return appt_id


def set_ref(fid, status=None, **fields):
    ref = con.execute("SELECT status, outcome FROM referrals WHERE id = ?", (fid,)).fetchone()
    db.update_referral(con, fid, status or ref["status"], ref["outcome"], **fields)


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
POWER = {"fault": "House battery flat by morning", "cause": "Battery at end of life or a parasitic draw overnight.",
         "why": "Solar input shows during the day, yet the battery falls away overnight. Either the battery has lost capacity or something is drawing power all night.",
         "suspected": "Failing house battery", "confirmed": "Solar charging during the day",
         "checks": ["volts"], "part": "battery", "labour": "0.5–1 hour", "higherIf": "the draw is in the charger circuit", "diy": "licensed",
         "diyWhy": "Battery and charger work: auto electrician recommended.", "fixerType": "workshop",
         "change": "If a load test passes the battery, trace the overnight draw."}
AIRCON = {"fault": "Air-conditioner blowing warm air", "cause": "Low refrigerant from a slow leak, or a failed start capacitor on the compressor.",
          "why": "The fan runs but the air stays warm and the compressor clicks without starting. That pattern points to the compressor not running.",
          "suspected": "Failed compressor start capacitor", "confirmed": "Fan runs, no cold air",
          "part": "none", "labour": "1–1.5 hours", "higherIf": "it needs a regas and leak repair", "diy": "licensed",
          "diyWhy": "Refrigerant and 240V work: licensed technician only.", "fixerType": "licensed",
          "change": "If a new capacitor doesn't start it, a regas test is next."}


def owner(name, phone, email, suburb, van, category, story):
    return dict(name=name, phone=phone, email=email, suburb=suburb, van=van,
                category=category, story=story)


SC, BN, GC = "Sunshine Coast Mobile Caravan Repairs", "Brisbane North Caravan Service", "Gold Coast Mobile Van Tech"
WB, TW, LK = "Wide Bay Caravan Repairs", "Toowoomba Caravan & RV", "Lockyer Mobile Caravan Repairs"

# 1. Brief accepted, quote not sent yet
j, t, new = make_job(dict(owner("Grace Holloway", "0412 555 101", "grace.demo@example.com", "Noosaville",
    "2019 Coromal Princeton", "Fridge", "The fridge stopped cooling on gas last weekend. Fine on 240V."),
    stage="brief accepted, quote to come", age=6, report=FRIDGE, photos=["Fridge vent", "Burner flame"]))
if new:
    fid, rep = brief(j, SC, 3, "accepted")
    log_at(j, "referral", "repairer:" + rep["id"] + ": " + SC + " accepted the brief", at(2), channel="brief page")
    message(j, "repairer:" + rep["id"], "Got it Grace. I'll have a price to you by tomorrow.", at(2), channel="brief page")

# 2. Two quotes in, owner to choose
j, t, new = make_job(dict(owner("Dennis Kowalski", "0412 555 102", "dennis.demo@example.com", "Bribie Island",
    "2015 Jayco Starcraft", "Water", "The pump keeps kicking on every few minutes even with every tap shut."),
    stage="two quotes waiting for owner", age=7, report=WATER, photos=["Pump", "Under sink"]))
if new:
    quote(j, BN, 4, 240, 5, start="08:30", mins=90)
    quote(j, SC, 4, 215, 8, start="13:00", mins=120)
    message(j, "owner", "Thanks both, I'll pick one tonight.", at(1))

# 3. Owner counter-offer waiting on repairer
j, t, new = make_job(dict(owner("Priya Raman", "0412 555 103", "priya.demo@example.com", "Southport",
    "2020 Lotus Trooper", "Air-conditioning", "Aircon fan runs but the air is warm. You can hear a click every minute."),
    stage="owner counter-offer", age=8, report=AIRCON, photos=["Aircon unit", "Control panel"]))
if new:
    fid, rep = quote(j, GC, 5, 560, 4, note="includes regas if needed", start="10:00", mins=150)
    set_ref(fid, "countered", counter_amount_cents=46000, counter_date=day(-6), counter_slot="am",
            counter_time="10:00", counter_end_time="12:30", counter_duration_mins=150,
            counter_note="The estimate was $250–$450 for the capacitor. Could you do $460 and only regas if it's needed?")
    log_at(j, "counter", "Owner offered $460 to " + GC + ".", at(1), channel="owner page")

# 4. Booked, repairer marked done, waiting for owner to confirm
j, t, new = make_job(dict(owner("Malcolm Reid", "0412 555 104", "malcolm.demo@example.com", "Hervey Bay",
    "2018 New Age Manta Ray", "Fridge", "Fridge won't light on gas. It cools fine on mains."),
    stage="repairer done, waiting on owner", age=16, report=FRIDGE, photos=["Fridge vent", "Gas bottle"]))
if new:
    fid, rep = quote(j, WB, 13, 220, -2)
    book(j, fid, rep, -2, booked_days=11)
    set_ref(fid, repairer_done_at=at(1))
    log_at(j, "booking", "repairer:" + rep["id"] + ": " + WB + " marked the job done.", at(1), channel="brief page")

# 5. Repairer done, owner silent, repairer asked Ben to review
j, t, new = make_job(dict(owner("Karen O'Brien", "0412 555 105", "karen.demo@example.com", "Springfield Lakes",
    "2017 Crusader Excalibur", "Water", "Pump keeps cycling overnight and wakes us up."),
    stage="review requested by repairer", age=24, report=WATER, photos=["Pump", "Hot water service"]))
if new:
    fid, rep = quote(j, LK, 21, 190, -10, start="12:00", mins=90)
    book(j, fid, rep, -10, start="12:00", mins=90, booked_days=19)
    set_ref(fid, repairer_done_at=at(8), review_at=at(2), review_by="repairer",
            review_note="Replaced the leaking fitting at the hot water service and tested for an hour. Owner hasn't replied to two texts.")
    message(j, "repairer:" + rep["id"], "Job finished, photo of the new fitting attached on my side.", at(8), channel="brief page")

# 6. Done on both sides, owner paid repairer, VanPulse fee paid
j, t, new = make_job(dict(owner("Bruce Whitfield", "0412 555 106", "bruce.demo@example.com", "Highfields",
    "2014 Jayco Expanda", "12V / battery", "Battery is flat every morning even after a sunny day."),
    stage="complete, fee paid", age=40, report=POWER, photos=["Battery box", "Solar controller"]))
if new:
    fid, rep = quote(j, TW, 37, 520, -32, start="08:00", mins=60)
    book(j, fid, rep, -32, start="08:00", mins=60, booked_days=35, appt_status="done")
    set_ref(fid, "done", repairer_done_at=at(33), owner_done_at=at(32), paid_at=at(32),
            fee_billed_at=at(28), fee_paid_at=at(22))
    message(j, "owner", "All good now, battery holding overnight. Thanks!", at(32))

# 7. Done, VanPulse fee billed 20 days ago and unpaid (overdue)
j, t, new = make_job(dict(owner("Sandra Lim", "0412 555 107", "sandra.demo@example.com", "Gatton",
    "2019 Zone RV Weekender", "Fridge", "Fridge is warm on gas. Works on 12V while driving."),
    stage="complete, fee overdue", age=45, report=FRIDGE, photos=["Fridge vent"]))
if new:
    fid, rep = quote(j, LK, 42, 210, -38)
    book(j, fid, rep, -38, booked_days=40, appt_status="done")
    set_ref(fid, "done", repairer_done_at=at(38), owner_done_at=at(37), paid_at=at(37),
            fee_billed_at=at(20))

# 8. Booked then cancelled before attendance, fee waived
j, t, new = make_job(dict(owner("Leo Fischer", "0412 555 108", "leo.demo@example.com", "Caloundra",
    "2016 Avan Aspire", "Air-conditioning", "Aircon trips the power after about ten minutes."),
    stage="booking cancelled, fee waived", age=20, report=AIRCON, photos=["Aircon unit"]))
if new:
    fid, rep = quote(j, SC, 17, 380, -12)
    appt = book(j, fid, rep, -12, booked_days=15, appt_status="cancelled")
    set_ref(fid, fee_waived_at=at(10))
    message(j, "owner", "Sorry, we've sold the van, need to cancel.", at(13))

# Booked job from the other seed gets a recent, not-yet-due invoice
helen = con.execute("SELECT r.id FROM referrals r JOIN jobs j ON j.id = r.job_id "
                    "WHERE j.name = 'Helen Marsh' AND r.status = 'booked'").fetchone()
if helen:
    set_ref(helen["id"], fee_billed_at=at(3))

# Repairer application waiting for approval
if not con.execute("SELECT 1 FROM repairers WHERE email = 'apply.demo@example.com'").fetchone():
    db.add_repairer(con, name="Nate Edwards", business="Redcliffe RV Fix", phone="0412 555 199",
                    email="apply.demo@example.com", area="Redcliffe peninsula",
                    categories="Fridge, 12V, water", service_type="mobile",
                    hourly_rate="95", licenses="Electrical (QLD)",
                    approval_status="pending", agreed_at=at(1),
                    notes="Applied through the website. 12 years on the tools.")
    print("created: pending repairer application")

# Working days and hours for every demo repairer (30 minute steps).
# Most work Mon-Fri 7 to 5; a few vary. Only fills repairers with none set.
WEEK = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
def hrs(days, start, end, **extra):
    out = {d: ([start, end] if d in days else None) for d in WEEK}
    out.update(extra)
    return json.dumps(out)
weekdays = ["mon", "tue", "wed", "thu", "fri"]
DEMO_HOURS = {
    "Sunshine Coast Mobile Caravan Repairs": hrs(weekdays, "07:00", "17:00", sat=["08:00", "12:00"]),
    "Brisbane North Caravan Service": hrs(weekdays, "07:00", "17:00"),
    "Gold Coast Mobile Van Tech": hrs(weekdays, "07:30", "16:30"),
    "Wide Bay Caravan Repairs": hrs(weekdays, "07:00", "17:00"),
    "Toowoomba Caravan & RV": hrs(weekdays, "06:30", "15:30"),
    "Lockyer Mobile Caravan Repairs": hrs(["mon", "tue", "wed", "thu"], "07:00", "17:30", sat=["07:00", "12:00"]),
    "Redcliffe RV Fix": hrs(weekdays, "08:00", "17:00"),
    "Test Repairer Co": hrs(weekdays, "07:00", "17:00"),
}
for biz, h in DEMO_HOURS.items():
    con.execute("UPDATE repairers SET hours = ? WHERE business = ? AND (hours IS NULL OR hours = '')", (h, biz))
con.commit()

# Demo photos for every job that has none
for row in con.execute("SELECT id, van, category FROM jobs WHERE id NOT IN "
                       "(SELECT job_id FROM uploads)").fetchall():
    add_photos(row["id"], row["van"] or "Caravan", row["category"], ["Fault photo", "Wide shot"])
print("done")
