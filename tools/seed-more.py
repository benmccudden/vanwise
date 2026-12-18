#!/usr/bin/env python3
"""Add about two months of past jobs and six weeks of future ones to the LOCAL
demo data, on top of what is there. Nothing is deleted or changed.

    py tools/seed-demo.py     (first, if the database is empty)
    py tools/seed-more.py

Uses the four demo repairers and stays inside their hours, off public
holidays and clear of the jobs already in their calendars. Same rule as
seed-demo.py: it only ever touches data/app.db. Runs once; it stops if its
owners are already there.
"""

import datetime
import importlib.util
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("seed_demo", os.path.join(HERE, "seed-demo.py"))
D = importlib.util.module_from_spec(spec)
spec.loader.exec_module(D)
con, db = D.con, D.db

rnd = random.Random(20261218)
BNE = datetime.timezone(datetime.timedelta(hours=10))  # Queensland has no daylight saving
NOW = datetime.datetime.now(BNE)
TODAY = NOW.date()
HOLIDAYS = {(12, 25), (12, 26), (12, 28), (1, 1), (1, 26)}

OWNERS = """Aaron Pike|Alison Grady|Andrew Teo|Angela Moretti|Barry Nolan|Beth Carmody|Brett Lawson|Carol Dempsey
Cheryl Watts|Colin Fraser|Daniel Osei|Debbie Harkin|Derek Simmons|Diane Kovac|Doug Petrie|Elaine Booth|Emma Sutcliffe
Frank Delaney|Gail Ritchie|Garry Holt|Geoff Lindqvist|Glenda Marsh|Graham Vines|Heather Quill|Ian Prescott|Jacinta Wolfe
Janet Rowley|Jeff Cardwell|Jenny Abbott|Joan Peverell|Judy Farrant|Keith Dunmore|Kerry Salter|Kevin Brandt|Lance Merritt
Linda Okafor|Louise Garside|Lyn Castle|Marcus Feeney|Marg Thornley|Maureen Kidd|Mick Darrow|Neil Ashworth|Noel Buckley
Pam Whitlock|Paul Iverson|Phil Grantham|Ray Coulter|Rhonda Ellis|Rob Tennant|Ros Hadley|Russell Penn|Sharon Voss
Shane Mulcahy|Stan Wickham|Sue Bramley|Tanya Reeve|Terry Colgan|Trevor Nash|Val Henshaw|Vince Barone|Warren Stokes
Wendy Alcott|Yvonne Drury|Adele Fenwick|Bernie Sholto|Clare Maddox|Des Harrigan|Fay Lockyer|Gordon Plummer|Hazel Trent
Irene Boswell|Jim Cavanagh|Ken Ostler|Lorna Pickett|Merv Standish""".replace("\n", "|").split("|")
VANS = ["Jayco Journey", "Jayco Starcraft", "Jayco Silverline", "Jayco Expanda", "Avan Aspire", "Coromal Element",
        "Coromal Princeton", "Windsor Rapid", "New Age Manta Ray", "Crusader Excalibur", "Lotus Trooper",
        "Lotus Freelander", "Zone RV Weekender", "Avida Esplanade"]
