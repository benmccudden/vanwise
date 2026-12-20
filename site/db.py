#!/usr/bin/env python3
"""SQLite for the caravan triage site: jobs, answers, uploads.

One file, no ORM. Every function takes a connection so the caller controls
transactions, and every timestamp is ISO 8601 UTC so it sorts as text.
"""

import datetime
import json
import os
import secrets
import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    id            TEXT PRIMARY KEY,
    token         TEXT NOT NULL UNIQUE,
    created_at    TEXT NOT NULL,
    updated_at    TEXT NOT NULL,
    status        TEXT NOT NULL DEFAULT 'new',
    paid          INTEGER NOT NULL DEFAULT 0,
    amount_cents  INTEGER NOT NULL DEFAULT 3900,
    payment_ref   TEXT DEFAULT '',
    name          TEXT DEFAULT '',
    phone         TEXT DEFAULT '',
    email         TEXT DEFAULT '',
    suburb        TEXT DEFAULT '',
    van           TEXT DEFAULT '',
    category      TEXT DEFAULT '',
    story         TEXT DEFAULT '',
    safety        TEXT DEFAULT '',
    intake_json   TEXT NOT NULL DEFAULT '{}',
    report_json   TEXT NOT NULL DEFAULT '{}',
    report_ready  INTEGER NOT NULL DEFAULT 0,
    sent_at       TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS uploads (
    id         TEXT PRIMARY KEY,
    job_id     TEXT NOT NULL,
    stored     TEXT NOT NULL,
    original   TEXT DEFAULT '',
    mime       TEXT DEFAULT '',
    size       INTEGER NOT NULL DEFAULT 0,
    kind       TEXT DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS uploads_job ON uploads(job_id);
CREATE TABLE IF NOT EXISTS repairers (
    id         TEXT PRIMARY KEY,
    name       TEXT NOT NULL,
    business   TEXT DEFAULT '',
    phone      TEXT DEFAULT '',
    email      TEXT DEFAULT '',
    area       TEXT DEFAULT '',
    categories TEXT DEFAULT '',
    payments   TEXT DEFAULT '',
    hourly_rate TEXT DEFAULT '',
    abn        TEXT DEFAULT '',
    abn_checked_at TEXT DEFAULT '',
    service_type TEXT DEFAULT '',
    licenses   TEXT DEFAULT '',
    password_hash TEXT DEFAULT '',
    notes      TEXT DEFAULT '',
    active     INTEGER NOT NULL DEFAULT 1,
    approval_status TEXT DEFAULT 'approved',
    agreed_at  TEXT DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS repairer_licenses (
    id           TEXT PRIMARY KEY,
    repairer_id  TEXT NOT NULL,
    license_type TEXT DEFAULT '',
    stored       TEXT NOT NULL,
    original     TEXT DEFAULT '',
    expires_at   TEXT DEFAULT '',
    created_at   TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS rep_lic_repairer ON repairer_licenses(repairer_id);
CREATE TABLE IF NOT EXISTS appointments (
    id           TEXT PRIMARY KEY,
    job_id       TEXT NOT NULL,
    repairer_id  TEXT DEFAULT '',
    appt_date    TEXT NOT NULL,
    slot         TEXT DEFAULT 'allday',
    start_time   TEXT DEFAULT '',
    end_time     TEXT DEFAULT '',
    duration_mins INTEGER DEFAULT 120,
    status       TEXT NOT NULL DEFAULT 'scheduled',
    notes        TEXT DEFAULT '',
    created_by   TEXT DEFAULT '',
    created_at   TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS owners (
    email         TEXT PRIMARY KEY,
    password_hash TEXT DEFAULT '',
    timezone      TEXT DEFAULT '',
    created_at    TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS fee_payments (
    session_id  TEXT PRIMARY KEY,
    repairer_id TEXT NOT NULL,
    ref_ids     TEXT NOT NULL,
    amount_cents INTEGER NOT NULL,
    created_at  TEXT NOT NULL,
    paid_at     TEXT DEFAULT '',
    payment_ref TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS app_settings (
    key        TEXT PRIMARY KEY,
    value      TEXT DEFAULT ''
);
CREATE INDEX IF NOT EXISTS appt_job ON appointments(job_id);
CREATE INDEX IF NOT EXISTS appt_repairer ON appointments(repairer_id);
CREATE INDEX IF NOT EXISTS appt_date_idx ON appointments(appt_date);
CREATE TABLE IF NOT EXISTS referrals (
    id          TEXT PRIMARY KEY,
    job_id      TEXT NOT NULL,
    repairer_id TEXT NOT NULL,
    sent_at     TEXT NOT NULL,
    status      TEXT NOT NULL DEFAULT 'sent',
    outcome     TEXT DEFAULT '',
    quote_amount_cents INTEGER,
    quote_date  TEXT DEFAULT '',
    quote_slot  TEXT DEFAULT '',
    quote_time  TEXT DEFAULT '',
    quote_end_time TEXT DEFAULT '',
    quote_duration_mins INTEGER DEFAULT 120,
    booked_at   TEXT DEFAULT '',
    booked_by   TEXT DEFAULT '',
    appointment_id TEXT DEFAULT '',
    repairer_done_at TEXT DEFAULT '',
    owner_done_at TEXT DEFAULT '',
    paid_at     TEXT DEFAULT '',
    review_at   TEXT DEFAULT '',
    review_by   TEXT DEFAULT '',
    review_note TEXT DEFAULT '',
    fee_billed_at TEXT DEFAULT '',
    fee_paid_at   TEXT DEFAULT '',
    fee_waived_at TEXT DEFAULT '',
    permission  INTEGER NOT NULL DEFAULT 0,
    UNIQUE(job_id, repairer_id)
);
CREATE INDEX IF NOT EXISTS referrals_job ON referrals(job_id);
CREATE TABLE IF NOT EXISTS comms (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id     TEXT NOT NULL,
    created_at TEXT NOT NULL,
    kind       TEXT NOT NULL,
    channel    TEXT DEFAULT '',
    recipient  TEXT DEFAULT '',
    message    TEXT NOT NULL,
    status     TEXT NOT NULL DEFAULT 'recorded'
);
CREATE INDEX IF NOT EXISTS comms_job ON comms(job_id);
-- Inbox notices that are also worth a text from Concierge's phone.
CREATE TABLE IF NOT EXISTS texts (
    notice_id INTEGER PRIMARY KEY,
    done_at   TEXT NOT NULL DEFAULT ''
);
-- Owners in places no repairer covers yet, to be told when one does.
CREATE TABLE IF NOT EXISTS waitlist (
    id         INTEGER PRIMARY KEY,
    email      TEXT NOT NULL,
    suburb     TEXT DEFAULT '',
    postcode   TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    told_at    TEXT NOT NULL DEFAULT ''
);
"""

STATUSES = ["new", "building", "ready", "sent", "closed"]


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


class Row(sqlite3.Row):
    """A database row that also answers .get(), like a dict does."""

    def get(self, key, default=None):
        return self[key] if key in self.keys() else default


def connect(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    con = sqlite3.connect(path, timeout=15)
    con.row_factory = Row
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA foreign_keys=ON")
    return con


def init(path):
    con = connect(path)
    con.executescript(SCHEMA)
    cols = [r[1] for r in con.execute("PRAGMA table_info(jobs)")]
    for col in ("van_location", "van_location_at", "van_make", "van_model", "van_year"):
        if cols and col not in cols:
            con.execute(f"ALTER TABLE jobs ADD COLUMN {col} TEXT DEFAULT ''")
    # The call before the brief goes out: "yes", "no", "noanswer" or "" (not called).
    for col in ("call_outcome", "call_at", "call_when"):
        if cols and col not in cols:
            con.execute(f"ALTER TABLE jobs ADD COLUMN {col} TEXT DEFAULT ''")
    # A safety answer stops the job. Those used to be the only jobs that cost $0.
    if cols and "stopped" not in cols:
        con.execute("ALTER TABLE jobs ADD COLUMN stopped INTEGER DEFAULT 0")
        con.execute("UPDATE jobs SET stopped = 1 WHERE amount_cents = 0")
    if "brief_token" not in cols:
        con.execute("ALTER TABLE jobs ADD COLUMN brief_token TEXT DEFAULT ''")
    rcols = [r[1] for r in con.execute("PRAGMA table_info(repairers)")]
    if rcols and "logo_path" not in rcols:
        con.execute("ALTER TABLE repairers ADD COLUMN logo_path TEXT DEFAULT ''")
    if rcols and "payments" not in rcols:
        con.execute("ALTER TABLE repairers ADD COLUMN payments TEXT DEFAULT ''")
    for col in ("service_type", "licenses", "password_hash", "hourly_rate", "abn", "abn_checked_at", "welcome_due", "clerk_id",
                "calendar_feed_token_hash", "calendar_last_sync_at", "timezone", "callout_fee"):
        if rcols and col not in rcols:
            con.execute(f"ALTER TABLE repairers ADD COLUMN {col} TEXT DEFAULT ''")
    if rcols:  # "Both" is no longer offered: those repairers choose again
        con.execute("UPDATE repairers SET service_type = '' WHERE service_type = 'Both'")
    if rcols and "approval_status" not in rcols:
        con.execute("ALTER TABLE repairers ADD COLUMN approval_status TEXT DEFAULT 'approved'")
    if rcols and "agreed_at" not in rcols:
        con.execute("ALTER TABLE repairers ADD COLUMN agreed_at TEXT DEFAULT ''")
    if rcols and "hours" not in rcols:
        con.execute("ALTER TABLE repairers ADD COLUMN hours TEXT DEFAULT ''")
    if rcols and "workshop_address" not in rcols:
        con.execute("ALTER TABLE repairers ADD COLUMN workshop_address TEXT DEFAULT ''")
    # Where they work from. Only a workshop's address is ever shown to owners.
    for col, kind in (("service_address", "TEXT DEFAULT ''"), ("address_ok", "TEXT DEFAULT ''"),
                      ("radius_km", "INTEGER DEFAULT 0"), ("lat", "REAL"), ("lng", "REAL")):
        if rcols and col not in rcols:
            con.execute(f"ALTER TABLE repairers ADD COLUMN {col} {kind}")
    # Map points for suburbs, so each is only looked up once.
    con.execute("CREATE TABLE IF NOT EXISTS places (place TEXT PRIMARY KEY, lat REAL, lng REAL, at TEXT NOT NULL)")
    fcols = [r[1] for r in con.execute("PRAGMA table_info(referrals)")]
    if fcols and "quote_amount_cents" not in fcols:
        con.execute("ALTER TABLE referrals ADD COLUMN quote_amount_cents INTEGER")
    if fcols:  # counteroffers are gone: an open one goes back to the repairer's quote
        con.execute("UPDATE referrals SET status = 'quoted' WHERE status = 'countered'")
        con.execute("DELETE FROM comms WHERE kind = 'notice' AND message LIKE '% offered $%Accept it, or reply.'")
    for col in ("quote_date", "quote_slot", "booked_at", "booked_by", "appointment_id",
                "repairer_done_at", "owner_done_at", "paid_at",
                "review_at", "review_by", "review_note",
                "fee_billed_at", "fee_paid_at", "fee_waived_at",
                "quote_time", "quote_end_time",
                "quote_where", "move_date", "move_time", "move_by", "move_at", "move_note",
                "cancelled_by", "cancelled_at", "fee_on_cancel", "fee_credit", "fee_covered_by",
                # What the repairer fitted: part_fitted is "yes", "no" or "" (not answered).
                "part_fitted", "part_name", "part_model", "part_at",
                # Answering in time: when the estimate went out, and when we reminded them.
                "quoted_at", "nudged_at",
                # The price on the day: "" not checked, "same", "less", "asked" (waiting on
                # the owner), "ok" (they agreed) or "no" (they didn't, so it's cancelled).
                "check_state", "check_at", "new_price_why",
                # After the job: was the repair brief right ("yes", "partly", "no")?
                "brief_right", "brief_note", "receipt_no", "rated_at", "rating_note",
                "brief_token"):
        if fcols and col not in fcols:
            con.execute(f"ALTER TABLE referrals ADD COLUMN {col} TEXT DEFAULT ''")
    # Each repairer's own private link to a job.
    con.execute("UPDATE referrals SET brief_token = lower(hex(randomblob(18))) WHERE brief_token = '' OR brief_token IS NULL")
    con.execute("CREATE INDEX IF NOT EXISTS referrals_brief ON referrals(brief_token)")
    # The booking fee, locked in when the owner confirms. Empty on bookings made
    # when the fee was a flat $30.
    for col in ("fee_cents INTEGER", "fee_rate INTEGER",
                "fee_off_cents INTEGER DEFAULT 0", "fee_credit_used INTEGER DEFAULT 0",
                "callout_cents INTEGER", "new_price_cents INTEGER", "final_cents INTEGER", "rating INTEGER"):
        if fcols and col.split()[0] not in fcols:
            con.execute("ALTER TABLE referrals ADD COLUMN " + col)
    for col in ("quote_duration_mins",):
        if fcols and col not in fcols:
            con.execute(f"ALTER TABLE referrals ADD COLUMN {col} INTEGER DEFAULT 120")
    acols = [r[1] for r in con.execute("PRAGMA table_info(appointments)")]
    for col, kind in (("start_time", "TEXT DEFAULT ''"), ("end_time", "TEXT DEFAULT ''")):
        if acols and col not in acols:
            con.execute(f"ALTER TABLE appointments ADD COLUMN {col} {kind}")
    if acols and "duration_mins" not in acols:
        con.execute("ALTER TABLE appointments ADD COLUMN duration_mins INTEGER DEFAULT 120")
    if acols:
        con.execute(
            "UPDATE appointments SET"
            " start_time = CASE slot WHEN 'pm' THEN '13:00'"
            " WHEN 'allday' THEN '09:00' ELSE '09:00' END,"
            " end_time = CASE slot WHEN 'pm' THEN '15:00'"
            " WHEN 'allday' THEN '17:00' ELSE '11:00' END,"
            " duration_mins = CASE slot WHEN 'allday' THEN 480 ELSE 120 END"
            " WHERE start_time = '' OR start_time IS NULL")
    # A repairer can't accept a job without quoting: old 'accepted' briefs are new briefs.
    con.execute("UPDATE referrals SET status = 'sent' WHERE status = 'accepted'")
    con.execute("UPDATE comms SET message = 'Pulse Check published.'"
                " WHERE kind = 'assessment' AND message LIKE 'Assessment published%'")
    con.commit()
    return con


def get_setting(con, key):
    row = con.execute("SELECT value FROM app_settings WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else ""


def set_setting(con, key, value):
    con.execute(
        "INSERT INTO app_settings (key, value) VALUES (?, ?)"
        " ON CONFLICT(key) DO UPDATE SET value = excluded.value", (key, value))
    con.commit()


def new_job(con, **fields):
    job_id = "J" + secrets.token_hex(4).upper()
    token = secrets.token_urlsafe(16)
    stamp = now()
    cols = {
        "id": job_id,
        "token": token,
        "created_at": stamp,
        "updated_at": stamp,
        "status": "new",
    }
    allowed = {"name", "phone", "email", "suburb", "van", "category", "story",
               "van_make", "van_model", "van_year",
               "safety", "intake_json", "amount_cents", "paid", "stopped"}
    for k, v in fields.items():
        if k in allowed:
            cols[k] = v
    names = ", ".join(cols)
    marks = ", ".join("?" for _ in cols)
    con.execute(f"INSERT INTO jobs ({names}) VALUES ({marks})", list(cols.values()))
    con.commit()
    return job_id, token


def get(con, job_id):
    return con.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()


def by_token(con, token):
    return con.execute("SELECT * FROM jobs WHERE token = ?", (token,)).fetchone()


def referral_by_token(con, token):
    return con.execute("SELECT * FROM referrals WHERE brief_token = ?", (token,)).fetchone() if token else None


def by_brief_token(con, token):
    """The job behind a repairer's own link, or behind an old link shared by the whole job."""
    if not token:
        return None
    ref = referral_by_token(con, token)
    if ref:
        return get(con, ref["job_id"])
    return con.execute(
        "SELECT * FROM jobs WHERE brief_token = ? AND brief_token != ''", (token,)
    ).fetchone()


def listing(con, status=None):
    tab = status or "all"
    known = {"all", "new", "in-progress", "ready", "done", "unpaid",
             "building", "sent", "closed"}
    if tab not in known:
        tab = "all"
    # Safety-stop jobs stay out of the list.
    not_safety = "stopped = 0"
    if tab == "all":
        where, params = "WHERE " + not_safety, ()
    elif tab == "in-progress":
        where, params = "WHERE status = ? AND " + not_safety, ("building",)
    elif tab == "done":
        where, params = "WHERE status IN ('sent', 'closed') AND " + not_safety, ()
    elif tab == "unpaid":
        where = ("WHERE paid = 0 AND status != 'closed' AND amount_cents > 0"
                 " AND " + not_safety)
        params = ()
    else:
        where, params = "WHERE status = ? AND " + not_safety, (tab,)
    rows = con.execute(
        "SELECT * FROM jobs %s ORDER BY created_at DESC" % where, params
    ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["files"] = con.execute(
            "SELECT COUNT(*) AS n FROM uploads WHERE job_id = ?", (r["id"],)
        ).fetchone()["n"]
        out.append(d)
    return out


def counts(con):
    out = {}
    not_safety = "stopped = 0"
    for s in STATUSES:
        out[s] = con.execute(
            "SELECT COUNT(*) AS n FROM jobs WHERE status = ? AND " + not_safety, (s,)
        ).fetchone()["n"]
    out["all"] = con.execute(
        "SELECT COUNT(*) AS n FROM jobs WHERE " + not_safety
    ).fetchone()["n"]
    out["in-progress"] = out.get("building", 0)
    out["done"] = out.get("sent", 0) + out.get("closed", 0)
    out["unpaid"] = con.execute(
        "SELECT COUNT(*) AS n FROM jobs WHERE paid = 0 AND status != 'closed' "
        "AND amount_cents > 0 AND " + not_safety
    ).fetchone()["n"]
    return out


def update(con, job_id, **fields):
    if not fields:
        return
    fields["updated_at"] = now()
    sets = ", ".join(k + " = ?" for k in fields)
    con.execute(f"UPDATE jobs SET {sets} WHERE id = ?",
                list(fields.values()) + [job_id])
    con.commit()


def set_report(con, job_id, state):
    update(con, job_id, report_json=json.dumps(state, ensure_ascii=False))


def add_upload(con, job_id, stored, original, mime, size, kind):
    up_id = "U" + secrets.token_hex(4).upper()
    con.execute(
        "INSERT INTO uploads (id, job_id, stored, original, mime, size, kind, created_at)"
        " VALUES (?,?,?,?,?,?,?,?)",
        (up_id, job_id, stored, original, mime, size, kind, now()),
    )
    con.commit()
    return up_id


def add_waiting(con, email, suburb, postcode):
    """One row per email and place, however many times they ask."""
    if not con.execute("SELECT 1 FROM waitlist WHERE lower(email) = lower(?) AND lower(suburb) = lower(?)"
                       " AND postcode = ? AND told_at = ''", (email, suburb, postcode)).fetchone():
        con.execute("INSERT INTO waitlist (email, suburb, postcode, created_at) VALUES (?,?,?,?)",
                    (email, suburb, postcode, now()))
        con.commit()


def waiting(con):
    """Everyone still waiting for a repairer near them, longest wait first."""
    return con.execute("SELECT * FROM waitlist WHERE told_at = '' ORDER BY created_at").fetchall()


def uploads(con, job_id):
    return con.execute(
        "SELECT * FROM uploads WHERE job_id = ? ORDER BY created_at, id", (job_id,)
    ).fetchall()


REFERRAL_STATUSES = ["sent", "accepted", "declined", "quoted", "booked", "done"]


def _days_ago(days):
    t = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=days)
    return t.isoformat(timespec="seconds")


def add_repairer(con, **fields):
    rid = "R" + secrets.token_hex(4).upper()
    allowed = {"name", "business", "phone", "email", "area", "categories",
               "payments", "hourly_rate", "callout_fee", "service_type", "licenses",
               "password_hash", "notes", "approval_status", "active", "agreed_at", "abn", "clerk_id",
               "workshop_address", "service_address", "radius_km", "lat", "lng", "address_ok"}
    cols = {"id": rid, "name": fields.get("name", ""), "created_at": now(),
            "approval_status": fields.get("approval_status") or "approved"}
    for k in allowed:
        if k in fields:
            cols[k] = fields[k]
    names = ", ".join(cols)
    marks = ", ".join("?" for _ in cols)
    con.execute(f"INSERT INTO repairers ({names}) VALUES ({marks})", list(cols.values()))
    con.commit()
    return rid


def repairers(con, active_only=False):
    where = ("WHERE active = 1 AND (approval_status IS NULL OR approval_status = ''"
             " OR approval_status = 'approved')") if active_only else ""
    return con.execute(
        "SELECT * FROM repairers %s ORDER BY business, name" % where
    ).fetchall()


def get_repairer(con, rid):
    return con.execute("SELECT * FROM repairers WHERE id = ?", (rid,)).fetchone()


def update_repairer(con, rid, **fields):
    allowed = {"name", "business", "phone", "email", "area", "categories",
               "payments", "hourly_rate", "callout_fee", "service_type", "licenses",
               "password_hash", "notes", "active", "logo_path", "approval_status",
               "agreed_at", "hours", "workshop_address", "service_address", "radius_km", "lat", "lng", "address_ok", "timezone", "abn", "abn_checked_at", "welcome_due", "clerk_id"}
    fields = {k: v for k, v in fields.items() if k in allowed}
    if "abn" in fields and "abn_checked_at" not in fields:
        was = get_repairer(con, rid)
        if was and (was["abn"] or "") != fields["abn"]:
            fields["abn_checked_at"] = ""  # a new number hasn't been looked up
    if not fields:
        return
    sets = ", ".join(k + " = ?" for k in fields)
    con.execute(f"UPDATE repairers SET {sets} WHERE id = ?",
                list(fields.values()) + [rid])
    con.commit()


def get_owner(con, email):
    return con.execute("SELECT * FROM owners WHERE email = ?",
                       ((email or "").strip().lower(),)).fetchone()


def save_owner(con, email, **fields):
    email = (email or "").strip().lower()
    if not get_owner(con, email):
        con.execute("INSERT INTO owners (email, created_at) VALUES (?, ?)", (email, now()))
    for k in ("password_hash", "timezone"):
        if k in fields:
            con.execute(f"UPDATE owners SET {k} = ? WHERE email = ?", (fields[k], email))
    con.commit()


def repairer_by_email(con, email):
    return con.execute(
        "SELECT * FROM repairers WHERE lower(email) = lower(?) AND email != ''"
        " ORDER BY active DESC LIMIT 1",
        ((email or "").strip(),),
    ).fetchone()


APPOINTMENT_SLOTS = ("am", "pm", "allday")
SLOT_ORDER = {"am": 0, "allday": 1, "pm": 2}
APPT_DAY_START_MINS = 6 * 60
APPT_DAY_END_MINS = 20 * 60
DURATION_OPTIONS = (30, 60, 90, 120, 180, 240, 360, 480)


def slot_for_start(start_mins):
    return "am" if start_mins < 12 * 60 else "pm"


def add_appointment(con, job_id, repairer_id, appt_date, slot="allday",
                    notes="", created_by="", status="scheduled",
                    start_time="", end_time="", duration_mins=120):
    aid = "A" + secrets.token_hex(4).upper()
    if start_time:
        try:
            start_mins = int(start_time[:2]) * 60 + int(start_time[3:5])
        except (ValueError, IndexError):
            start_time = ""
            start_mins = 9 * 60
        slot = slot_for_start(start_mins)
    con.execute(
        "INSERT INTO appointments"
        " (id, job_id, repairer_id, appt_date, slot, start_time, end_time,"
        " duration_mins, status, notes, created_by, created_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (aid, job_id, repairer_id, appt_date,
         slot if slot in APPOINTMENT_SLOTS else "allday",
         start_time or "", end_time or "", int(duration_mins or 120),
         status if status in ("proposed", "scheduled", "done", "cancelled") else "scheduled",
         notes, created_by, now()))
    con.commit()
    return aid


def get_appointment(con, appointment_id):
    return con.execute(
        "SELECT * FROM appointments WHERE id = ?", (appointment_id,)).fetchone()


def appointments_for_job(con, job_id):
    return con.execute(
        "SELECT a.*, p.business AS repairer_business, p.name AS repairer_name,"
        " j.van AS van, j.category AS category, j.suburb AS suburb, j.name AS owner_name"
        " FROM appointments a"
        " LEFT JOIN repairers p ON p.id = a.repairer_id"
        " JOIN jobs j ON j.id = a.job_id"
        " WHERE a.job_id = ? ORDER BY a.appt_date, a.start_time, a.slot", (job_id,)).fetchall()


def update_appointment(con, appointment_id, **fields):
    allowed = {"repairer_id", "appt_date", "slot", "status", "notes",
               "start_time", "end_time", "duration_mins"}
    if fields.get("start_time"):
        try:
            fields["slot"] = slot_for_start(
                int(fields["start_time"][:2]) * 60 + int(fields["start_time"][3:5]))
        except (ValueError, IndexError):
            pass
    fields = {k: v for k, v in fields.items() if k in allowed}
    if not fields:
        return
    sets = ", ".join(k + " = ?" for k in fields)
    con.execute(f"UPDATE appointments SET {sets} WHERE id = ?",
                list(fields.values()) + [appointment_id])
    con.commit()


def referrals_all(con):
    return con.execute(
        "SELECT r.*, j.van AS van, j.category AS category, j.suburb AS suburb,"
        " j.name AS owner_name,"
        " p.business AS repairer_business, p.name AS repairer_name"
        " FROM referrals r"
        " JOIN jobs j ON j.id = r.job_id"
        " JOIN repairers p ON p.id = r.repairer_id"
        " ORDER BY r.sent_at DESC",
    ).fetchall()


def referrals_for_repairer(con, repairer_id):
    return con.execute(
        "SELECT r.*, j.van AS van, j.category AS category, j.suburb AS suburb,"
        " j.name AS owner_name"
        " FROM referrals r JOIN jobs j ON j.id = r.job_id"
        " WHERE r.repairer_id = ? ORDER BY r.sent_at DESC",
        (repairer_id,),
    ).fetchall()


def add_repairer_license(con, repairer_id, license_type, stored, original, expires_at):
    lid = "L" + secrets.token_hex(4).upper()
    con.execute(
        "INSERT INTO repairer_licenses"
        " (id, repairer_id, license_type, stored, original, expires_at, created_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?)",
        (lid, repairer_id, license_type, stored, original, expires_at, now()),
    )
    con.commit()
    return lid


def repairer_licenses(con, repairer_id):
    return con.execute(
        "SELECT * FROM repairer_licenses WHERE repairer_id = ? ORDER BY created_at, id",
        (repairer_id,),
    ).fetchall()


def get_repairer_license(con, license_id):
    return con.execute(
        "SELECT * FROM repairer_licenses WHERE id = ?", (license_id,)
    ).fetchone()


def delete_repairer_license(con, license_id):
    con.execute("DELETE FROM repairer_licenses WHERE id = ?", (license_id,))
    con.commit()


def log_comm(con, job_id, kind, message, channel="", recipient="", status="recorded"):
    cur = con.execute(
        "INSERT INTO comms (job_id, created_at, kind, channel, recipient, message, status)"
        " VALUES (?,?,?,?,?,?,?)",
        (job_id, now(), kind, channel, recipient, (message or "")[:1000], status),
    )
    con.commit()
    return cur.lastrowid


def comms(con, job_id):
    return con.execute(
        "SELECT * FROM comms WHERE job_id = ? ORDER BY id DESC", (job_id,)
    ).fetchall()


def send_referral(con, job_id, repairer_id, permission):
    rid = "F" + secrets.token_hex(4).upper()
    con.execute(
        "INSERT INTO referrals (id, job_id, repairer_id, sent_at, status, outcome, permission, brief_token)"
        " VALUES (?,?,?,?, 'sent', '', ?, ?)"
        " ON CONFLICT(job_id, repairer_id) DO UPDATE SET"
        " sent_at = excluded.sent_at, status = 'sent', permission = excluded.permission,"
        " quote_amount_cents = NULL, quote_date = '', quote_slot = '',"
        " quote_time = '', quote_end_time = '', quote_duration_mins = 120,"
        " booked_at = '', booked_by = '', appointment_id = '',"
        " quoted_at = '', nudged_at = '', callout_cents = NULL,"
        " check_state = '', check_at = '', new_price_cents = NULL, new_price_why = ''",
        (rid, job_id, repairer_id, now(), 1 if permission else 0, secrets.token_hex(18)),
    )
    con.commit()
    row = con.execute(
        "SELECT id FROM referrals WHERE job_id = ? AND repairer_id = ?",
        (job_id, repairer_id),
    ).fetchone()
    return row["id"]


def referrals(con, job_id):
    return con.execute(
        "SELECT r.*, p.name AS repairer_name, p.business AS repairer_business,"
        " p.phone AS repairer_phone, p.email AS repairer_email"
        " FROM referrals r JOIN repairers p ON p.id = r.repairer_id"
        " WHERE r.job_id = ? ORDER BY r.sent_at DESC",
        (job_id,),
    ).fetchall()


def update_referral(con, referral_id, status, outcome, **extra):
    if status not in REFERRAL_STATUSES:
        return
    allowed = {"quote_amount_cents", "quote_date", "quote_slot", "quote_where",
               "quote_time", "quote_end_time", "quote_duration_mins",
               "booked_at", "booked_by", "appointment_id",
               "repairer_done_at", "owner_done_at", "paid_at",
               "review_at", "review_by", "review_note",
               "fee_billed_at", "fee_paid_at", "fee_waived_at", "fee_cents", "fee_rate",
               "move_date", "move_time", "move_by", "move_at", "move_note",
               "cancelled_by", "cancelled_at", "fee_on_cancel", "fee_credit", "fee_covered_by",
               "part_fitted", "part_name", "part_model", "part_at",
               "quoted_at", "nudged_at", "callout_cents", "check_state", "check_at", "new_price_cents",
               "new_price_why", "final_cents", "brief_right", "brief_note", "receipt_no",
               "rating", "rating_note", "rated_at"}
    sets = ["status = ?", "outcome = ?"]
    vals = [status, (outcome or "")[:500]]
    for k, v in extra.items():
        if k in allowed:
            sets.append(k + " = ?")
            vals.append(v)
    con.execute(
        f"UPDATE referrals SET {', '.join(sets)} WHERE id = ?",
        vals + [referral_id],
    )
    con.commit()


def followups(con):
    briefs = con.execute(
        "SELECT r.*, p.name AS repairer_name, p.business AS repairer_business,"
        " p.phone AS repairer_phone,"
        " j.van AS van, j.suburb AS suburb,"
        " j.status AS job_status, j.paid AS job_paid, j.amount_cents AS job_amount"
        " FROM referrals r"
        " JOIN repairers p ON p.id = r.repairer_id"
        " JOIN jobs j ON j.id = r.job_id"
        " WHERE r.status = 'sent' AND r.sent_at <= ?"
        " AND NOT EXISTS (SELECT 1 FROM comms c WHERE c.job_id = r.job_id"
        "   AND c.kind = 'texted'"
        "   AND c.message LIKE ('repairer:' || r.repairer_id || ': Text sent%')"
        "   AND c.created_at > r.sent_at AND c.created_at > ?)"
        " ORDER BY r.sent_at",
        (_days_ago(3), _days_ago(3)),
    ).fetchall()
    owners = con.execute(
        "SELECT * FROM jobs WHERE status = 'sent' AND sent_at != '' AND sent_at <= ?"
        " AND NOT EXISTS (SELECT 1 FROM referrals rr WHERE rr.job_id = jobs.id"
        "   AND rr.status IN ('sent', 'quoted', 'booked'))"
        " AND NOT EXISTS (SELECT 1 FROM comms c WHERE c.job_id = jobs.id"
        "   AND c.kind = 'texted' AND c.message LIKE 'owner: Text sent%'"
        "   AND c.created_at > jobs.sent_at AND c.created_at > ?)"
        " ORDER BY sent_at",
        (_days_ago(7), _days_ago(7)),
    ).fetchall()
    return {"briefs": briefs, "owners": owners}


def report_state(job):
    try:
        return json.loads(job["report_json"] or "{}")
    except ValueError:
        return {}
