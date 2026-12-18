#!/usr/bin/env python3
"""Fill the LOCAL demo data with a full, normal workload for all four repairers.

    py tools/seed-busy.py --try some/folder/app.db    (writes a filled copy there)
    py tools/seed-busy.py                             (backs up, then fills data/app.db)

Adds to what is there; nothing is deleted. Stop the site first. Weekly volume:
a one-person mobile repairer does three or four jobs a day with travel between
them; a two-tech workshop turns over five or six vans a day, some side by side.
The next week is nearly full and it thins out from there. Workshops shut
between Christmas and the first Monday of the new year.

Like the other seed scripts it only ever changes data/app.db, never the live
site, and it runs once.
"""

import collections
import contextlib
import datetime
import importlib.util
import io
import json
import os
import random
import shutil
import sqlite3
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("seed_more", os.path.join(HERE, "seed-more.py"))
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)
D, db = M.D, M.db
rnd = M.rnd
DAY = datetime.timedelta(days=1)

# Jobs on a normal weekday (and Saturday), and how many can overlap.
LOAD = {"SC": (4, 1), "GC": (3.5, 0), "BN": (6, 0), "IP": (5, 0)}
BAYS = {"SC": 1, "GC": 1, "BN": 3, "IP": 3}
WORKSHOPS = ("BN", "IP")
# How full the diary is, by weeks from this one.
AHEAD = {0: .95, 1: .95, 2: .8, 3: .75, 4: .5, 5: .3, 6: .15, 7: .08}
PAST_DAYS = 60
LENGTHS = {"Fridge": (90, 90, 120), "Water": (60, 90, 90), "12V / battery": (60, 60, 90),
           "Air-conditioning": (90, 90, 120), "Hot water": (90, 90, 120),
           "Brakes / running gear": (120, 180, 180, 240)}
LAST = """Abbott|Barker|Beattie|Carlisle|Conroy|Dalton|Doherty|Eastman|Farrow|Gallagher|Hargreaves|Hewitt|Ingram|Jessop
Kavanagh|Lambert|Mackie|Norris|O'Brien|Pascoe|Quinlan|Radford|Sheridan|Thorpe|Underwood|Vickers|Whelan|Yates""".replace("\n", "|").split("|")


def owners():
    """Plenty of different owners, none already in the data."""
    used = {r[0] for r in M.con.execute("SELECT name FROM jobs")}
    names = [f"{n.split()[0]} {last}" for n in M.OWNERS for last in LAST]
    names = [n for n in dict.fromkeys(names) if n not in used]
    rnd.shuffle(names)
    yield from names


class Diary(M.Diary):
    """Mobile repairers drive between jobs; workshops run vans side by side."""

    def slot(self, key, date, length):
        rep = self.R[key]
        work = json.loads(rep["hours"]).get(D.WEEK[date.weekday()])
        if not work or (date.month, date.day) in M.HOLIDAYS:
            return None
        lo, hi = M.mins_of(work[0]), M.mins_of(work[1])
        busy = self.taken.get((rep["id"], date.isoformat()), [])
        gap = 30 if BAYS[key] == 1 else 0
        free = [s for s in range(lo, hi - length + 1, 30)
                if all(sum(1 for b, e in busy if t < e + gap and t + 30 > b - gap) < BAYS[key]
                       for t in range(s, s + length, 30))]
        # Repairers fill the day from the front, with the odd later start.
        return None if not free else free[0] if rnd.random() < .7 else rnd.choice(free[:4])

    def count(self, key, date):
        return len(self.taken.get((self.R[key]["id"], date.isoformat()), []))


def shut(key, date):
    """Workshops close from Christmas Eve to the first Monday of January."""
    if key not in WORKSHOPS:
        return False
    if date.month == 12:
        return date.day >= 24
    first = datetime.date(date.year, 1, 1)
    return date.month == 1 and date < first + DAY * ((7 - first.weekday()) % 7)