STORIES = {
    "Fridge": ["Fridge won't cool on gas but is fine on 240V.", "Fridge flame goes out after a minute on gas.",
               "Fridge is warm on gas. It worked on our last trip."],
    "Water": ["Water pump keeps cutting in with every tap off.", "Pump runs every few minutes overnight.",
              "Damp patch under the sink and the pump won't stop cycling."],
    "12V / battery": ["House battery is flat by morning.", "Lights go dim overnight even after a sunny day.",
                      "Battery drops away as soon as the sun goes down."],
    "Air-conditioning": ["Aircon fan runs but the air is warm.", "Aircon clicks every minute and never gets cold.",
                         "Aircon stopped cooling on the second day away."],
    "Hot water": ["Hot water won't light on gas, fine on 240V.", "Hot water clicks but won't stay lit."],
    "Brakes / running gear": ["Electric brakes have stopped working.", "Brakes feel weak and the controller beeps.",
                              "One side brakes harder than the other."],
}
DOES = {
    "SC": (["Fridge", "Water", "12V / battery", "Fridge"],
           ["Noosaville", "Coolum Beach", "Buderim", "Caloundra", "Nambour", "Maroochydore", "Cooroy", "Landsborough"]),
    "BN": (["Water", "Hot water", "Brakes / running gear", "12V / battery"],
           ["Redcliffe", "North Lakes", "Strathpine", "Caboolture", "Deception Bay", "Samford", "Burpengary"]),
    "GC": (["Air-conditioning", "Fridge", "12V / battery", "Air-conditioning"],
           ["Southport", "Nerang", "Coomera", "Burleigh Heads", "Robina", "Beenleigh", "Tallebudgera"]),
    "IP": (["Brakes / running gear", "Hot water", "Water"],
           ["Goodna", "Springfield Lakes", "Laidley", "Rosewood", "Gatton", "Ripley"]),
}
MINS = {"12V / battery": 60, "Brakes / running gear": 180}
HOURS = {"12V / battery": (0.5, 1), "Brakes / running gear": (2, 3)}
STREETS = ["14 Wattle St", "7 Banksia Ct", "32 Ridge Rd", "5 Lakeview Dr", "118 Mill Rd", "21 Jacaranda Ave"]
PARKS = ["Riverside Caravan Park", "Beachfront Tourist Park", "Hinterland Holiday Park"]


def ago(when):
    """Days ago for seed-demo's helpers."""
    return (NOW - when).total_seconds() / 86400


def iso(when):
    return when.astimezone(datetime.timezone.utc).isoformat(timespec="seconds")


def clock(date, mins):
    return datetime.datetime(date.year, date.month, date.day, mins // 60, mins % 60, tzinfo=BNE)


def hhmm(m):
    return f"{m // 60:02d}:{m % 60:02d}"


def mins_of(t):
    return int(t[:2]) * 60 + int(t[3:5])


class Diary:
    """Each repairer's taken times, starting with what is already booked."""

    def __init__(self, R):
        self.R = R
        self.taken = {}
        for a in con.execute("SELECT repairer_id, appt_date, start_time, end_time FROM appointments"
                             " WHERE status != 'cancelled' AND start_time != ''"):
            self.taken.setdefault((a[0], a[1]), []).append((mins_of(a[2]), mins_of(a[3] or a[2])))
        for a in con.execute("SELECT repairer_id, quote_date, quote_time, quote_end_time FROM referrals"
                             " WHERE status IN ('quoted', 'countered') AND quote_time != ''"):
            self.taken.setdefault((a[0], a[1]), []).append((mins_of(a[2]), mins_of(a[3] or a[2])))

    def slot(self, key, date, length):
        """A free start time that day, or None."""
        rep = self.R[key]
        work = json.loads(rep["hours"]).get(D.WEEK[date.weekday()])
        if not work or (date.month, date.day) in HOLIDAYS:
            return None
        lo, hi = mins_of(work[0]), mins_of(work[1])
        busy = self.taken.get((rep["id"], date.isoformat()), [])
        free = [s for s in range(lo, hi - length + 1, 30)
                if all(s + length + 30 <= b or s >= e + 30 for b, e in busy)]
        return rnd.choice(free) if free else None

    def take(self, key, date, start, length):
        self.taken.setdefault((self.R[key]["id"], date.isoformat()), []).append((start, start + length))


def price(rep, cat):
    """A quote inside, or now and then above, that repairer's estimate."""
    if cat == "12V / battery":
        lo, hi = 250, 450
    else:
        a, b = HOURS.get(cat, (1, 1.5))
        rate, part = float(rep["hourly_rate"]), (25, 50) if cat == "Water" else (0, 0)
        lo, hi = a * rate + part[0], b * rate + part[1]
    above = rnd.random() < 0.15
    dollars = int(round((hi * rnd.uniform(1.1, 1.3) if above else rnd.uniform(lo, hi)) / 5) * 5)
    return dollars, rnd.choice(["extra travel included", "allows for a second visit", "older fittings, may take longer"]) if above else ""


def notice(job_id, to, step, text, href, when):
    if not con.execute("SELECT 1 FROM comms WHERE job_id = ? AND kind = 'notice' AND recipient = ? AND channel = ?",
                       (job_id, to, step)).fetchone():
        D.log_at(job_id, "notice", href + "::" + text, iso(when), channel=step, recipient=to)


def read_up_to_now(job_id, *who):
    for w in who:
        db.log_comm(con, job_id, "message-read", w, channel="messages")


owners = iter(OWNERS)


def new_job(key, cat, created, status="sent"):
    name = next(owners)
    van = f"{rnd.randint(2011, 2024)} {rnd.choice(VANS)}"
    email = name.lower().replace(" ", ".").replace("'", "") + "@example.com"
    j = D.job(name, email, rnd.choice(DOES[key][1]), van, cat, rnd.choice(STORIES[cat]), age=ago(created), status=status)
    if status in ("sent", "closed") and ago(created) > 8:
        row = db.get(con, j)
        D.log_at(j, "texted", "owner: Text sent marked by Ben.", D.at(3), channel="sms (your phone)", recipient=row["phone"])
    return j


def booked_job(R, diary, key, date, outcome):
    """One job from Pulse Check to booking, then `outcome`."""
    rep, cat = R[key], rnd.choice(DOES[key][0])
    length = MINS.get(cat, 90)
    start = diary.slot(key, date, length)
    if start is None:
        return False
    visit = clock(date, start)
    # Work back from the visit, but nothing can have happened in the future.
    booked = min(visit - datetime.timedelta(days=rnd.uniform(1.5, 8)), NOW - datetime.timedelta(days=rnd.uniform(0.2, 9)))
    booked = booked.replace(hour=rnd.randint(8, 20), minute=rnd.randint(0, 59))
    if booked > NOW - datetime.timedelta(hours=1):
        booked -= datetime.timedelta(days=1)
    quoted = booked - datetime.timedelta(hours=rnd.uniform(5, 40))
    briefed = quoted - datetime.timedelta(hours=rnd.uniform(1.5, 26))
    created = briefed - datetime.timedelta(days=rnd.uniform(1.15, 2))
    diary.take(key, date, start, length)
    j = new_job(key, cat, created)
    row = db.get(con, j)
    dollars, note = price(rep, cat)
    where = {"where": "workshop"} if key == "BN" else {}
    days = (date - D.TODAY).days
    fid = D.quote(j, rep, ago(briefed), dollars, days, start=hhmm(start), mins=length, note=note,
                  replied_days=ago(quoted), **({"quote_where": where["where"]} if where else {}))
    others = [k for k in R if k != key and cat in DOES[k][0]]
    if others and rnd.random() < 0.45:
        k2 = rnd.choice(others)
        r2 = R[k2]
        if rnd.random() < 0.45:
            D.brief(j, r2, ago(briefed), "declined", rnd.choice(["Booked out that week.", "Too far for us."]))
            D.log_at(j, "referral", f"repairer:{r2['id']}: {r2['business']} passed on the brief",
                     iso(briefed + datetime.timedelta(hours=1)), channel="brief page")
        else:
            d2, _ = price(r2, cat)
            f2 = D.quote(j, r2, ago(briefed), d2 + 20, days + 1, start="09:00", mins=length, replied_days=ago(quoted))
            db.update_referral(con, f2, "declined", "Not selected: owner booked another repairer")
            notice(j, "repairer:" + r2["id"], "lost",
                   f"{row['name'].split()[0]} booked another repairer for the {row['van']}. Thanks for quoting.",
                   "/repairer/jobs/" + row["brief_token"], booked)
        read_up_to_now(j, "repairer:" + r2["id"])
    appt = D.book(j, fid, rep, days, start=hhmm(start), mins=length, booked_days=ago(booked),
                  appt_status="cancelled" if outcome == "cancelled" else "scheduled")
    con.execute("UPDATE appointments SET created_at = ? WHERE id = ?", (iso(booked), appt))
    con.commit()
    rkey, first = "repairer:" + rep["id"], row["name"].split()[0]
    notice(j, rkey, "booked:" + appt, f"{first} booked you for the {row['van']} on {date:%a} {date.day} {date:%b}.",
           "/repairer/jobs/" + row["brief_token"], booked)
    mobile = key in ("SC", "GC") or where.get("where") == "van"
    if mobile and (outcome != "future" or rnd.random() < 0.6):
        loc = ({"kind": "home", "park": "", "site": "", "address": f"{rnd.choice(STREETS)}, {row['suburb']} QLD", "note": ""}
               if rnd.random() < 0.6 else
               {"kind": "park", "park": rnd.choice(PARKS), "site": str(rnd.randint(2, 80)),
                "address": f"{row['suburb']} QLD", "note": "Check in at the office first."})
        db.update(con, j, van_location=json.dumps(loc), van_location_at=iso(booked + datetime.timedelta(minutes=20)))
    if rnd.random() < 0.3:
        D.message(j, "owner", rnd.choice(["Thanks, see you then.", "Great, the van's easy to get to.",
                                          "Can you ring me when you're on the way?"]), iso(booked + datetime.timedelta(minutes=30)))
    if outcome == "cancelled":
        gone = min(booked + datetime.timedelta(hours=rnd.uniform(6, 30)), visit - datetime.timedelta(hours=4))
        D.message(j, "owner", rnd.choice(["Sorry, our trip's been called off. Can we cancel?",
                                          "We've sorted it ourselves, so please cancel."]), iso(gone))
        D.log_at(j, "appointment", "Booking cancelled: " + date.isoformat() + ".", iso(gone + datetime.timedelta(minutes=40)),
                 channel="admin")
        D.set_ref(fid, fee_waived_at=iso(gone + datetime.timedelta(minutes=40)))
        gone += datetime.timedelta(minutes=40)
        notice(j, rkey, "cancelled:" + appt, f"The booking for {first}'s {row['van']} was cancelled. Nothing more to do.",
               "/repairer/jobs/" + row["brief_token"], gone)
        notice(j, "owner", "cancelled:" + appt, f"Your booking with {rep['business']} was cancelled. Message Ben if you need help.",
               "/owner/jobs/" + row["token"], gone)
    elif outcome != "future":
        done = visit + datetime.timedelta(minutes=length + rnd.randint(0, 70))
        D.finish(j, fid, rep, ago(done))
        if outcome != "confirm":
            owner = done + datetime.timedelta(hours=rnd.uniform(1, 26))
            paid = owner + datetime.timedelta(hours=rnd.uniform(0.2, 60))
            owner, paid = min(owner, NOW - datetime.timedelta(minutes=50)), min(paid, NOW - datetime.timedelta(minutes=20))
            D.set_ref(fid, "done", owner_done_at=iso(owner), paid_at=iso(paid) if outcome == "paid" else "")
            con.execute("UPDATE appointments SET status = 'done' WHERE id = ?", (appt,))
            con.commit()
            D.log_at(j, "booking", "Owner confirmed the job is done.", iso(owner), channel="owner page")
            if outcome == "paid":
                D.log_at(j, "booking", f"{rep['business']} marked the job paid: ${dollars:,}.", iso(paid), channel="job page")
                if rnd.random() < 0.35:
                    D.message(j, "owner", rnd.choice(["All working perfectly, thank you!", "Great job, very happy.",
                                                      "Back on the road. Thanks for sorting it so quickly."]),
                              iso(paid + datetime.timedelta(minutes=10)))
    if outcome not in ("cancelled",):  # the $30 fee: billed on the 1st, paid within the week
        bill = (booked.date().replace(day=1) + datetime.timedelta(days=32)).replace(day=1)
        if bill <= TODAY:
            billed = clock(bill, 5)
            D.set_ref(fid, fee_billed_at=iso(billed),
                      fee_paid_at=iso(billed + datetime.timedelta(days=rnd.uniform(0.4, 6.5))))
    if outcome in ("paid", "cancelled") or booked < NOW - datetime.timedelta(days=3):
        read_up_to_now(j, "owner", "repairer:" + rep["id"], "admin")
    return True


def spread(R, diary, first, last, count, outcome):
    """`count` jobs on working days between two offsets from today, shared around."""
    made = tries = missed = 0
    keys = ["SC", "BN", "GC", "IP", "SC", "BN", "GC"]
    while made < count and tries < count * 40:
        tries += 1
        date = TODAY + datetime.timedelta(days=first + (made * (last - first)) // max(count - 1, 1) + rnd.randint(-1 - missed // 6, 1 + missed // 6))
        if not first <= (date - TODAY).days <= last:
            continue
        pick = outcome(made) if callable(outcome) else outcome
        ok = booked_job(R, diary, rnd.choice(keys), date, pick)
        made, missed = made + ok, 0 if ok else missed + 1  # look further out around closed days
    return made


def waiting(R, diary, quotes=(("GC", 9), ("BN", 18), ("IP", 24))):
    """Jobs still waiting on someone: quotes with the owner, and a brief just sent."""
    for key, offset in quotes:  # quotes waiting on the owner
        cat = DOES[key][0][1]
        for n in range(8):
            date = TODAY + datetime.timedelta(days=offset + n)
            start = diary.slot(key, date, 90)
            if start is not None:
                diary.take(key, date, start, 90)
                j = new_job(key, cat, NOW - datetime.timedelta(days=4.5))
                dollars, note = price(R[key], cat)
                D.quote(j, R[key], 2.8, dollars, (date - D.TODAY).days, start=hhmm(start), mins=90, note=note, replied_days=1.6)
                break
    j = new_job("IP", "Hot water", NOW - datetime.timedelta(days=2.2))  # brief just sent
    D.brief(j, R["IP"], 0.6)


def main():
    real = os.path.abspath(con.execute("PRAGMA database_list").fetchone()["file"])
    if real != D.DB_PATH:
        sys.exit(f"Refusing to seed {real}: only {D.DB_PATH}")
    R = {}
    for spec_ in D.REPAIRERS:
        r = db.repairer_by_email(con, spec_["email"])
        if not r:
            sys.exit("The demo repairers aren't here. Run tools/seed-demo.py first.")
        R[spec_["key"]] = r
    if con.execute("SELECT 1 FROM jobs WHERE name = ?", (OWNERS[0],)).fetchone():
        sys.exit("These jobs have already been added.")
    D.phone_n[0] = 600
    diary = Diary(R)
    before = con.execute("SELECT count(*) FROM jobs").fetchone()[0]
    past = spread(R, diary, -60, -4, 36, lambda n: "cancelled" if n % 12 == 7 else "paid")
    recent = sum(spread(R, diary, a, b, 1, o) for a, b, o in
                 ((-5, -1, "unpaid"), (-5, -1, "unpaid"), (-4, -1, "confirm")))
    future = spread(R, diary, 1, 42, 18, "future")
    for key, back, status in (("SC", 52, "closed"), ("GC", 33, "closed"), ("BN", 17, "closed"),
                              ("GC", 5, "sent"), ("BN", 3, "sent"), ("IP", 0.3, "new")):
        new_job(key, DOES[key][0][0], NOW - datetime.timedelta(days=back), status)
    waiting(R, diary)
    D.settle()
    total = con.execute("SELECT count(*) FROM jobs").fetchone()[0]
    print(f"done: {past} past, {recent} just finished, {future} future, {total - before - past - recent - future} others;"
          f" {total} jobs now")


if __name__ == "__main__":
    main()