def wanted(key, date):
    """How many jobs that repairer should have that day."""
    weekday, saturday = LOAD[key]
    base = {5: saturday, 6: 0}.get(date.weekday(), weekday)
    if not base or shut(key, date):
        return 0
    if date > M.TODAY:
        monday = M.TODAY - DAY * M.TODAY.weekday()
        fill = AHEAD.get((date - monday).days // 7, 0)
        if (date.month, date.day) > (12, 28):
            fill *= .6  # quieter between Christmas and New Year
        base *= fill
    elif date.weekday() < 5:
        base += rnd.choice((-1, 0, 0, 0, 1))
    return int(base) + (rnd.random() < base % 1)


def fill(R, diary):
    made = collections.Counter()
    for offset in range(-PAST_DAYS, 50):
        date = M.TODAY + DAY * offset
        for key in LOAD:
            missed, target = 0, wanted(key, date)
            while diary.count(key, date) < target and missed < 4:
                M.MINS = {c: rnd.choice(v) for c, v in LENGTHS.items()}
                over = M.clock(date, 17 * 60) < M.NOW
                outcome = ("cancelled" if rnd.random() < .05 else "paid") if offset < 0 else \
                    "unpaid" if offset == 0 and over else "future"
                if not M.booked_job(R, diary, key, date, outcome):
                    missed += 1
                    continue
                made[key, "past" if offset < 0 else "today" if not offset else "future"] += 1
    return made


def in_the_pipeline(R, diary):
    """What a normal week has on the go: checks to build, briefs, quotes, offers."""
    for key, cat, hours, status in (("SC", "Fridge", 2, "new"), ("GC", "Air-conditioning", 3, "new"),
                                    ("BN", "Water", 4, "new"), ("IP", "Brakes / running gear", 6, "new"),
                                    ("GC", "12V / battery", 9, "building"), ("BN", "Hot water", 14, "ready")):
        M.new_job(key, cat, M.NOW - datetime.timedelta(hours=hours), status)
    for key in LOAD:
        for _ in range(3 if key not in WORKSHOPS else 4):  # briefs just sent
            j = M.new_job(key, rnd.choice(M.DOES[key][0]), M.NOW - datetime.timedelta(days=rnd.uniform(1.5, 2.6)))
            D.brief(j, R[key], rnd.uniform(.1, .9))
    M.waiting(R, diary, quotes=[(k, d) for k in LOAD for d in (17, 19, 24, 26, 31)])
    for key in ("SC", "BN", "GC"):  # an owner has offered less
        ref = M.con.execute("SELECT * FROM referrals WHERE repairer_id = ? AND status = 'quoted'"
                            " ORDER BY sent_at DESC LIMIT 1", (R[key]["id"],)).fetchone()
        if ref:
            offer = int(ref["quote_amount_cents"] * .88 / 500) * 500
            D.set_ref(ref["id"], "countered", counter_amount_cents=offer)


def tidy(R, first_new):
    """Bring the new rows in line with how the site records things today."""
    con = M.con
    con.execute("UPDATE referrals SET quote_where = 'workshop' WHERE quote_where = '' AND quote_time != ''"
                " AND repairer_id IN (?, ?)", tuple(R[k]["id"] for k in WORKSHOPS))
    con.execute("UPDATE referrals SET cancelled_by = 'owner', fee_on_cancel = 'credit', cancelled_at = fee_waived_at"
                " WHERE fee_waived_at != '' AND cancelled_by = '' AND rowid > ?", (first_new,))
    con.execute("UPDATE comms SET message = replace(message, 'was cancelled. Nothing more to do.',"
                " 'was cancelled. You won''t be charged the $30 VanPulse fee.')"
                " WHERE kind = 'notice' AND message LIKE '%was cancelled. Nothing more to do.'")
    # Demo numbers stay in the 0412 555 xxx range.
    for j in con.execute("SELECT id, phone, intake_json FROM jobs WHERE length(phone) > 12").fetchall():
        phone = f"0412 555 {400 + int(j['phone'].split()[-1]) % 600:03d}"
        con.execute("UPDATE jobs SET phone = ?, intake_json = ? WHERE id = ?",
                    (phone, j["intake_json"].replace(j["phone"], phone), j["id"]))
    con.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES ('seed_busy', ?)", (M.TODAY.isoformat(),))
    con.commit()


def reuse_photos():
    """Share the demo photos already there instead of making two per job."""
    have = {r["original"]: (r["stored"], r["size"]) for r in M.con.execute("SELECT * FROM uploads")
            if os.path.isfile(os.path.join(D.UPLOADS, r["stored"]))}
    D.picture = lambda label, *a: have.get(label.lower().replace(" ", "-") + ".jpg")


def copy_db(src, dst):
    a, b = sqlite3.connect(src), sqlite3.connect(dst)
    a.backup(b)
    b.close()
    a.close()


def main():
    trial = os.path.abspath(sys.argv[2]) if sys.argv[1:2] == ["--try"] and len(sys.argv) > 2 else ""
    if sys.argv[1:] and not trial:
        sys.exit(__doc__)
    if D.con.execute("SELECT 1 FROM app_settings WHERE key = 'seed_busy'").fetchone():
        sys.exit("The busy data has already been added.")
    D.con.close()
    work = os.path.join(tempfile.mkdtemp(prefix="seed-busy-"), "app.db")  # quick local disk, not OneDrive
    copy_db(D.DB_PATH, work)
    D.con = M.con = db.init(work)
    M.con.execute("PRAGMA synchronous = OFF")
    R = {}
    for s in D.REPAIRERS:
        R[s["key"]] = db.repairer_by_email(M.con, s["email"]) or sys.exit("Run tools/seed-demo.py first.")
    M.owners, D.phone_n[0] = owners(), 400
    reuse_photos()
    diary = Diary(R)
    first_new = M.con.execute("SELECT max(rowid) FROM referrals").fetchone()[0] or 0
    with contextlib.redirect_stdout(io.StringIO()):
        in_the_pipeline(R, diary)
        made = fill(R, diary)
    tidy(R, first_new)
    for key in LOAD:
        print(f"{R[key]['business']:40}", *(f"{w} {made[key, w]:4}" for w in ("past", "today", "future")))
    print(M.con.execute("SELECT count(*) FROM jobs").fetchone()[0], "jobs in total")
    M.con.close()
    if not trial:
        keep = os.path.join(HERE, "..", "backups", f"app-before-busy-{datetime.datetime.now():%Y%m%d-%H%M}.db")
        os.makedirs(os.path.dirname(keep), exist_ok=True)
        copy_db(D.DB_PATH, keep)
        print("backup:", os.path.abspath(keep))
    copy_db(work, trial or D.DB_PATH)
    shutil.rmtree(os.path.dirname(work), ignore_errors=True)


if __name__ == "__main__":
    main()
