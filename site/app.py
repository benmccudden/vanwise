#!/usr/bin/env python3
"""VanPulse: the public site, the job store, and the admin.

One Flask process. SQLite for jobs, files on disk, no JS build step, no Tally.

    PYTHONPATH=/tmp/opencode/web python3 site/app.py

Environment:
    SECRET_KEY      session key; generated once into data/secret_key if unset
    ADMIN_PASSWORD  the admin password (required in production)
    PAYMENT_URL     a Stripe Payment Link; empty means "payment link to follow"
    PUBLIC_BASE   the public origin used in links, e.g. https://example.com.au
    DATA_DIR        where the database and uploads live, default ./data
    STRIPE_WEBHOOK_SECRET  whsec_... for POST /stripe/webhook; empty disables it
    STRIPE_SECRET_KEY      lets repairers pay VanPulse fees by card; with the
                    webhook secret it also turns on monthly fee billing
    BEN_NOTIFY_EMAIL  where new-job / paid alerts go (defaults to EMAIL)
    NOTIFY_WEBHOOK_URL  POST JSON alerts here (ntfy, a relay, Slack-style hook)
    SMTP_HOST / SMTP_PORT / SMTP_USERNAME / SMTP_PASSWORD / SMTP_FROM / SMTP_USE_TLS
                    email sending; with no SMTP_HOST, alerts are logged in comms only
"""

import math
import base64
import datetime
import functools
import hashlib
import hmac
import json
import os
import re
import secrets
import smtplib
import statistics
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from email.message import EmailMessage

from flask import (Flask, Response, abort, flash, g, has_request_context, redirect,
                   render_template, request, send_from_directory, session, url_for)
from markupsafe import Markup, escape

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import areas  # noqa: E402
import db  # noqa: E402

DATA_DIR = os.environ.get("DATA_DIR") or os.path.join(ROOT, "data")
UPLOAD_DIR = os.path.join(DATA_DIR, "uploads")
DB_PATH = os.path.join(DATA_DIR, "app.db")
TOOLS = os.path.join(ROOT, "tools")

ALLOWED = {
    ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png",
    ".heic": "image/heic", ".webp": "image/webp",
    ".mp4": "video/mp4", ".mov": "video/quicktime", ".m4v": "video/mp4",
}
MAX_FILE = 150 * 1024 * 1024
MAX_FILES = 14

DANGER = [
    "Smell of gas",
    "Smoke or burning smell",
    "Sparks or hot wires",
    "A battery that is hot, swollen or hissing",
]
CATEGORIES = [
    "Power and battery",
    "Fridge not cooling",
    "Water, pumps and plumbing",
    "Hot water",
    "Gas, cooking and heating",
    "Air-conditioning",
    "240V power",
    "Brakes, wheels and towing",
    "Leaks, roof and body",
    "Awning, doors and windows",
    "Toilet",
    "Something else",
]

# Servicing skips the Pulse Check: there's no fault to work out, so the request
# goes to repairers as it is. {job category: (what they tick, work repairers list,
# what it covers in a few words, minutes to set aside)}
SERVICES = {
    "Chassis service": ("Chassis service", ["chassis servicing"], "Brakes, bearings, tyres and suspension.", 180),
    "House service": ("House service", ["house servicing"], "Appliances, filters, water, seals and 12V.", 180),
    "Chassis and house service": ("Both", ["chassis servicing", "house servicing"], "The whole van, in one booking.", 480),
}
# What each service normally covers, for the repairer to quote on.
SERVICE_COVERS = {
    "Chassis": ["Brakes: inspect, clean and adjust, and test the breakaway if fitted",
                "Wheel bearings: inspect, repack with grease and fit new seals",
                "Suspension, axles and U-bolts: check for wear and tighten",
                "Tyres: wear, age and pressures, and wheel nuts to the right torque",
                "Coupling, safety chains, jockey wheel and handbrake: check and grease",
                "Road lights and trailer plug: check they all work"],
    "House": ["Fridge, cooktop, hot water and air-conditioner: run each one",
              "Filters: clean the air-conditioner filter, and clean or replace the water filter",
              "Water pump, taps, tanks and drains: run and check for leaks",
              "Roof, window, hatch and body seams: check, and reseal where needed",
              "12V battery, charger and lights: check and test",
              "Awning, doors, hinges and locks: check and lubricate",
              "Smoke alarm and fire extinguisher: test, and check the dates"],
}
# Usually used up on each service, for the repairer to allow for (CONSUMABLES in
# report-assemble.js), and the parts a service often needs.
SERVICE_CONSUMABLES = {
    "Chassis": ["grease", "grease-seals", "split-pins", "brake-cleaner", "spray-lube", "threadlocker", "sundries"],
    "House": ["roof-sealant", "silicone-spray", "thread-tape", "o-rings", "tank-sanitiser", "descaler",
              "smoke-battery", "battery-protector", "fuses", "sundries"],
}
SERVICE_PARTS = {"Chassis": [], "House": ["Water filter", "Air-conditioner filter", "Hot water anode"]}
LAST_SERVICED = ["In the last year", "1 to 2 years ago", "More than 2 years ago", "Never", "Not sure"]
WHEELS_A_SIDE = ["One", "Two or more", "Not sure"]


def _is_service(job):
    return bool(job) and job["category"] in SERVICES


def _can_brief(job):
    """Whether repairers can be asked to quote: the Pulse Check is out, or it's a service."""
    return bool(job["report_ready"]) or _is_service(job)


def _svc(text, job):
    """Our own wording about a job, with "service" in place of "repair" when it is one."""
    if not text or not _is_service(job):
        return text
    text = re.sub(r"^(Not )?(Repair|repair)(?=(ed)?( to be| complete| done|$))", lambda m: (m.group(1) or "")
                  + ("Service" if m.group(2)[0] == "R" else "service"), text)
    text = re.sub(r"^Serviceed", "Serviced", text).replace("serviceed", "serviced")
    return re.sub(r"\brepair(ed)?\b", lambda m: "serviced" if m.group(1) else "service", text)


def _service_view(job):
    """What a service job asks for, for every page that shows it. None for a repair."""
    if not _is_service(job):
        return None
    asked = json.loads(job["intake_json"] or "{}")
    return {"title": job["category"],
            "answers": [(k, asked[k]) for k in ("Last serviced", "Wheels on each side") if asked.get(k)],
            "notes": job["story"] or "",
            "allow": _service_allow(job),
            "covers": [(k, v) for k, v in SERVICE_COVERS.items() if k.lower() in job["category"].lower()]}


def _service_allow(job):
    """Parts and consumables a service usually uses, once each."""
    out = []
    for k in SERVICE_COVERS:
        if k.lower() in job["category"].lower():
            out += SERVICE_PARTS[k] + [_consumables()[i]["label"] for i in SERVICE_CONSUMABLES[k]]
    return sorted(dict.fromkeys(out), key=lambda n: n.startswith("Workshop sundries"))


# Offered as the owner types. Any other make is kept as typed.
VAN_MAKES = [
    "Adria", "AOR", "Avan", "Avida", "Bailey", "Blue Sky", "Bushtracker", "Concept",
    "Condor", "Coromal", "Cricket", "Crusader", "Cub", "Design RV",
    "Elddis", "Essential", "Evernew", "Franklin", "Galaxy", "Golden Eagle",
    "Goldstream", "Highline", "Hilltop", "JB", "Jayco", "Jurgens", "Kedron",
    "Kokoda", "La Vista", "Legend", "Leader", "Lotus", "Majestic", "Market Direct",
    "Millard", "MDC", "New Age", "Newlands", "Nova", "On The Move", "Opalite",
    "Option RV", "Olympic", "Paramount", "Patriot", "Retreat", "Regal", "Roadstar",
    "Royal Flair", "Roma", "Silver Star", "Snowy River", "Spinifex",
    "Sunland", "Supreme", "Swift", "Titanium", "Traveller", "Trakmaster",
    "Universal", "Viscount", "Windsor", "Wonderland",
    "Zone RV",
]


def _van_parts(form):
    """(make, model, year) from the owner's form, tidied so the same van always
    matches: known makes get one spelling, and a year is four digits or blank."""
    make = " ".join(clean(form.get("van_make"), 40).split())
    model = " ".join(clean(form.get("van_model"), 60).split())
    found = re.search(r"(?<!\d)(19[5-9]\d|20\d\d)(?!\d)", clean(form.get("van_year"), 20))
    year = found.group() if found and int(found.group()) <= datetime.date.today().year + 1 else ""
    for known in sorted(VAN_MAKES, key=len, reverse=True):
        m = re.match(re.escape(known).replace(r"\ ", r"[\s-]*") + r"(?![a-z0-9])[\s,-]*", make, re.I)
        if m:
            # "Jayco Silverline" typed into the make box is a make and a model.
            rest = make[m.end():].strip()
            if rest and rest.lower() not in ("caravan", "caravans") and rest.lower() not in model.lower():
                model = (rest + " " + model).strip()
            make = known
            break
    if make and model.lower().startswith(make.lower() + " "):
        model = model[len(make):].strip()
    return make, model, year


# Which Pulse Check branch each category opens, with older names kept.
BRANCH = {"power and battery": "12v", "12v / battery": "12v",
          "fridge not cooling": "fridge", "fridge": "fridge",
          "water, pumps and plumbing": "water", "water": "water",
          "hot water": "hotwater", "gas, cooking and heating": "gas", "gas": "gas",
          "air-conditioning": "aircon", "240v power": "240v",
          "brakes, wheels and towing": "brakes", "brakes / running gear": "brakes",
          "leaks, roof and body": "leaks", "awning, doors and windows": "fittings",
          "toilet": "toilet"}

# What suits each branch in a repairer's work categories, for "best match".
BRANCH_WORK = {
    "fridge": (["fridge"], "Fridge work"),
    "water": (["water pump", "plumb"], "Water work"),
    "hotwater": (["hot water"], "Hot water work"),
    "gas": (["gas"], "Gas work"),
    "aircon": (["air-con"], "Air-conditioning work"),
    "brakes": (["brake", "running gear"], "Brakes and running gear"),
    "12v": (["12v", "battery", "solar", "charg"], "12V / power work"),
    "240v": (["240"], "240V work"),
    "toilet": (["plumb"], "Plumbing work"),
}


def secret_key():
    env = os.environ.get("SECRET_KEY")
    if env:
        return env
    path = os.path.join(DATA_DIR, "secret_key")
    os.makedirs(DATA_DIR, exist_ok=True)
    if os.path.exists(path):
        with open(path, "rb") as f:
            return f.read()
    key = secrets.token_bytes(32)
    with open(path, "wb") as f:
        f.write(key)
    return key


app = Flask(__name__, template_folder=os.path.join(HERE, "templates"),
            static_folder=os.path.join(HERE, "static"))
app.secret_key = secret_key()
app.jinja_env.filters["svc"] = _svc
app.jinja_env.auto_reload = True   # edit a template, refresh the browser
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=bool(os.environ.get("PUBLIC_BASE", "").startswith("https://")),
    PERMANENT_SESSION_LIFETIME=datetime.timedelta(days=7),
)

from werkzeug.middleware.proxy_fix import ProxyFix  # noqa: E402
from werkzeug.security import check_password_hash, generate_password_hash  # noqa: E402
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
app.config["MAX_CONTENT_LENGTH"] = 600 * 1024 * 1024
db.init(DB_PATH)


class _RequestConnection:
    """One SQLite connection per request, created on first use.

    Flask's dev server and gunicorn both handle requests on more than one
    thread, and a sqlite3 connection may only be used from the thread that
    made it. Rather than turn off that check, every route reaches the database
    through this proxy, which opens a connection for the current request and
    closes it at the end.
    """

    def __getattr__(self, name):
        return getattr(_connection(), name)


def _connection():
    from flask import g
    if "db" not in g:
        g.db = db.connect(DB_PATH)
    return g.db


@app.teardown_appcontext
def _close_connection(exc):
    from flask import g
    c = g.pop("db", None)
    if c is not None:
        c.close()


con = _RequestConnection()


# ---------------------------------------------------------------- site identity

BRAND = os.environ.get("BRAND_NAME", "VanPulse").strip()
EMAIL = os.environ.get("EMAIL", "").strip()
ABN = os.environ.get("ABN", "").strip()
ADMIN_NAME = os.environ.get("ADMIN_NAME", "Ben").strip() or "Ben"
ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "").strip().lower()
CLERK_PUBLISHABLE_KEY = os.environ.get("CLERK_PUBLISHABLE_KEY", "").strip()
CLERK_SECRET_KEY = os.environ.get("CLERK_SECRET_KEY", "").strip()
CLERK_JWT_KEY = os.environ.get("CLERK_JWT_KEY", "").strip()
# Test-only account switcher in the navbar dropdown. Never enable in
# production: it signs you in as admin/repairer/owner with no password.
ACCOUNT_SWITCH = os.environ.get("ACCOUNT_SWITCH", "").strip().lower() in ("1", "true", "yes")


STATE_RE = re.compile(r"\b(QLD|NSW|VIC|TAS|SA|WA|ACT|NT)\.?$", re.I)


def _with_state(place):
    """A suburb or area with its state abbreviation (QLD unless one is given)."""
    t = re.sub(r"[\s.]+$", "", (place or "").strip())
    if not t:
        return ""
    return t if STATE_RE.search(t) else t + " QLD"


app.jinja_env.filters["with_state"] = _with_state


CONCIERGE_FULL_NAME = os.environ.get("CONCIERGE_FULL_NAME", "Ben McCudden").strip() or "Ben McCudden"


def _switch_accounts():
    """Every testing account, for the Switch Account picker. Accounts on the
    job this page is about come first and are marked."""
    try:
        job = _job_from_path(request.path)
    except Exception:
        job = None
    on_reps, on_owner = set(), ""
    if job is not None:
        on_reps = {r["repairer_id"] for r in db.referrals(con, job["id"])}
        on_owner = (job["email"] or "").lower()
    reps = [{"value": "repairer:" + r["id"], "name": r["business"] or r["name"],
             "sub": r["name"] if r["business"] else _with_state(r["area"]),
             "here": r["id"] in on_reps, "on": session.get("repairer_id") == r["id"]}
            for r in db.repairers(con, active_only=True)]
    seen, owners = set(), []
    for o in con.execute("SELECT name, email, van FROM jobs WHERE email != ''"
                         " ORDER BY created_at DESC").fetchall():
        key = o["email"].lower()
        if key in seen:
            continue
        seen.add(key)
        owners.append({"value": "owner:" + key, "name": o["name"] or key, "sub": o["van"] or "",
                       "here": key == on_owner,
                       "on": bool(session.get("owner")) and (session.get("owner_email") or "").lower() == key})
    here_first = lambda xs: sorted(xs, key=lambda x: (not x["here"], x["name"].lower()))  # noqa: E731
    return {"admin": [{"value": "admin", "name": CONCIERGE_FULL_NAME, "sub": "Concierge",
                       "here": False, "on": bool(session.get("admin"))}],
            "repairer": here_first(reps), "owner": here_first(owners)}


def _local_account():
    """Signed-in local (non-Clerk) identity for the account dropdown."""
    if session.get("admin"):
        return {"name": CONCIERGE_FULL_NAME, "email": EMAIL, "type": "Concierge"}
    rid = session.get("repairer_id")
    if rid:
        r = db.get_repairer(con, rid)
        if r:
            return {"name": r["business"] or r["name"],
                    "email": r["email"] or "", "type": "Repairer"}
    if session.get("owner"):
        email = session.get("owner_email") or "owner@example.com"
        row = con.execute("SELECT name FROM jobs WHERE lower(email) = ? ORDER BY created_at DESC LIMIT 1",
                          (email.lower(),)).fetchone()
        return {"name": (row["name"] if row else "") or "Test Owner",
                "email": email, "type": "Owner"}
    return None


def _autofill_places():
    """Testing only: places a repairer covers, for the Auto fill button."""
    return [p for p in (("Buderim", "4556"), ("Caloundra", "4551"), ("Noosaville", "4566"), ("Redcliffe", "4020"),
                        ("Chermside", "4032"), ("Robina", "4226"), ("Southport", "4215"), ("Ipswich", "4305"),
                        ("Cleveland", "4163"), ("Bundaberg", "4670"))
            if _repairers_near(*p)]


@app.context_processor
def site_identity():
    return {
        "brand": BRAND,
        "email": EMAIL,
        "abn": ABN,
        "year": datetime.datetime.now().year,
        "base_url": base_url,
        "clerk_publishable_key": CLERK_PUBLISHABLE_KEY,
        "clerk_domain": _clerk_frontend_domain(),
        "local_account": _local_account(),
        "switch_accounts": _switch_accounts() if ACCOUNT_SWITCH else None,
        "account_switch": ACCOUNT_SWITCH,
        "autofill_places": _autofill_places,
        "messages_unread": _unread_total(),
        "needs_you": _needs_you_count(),
        "csrf": csrf_token(),
    }


# ---------------------------------------------------------------- helpers

# Day without a leading zero: "%-d" is Linux/macOS only, Windows needs "%#d".
DAY_FMT = "%#d %b" if os.name == "nt" else "%-d %b"

def money(cents):
    return "$%d" % (cents // 100)


def price_of(cents):
    """Templates carry the dollar sign themselves, so hand them the number.
    Empty when it's free, so a template can leave the price out."""
    return str(cents // 100) if cents else ""


# What an owner pays for a Pulse Check. Free: VanPulse earns from booking fees.
# Setting this brings back the price, the payment step and the refund promise.
PULSE_PRICE_CENTS = int(os.environ.get("PULSE_PRICE_CENTS") or 0)


TIMEZONES = [  # (IANA name, label, fallback UTC offset hours without daylight saving)
    ("Australia/Brisbane", "Queensland (AEST)", 10),
    ("Australia/Sydney", "NSW and ACT (AEST/AEDT)", 10),
    ("Australia/Melbourne", "Victoria (AEST/AEDT)", 10),
    ("Australia/Hobart", "Tasmania (AEST/AEDT)", 10),
    ("Australia/Adelaide", "South Australia (ACST/ACDT)", 9.5),
    ("Australia/Darwin", "Northern Territory (ACST)", 9.5),
    ("Australia/Perth", "Western Australia (AWST)", 8),
]
DEFAULT_TZ = "Australia/Brisbane"
STATE_TZ = {"QLD": "Australia/Brisbane", "NSW": "Australia/Sydney", "ACT": "Australia/Sydney",
            "VIC": "Australia/Melbourne", "TAS": "Australia/Hobart", "SA": "Australia/Adelaide",
            "NT": "Australia/Darwin", "WA": "Australia/Perth"}


def rep_logo(repairer_id, small=False):
    """A repairer's logo (or coloured initials) for beside their name."""
    try:
        r = db.get_repairer(con, repairer_id) if repairer_id else None
    except Exception:
        r = None
    if not r:
        return Markup("")
    cls = "rep-logo rep-logo-sm" if small else "rep-logo"
    if r["logo_path"]:
        src = url_for("static", filename="img/repairer-logos/" + r["logo_path"])
        return Markup(f'<img class="{cls}" src="{escape(src)}" alt="">')
    words = (r["business"] or r["name"] or "?").split()
    initials = "".join(w[0] for w in words[:2]).upper()
    palette = ["#0d4472", "#1498dd", "#1f6b46", "#b45f12", "#6d4c9f", "#8c3a22"]
    colour = palette[sum(r["id"].encode()) % len(palette)]
    fcls = "rep-logo-fallback rep-logo-sm" if small else "rep-logo-fallback"
    return Markup(f'<span class="{fcls}" style="background:{colour}" aria-hidden="true">{escape(initials)}</span>')


app.jinja_env.globals["rep_logo"] = rep_logo


def nice_date(iso):
    """'2027-09-04' -> '4 Sep 2027'."""
    try:
        d = datetime.date.fromisoformat((iso or "")[:10])
    except ValueError:
        return iso or ""
    return f"{d.day} {d:%b %Y}"


app.jinja_env.filters["nice_date"] = nice_date


def _tz(name):
    name = name if any(name == t[0] for t in TIMEZONES) else DEFAULT_TZ
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo(name)
    except Exception:
        hrs = next(t[2] for t in TIMEZONES if t[0] == name)
        return datetime.timezone(datetime.timedelta(hours=hrs))


def _tz_from_place(place):
    m = re.search(r"\b(QLD|NSW|ACT|VIC|TAS|SA|NT|WA)\b", (place or "").upper())
    return STATE_TZ[m.group(1)] if m else DEFAULT_TZ


def _viewer_tz_name():
    """The signed-in account's time zone (Concierge: CONCIERGE_TZ)."""
    if not has_request_context():
        return DEFAULT_TZ
    if "viewer_tz" in g:
        return g.viewer_tz
    name = DEFAULT_TZ
    try:
        if session.get("admin"):
            name = os.environ.get("CONCIERGE_TZ", DEFAULT_TZ)
        elif session.get("repairer_id"):
            r = db.get_repairer(con, session["repairer_id"])
            name = (r["timezone"] if r and r["timezone"] else _tz_from_place(r["area"] if r else ""))
        elif session.get("owner"):
            o = db.get_owner(con, session.get("owner_email") or "")
            if o and o["timezone"]:
                name = o["timezone"]
            else:
                j = con.execute("SELECT suburb FROM jobs WHERE lower(email) = ? ORDER BY created_at DESC LIMIT 1",
                                ((session.get("owner_email") or "").lower(),)).fetchone()
                name = _tz_from_place(_with_state(j["suburb"]) if j else "")
    except Exception:
        name = DEFAULT_TZ
    g.viewer_tz = name
    return name


def _clock(when):
    """12-hour time like 9 AM or 10:30 AM."""
    h = when.hour % 12 or 12
    return f"{h}{':%02d' % when.minute if when.minute else ''} {'AM' if when.hour < 12 else 'PM'}"


def pretty(stamp):
    """A stored UTC timestamp as '11 Dec, 8:16 AM' in the viewer's time zone."""
    if not stamp:
        return ""
    try:
        when = datetime.datetime.fromisoformat(stamp)
    except ValueError:
        return stamp
    if when.tzinfo is None:
        when = when.replace(tzinfo=datetime.timezone.utc)
    when = when.astimezone(_tz(_viewer_tz_name()))
    return when.strftime(DAY_FMT) + ", " + _clock(when)


def _fmt_mins(mins):
    if mins is None:
        return "–"
    m = max(0, int(round(mins)))
    if m >= 60:
        return f"{m // 60}h" if m % 60 == 0 else f"{m // 60}h {m % 60:02d}m"
    return f"{m} min"


def base_url():
    return (os.environ.get("PUBLIC_BASE") or request.url_root).rstrip("/")


def brief_url(ref):
    """One repairer's private link to a job."""
    return base_url() + url_for("repairer_job", token=ref["brief_token"])


def _brief_job(token):
    """The job behind a brief link, remembering which repairer is looking at it.
    Old links were shared by every repairer on the job, so those ask for a login
    when more than one repairer has it."""
    job = db.by_brief_token(con, token)
    if not job:
        abort(404)
    rids = [r["repairer_id"] for r in db.referrals(con, job["id"])]
    own = db.referral_by_token(con, token)
    sid = session.get("repairer_id")
    g.brief_rid = (sid if sid in rids else own["repairer_id"] if own
                   else rids[0] if len(rids) == 1 else "")
    if rids and not g.brief_rid:
        abort(redirect(url_for("account_login")))
    return job


def _viewer_rid():
    """The repairer this page is for: from their private link, or signed in."""
    return g.get("brief_rid") or session.get("repairer_id") or ""


def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(16)
    return session["csrf"]


def check_csrf():
    want = session.get("csrf")
    got = request.form.get("csrf") or request.headers.get("X-CSRF")
    return want and got and hmac.compare_digest(want, got)


def safe_next(target):
    """A path on this site to go to after login, or None.

    Anything that could leave the site is refused: full URLs, "//host", and
    the backslash or control-character tricks browsers read as "//host".
    """
    target = target or ""
    if (not target.startswith("/") or target.startswith("//")
            or "\\" in target or any(ord(c) < 33 for c in target)):
        return None
    return target


def admin_required(view):
    @functools.wraps(view)
    def wrapped(*a, **kw):
        if not session.get("admin"):
            acct = _clerk_account_from_request()
            if acct and acct["type"] == "Concierge":
                session["admin"] = True
                session.permanent = True
            else:
                return redirect(url_for("account_login", next=request.path))
        return view(*a, **kw)
    return wrapped


def owner_required(view):
    @functools.wraps(view)
    def wrapped(*a, **kw):
        if not session.get("owner"):
            acct = _clerk_account_from_request()
            if acct and acct["type"] == "Owner":
                session["owner"] = True
                session["owner_email"] = acct["email"]
                session.permanent = True
            else:
                return redirect(url_for("account_login"))
        return view(*a, **kw)
    return wrapped


def repairer_required(view):
    @functools.wraps(view)
    def wrapped(*a, **kw):
        if not session.get("repairer_id"):
            acct = _clerk_account_from_request()
            if acct and acct["type"] == "Repairer" and acct["repairerId"]:
                session["repairer_id"] = acct["repairerId"]
                session.permanent = True
            else:
                return redirect(url_for("account_login"))
        return view(*a, **kw)
    return wrapped


# ---------------------------------------------------------------- Clerk auth
# Everyone signs up and logs in with Clerk, using their email and a password they
# choose. Clerk emails a code to prove the address is theirs, then the browser holds
# a short-lived signed token (the __session cookie). We check it here, work out the
# account type from the email (ADMIN_EMAIL is Concierge, a repairer's record is
# Repairer, anyone else is Owner) and carry on with our own session.
# Without CLERK_PUBLISHABLE_KEY the site falls back to its own passwords.

_CLERK_JWKS = {"keys": {}, "expires": 0.0}
_CLERK_USER_CACHE = {}


def _b64url_decode(text):
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _clerk_frontend_domain():
    parts = CLERK_PUBLISHABLE_KEY.split("_")
    if len(parts) < 3:
        return ""
    try:
        return _b64url_decode(parts[2]).decode("utf-8").rstrip("$")
    except Exception:
        return ""


def _clerk_jwk(kid):
    now = time.time()
    # An unknown key asks again at most every 30 seconds, not on every page.
    if _CLERK_JWKS["expires"] > now and (kid in _CLERK_JWKS["keys"] or _CLERK_JWKS.get("asked", 0) > now - 30):
        return _CLERK_JWKS["keys"].get(kid)
    domain = _clerk_frontend_domain()
    if not domain:
        return None
    req = urllib.request.Request(
        f"https://{domain}/.well-known/jwks.json",
        headers={"Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=5) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    _CLERK_JWKS["keys"] = {k.get("kid"): k for k in data.get("keys", [])}
    _CLERK_JWKS.update(expires=now + 300, asked=now)
    return _CLERK_JWKS["keys"].get(kid)


def _clerk_verify(token):
    """Verify a Clerk session JWT; return its claims or None."""
    if not token or not (CLERK_PUBLISHABLE_KEY or CLERK_JWT_KEY):
        return None
    try:
        import jwt as pyjwt
        kid = pyjwt.get_unverified_header(token).get("kid", "")
    except Exception:
        return None
    try:
        from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicNumbers
        from cryptography.hazmat.primitives.serialization import load_pem_public_key
        if CLERK_JWT_KEY:
            key = load_pem_public_key(
                CLERK_JWT_KEY.replace("\\n", "\n").encode("utf-8"))
        else:
            jwk = _clerk_jwk(kid)
            if not jwk:
                return None
            key = RSAPublicNumbers(
                int.from_bytes(_b64url_decode(jwk["e"]), "big"),
                int.from_bytes(_b64url_decode(jwk["n"]), "big"),
            ).public_key()
        claims = pyjwt.decode(token, key, algorithms=["RS256"], leeway=10,
                              options={"verify_aud": False, "require": ["exp", "sub"]})
    except Exception:
        return None
    azp = claims.get("azp", "")
    public_base = os.environ.get("PUBLIC_BASE", "").rstrip("/")
    if azp and public_base and azp.rstrip("/") != public_base:
        return None
    return claims


def _clerk_user(sub):
    """Best-effort Clerk Backend API user lookup (cached 60 s)."""
    if not sub:
        return None
    hit = _CLERK_USER_CACHE.get(sub)
    if hit and hit[0] > time.time():
        return hit[1]
    user = None
    if CLERK_SECRET_KEY:
        try:
            req = urllib.request.Request(
                f"https://api.clerk.com/v1/users/{sub}",
                headers={"Authorization": "Bearer " + CLERK_SECRET_KEY,
                         "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=5) as resp:
                raw = json.loads(resp.read().decode("utf-8"))
            emails = {e.get("id"): e.get("email_address")
                      for e in raw.get("email_addresses", [])}
            name = " ".join(x for x in [raw.get("first_name"),
                                        raw.get("last_name")] if x).strip()
            checked = any(e.get("id") == raw.get("primary_email_address_id")
                          and (e.get("verification") or {}).get("status") == "verified"
                          for e in raw.get("email_addresses", []))
            user = {"email": emails.get(raw.get("primary_email_address_id"), "") if checked else "",
                    "name": name,
                    "metadata": raw.get("public_metadata") or {}}
            _CLERK_USER_CACHE[sub] = (time.time() + 60, user)
        except Exception:
            user = None
    return user


def _repairer_approved(row):
    if row is None:
        return False
    try:
        status = row["approval_status"]
    except (KeyError, IndexError, TypeError):
        return True
    return status in ("", "approved")


def _clerk_account(claims):
    user = _clerk_user(claims.get("sub", "")) or {}
    # Only an address they've proved is theirs decides which account they get.
    # While testing, made-up addresses can't get a code, so they count too.
    verified = ACCOUNT_SWITCH or claims.get("email_verified") in (True, "true")
    email = (user.get("email") or (claims.get("email") if verified else "") or "").strip().lower()
    sub, name = claims.get("sub", ""), user.get("name") or claims.get("name") or ""
    atype, repairer, applied = "Owner", None, ""
    if ADMIN_EMAIL and email == ADMIN_EMAIL:
        atype = "Concierge"
    else:
        r = con.execute("SELECT * FROM repairers WHERE clerk_id = ?", (sub,)).fetchone() if sub else None
        if not r and email:  # first login: tie this login to their repairer record
            r = db.repairer_by_email(con, email)
            if r and r["clerk_id"]:
                r = None  # already someone else's login
            elif r and sub:
                db.update_repairer(con, r["id"], clerk_id=sub)
        if r:
            applied = "paused" if _repairer_approved(r) and not r["active"] else r["approval_status"] or "approved"
            if applied == "approved":
                repairer, atype = r, "Repairer"
    if repairer:
        name = repairer["business"] or repairer["name"] or name
    return {"signedIn": True, "configured": True,
            "userId": claims.get("sub", ""), "name": name, "email": email,
            "type": atype, "applied": applied,
            "repairerId": repairer["id"] if repairer else ""}


def _clerk_claims():
    """The signed-in person's checked claims, or None. Another Clerk site on the same
    address (two sites on localhost) leaves its own cookie, so try each one."""
    auth = request.headers.get("Authorization", "")
    tokens = [auth[7:].strip()] if auth.lower().startswith("bearer ") else [
        v for k, v in request.cookies.items() if k == "__session" or k.startswith("__session_")]
    return next((c for c in map(_clerk_verify, tokens[:5]) if c), None)


def _clerk_account_from_request():
    if not (CLERK_PUBLISHABLE_KEY or CLERK_JWT_KEY):
        return None
    if "clerk_account" not in g:
        claims = _clerk_claims()
        g.clerk_account = _clerk_account(claims) if claims else None
    return g.clerk_account


# ------------------------------------------------------------- addresses
# Every page sits under the account it belongs to: /concierge, /repairer or
# /owner, then /jobs/<job>, then the part of the job. Shared pages (/login,
# /messages, /start) have no prefix. The addresses used before that are below,
# so links already texted, emailed or bookmarked still open the right page.

OLD_PATHS = [(re.compile("^" + old + "$"), new) for old, new in (
    (r"/dashboard", "/concierge"),
    (r"/admin", "/concierge/jobs"),
    (r"/admin/(?:stats|reports)", "/concierge"),
    (r"/admin/job/([^/]+)/report\.json", r"/concierge/jobs/\1/report"),
    (r"/admin/job/([^/]+)(/[^/]+)?", r"/concierge/jobs/\1\2"),
    (r"/admin/upload/([^/]+)", r"/concierge/files/\1"),
    (r"/admin/repairers/([^/]+)/licenses/([^/]+)/file", r"/concierge/repairers/\1/licences/\2"),
    (r"/admin/repairers(/[^/]+/stats)?", r"/concierge/repairers\1"),
    (r"/admin/followups/mark", "/concierge/follow-ups/mark"),
    (r"/(?:admin|repairer)/login", "/login"),
    (r"/(?:admin|repairer|account)/logout", "/logout"),
    (r"/calendar", "/concierge/jobs?view=calendar"),
    (r"/calendar-feed-token", "/concierge/calendar-link"),
    (r"/s/([^/]+)/file/([^/]+)", r"/owner/jobs/\1/files/\2"),
    (r"/s/([^/]+)(/[^/]+)?", r"/owner/jobs/\1\2"),
    (r"/owner/calendar", "/owner/bookings"),
    (r"/brief/([^/]+)", r"/repairer/jobs/\1/brief"),
    (r"/brief/([^/]+)/job", r"/repairer/jobs/\1"),
    (r"/brief/([^/]+)(/[^/]+)", r"/repairer/jobs/\1\2"),
    (r"/job/([^/]+)(/[^/]+)?", r"/repairer/jobs/\1\2"),
    (r"/repairer/briefs", "/repairer/jobs"),
    (r"/repairer/calendar", "/repairer/jobs?view=calendar"),
    (r"/repairer/calendar-feed-token", "/repairer/calendar-link"),
    (r"/repairer/licenses/([^/]+)/file", r"/repairer/licences/\1"),
    (r"/repairer/licenses(/delete)?", r"/repairer/licences\1"),
    (r"/appointments/([^/]+\.ics)", r"/bookings/\1"),
)]


def _new_path(path):
    """Today's address for a path on this site; unchanged if it's current."""
    path = path or ""
    m = re.match(r"([^?#]*)(\?[^#]*)?(#.*)?$", path, re.S)
    if not m:
        return path
    bare, query, frag = m.group(1), m.group(2) or "", m.group(3) or ""
    for old, new in OLD_PATHS:
        hit = old.match(bare)
        if hit:
            to = hit.expand(new)
            if "?" in to and query:
                query = "&" + query[1:]
            return to + query + frag
    return path


@app.before_request
def _old_address():
    """Forward an old address to the page's current one."""
    path = urllib.parse.quote(request.path)
    to = _new_path(path)
    if to == path:
        return None
    query = request.query_string.decode("latin-1")
    if query:
        to += ("&" if "?" in to else "?") + query
    return redirect(to, code=301 if request.method in ("GET", "HEAD") else 308)


@app.post("/account/switch")
def account_switch():
    """Test-only one-click account switching (ACCOUNT_SWITCH=1)."""
    if not ACCOUNT_SWITCH:
        abort(404)
    if not check_csrf():
        abort(400)
    account = clean(request.form.get("account"), 200)
    account, _, pick_id = account.partition(":")
    nxt = request.form.get("next") or ""
    if not nxt.startswith("/") or nxt.startswith("//"):
        nxt = ""
    job_here = _job_from_path(nxt)
    current_rid = session.get("repairer_id") or ""
    if pick_id and account == "repairer":
        current_rid = pick_id
    elif job_here is not None and account == "repairer":
        on_job = [r for r in db.referrals(con, job_here["id"])]
        pick = next((r for r in on_job if r["status"] in ("booked", "done")), None) \
            or next((r for r in on_job if r["status"] != "declined"), None) \
            or (on_job[0] if on_job else None)
        if pick:
            current_rid = pick["repairer_id"]
    session.pop("admin", None)
    session.pop("repairer_id", None)
    session.pop("owner", None)
    session.pop("owner_email", None)
    session.pop("test_switch", None)
    session.permanent = True
    if account == "admin":
        session["admin"] = True
        return redirect(_switch_target(nxt, "admin", job_here) or url_for("dashboard"))
    if account == "repairer":
        r = db.get_repairer(con, current_rid) if current_rid else None
        if not (r and r["active"]):
            actives = db.repairers(con, active_only=True)
            r = actives[0] if actives else None
        if r:
            session["repairer_id"] = r["id"]
            return redirect(_switch_target(nxt, "repairer", job_here) or url_for("repairer_dashboard"))
        flash("No active repairer account to switch to yet.", "error")
        return redirect(url_for("index"))
    if account == "owner":
        email = pick_id.strip().lower()
        if not email and job_here is not None:
            email = (job_here["email"] or "").lower()
        if not email:
            row = con.execute("SELECT email FROM jobs WHERE email != '' ORDER BY created_at DESC LIMIT 1").fetchone()
            email = (row["email"] if row else "owner@example.com").lower()
        session["owner"] = True
        session["owner_email"] = email
        return redirect(_switch_target(nxt, "owner", job_here) or url_for("owner_dashboard"))
    abort(400)


def _job_from_path(path):
    """The job a page is about, from its URL, for any account's version of it."""
    parts = [p for p in _new_path(path).split("?")[0].split("#")[0].split("/") if p]
    try:
        if len(parts) >= 3 and parts[1] == "jobs":
            if parts[0] == "concierge":
                return db.get(con, parts[2])
            if parts[0] == "owner":
                return db.by_token(con, parts[2])
            if parts[0] == "repairer":
                return db.by_brief_token(con, parts[2])
        if len(parts) >= 2 and parts[0] == "messages" and parts[1].startswith("J"):
            return db.get(con, parts[1])
    except Exception:
        return None
    return None


def _switch_target(path, account, job):
    """Same page, as the other account sees it. None means their dashboard."""
    if not path:
        return None
    path = _new_path(path)
    bare = path.split("?")[0].split("#")[0].rstrip("/") or "/"
    parts = [p for p in bare.split("/") if p]
    if job is not None:
        if parts[0] == "messages":
            return path
        report = len(parts) > 3 and parts[3] in ("report", "preview", "brief")
        if account == "admin":
            return url_for("admin_preview" if report else "admin_job", job_id=job["id"])
        if account == "owner":
            return url_for("status_report" if report else "status", token=job["token"])
        refs = db.referrals(con, job["id"])
        ref = next((r for r in refs if r["repairer_id"] == session.get("repairer_id")), refs[0] if refs else None)
        return url_for("brief_page" if report else "repairer_job", token=ref["brief_token"]) if ref else None
    if bare == "/owner/bookings" or (bare.endswith("/jobs") and "view=calendar" in path):
        return {"admin": url_for("admin", view="calendar"),
                "repairer": url_for("repairer_briefs", view="calendar"),
                "owner": url_for("owner_dashboard")}[account]
    if bare in ("/concierge/jobs", "/repairer/jobs"):
        return {"admin": url_for("admin"), "repairer": url_for("repairer_briefs"),
                "owner": url_for("owner_dashboard")}[account]
    if parts and parts[0] in ("concierge", "repairer", "owner"):
        return None
    return path


def _forget_login():
    for k in ("admin", "repairer_id", "owner", "owner_email", "test_switch"):
        session.pop(k, None)


@app.get("/logout")
def account_logout():
    _forget_login()
    if CLERK_PUBLISHABLE_KEY:  # Clerk has its own session in the browser: end that too
        return render_template("clerk_auth.html", mode="logout", next_url=url_for("index"))
    return redirect(url_for("index"))


@app.get("/account/continue")
def account_continue():
    """Where Clerk sends people after signing up or logging in."""
    acct = _clerk_account_from_request()
    if not acct or not acct["email"]:
        print("Log in stopped: " + ("Clerk sent no confirmed email" if acct else "no valid Clerk token"), flush=True)
        return redirect(url_for("account_login", stuck=1))
    _forget_login()
    session.permanent = True
    nxt = safe_next(request.args.get("next"))
    if acct["type"] == "Concierge":
        session["admin"] = True
        return redirect(nxt or url_for("dashboard"))
    if acct["type"] == "Repairer":
        session["repairer_id"] = acct["repairerId"]
        return redirect(nxt or url_for("repairer_dashboard"))
    if nxt == url_for("repairer_signup"):
        return redirect(nxt)
    if acct["applied"] and not _owner_jobs(acct["email"]):
        return redirect(url_for("repairer_signup_thanks"))
    _sign_in_owner(acct["email"])
    return redirect(nxt or url_for("owner_dashboard"))


@app.get("/account/me")
def account_me():
    """Who Clerk says is signed in."""
    if not (CLERK_PUBLISHABLE_KEY or CLERK_JWT_KEY):
        return {"configured": False, "signedIn": False}
    return _clerk_account_from_request() or ({"configured": True, "signedIn": False}, 401)


def clean(value, limit=400):
    return (value or "").strip()[:limit]


def _smtp_configured():
    return bool(os.environ.get("SMTP_HOST", "").strip())


def _send_email(to, subject, body):
    msg = EmailMessage()
    msg["From"] = (os.environ.get("SMTP_FROM") or EMAIL or "VanPulse site").strip()
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    host = os.environ["SMTP_HOST"].strip()
    use_tls = os.environ.get("SMTP_USE_TLS", "1").strip() not in ("0", "false", "no")
    port = int(os.environ.get("SMTP_PORT") or (587 if use_tls else 25))
    with smtplib.SMTP(host, port, timeout=10) as smtp:
        if use_tls:
            smtp.starttls()
        user = os.environ.get("SMTP_USERNAME", "").strip()
        if user:
            smtp.login(user, os.environ.get("SMTP_PASSWORD", ""))
        smtp.send_message(msg)


def notify(job_id, kind, subject, body, email_to=None):
    """Best-effort alerts (webhook + email). Every attempt is logged in comms."""
    delivered = False
    hook = os.environ.get("NOTIFY_WEBHOOK_URL", "").strip()
    if hook:
        payload = {"kind": kind, "job": job_id, "subject": subject, "body": body}
        try:
            payload["link"] = base_url() + url_for("admin_job", job_id=job_id)
        except Exception:
            pass
        try:
            req = urllib.request.Request(
                hook, data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=5) as resp:
                resp.read(1024)
            db.log_comm(con, job_id, kind, subject, channel="webhook",
                        recipient="webhook", status="sent")
            delivered = True
        except Exception as exc:  # noqa: BLE001 - alerting must never break a job flow
            db.log_comm(con, job_id, kind, subject, channel="webhook",
                        recipient="webhook", status=("failed: " + str(exc))[:140])
    if email_to:
        if _smtp_configured():
            try:
                _send_email(email_to, subject, body)
                db.log_comm(con, job_id, kind, subject, channel="email",
                            recipient=email_to, status="sent")
                delivered = True
            except Exception as exc:  # noqa: BLE001
                db.log_comm(con, job_id, kind, subject, channel="email",
                            recipient=email_to, status=("failed: " + str(exc))[:140])
        else:
            db.log_comm(con, job_id, kind, subject, channel="email",
                        recipient=email_to, status="not configured")
    if not hook and not email_to:
        db.log_comm(con, job_id, kind, subject, channel="", recipient="",
                    status="not configured")
    return delivered


def _email_ready(job):
    """Email the owner that their Pulse Check is ready. True when the email went."""
    notify(job["id"], "assessment-ready", "Your Pulse Check is ready",
           "Hi " + _first_name(job["name"] or "there") + ",\n\n"
           "Good news, your Pulse Check is ready to read here:\n"
           + base_url() + url_for("status_report", token=job["token"]) + "\n\n"
           "It says in plain words what's most likely wrong, whether the van is safe "
           "to use, and what I'd suggest doing next.\n\n"
           + _brief_promise(job) + "\n\n"
           "Thanks for choosing VanPulse.\n\nWarm regards,\nBen\nVanPulse",
           email_to=job["email"] or None)
    return any(c["kind"] == "assessment-ready" and c["channel"] == "email" and c["status"] == "sent"
               for c in db.comms(con, job["id"]))


def notify_ben(job, kind, subject, body):
    to = os.environ.get("BEN_NOTIFY_EMAIL", "").strip() or EMAIL
    return notify(job["id"], kind, subject, body, email_to=to or None)


def au_sms_number(value):
    """Normalise an AU mobile to +61... for sms: links; '' if unusable."""
    raw = re.sub(r"[^0-9+]", "", value or "")
    if raw.startswith("+"):
        digits = re.sub(r"\D", "", raw[1:])
        return "+" + digits if len(digits) >= 8 else ""
    digits = re.sub(r"\D", "", raw)
    if digits.startswith("04") and len(digits) == 10:
        return "+61" + digits[1:]
    if digits.startswith("61") and len(digits) == 11:
        return "+" + digits
    return digits if len(digits) >= 8 else ""


def sms_href(number, body):
    num = au_sms_number(number)
    if not num:
        return ""
    return "sms:" + num + "?&body=" + urllib.parse.quote(body or "", safe="")


def _texted_state(rows, prefix):
    for c in rows:
        if c["kind"] == "texted" and c["message"].startswith(prefix):
            return "Text sent marked" in c["message"]
    return False


def _parse_job_message(msg):
    """Shared job-thread messages are stored as
    'admin::<text>' / 'owner::<text>' / 'repairer:<id>::<text>'."""
    if "::" not in (msg or ""):
        return None
    head, body = msg.split("::", 1)
    body = body.strip()
    if head == "admin":
        return ("admin", "", body)
    if head == "owner":
        return ("owner", "", body)
    if head.startswith("repairer:"):
        return ("repairer", head.split(":", 1)[1], body)
    return None


# ---------------------------------------------------------------- notices
# When a job reaches a step where someone has to act, that person gets a
# notice in their Messages inbox (once per step). Stored in comms as
# kind='notice', recipient=<account key>, channel=<step key>, message='href::text'.

def _post_notice(job_id, to, step, text, href):
    if con.execute("SELECT 1 FROM comms WHERE job_id = ? AND kind = 'notice'"
                   " AND recipient = ? AND channel = ?", (job_id, to, step)).fetchone():
        return
    job = db.get(con, job_id)
    text = _svc(text, job)
    nid = _orig_log_comm(con, job_id, "notice", href + "::" + text, channel=step, recipient=to)
    subject = TEXT_WORTHY["owner" if to == "owner" else "repairer"].get(step.split(":")[0]) if to != "admin" else None
    subject = _svc(subject, job)
    if subject:
        con.execute("INSERT OR IGNORE INTO texts (notice_id) VALUES (?)", (nid,))
        con.commit()
        if step != "report":  # publishing already emails it
            _email_notice(job_id, to, subject, text, href)


# Notices that can't wait for someone to open their inbox: these are emailed too,
# and put in Concierge's "Needs your attention" as a text to send. {step: email subject}
TEXT_WORTHY = {
    "repairer": {"brief": "New repair brief", "booked": "You've been booked", "cancelled": "Booking cancelled",
                 "move": "Booking change to answer", "moved": "Booking moved",
                 "movekept": "Booking time stays the same", "moveoff": "Booking time stays the same",
                 "remind": "A repair brief is waiting for you", "lost": "Your estimate wasn't chosen",
                 "tomorrow": "You have a booking tomorrow", "priceok": "New price agreed",
                 "paid": "Job finished and paid"},
    "owner": {"quote": "You have an estimate for your van", "location": "Where will your van be?",
              "cancelled": "Your booking was cancelled", "move": "Booking change to answer",
              "moved": "Booking moved", "movekept": "Booking time stays the same",
              "moveoff": "Booking time stays the same", "tomorrow": "Your booking is tomorrow",
              "report": "Your Pulse Check is ready", "answer": "An estimate is waiting for you",
              "price": "Your repairer has a new price", "confirm": "Your repairer has finished",
              "pay": "Your job is finished", "paid": "Your job is paid"}}


def _email_notice(job_id, to, subject, text, href):
    """Email an inbox notice to the person it's for. Does nothing until email is set up."""
    if not _smtp_configured():
        return
    if to == "owner":
        job = db.get(con, job_id)
        email, who, name = job["email"], _first_name(job["name"] or ""), "Ben"
    else:
        rep = db.get_repairer(con, to.split(":", 1)[1])
        email, who, name = rep["email"], rep["business"] or rep["name"], "VanPulse"
    if not email:
        return
    try:
        _send_email(email, subject, f"Hi {who or 'there'},\n\n{text}\n\n{base_url()}{href}\n\nThanks,\n{name}\nVanPulse")
        status = "sent"
    except Exception as exc:  # noqa: BLE001 - never break a job over an email
        status = ("failed: " + str(exc))[:140]
    _orig_log_comm(con, job_id, "notice-email", subject, channel="email", recipient=to, status=status)


def _brief_text(job, ref):
    """The text that goes with a repair brief, with this repairer's own link."""
    if _is_service(job):
        return ("Hi " + (ref["repairer_business"] or ref["repairer_name"] or "there")
                + ", Ben from VanPulse here. I have a " + job["category"].lower() + " for you to price: "
                + (job["van"] or "caravan") + ((" in " + _with_state(job["suburb"])) if job["suburb"] else "") + ".\n\n"
                "What the owner needs is all here: " + brief_url(ref) + "\n\n"
                "Send your estimate from that page, or pass if it's not for you.\n\nThanks, Ben")
    return ("Hi " + (ref["repairer_business"] or ref["repairer_name"] or "there")
            + ", Ben from VanPulse here. I have a repair job for you to price: " + (job["van"] or "caravan")
            + ((" in " + _with_state(job["suburb"])) if job["suburb"] else "") + ".\n\n"
            "The likely fault, parts and price band are all here: " + brief_url(ref) + "\n\n"
            "Send your estimate from that page, or pass if it's not for you.\n\nThanks, Ben")


def _owner_ready_text(job):
    """The text that tells an owner their Pulse Check is ready."""
    return ("Hi " + ((job["name"] or "there").split() or ["there"])[0] + ", it's Ben from VanPulse. Good news, your "
            "Pulse Check is ready: " + base_url() + url_for("status_report", token=job["token"])
            + "\n\nIt says in plain words what's most likely wrong, whether the van is safe to use, "
            "and what to do next.\n\n" + _brief_promise(job) + "\n\nBen")


def _texts_due(job_id=None):
    """Notices still worth a text from Concierge's phone, oldest first. One drops off
    by itself once it no longer matters, such as a quote after the owner has booked."""
    since = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=14)).isoformat()
    rows = con.execute("SELECT c.* FROM texts t JOIN comms c ON c.id = t.notice_id"
                       " WHERE t.done_at = '' AND c.created_at > ?" + (" AND c.job_id = ?" if job_id else "")
                       + " ORDER BY c.id", (since, job_id) if job_id else (since,)).fetchall()
    latest = {}
    for c in rows:
        kind, _, rest = c["channel"].partition(":")
        about = rest.split(":")[0] if kind in ("quote", "answer") else ""
        same = {"remind": "brief", "answer": "quote", "pay": "confirm"}.get(kind, kind)
        latest[(c["job_id"], c["recipient"], "move" if kind.startswith("move") else same, about)] = c
    out = []
    for c in sorted(latest.values(), key=lambda c: c["id"]):
        job = db.get(con, c["job_id"])
        if not job or job["status"] == "closed":
            continue
        kind, _, rest = c["channel"].partition(":")
        refs = db.referrals(con, job["id"])
        taken = next((r for r in refs if r["status"] in ("booked", "done")), None)
        rid = c["recipient"].split(":", 1)[1] if c["recipient"] != "owner" else ""
        ref = (next((r for r in refs if r["repairer_id"] == rid), None) if rid
               else next((r for r in refs if r["repairer_id"] == rest.split(":")[0]), None)
               if kind in ("quote", "answer") else taken)
        if kind == "report" and job["status"] == "sent" and not taken and not any(r["status"] == "quoted" for r in refs):
            first = _first_name(job["name"] or "") or "the owner"
            out.append({"kind": kind, "who": first, "why": f"The Pulse Check for {_van_words(job, 'admin')} is ready to read.",
                        "job_id": job["id"], "rid": "",
                        "contact": {"sms": sms_href(job["phone"], _owner_ready_text(job)) if job["phone"] else "",
                                    "phone": job["phone"], "job_id": job["id"], "audience": "owner", "notice": c["id"]}})
        if not ref:
            continue
        cancelled, done = _booking_cancelled(ref), ref["status"] == "done" or ref["repairer_done_at"]
        live = ref["status"] == "booked" and not done and not cancelled
        biz, van = ref["repairer_business"] or ref["repairer_name"], _van_words(job, "admin")
        appt = db.get_appointment(con, ref["appointment_id"]) if ref["appointment_id"] else None
        ok, why = {
            "brief": (ref["status"] == "sent" and not taken, f"Brief for {van}."),
            "quote": (ref["status"] == "quoted" and not taken, f"{biz} sent an estimate for {van}."),
            "booked": (live, f"Booked in for {van}."),
            "cancelled": (cancelled, f"The booking for {van} was cancelled."),
            "move": (live and ref["move_at"] == rest, f"Asked to change the booking for {van}."),
            "moved": (live, f"The booking for {van} has moved."),
            "movekept": (live, f"The booking for {van} stays as it was."),
            "moveoff": (live, f"The booking for {van} stays as it was."),
            "location": (live and not job["van_location"], f"{biz} needs to know where {van} will be."),
            "remind": (ref["status"] == "sent" and not taken, f"They haven't answered the brief for {van}."),
            "answer": (ref["status"] == "quoted" and not taken, f"{biz}'s estimate for {van} is still waiting on an answer."),
            "lost": (ref["status"] == "declined", f"Their estimate for {van} wasn't chosen."),
            "price": (live and ref["check_state"] == "asked" and ref["check_at"] == rest,
                      f"{biz} is waiting on a yes to a new price for {van}."),
            "priceok": (live and ref["check_state"] == "ok", f"The new price for {van} was agreed."),
            "confirm": (ref["status"] == "booked" and ref["repairer_done_at"] and not cancelled,
                        f"{biz} has finished {van}."),
            # An owner who confirmed it themselves already knows it's finished.
            "pay": (ref["status"] == "done" and not ref["paid_at"] and not con.execute(
                "SELECT 1 FROM comms WHERE job_id = ? AND kind = 'notice' AND channel = ?",
                (job["id"], "confirm:" + ref["repairer_id"])).fetchone(), f"{van} is finished and ready to pay."),
            "paid": (bool(ref["paid_at"]), f"{van} is finished and paid."),
            "tomorrow": (live and appt and appt["appt_date"] == rest.split(":")[-1]
                         and appt["appt_date"] > _repairer_now(ref["repairer_id"]).date().isoformat(),
                         f"{van} is booked with {biz} tomorrow."),
        }.get(kind, (False, ""))
        if not ok:
            continue
        href, _, body = c["message"].partition("::")
        who, phone = (biz, ref["repairer_phone"]) if rid else (_first_name(job["name"] or "") or "the owner", job["phone"])
        text = _brief_text(job, ref) if kind == "brief" else (
            f"Hi {who if who != 'the owner' else 'there'}, it's Ben from VanPulse. "
            + body.replace("Message Ben", "Message me") + f"\n\n{base_url()}{_new_path(href)}\n\nThanks, Ben")
        out.append({"kind": kind, "who": who, "why": why[:1].upper() + why[1:], "job_id": job["id"], "rid": rid,
                    "contact": {"sms": sms_href(phone, text) if phone else "", "phone": phone,
                                "job_id": job["id"], "audience": c["recipient"], "notice": c["id"]}})
    return out


def _remind_tomorrow():
    """Tell the owner and the repairer the day before a booking."""
    for a in con.execute("SELECT a.* , j.van AS van, j.token AS token, j.name AS oname, r.brief_token AS btok,"
                         " p.business AS business, p.name AS rname"
                         " FROM appointments a JOIN jobs j ON j.id = a.job_id JOIN repairers p ON p.id = a.repairer_id"
                         " JOIN referrals r ON r.appointment_id = a.id AND r.status = 'booked'"
                         " WHERE a.status = 'scheduled' AND a.appt_date >= ?",
                         (datetime.date.today().isoformat(),)).fetchall():
        tomorrow = (_repairer_now(a["repairer_id"]).date() + datetime.timedelta(days=1)).isoformat()
        if a["appt_date"] == tomorrow:
            v = _appt_view(a)
            _post_notice(a["job_id"], "owner", f"tomorrow:{a['id']}:{tomorrow}",
                         f"Reminder: your {a['van'] or 'van'} is booked with {a['business'] or a['rname']} tomorrow,"
                         f" {v['slot_label']}.", "/owner/jobs/" + a["token"])
            _post_notice(a["job_id"], "repairer:" + a["repairer_id"], f"tomorrow:{a['id']}:{tomorrow}",
                         f"Reminder: you're booked with {_first_name(a['oname'] or '') or 'the owner'} for the"
                         f" {a['van'] or 'van'} tomorrow, {v['slot_label']}.", "/repairer/jobs/" + a["btok"])


# How long people have to answer. We remind them once, then the brief or estimate
# closes by itself so the job never sits still.
BRIEF_REMIND_HOURS, BRIEF_DAYS = 24, 3
ESTIMATE_REMIND_HOURS, ESTIMATE_DAYS = 72, 7


def _answer_by(ref):
    """When a brief or an estimate closes if nobody answers it, in UTC."""
    quoted = ref["status"] == "quoted"
    start = _ts(ref["quoted_at"] if quoted else "") or _ts(ref["sent_at"])
    hours, remind = (ESTIMATE_DAYS * 24, ESTIMATE_REMIND_HOURS) if quoted else (BRIEF_DAYS * 24, BRIEF_REMIND_HOURS)
    if not start:
        return None
    end, nudged = start + datetime.timedelta(hours=hours), _ts(ref["nudged_at"])
    # Always a fair gap after the reminder, however late that went out.
    return max(end, nudged + datetime.timedelta(hours=hours - remind)) if nudged else end


def _close_referral(job_id, ref, outcome, words):
    """End one repairer's part in a job: their offered time is freed and they're told."""
    db.update_referral(con, ref["id"], "declined", outcome)
    for a in db.appointments_for_job(con, job_id):
        if a["repairer_id"] == ref["repairer_id"] and a["status"] == "proposed":
            db.update_appointment(con, a["id"], status="cancelled")
    db.log_comm(con, job_id, "referral", "repairer:" + ref["repairer_id"] + ": " + words, channel="system")
    _sync_notices(job_id)


def _chase_answers(now=None):
    """Remind repairers about briefs and owners about estimates, then close the
    ones nobody answered. Nothing closes without a reminder first."""
    now = now or datetime.datetime.now(datetime.timezone.utc)
    for r in con.execute("SELECT r.*, j.van AS van, j.name AS oname, j.token AS token, p.business AS business, p.name AS rname"
                         " FROM referrals r JOIN jobs j ON j.id = r.job_id JOIN repairers p ON p.id = r.repairer_id"
                         " WHERE r.status IN ('sent', 'quoted') AND j.status != 'closed' AND NOT EXISTS"
                         " (SELECT 1 FROM referrals x WHERE x.job_id = r.job_id AND x.status IN ('booked', 'done'))").fetchall():
        quoted, biz, van = r["status"] == "quoted", r["business"] or r["rname"], r["van"] or "van"
        start = _ts(r["quoted_at"] if quoted else "") or _ts(r["sent_at"])
        if not start:
            continue
        if not r["nudged_at"]:
            if now < start + datetime.timedelta(hours=ESTIMATE_REMIND_HOURS if quoted else BRIEF_REMIND_HOURS):
                continue
            stamp = now.isoformat(timespec="seconds")
            db.update_referral(con, r["id"], r["status"], r["outcome"], nudged_at=stamp)
            by = _answer_by(dict(r, nudged_at=stamp)).astimezone(_tz(DEFAULT_TZ))
            day = f"{by:%A} {by.day} {by:%B}"
            if quoted:
                _post_notice(r["job_id"], "owner", f"answer:{r['repairer_id']}:{stamp}",
                             f"{biz}'s estimate of {_money_cents(_quote_amount(r)) or 'the job'} for your {van} closes on {day}."
                             " Book it or say no before then.", f"/owner/jobs/{r['token']}#quote-{r['id']}")
            else:
                _post_notice(r["job_id"], "repairer:" + r["repairer_id"], "remind:" + stamp,
                             f"{_first_name(r['oname'] or '') or 'The owner'}'s {van} is still waiting on you."
                             f" Send your estimate or pass before {day}, when the brief closes.", "/repairer/jobs/" + r["brief_token"])
        elif now >= _answer_by(r):
            if quoted:
                _close_referral(r["job_id"], r, "Ran out: the owner didn't answer in time",
                                f"the estimate from {biz} closed because the owner didn't answer in time.")
            else:
                _close_referral(r["job_id"], r, "No reply in time", f"{biz} didn't reply in time, so their brief closed.")


def _closed_why(ref):
    """Why one repairer's part ended: lost, refused, ranout, noreply or passed."""
    said = ref["outcome"] or ""
    return next((k for k, w in (("lost", "Not selected"), ("refused", "Owner said no"), ("ranout", "Ran out"),
                                ("noreply", "No reply")) if said.startswith(w)), "passed")


def _none_left(refs):
    """What to tell Concierge once every repairer sent the brief is out."""
    why = {_closed_why(r) for r in refs}
    if "ranout" in why:
        return "The owner didn't answer in time. Check they still want the job, then pick someone else."
    if "refused" in why:
        return "The owner said no to the estimate. Pick someone else."
    return "Nobody sent the brief so far can take it. Pick someone else."


def _sync_notices(job_id):
    job = db.get(con, job_id)
    if not job or not job["paid"]:
        return
    job = dict(job)
    van = job["van"] or "van"
    owner = _first_name(job["name"] or "") or "The owner"
    where = (job["suburb"] or "").strip()
    owner_url = "/owner/jobs/" + job["token"]
    admin_url = "/concierge/jobs/" + job_id
    if job["status"] in ("new", "building") and not job["report_ready"]:
        _post_notice(job_id, "admin", "build",
                     f"New Pulse Check to build: {job['name'] or 'an owner'}'s {van}. Answer due within 24 hours.",
                     admin_url + "#pulse-check")
    if job["status"] == "ready":
        _post_notice(job_id, "admin", "send",
                     f"{job['name'] or 'The owner'}'s Pulse Check is built. Send it to them.", admin_url + "#pulse-check")
    refs_all = db.referrals(con, job_id)
    if _is_service(job) and job["status"] == "sent" and not refs_all:
        _post_notice(job_id, "admin", "service",
                     f"New service request: {job['name'] or 'an owner'}'s {van}. Pick repairers to send an estimate.",
                     admin_url + "#repairer")
    if job["report_ready"] and job["status"] == "sent" \
            and not any(x["status"] in ("booked", "done") for x in refs_all):
        _post_notice(job_id, "owner", "report",
                     f"Your Pulse Check for the {van} is ready. Have a read.", owner_url + "/report")
    for r in refs_all:
        r = dict(r)
        rid, rkey = r["repairer_id"], "repairer:" + r["repairer_id"]
        rep_url = "/repairer/jobs/" + r["brief_token"]
        biz = r["repairer_business"] or r["repairer_name"] or "Your repairer"
        st = r["status"]
        amount = _money_cents(_job_price(r)) or ""
        if st == "sent":
            _post_notice(job_id, rkey, "brief",
                         f"New repair brief: {owner}'s {van}{' in ' + _with_state(where) if where else ''}."
                         " Send an estimate, or pass.", rep_url)
        elif st == "quoted":
            _post_notice(job_id, "owner", f"quote:{rid}:{amount}",
                         f"{biz} estimated {amount or 'for the job'} for your {van}. Review it and book.",
                         owner_url + "#quote-" + r["id"])
        elif st == "booked" and _booking_cancelled(r):
            refused = r["cancelled_by"] == "price"
            callout = _money_cents(r["callout_cents"]) if r["callout_cents"] else ""
            _post_notice(job_id, rkey, f"cancelled:{r['appointment_id']}",
                         (f"{owner} said no to the new price for the {van}, so the job won't go ahead. "
                          + (f"You can charge your {callout} call-out fee. " if callout else "There's nothing to charge them. ")
                          if refused else f"The booking for {owner}'s {van} was cancelled. ") + _cancel_fee_note(r), rep_url)
            if refused:
                _post_notice(job_id, "owner", f"noprice:{r['appointment_id']}",
                             f"You said no to {biz}'s new price, so the job won't go ahead. "
                             + (f"Please pay them their {callout} call-out fee." if callout else "You owe them nothing.")
                             + " Message Ben if you need help.", owner_url)
            else:
                _post_notice(job_id, "owner", f"cancelled:{r['appointment_id']}",
                             f"Your booking with {biz} was cancelled. Message Ben if you need help.", owner_url)
        elif st == "booked":
            v = _quote_view(r)
            when = f" on {v['date_label']}, {v['slot_label']}" if v.get("proposed_date") else ""
            if not r.get("repairer_done_at"):
                _post_notice(job_id, rkey, f"booked:{r['appointment_id'] or ''}",
                             f"{owner} booked you for the {van}{when}.", rep_url)
            w = _where_view(job, r, "owner")
            if w and w["mode"] == "mobile" and not w["set"] and w["editable"]:
                _post_notice(job_id, "owner", f"location:{rid}",
                             f"Tell {biz} where your van will be for the visit.", owner_url + "#van-location")
            was, new = _money_cents(_quote_amount(r)), _money_cents(r["new_price_cents"])
            if r["check_state"] == "asked":
                _post_notice(job_id, "owner", "price:" + r["check_at"],
                             f"{biz} has looked at your {van}. The price is now {new}, not {was}."
                             " They need your yes or no before they start.", owner_url + "#price-change")
            elif r["check_state"] == "less":
                _post_notice(job_id, "owner", "lower:" + r["check_at"],
                             f"Good news, {biz} has dropped the price for your {van} from {was} to {new}.", owner_url)
            elif r["check_state"] == "ok" and not r.get("repairer_done_at"):
                _post_notice(job_id, rkey, "priceok:" + r["check_at"],
                             f"{owner} said yes to {new} for the {van}. You can start.", rep_url)
            if r.get("repairer_done_at") and not r.get("owner_done_at"):
                _post_notice(job_id, "owner", f"confirm:{rid}",
                             f"{biz} has marked the repair done. Check it and confirm.", owner_url + "#quote")
            if r.get("owner_done_at") and not r.get("repairer_done_at"):
                _post_notice(job_id, rkey, "markdone",
                             f"{owner} has confirmed the repair is done. Mark the job completed to finish it.",
                             rep_url + "#finish-job")
            if r.get("review_at"):
                who = owner if r.get("review_by") == "owner" else biz
                _post_notice(job_id, "admin", f"review:{r['review_at']}",
                             f"{who} asked you to review the {van} job.", admin_url + "#repairer")
        elif st == "done" and not r.get("paid_at"):
            _post_notice(job_id, "owner", f"pay:{rid}",
                         f"The repair is complete. Please pay {biz}{' ' + amount if amount else ''} directly.",
                         owner_url + "#quote")
            _post_notice(job_id, rkey, "getpaid",
                         f"The job on {owner}'s {van} is complete. Mark it paid once"
                         f" {'the ' + amount if amount else 'the money'} arrives.", rep_url + "#finish-job")
        elif st == "done" and r["receipt_no"]:
            _post_notice(job_id, "owner", f"paid:{rid}",
                         f"{biz} has your {amount + ' ' if amount else ''}payment for the {van}. Receipt {r['receipt_no']}."
                         " How did they go? It takes a second to rate them.", owner_url + "#rate")
            _post_notice(job_id, rkey, "paid",
                         f"{owner}'s {van} is finished and paid{': ' + amount if amount else ''}, receipt {r['receipt_no']}."
                         " Thanks for doing this job.", rep_url)
        elif st == "declined" and _closed_why(r) != "passed":
            _post_notice(job_id, rkey, {"ranout": "ranout", "noreply": "noreply"}.get(_closed_why(r), "lost"),
                         {"lost": f"{owner} booked another repairer for the {van}. Thanks for your estimate.",
                          "refused": f"{owner} said no to your estimate for the {van}. Thanks for sending it.",
                          "ranout": f"{owner} didn't answer your estimate for the {van} in time, so it has closed.",
                          "noreply": f"The brief for {owner}'s {van} has closed, because we didn't hear from you in time."}
                         [_closed_why(r)], rep_url)


_orig_log_comm = db.log_comm


def _log_comm_tracked(con_, job_id, kind, *a, **kw):
    """db.log_comm, remembering which jobs changed so notices can be synced."""
    _orig_log_comm(con_, job_id, kind, *a, **kw)
    if kind not in ("notice", "message-read") and has_request_context():
        g.setdefault("notice_jobs", set()).add(job_id)


db.log_comm = _log_comm_tracked


@app.after_request
def _notices_after_change(response):
    for jid in g.pop("notice_jobs", set()) if has_request_context() else ():
        try:
            _sync_notices(jid)
        except Exception as e:  # never break a request over a notice
            app.logger.warning("notice sync failed for %s: %s", jid, e)
    return response


def _job_messages(job_id, repairer_names, owner_name="Owner", actor=None):
    """Thread messages for a job, oldest first, with sender labels.
    With actor, the notices addressed to that account are included too."""
    out = []
    for r in db.comms(con, job_id):
        if r["kind"] == "notice":
            if actor and r["recipient"] == actor[1]:
                href, _, body = (r["message"] or "").partition("::")
                out.append({"role": "notice", "rid": "", "body": body, "label": "VanPulse",
                            "href": _new_path(href), "when": pretty(r["created_at"]), "ts": r["created_at"]})
            continue
        if r["kind"] != "message":
            continue
        parsed = _parse_job_message(r["message"] or "")
        if not parsed:
            continue
        role, rid, body = parsed
        if role == "admin":
            label = ADMIN_NAME
        elif role == "repairer":
            label = repairer_names.get(rid, "Repairer")
        else:
            label = owner_name or "Owner"
        out.append({"role": role, "rid": rid, "body": body, "label": label,
                    "when": pretty(r["created_at"]), "ts": r["created_at"]})
    return list(reversed(out))


def _message_actor(local_only=False):
    """(role, key, repairer_id) for the signed-in account, or None.
    Bridges a Clerk identity into a local session like the decorators do."""
    if session.get("admin"):
        return ("admin", "admin", "")
    rid = session.get("repairer_id") or ""
    if rid:
        r = db.get_repairer(con, rid)
        if r and r["active"] and _repairer_approved(r):
            return ("repairer", "repairer:" + rid, rid)
        return None
    if session.get("owner"):
        return ("owner", "owner", "")
    if local_only:
        return None
    acct = _clerk_account_from_request()
    if not acct:
        return None
    session.permanent = True
    if acct["type"] == "Concierge":
        session["admin"] = True
        return ("admin", "admin", "")
    if acct["type"] == "Owner":
        session["owner"] = True
        session["owner_email"] = acct["email"]
        return ("owner", "owner", "")
    if acct["type"] == "Repairer" and acct.get("repairerId"):
        session["repairer_id"] = acct["repairerId"]
        return ("repairer", "repairer:" + acct["repairerId"], acct["repairerId"])
    return None


def _mark_messages_read(job_id, actor_key):
    if actor_key:
        g.pop("unread_counts", None)
        db.log_comm(con, job_id, "message-read", actor_key, channel="messages")


def _unread_counts(actor):
    """{job_id: unread messages and notices} for this account, in one pass and
    once per request: every page shows the total, so it has to stay quick."""
    role, key, rid = actor
    cache = g.setdefault("unread_counts", {})
    if actor in cache:
        return cache[actor]
    last = {r["job_id"]: r["ts"] for r in con.execute(
        "SELECT job_id, MAX(created_at) AS ts FROM comms"
        " WHERE kind = 'message-read' AND message = ? GROUP BY job_id", (key,))}
    counts = {}
    for c in con.execute("SELECT job_id, kind, message, created_at FROM comms"
                         " WHERE kind = 'message' OR (kind = 'notice' AND recipient = ?)", (key,)):
        seen = last.get(c["job_id"])
        if seen and (c["created_at"] or "") <= seen:
            continue
        if c["kind"] == "message":
            parsed = _parse_job_message(c["message"] or "")
            if not parsed or (parsed[0] == role and (role != "repairer" or parsed[1] == rid)):
                continue
        counts[c["job_id"]] = counts.get(c["job_id"], 0) + 1
    cache[actor] = counts
    return counts


def _unread_messages(job_id, actor):
    return _unread_counts(actor).get(job_id, 0)


def _attention():
    """Everything waiting on the signed-in account, most urgent first. The
    "Needs your attention" list shows these rows and the bell counts them, so
    the two always agree: add any new kind of task here and nowhere else.
    New messages are not tasks: they have the envelope and their own card."""
    if "attention" not in g:
        actor = _message_actor(local_only=True)
        if not actor:
            return []
        tasks = {"admin": _admin_tasks, "repairer": _repairer_tasks,
                 "owner": _owner_tasks}[actor[0]]()
        g.attention = sorted(tasks, key=lambda t: t["p"])
    return g.attention


def _task(p, title, text, href, btn, main=True, job_id="", contact=None, group=""):
    """group: what several of these are called together, e.g. "Pulse Checks to build"."""
    if job_id:
        job = db.get(con, job_id)
        title, text = _svc(title, job), _svc(text, job)
    return {"p": p, "title": title, "text": text, "href": href, "btn": btn,
            "main": main, "job_id": job_id, "contact": contact, "group": group}


def _task_groups(tasks):
    """The same tasks, gathered by kind, for the dashboard list. Kinds stay in
    order of their most urgent task, and a kind with one task is just its row."""
    kinds = {}
    for i, t in enumerate(tasks):
        kinds.setdefault(t["group"] or i, []).append(t)
    return [{"title": f"{len(k)} {k[0]['group']}", "key": k[0]["group"], "tasks": k,
             # Rows that all say the same thing don't repeat it under the heading.
             "same": len({t["title"] for t in k}) == 1} for k in kinds.values()]


def _unread_note():
    """The line on the dashboard's New messages card."""
    actor = _message_actor(local_only=True)
    jobs = [j for j in _scoped_jobs(actor) if _unread_messages(j["id"], actor)] if actor else []
    return ("About " + _van_words(jobs[0], actor[0]) + "." if len(jobs) == 1
            else f"Across {len(jobs)} jobs.")


app.jinja_env.globals.update(task_groups=_task_groups, unread_note=_unread_note)


def _van_words(job, audience):
    van = job["van"] or job["category"] or "the van"
    first = _first_name(job["name"] or "")
    return van if audience == "owner" or not first else f"{first}'s {van}"


def _admin_tasks():
    out = []
    refs_by = {}
    for r in con.execute("SELECT job_id, status, outcome, review_at, repairer_done_at, appointment_id, paid_at FROM referrals"):
        refs_by.setdefault(r["job_id"], []).append(r)
    finding = set()
    for j in db.listing(con, "all"):
        j = dict(j)
        rank = _concierge_rank(j, refs_by.get(j["id"], []))[0]
        link, who, van = url_for("admin_job", job_id=j["id"]), _first_name(j["name"] or "") or "the owner", _van_words(j, "admin")
        if rank == 1:
            out.append(_task(1, "Check a finished job", f"A repairer has asked you to review the work on {van}.", link + "#repairer", "Review", True, j["id"], group="finished jobs to check"))
        elif rank == 2:
            out.append(_task(2, f"Send {who} their Pulse Check", f"The one for {van} is built and ready.", link + "#pulse-check", "Send", True, j["id"],
                             {"sms": sms_href(j["phone"], _owner_ready_text(j)) if j["phone"] else "", "phone": j["phone"],
                              "job_id": j["id"], "audience": "owner"}, group="Pulse Checks to send"))
        elif rank == 3:
            started = j["status"] == "building"
            out.append(_task(3, f"{'Finish' if started else 'Build'} {who}'s Pulse Check",
                             f"{j['van'] or 'Van not given'}. Answer due within 24 hours.",
                             link + "#pulse-check", "Finish" if started else "Build", True, j["id"], group="Pulse Checks to build"))
        elif rank == 4:
            finding.add(j["id"])
            passed = bool(refs_by.get(j["id"]))
            sent = _days_since(j["sent_at"]) if j["sent_at"] else ""
            if _is_service(j) and not passed:
                out.append(_task(4, f"Find a repairer for {who}", f"{j['category']} for {j['van'] or 'their van'}. Pick who should send an estimate.",
                                 link + "#repairer", "Find", True, j["id"], group="jobs that need a repairer"))
                continue
            out.append(_task(4, f"Find {'another' if passed else 'a'} repairer for {who}",
                             (f"{j['van'] or 'The job'}. {_none_left(refs_by[j['id']])}" if passed
                              else f"{j['van'] or 'The van'} has no repairer yet." + (f" Pulse Check sent {sent}." if sent else "")),
                             link + "#repairer", "Find", True, j["id"], group="jobs that need a repairer"))
    for r in con.execute("SELECT id, name, business FROM repairers WHERE approval_status = 'pending' ORDER BY created_at"):
        out.append(_task(5, f"Approve {r['business'] or r['name'] or 'a new repairer'}",
                         "New repairer. Check their ABN and licences, then approve or decline.", url_for("repairer_admin") + "#rep-" + r["id"], "Review", group="repairers to approve"))
    for r in con.execute("SELECT id, name, business FROM repairers WHERE approval_status = 'approved' AND active = 1"
                         " AND abn != '' AND abn_checked_at = '' ORDER BY business, name"):
        out.append(_task(6, f"Check the ABN for {r['business'] or r['name']}",
                         "Look it up, then mark it as checked.", url_for("repairer_admin") + "#rep-" + r["id"], "Check", group="ABNs to check"))
    for r in con.execute("SELECT * FROM repairers WHERE welcome_due != ''"
                         " AND approval_status = 'approved' AND active = 1 ORDER BY business, name"):
        out.append(_task(4, f"Text {r['business'] or r['name']}", "You approved them. Let them know they can log in.",
                         url_for("repairer_admin") + "#rep-" + r["id"], "Open", True, "",
                         {"sms": sms_href(r["phone"], _welcome_text(r)) if r["phone"] else "", "phone": r["phone"],
                          "job_id": "", "audience": "welcome:" + r["id"]}, group="texts to send"))
    for w in _waiting_places():
        if w["covered"]:
            out.append(_task(6, f"Tell {w['n']} owner{'' if w['n'] == 1 else 's'} in {w['place']}",
                             "They asked to know when there's a repairer near them, and now there is.",
                             url_for("repairer_admin") + "#waiting", "Open", True, group="places now covered"))
    texts = _texts_due()
    for t in texts:
        out.append(_task(4, ("Text " if t["contact"]["sms"] else "Contact ") + t["who"], t["why"],
                         url_for("admin_job", job_id=t["job_id"]), "Open", True, t["job_id"], t["contact"], group="texts to send"))
    fu = db.followups(con)
    for j in fu["owners"]:
        if j["id"] in finding:  # already listed above
            continue
        first = _first_name(j["name"] or "")
        check_in = ("Hi " + (first or "there") + ", it's Ben from VanPulse just checking in. "
                    "How did you get on after your Pulse Check? Is the van sorted, "
                    "or has anything not matched what I described? Just reply here "
                    "and I'll happily take another look.\n\nThanks, Ben")
        last = _last_text(j["id"], "owner", j["sent_at"])
        out.append(_task(7, f"Ask {first or 'the owner'} how the repair went",
                         f"Pulse Check for {j['van'] or j['id']} sent {_days_since(j['sent_at'])}"
                         + (f", checked in {_days_since(last)}" if last else "") + ".",
                         url_for("admin_job", job_id=j["id"]), "Open", True, j["id"],
                         {"sms": sms_href(j["phone"], check_in) if j["phone"] else "",
                          "phone": j["phone"], "job_id": j["id"], "audience": "owner"}, group="owners to check in with"))
    for rid, f in _fee_summaries().items():
        if f["overdue"]:
            rep = db.get_repairer(con, rid)
            out.append(_task(8, "Overdue fees: " + ((rep["business"] or rep["name"]) if rep else "a repairer"),
                             f"{_money_cents(f['owed_cents'])} not paid on time. VanPulse has reminded them.",
                             url_for("repairer_admin") + "#rep-" + rid, "View", False, group="repairers with overdue fees"))
    return out


REPAIRER_GROUPS = {
    "Reply to a new brief": "new briefs to reply to",
    "Answer a booking change": "booking changes to answer", "Mark the job done": "jobs to mark done",
    "Check the price before you start": "prices to check",
    "Mark the job paid": "jobs to mark paid"}


def _repairer_tasks():
    rid = session.get("repairer_id")
    d = dict(db.get_repairer(con, rid))
    refs = [dict(x) for x in db.referrals_for_repairer(con, rid)]
    for r in refs:
        r["cta"] = _repairer_cta(r)
    out = []
    for r in _split_repairer_refs(refs)[0]:
        if not r["cta"][1]:
            continue
        q, st = _quote_view(r), r["status"]
        first = _first_name(r.get("owner_name") or "")
        who = (f"{first}'s " if first else "") + (r.get("van") or r["job_id"])
        link = url_for("repairer_job", token=r["brief_token"]) + _cta_spot(r) if r.get("brief_token") else url_for("repairer_briefs")
        if st == "sent":
            t = (2, "Reply to a new brief", who + (" in " + _with_state(r["suburb"]) if r.get("suburb") else "") + ". Send an estimate, or pass.", link, "Reply", True)
        elif st == "booked" and r["cta"][1] == "Reply":
            t = (1, "Answer a booking change", f"{first or 'The owner'} asked to move {r.get('van') or 'their booking'} to {_move_waiting(r, 'repairer')}.", link, "Reply", True)
        elif st == "booked" and r["cta"][1] == "Check price":
            t = (2, "Check the price before you start", who + (f", booked for {q['date_label']}" if q.get("date_label") else "") + ".", link, "Check", True)
        elif st == "booked":
            t = (6, "Mark the job done", who + (f", booked for {q['date_label']}" if q.get("date_label") else "") + ".", link, "Open", False)
        elif st == "done":
            t = (7, "Mark the job paid", f"{who} is done. Mark it paid once {q.get('amount_label') or 'the money'} arrives.", link, "Open", False)
        else:
            t = (3, r["cta"][1], who + ".", link, r["cta"][1], True)
        out.append(_task(*t, job_id=r["job_id"], group=REPAIRER_GROUPS.get(t[1], "")))
    fees = _fee_summaries().get(rid)
    if fees and fees["billed_unpaid"]:
        tz = d.get("timezone") or _tz_from_place(d.get("area") or "")
        day = _fee_day(fees["billed_unpaid"][0]["fee_billed_at"], tz)
        by = _short_date(day + datetime.timedelta(days=FEE_DUE_DAYS)) if day else ""
        amount, home = _money_cents(fees["owed_cents"]), url_for("repairer_dashboard") + "#fees"
        out.append(_task(0, "Pay your overdue VanPulse fees", f"{amount} was due by {by}. New briefs pause until it is paid.", home, "Pay")
                   if fees["overdue"] else
                   _task(5, "Pay your VanPulse fees", f"{amount} is due by {by}.", home, "Pay", False))
    if not d.get("hourly_rate"):
        out.append(_task(4, "Add your hourly rate", "Your estimates are worked out from it.", url_for("repairer_profile") + "#p-hourly", "Add"))
    if not d.get("callout_fee"):
        out.append(_task(4, "Add your call-out fee", "It shows on your estimates. Put 0 if you don't charge one.",
                         url_for("repairer_profile") + "#p-callout", "Add"))
    if d.get("service_type") not in SERVICE_TYPES:
        out.append(_task(4, "Choose mobile or workshop", "So owners know where the repair happens.", url_for("repairer_profile") + "#p-service", "Choose"))
    elif not d.get("workshop_address" if d["service_type"] == "Workshop" else "service_address"):
        out.append(_task(4, f"Add your {d['service_type'].lower() if d['service_type'] == 'Workshop' else 'service'} address", "So you're matched with jobs near you.", url_for("repairer_profile") + "#p-service", "Add"))
    if not d.get("payments"):
        out.append(_task(4, "Add how you take payment", "Tick at least one type, so owners know how to pay you.", url_for("repairer_profile") + "#p-payments", "Add"))
    docs = _license_docs(rid)
    gone = {x["license_type"] for x in docs if x["status"] == "expired"}
    for cat in _categories_unlicensed((d.get("categories") or "").split(", "), _current_licenses(docs)):
        if not gone & set(CATEGORY_LICENCES[cat]):
            out.append(_task(4, f"Upload {_licence_words(CATEGORY_LICENCES[cat])}",
                             f"You can't be sent {cat if cat[0].isdigit() else cat.lower()} jobs until it's on file.",
                             url_for("repairer_licences"), "Upload"))
    if any(x["status"] == "expired" for x in docs):
        out.append(_task(4, "Replace an expired licence", "Upload a current copy so you keep getting briefs.", url_for("repairer_licences"), "Upload"))
    if any(x["status"] == "expiring" for x in docs):
        out.append(_task(7, "Renew a licence soon", "One expires within 30 days.", url_for("repairer_licences"), "Check", False))
    return out


def _owner_tasks():
    out = []
    for j in _scoped_jobs(("owner", "owner", "")):
        refs = [dict(r) for r in db.referrals(con, j["id"])]
        van = j["van"] or j["category"] or "your van"
        link = url_for("status", token=j["token"])
        add = lambda p, title, text, href, btn, main=True, group="": out.append(_task(p, title, text, href, btn, main, j["id"], group=group))
        if not j["paid"] and j["status"] != "closed":
            add(1, "Pay for your Pulse Check", f"For {van}. "
                + ("It's ready to read." if j["report_ready"] else "Ben starts once payment is through."), link + "#payment", "Pay", group="Pulse Checks to pay for")
        b = next((r for r in refs if r["status"] in ("booked", "done")), None)
        if b and not _booking_cancelled(b):
            q = _quote_view(b)
            w = _where_view(j, b, "owner")
            if _move_waiting(b, "owner"):
                add(1, "Answer a booking change", f"{q['business']} asked to move {van} to {_move_waiting(b, 'owner')}.", link + "#booking-change", "Reply")
            if w and w["mode"] == "mobile" and not w["set"] and w["editable"]:
                add(2, f"Tell {q['business']} where your van is",
                    f"They are coming to {van}" + (f" on {q['date_label']}" if q.get("date_label") else "")
                    + ". Add the address or caravan park.", link + "#van-location", "Add")
            if b["status"] == "booked" and b["check_state"] == "asked":
                add(0, "Answer a new price", f"{q['business']} needs {_money_cents(b['new_price_cents'])} for {van}, not {q['amount_label']}. "
                    "They're waiting on you before they start.", link + "#price-change", "Answer")
            if _can_rate(b):
                add(6, f"Rate {q['business']}", f"How did they go with {van}?", link + "#rate", "Rate", False)
            if b["status"] == "booked" and b["repairer_done_at"] and not b["owner_done_at"]:
                add(2, "Confirm the repair is done", f"{q['business']} has marked {van} as repaired. Check it and confirm.", link + "#quote", "Confirm")
            if b["status"] == "done" and not b["paid_at"]:
                add(4, f"Pay {q['business']}", f"{van} is repaired. Pay them {q.get('amount_label') or 'for the job'} directly. "
                    "This clears once they mark it paid.", link + "#quote", "Open")
        if not b:
            for r in refs:
                if r["status"] == "quoted":
                    q = _quote_view(r)
                    add(3, "Answer an estimate", f"{q['business']} estimated {q.get('amount_label') or 'for the job'} for {van}.", link + "#quote-" + r["id"], "Review", group="estimates to look at")
        if j["report_ready"] and not refs and j["status"] != "closed" and j["paid"]:
            add(5, "Read your Pulse Check", f"Your answer for {van} is ready.", url_for("status_report", token=j["token"]), "Read", False, group="Pulse Checks to read")
    return out


def _needs_you_count():
    """What the bell shows: exactly the rows in "Needs your attention"."""
    try:
        return len(_attention())
    except Exception as e:
        app.logger.warning("needs-you count failed: %s", e)
    return 0


def _unread_total():
    actor = _message_actor(local_only=True)
    if not actor:
        return 0
    return sum(_unread_messages(j["id"], actor) for j in _scoped_jobs(actor))


def _scoped_jobs(actor):
    """Jobs whose message thread this account may see."""
    role, _key, rid = actor
    if role == "admin":
        return db.listing(con)
    if role == "owner":
        if session.get("test_switch"):
            rows = con.execute(
                "SELECT * FROM jobs WHERE stopped = 0"
                " ORDER BY created_at DESC").fetchall()
        else:
            email = (session.get("owner_email") or "").strip().lower()
            if not email:
                return []
            rows = con.execute(
                "SELECT * FROM jobs WHERE lower(email) = ? AND stopped = 0"
                " ORDER BY created_at DESC", (email,)).fetchall()
        return [dict(r) for r in rows]
    if session.get("test_switch"):
        rows = con.execute(
            "SELECT DISTINCT j.* FROM jobs j JOIN referrals r ON r.job_id = j.id"
            " WHERE j.stopped = 0 ORDER BY j.created_at DESC").fetchall()
    else:
        rows = con.execute(
            "SELECT DISTINCT j.* FROM jobs j JOIN referrals r ON r.job_id = j.id"
            " WHERE r.repairer_id = ? ORDER BY j.created_at DESC", (rid,)).fetchall()
    return [dict(r) for r in rows]


def _activity_items(rows, repairer_names, owner_name="Owner"):
    """Comms rows -> simple timeline items for the job page.

    Drops plumbing (notification delivery attempts, duplicate status
    transition logs), strips internal prefixes, and rewrites each event
    in plain words. Raw comms stay untouched in the database."""
    items = []
    for r in rows:
        kind, channel = r["kind"], r["channel"] or ""
        msg = (r["message"] or "").strip()
        # Bell notices and alert emails repeat events that have their own line.
        if kind in ("message-read", "notice") or r["status"] == "not configured":
            continue
        if channel in ("webhook", "email"):
            continue
        if kind == "status" and msg.startswith("Status "):
            continue
        tone, text, rid, actor = "note", msg, "", ""
        if kind == "message":
            parsed = _parse_job_message(msg)
            if not parsed:
                continue
            role, rid, body = parsed
            if role == "admin":
                tone, label, actor = "msg-admin", ADMIN_NAME, "admin"
            elif role == "repairer":
                tone, label = "msg-repairer", repairer_names.get(rid, "Repairer")
                actor = "repairer"
            else:
                tone, label, actor = "msg-owner", owner_name or "Owner", "owner"
            text = f"{label}: {body}"
        else:
            m = re.match(r"repairer:([^:]+):\s*(.*)$", msg, re.S)
            if m:
                rid, text = m.group(1), m.group(2).strip()
            elif msg.startswith("owner:"):
                text = msg[len("owner:"):].strip()
        who = repairer_names.get(rid, "Repairer") if rid else ""
        if kind == "message":
            pass
        elif text.startswith("Safety stop job created"):
            tone = "safety"
            detail = text.split(":", 1)[1].strip() if ":" in text else ""
            text = "Safety stop" + ((" · " + detail) if detail else "") + " (no charge)"
        elif kind == "intake":
            tone, actor = "intake", "owner"
            parts = [p.strip() for p in text.split("·") if p.strip()]
            if parts and parts[0].lower().startswith("intake received"):
                parts = parts[1:]
            text = "Owner's intake received" + ((" · " + " · ".join(parts)) if parts else "")
        elif kind == "assessment":
            tone, actor = "assessment", "admin"
            text = text.rstrip(".")
        elif kind == "payment":
            tone = "paid"
            text = re.sub(r"^Paid via Stripe.*", "Payment received", text).rstrip(".")
        elif kind == "texted":
            tone = "texted"
            actor = "repairer" if rid else "owner"
            not_sent = "not sent" in text.lower()
            if rid:
                text = f"{who} text marked not sent" if not_sent else f"{who} texted"
            else:
                text = "Owner text marked not sent" if not_sent else "Owner texted"
        elif kind == "referral":
            tone, actor = "repairer", "repairer"
            text = text.replace(" (covered by purchase agreement).", "")
            text = text.rstrip(".")
            if text.startswith("Repair brief sent to "):
                text = "Brief sent to " + text[len("Repair brief sent to "):]
            text = text.replace(" sent a quote: Quote $", " estimated $")
        elif kind == "photos":
            tone, actor = "owner", "owner"
            text = text.rstrip(".")
        elif kind == "appointment":
            tone, actor = "repairer", "admin"
            text = re.sub(r"^Appointment\b", "Booking", text).rstrip(".")
        elif kind == "counter":
            tone, actor = "repairer", "owner"
            text = text.rstrip(".")
        elif kind == "booking":
            tone = "repairer"
            if text.startswith("Owner "):
                actor = "owner"
            elif text.startswith("Concierge ") or "(by concierge)" in text:
                actor = "admin"
            else:
                actor = "repairer"
            text = text.rstrip(".")
        elif kind == "note":
            actor = "admin"
        elif kind == "status":
            tone = "closed"
            text = text.rstrip(".")
        if not text:
            continue
        if (tone == "repairer" and text.startswith("Brief sent to ") and items
                and items[-1]["text"] == text[len("Brief sent to "):] + " texted"):
            continue
        if (tone == "texted" and items
                and items[-1]["text"] == "Brief sent to " + text.removesuffix(" texted")):
            continue
        item = {"text": text, "when": pretty(r["created_at"]), "tone": tone, "actor": actor}
        if items and items[-1]["text"] == text:
            continue
        items.append(item)
    return items


def slug(name):
    return re.sub(r"[^A-Za-z0-9._-]", "_", name or "file")[:80]


def save_uploads(job_id, files, kind="photo"):
    """Photos only. kind "proof" is for a review, which repairers are never shown."""
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    saved = 0
    for item in files:
        if not item or not item.filename:
            continue
        if saved >= MAX_FILES:
            break
        ext = os.path.splitext(item.filename)[1].lower()
        mime = ALLOWED.get(ext)
        if not mime or mime.startswith("video/"):
            continue
        blob = item.read(MAX_FILE + 1)
        if not blob or len(blob) > MAX_FILE:
            continue
        name = secrets.token_hex(12) + ext
        path = os.path.join(UPLOAD_DIR, name)
        with open(path, "wb") as f:
            f.write(blob)
        db.add_upload(con, job_id, name, slug(item.filename), mime, len(blob), kind)
        saved += 1
    return saved


# ---------------------------------------------------------------- public

def _account_type():
    acct = _local_account()
    if acct:
        return acct["type"]
    clerk = _clerk_account_from_request()
    return clerk["type"] if clerk else None


def _home_for_type(atype):
    return {"Concierge": "dashboard", "Repairer": "repairer_dashboard",
            "Owner": "owner_dashboard"}.get(atype or "")


@app.get("/")
def index():
    endpoint = _home_for_type(_account_type())
    if endpoint:
        return redirect(url_for(endpoint))
    return render_template("index.html", price=price_of(PULSE_PRICE_CENTS), danger=DANGER)


@app.get("/start")
def start():
    atype = _account_type()
    if atype in ("Concierge", "Repairer"):
        return redirect(url_for(_home_for_type(atype)))
    return render_template("intake.html", danger=DANGER, categories=CATEGORIES,
                           csrf=csrf_token(), price=price_of(PULSE_PRICE_CENTS), makes=VAN_MAKES,
                           form={"need": "service"} if request.args.get("need") == "service" else {},
                           triage=_triage_by_category(), services=SERVICES, last_serviced=LAST_SERVICED,
                           wheels=WHEELS_A_SIDE)


@app.post("/start/area")
def start_area():
    """The form asks this near the start: are there repairers near the van?"""
    if not check_csrf():
        abort(400)
    return {"near": _repairers_near(clean(request.form.get("suburb"), 120),
                                    clean(request.form.get("postcode"), 10))}


@app.post("/start/waiting")
def start_waiting():
    """No repairer near them yet: keep their email, so Ben can tell them when there is."""
    if not check_csrf():
        abort(400, "Bad form token. Go back and try again.")
    email = clean(request.form.get("email"), 120)
    suburb = clean(request.form.get("suburb"), 120)
    postcode = areas.postcode_of(clean(request.form.get("postcode"), 10), suburb)
    suburb = re.sub(r"[\s,]*\b\d{4}$", "", suburb) if postcode else suburb
    ok = bool(re.fullmatch(r"[^@\s,]+@[^@\s,]+\.[^@\s,]+", email)) and bool(suburb or postcode)
    if ok:
        db.add_waiting(con, email, suburb, postcode)
    if request.form.get("inline"):
        return {"ok": ok}
    return render_template("not_yet.html", done=ok, email=email, suburb=suburb, postcode=postcode,
                           error="" if ok else "Check the email address.", csrf=csrf_token())


def _waiting_places():
    """The waiting list by place: who is waiting, and whether someone covers it now."""
    out = {}
    for w in db.waiting(con):
        p = out.setdefault((areas.plain(w["suburb"]), w["postcode"]), {
            "place": " ".join(x for x in (w["suburb"] and _with_state(w["suburb"]), w["postcode"]) if x),
            "covered": _repairers_near(w["suburb"], w["postcode"]) is True, "people": []})
        p["people"].append(w)
    esc = lambda t: urllib.parse.quote(t, safe="@,")
    for p in out.values():
        p["n"] = len(p["people"])
        p["ids"] = ",".join(str(w["id"]) for w in p["people"])
        # Bcc, so nobody sees anyone else's address.
        p["mail"] = ("mailto:?bcc=" + esc(",".join(w["email"] for w in p["people"]))
                     + "&subject=" + esc("There's a caravan repairer near you now") + "&body="
                     + esc("Hi,\n\nYou asked me to let you know when there's a caravan repairer near you. "
                           "There is now.\n\nIf the van still needs a look, you can get a Pulse Check here: "
                           + base_url() + url_for("start") + "\n\nThanks,\nBen\nVanPulse"))
    return sorted(out.values(), key=lambda p: (not p["covered"], -p["n"], p["place"]))


@app.post("/start")
def submit():
    atype = _account_type()
    if atype in ("Concierge", "Repairer"):
        return redirect(url_for(_home_for_type(atype)))
    if not check_csrf():
        abort(400, "Bad form token. Go back and try again.")

    safety = clean(request.form.get("safety"), 120)
    name = clean(request.form.get("name"), 80)
    phone = clean(request.form.get("phone"), 30)
    email = clean(request.form.get("email"), 120)
    suburb = clean(request.form.get("suburb"), 120)
    van_make, van_model, van_year = _van_parts(request.form)
    van = " ".join(x for x in (van_year, van_make, van_model) if x)
    category = clean(request.form.get("category"), 60)
    story = clean(request.form.get("story"), 1500)
    device = clean(request.form.get("device"), 120)
    postcode = areas.postcode_of(clean(request.form.get("postcode"), 10), suburb)
    suburb = re.sub(r"[\s,]*\b\d{4}$", "", suburb) if postcode else suburb
    agree = request.form.get("agree")
    service = request.form.get("need") == "service"
    if service:
        category = clean(request.form.get("service"), 60)
        category = category if category in SERVICES else ""
        story, device = clean(request.form.get("service_notes"), 1500), ""
    taps = {} if service else _triage_answers(request.form, category)
    safety = _triage_danger(category, taps) or safety

    if safety in DANGER:
        job_id, token = db.new_job(
            con, name=name, phone=phone, email=email, suburb=suburb, van=van,
            van_make=van_make, van_model=van_model, van_year=van_year,
            category=category, story=story, safety=safety, amount_cents=0, stopped=1,
            intake_json=json.dumps({"safety": safety, "name": name, "phone": phone,
                                    "email": email, "suburb": suburb, "van": van,
                                    "category": category, "device": device,
                                    "story": story, "triage": taps},
                                   ensure_ascii=False),
        )
        db.update(con, job_id, status="closed")
        db.log_comm(con, job_id, "intake",
                    "Safety stop job created (free, closed): " + safety,
                    channel="system")
        notify_ben(db.get(con, job_id), "safety-job",
                   "Safety job " + job_id + " closed, no charge",
                   "Danger answer at intake. No charge.\n"
                   + (name or "?") + " · " + (phone or "?") + " · " + (van or "?"))
        return redirect(url_for("stop", token=token))

    if _repairers_near(suburb, postcode) is False:
        return render_template("not_yet.html", done=False, email=email, suburb=suburb,
                               postcode=postcode, error="", csrf=csrf_token())

    problems = []
    if not name:
        problems.append("your name")
    if not phone:
        problems.append("a mobile number")
    if service and not category:
        problems.append("which service you need")
    if not service and not story:
        problems.append("what is happening")
    if not service and category not in CATEGORIES:
        problems.append("what is not working")
    if not suburb and not postcode:
        problems.append("where the van is")
    photos = [f for f in request.files.getlist("photos") if f and f.filename]
    if not agree:
        problems.append("a tick to say you agree")
    if problems:
        flash("Still needed: " + ", ".join(problems) + ".", "error")
        return render_template("intake.html", danger=DANGER, categories=CATEGORIES,
                               csrf=csrf_token(), price=price_of(PULSE_PRICE_CENTS), form=request.form,
                               makes=VAN_MAKES, triage=_triage_by_category(), services=SERVICES,
                               last_serviced=LAST_SERVICED, wheels=WHEELS_A_SIDE)

    intake = {
        "safety": safety, "name": name, "phone": phone, "email": email,
        "suburb": suburb, "van": van, "category": category, "device": device,
        "story": story, "triage": taps,
    }
    if postcode:
        intake["postcode"] = postcode
    intake["share_photos"] = True  # what they ticked says repairers can see them
    if service:
        for key, field, allowed in (("Last serviced", "last_serviced", LAST_SERVICED),
                                    ("Wheels on each side", "wheels", WHEELS_A_SIDE)):
            if request.form.get(field) in allowed and (field != "wheels" or "hassis" in category):
                intake[key] = request.form.get(field)
    price = 0 if service else PULSE_PRICE_CENTS
    job_id, token = db.new_job(
        con, name=name, phone=phone, email=email, suburb=suburb, van=van,
        van_make=van_make, van_model=van_model, van_year=van_year,
        category=category, story=story, safety=safety,
        amount_cents=price, paid=0 if price else 1,
        intake_json=json.dumps(intake, ensure_ascii=False),
    )
    if service:  # nothing to build or send first: it's ready for repairers
        db.update(con, job_id, status="sent")
    save_uploads(job_id, photos)
    db.log_comm(con, job_id, "intake",
                "Intake received · " + category + ((" · " + suburb) if suburb else ""),
                channel="system")
    notify_ben(db.get(con, job_id), "new-job",
               "New VanPulse " + ("service request " if service else "job ") + job_id + (" (not paid yet)" if price else ""),
               (name or "?") + " · " + (phone or "?") + "\n"
               + (category or "?") + ((" · " + suburb) if suburb else "") + "\n"
               + ((device + "\n") if device else "")
               + (story or "")[:300])
    _sync_notices(job_id)

    return redirect(url_for("thanks", token=token))


# The tap questions, shared by the owner's form, the server and the draft.
with open(os.path.join(TOOLS, "triage-questions.json"), encoding="utf-8") as _f:
    TRIAGE = {k: v for k, v in json.load(_f).items() if k != "_"}


def _asked(question, answers):
    """Whether a tap question is asked, given the answers so far. The same rule
    as asked() in report-assemble.js and the owner's form."""
    for cond in (question[3] if len(question) > 3 else "").split():
        qid, _, allowed = cond.partition(":")
        if answers.get(qid, "unsure") not in allowed.split(","):
            return False
    return True


def _triage_answers(form, category):
    """The tap answers for this kind of fault: {question id: answer id}.
    Anything that isn't one of our answers is dropped."""
    branch = BRANCH.get(category.lower(), "other")
    got = {}
    for q in TRIAGE.get(branch, []):
        if not _asked(q, got):
            continue
        val = form.get(f"q-{branch}-{q[0]}", "")
        if any(o.split("|")[0] == val for o in q[2]):
            got[q[0]] = val
    return got


def _triage_by_category():
    """For the owner's form: each category, its branch and its tap questions."""
    out = []
    for c in CATEGORIES:
        branch = BRANCH.get(c.lower(), "other")
        out.append({"category": c, "branch": branch, "questions": [
            {"id": q[0], "ask": q[1], "when": q[3] if len(q) > 3 else "",
             "options": [dict(zip(("id", "label", "flag"), (f[0], f[1], f[4] if len(f) > 4 else "")))
                         for f in (o.split("|") for o in q[2])]}
            for q in TRIAGE.get(branch, [])]})
    return out


def _triage_danger(category, taps):
    """The danger a tap answer names, such as smelling gas, or ""."""
    for q in TRIAGE.get(BRANCH.get(category.lower(), "other"), []):
        for o in q[2]:
            f = o.split("|")
            if taps.get(q[0]) == f[0] and len(f) > 4 and f[4].startswith("danger;"):
                return f[4].split(";", 1)[1]
    return ""


def _told(job):
    """What the owner told us, with their tap answers as plain questions and answers."""
    intake = json.loads(job["intake_json"] or "{}")
    taps = intake.pop("triage", None) or {}
    intake.pop("share_photos", None)
    for q in TRIAGE.get(BRANCH.get((job["category"] or "").lower(), "other"), []):
        for o in q[2]:
            if taps.get(q[0]) == o.split("|")[0]:
                intake[q[1]] = o.split("|")[1]
    return intake


@app.get("/thanks/<token>")
def thanks(token):
    job = db.by_token(con, token)
    if not job:
        abort(404)
    return render_template("thanks.html", job=job, money=money,
                           paid=bool(job["paid"]), service=_service_view(job),
                           price=price_of(0 if _is_service(job) else PULSE_PRICE_CENTS),
                           payment_url=os.environ.get("PAYMENT_URL", "").strip())


@app.get("/stop/<token>")
def stop(token):
    job = db.by_token(con, token)
    if not job:
        abort(404)
    return render_template("stop.html", job=job)


def job_progress(job, refs, audience, ref=None):
    out = _job_progress(job, refs, audience, ref)
    if _is_service(job):
        for s in out["stages"]:
            s["label"] = _svc(s["label"], job)
        out["title"], out["text"] = _svc(out["title"], job), _svc(out["text"], job)
        out["facts"] = [_svc(f, job) for f in out.get("facts") or []]
    return out


def _job_progress(job, refs, audience, ref=None):
    """One progress tracker for every job page. Same steps and look for each
    account; the labels and the current-step words are written for that
    account. Repairers see only their own part: brief to complete."""
    job = dict(job)
    refs = [dict(r) for r in refs]
    booked = next((r for r in refs if r["status"] in ("booked", "done")), None)
    biz = lambda r: (r.get("repairer_business") or r.get("repairer_name")
                     or (db.get_repairer(con, r["repairer_id"]) or {"business": "the repairer"})["business"])
    if audience == "repairer" and ref is not None:
        ref = dict(ref)
        st = ref["status"]
        mine = booked and booked["id"] == ref["id"]
        if st == "declined" or (booked and not mine):
            return {"stages": [], "title": "Nothing more for you to do",
                    "text": {"passed": "You passed on this job.",
                             "refused": "The owner said no to your estimate this time. Thanks for sending it.",
                             "ranout": "The owner didn't answer in time, so your estimate has closed.",
                             "noreply": "This brief closed because we didn't hear from you in time."}.get(
                                 _closed_why(ref) if st == "declined" else "",
                                 "The owner went with another repairer this time. Thanks for your estimate.")}
        # Each step's name is (once it's done, until then).
        steps = [(("Brief received", "Brief to come"), True),
                 (("Estimate sent", "Estimate to be sent"), st in ("quoted", "booked", "done")),
                 (("Booked", "To be booked"), st in ("booked", "done")),
                 (("Repaired", "To be repaired"), bool(ref.get("repairer_done_at")) or st == "done"),
                 (("Completed", "To be completed"), st == "done")]
        who = _first_name(job.get("name") or "") or "The owner"
        vd = _visit_date(ref)
        vlabel = (vd.strftime("%A ") + str(vd.day) + vd.strftime(" %B")) if vd else "the booked day"
        words = [None,
                 ("You've accepted this job. Send your estimate" if st == "accepted" else "You've got a new job brief",
                  f"Send {who} a price and a time below, or pass if it isn't for you."
                  + (f" It closes on {_short_day(_answer_by(ref).astimezone(_tz(DEFAULT_TZ)).date().isoformat())}."
                     if st == "sent" and _answer_by(ref) else "")),
                 (f"{who} is looking at your estimate", "We'll let you know as soon as they accept it."),
                 (f"You're booked in with {who}",
                  f"Waiting for {who} to answer your new price. Don't start until they say yes." if ref["check_state"] == "asked"
                  else "Look the van over and check the price before you start." if _check_due(ref)
                  else "Once the repair is finished, mark the job done below." if _visit_due(ref)
                  else "You can mark the job done from the booked day."),
                 (f"Waiting for {who} to confirm",
                  "You've marked it done. They'll check the repair and confirm.")]
    else:
        quoted = any(r["status"] == "quoted" for r in refs)
        sent = job["status"] == "sent" or bool(job.get("sent_at"))
        done = bool(booked) and booked["status"] == "done"
        repaired = bool(booked) and (bool(booked.get("repairer_done_at")) or done)
        owner = audience == "owner"
        steps = [(("Paid", "To be paid"), bool(job["paid"]) or not job["amount_cents"]),
                 (("Pulse Check built", "Pulse Check to be built"), _can_brief(job)),
                 (("Sent to owner", "To be sent to owner"), sent),
                 (("Brief sent", "Brief to be sent"), bool(refs)),
                 (("Estimate received", "Estimate to come"), quoted or bool(booked)),
                 (("Booked", "To be booked"), bool(booked)),
                 (("Repaired", "To be repaired"), repaired),
                 (("Completed", "To be completed"), done)]
        name = biz(booked) if booked else ""
        owner_first = _first_name(job.get("name") or "") or "The owner"
        if owner:
            words = [("Pay to get started", "Your photos are saved. Ben starts once payment is through."),
                     ("Ben is looking at it", "Your answer usually comes the same day."),
                     ("Your answer is nearly ready", "Ben is finishing it now."),
                     ("Read your answer", "When you are ready, Ben can send the job to a repairer for an estimate."),
                     ("Waiting for estimates", "Repairers are looking at the job now."),
                     ("Answer an estimate", "Review the estimate below."),
                     ("You're booked in with " + name, name + " will mark the job done once it's repaired."),
                     ("Is your van fixed?", name + " has marked the job done. Check the repair and confirm below.")]
            words[0] = ("Pay to get started", "Your answers are saved. Ben starts on your Pulse Check once payment is through.")
            words[1] = ("Ben is looking at your van", "You'll usually have your answer the same day.")
            words[2] = ("Your answer is nearly ready", "Ben is just finishing it.")
            words[3] = ("Your Pulse Check is ready", "Ben is sending your job to repairers near you, so they can send an estimate.")
            words[4] = ("Ben has sent your job to repairers", "You'll see their estimates here as soon as they come in.")
            words[5] = ("You've got an estimate", "Have a look below, then confirm the booking.")
        else:
            words = [("Waiting for payment", "Text the owner their payment link, or mark it paid if they paid another way."),
                     (f"Build {owner_first}'s Pulse Check", "Their answers are in. The draft saves as you build."),
                     (f"Send {owner_first} their Pulse Check", "It's published. Tap Send to owner below."),
                     (f"Find a repairer for {owner_first}", "Pick a repairer below and text them the brief."),
                     ("You're waiting on an estimate", "They get a reminder after a day, and the brief closes after 3."),
                     (f"{owner_first} is choosing an estimate", "Nothing for you to do until they accept one on their page."),
                     (f"{owner_first} is booked in with " + name, "Check the booking below, and chase if nothing happens after the date."),
                     (f"Waiting on {owner_first} to confirm", name + " has marked the repair done.")]
            if refs and all(r["status"] == "declined" for r in refs):
                words[4] = ("Send the brief to another repairer", _none_left(refs))
            elif any(r["status"] == "accepted" for r in refs):
                acc = next(r for r in refs if r["status"] == "accepted")
                words[4] = ("You're waiting on an estimate", biz(acc) + " can take the job and will send an estimate.")
            if booked and booked.get("check_state") == "asked":
                words[6] = (f"{owner_first} has a new price to answer", name + " won't start until they say yes. Give them a call if it's dragging on.")
            if booked and booked.get("review_at"):
                words[7] = ("Check the finished job", name + " has asked you to review the work. Read their note below, then close out the job.")
        if owner and refs and all(r["status"] == "declined" for r in refs):
            words[4] = ("Ben is finding you another repairer", "You'll see their estimate here as soon as it comes in.")
        if owner and booked and booked.get("check_state") == "asked":
            words[6] = (name + " has a new price", "Have a look below, then say yes or no.")
        if owner and _is_service(job):
            words[3] = ("Ben has your request", "He'll send it to repairers near you, so they can send an estimate.")
            words[7] = ("Is the service done?", name + " has marked the job done. Check it and confirm below.")
    now = next((i for i, (_, ok) in enumerate(steps) if not ok), len(steps))
    # Finished steps read in the past tense, steps still ahead in the future.
    # After a cancelled booking nothing more is coming, so those read "Not ...".
    focus0 = ref if (audience == "repairer" and ref is not None) else booked
    cancelled = bool(focus0) and focus0["status"] == "booked" and _booking_cancelled(focus0)

    def name_step(names, ok):
        if ok:
            return names[0]
        return "Not " + names[0].lower() if cancelled else names[1]

    stages = [{"label": name_step(names, ok), "state": "done" if i < now else ("now" if i == now else "")}
              for i, (names, ok) in enumerate(steps)]
    if len(steps) == 8:
        # Owner and Concierge see 5 steps; the 8 internal ones fold into them.
        # One that was paid for starts with the payment, a free one shows the brief going out.
        # Concierge's current step names the exact thing to do next.
        admin = audience == "admin"
        groups = [(("Paid", "To be paid"), [0]),
                  (("Pulse Check sent", "Pulse Check to come" if not admin else
                    "Pulse Check to be built" if now < 2 else "Pulse Check to be sent"), [1, 2]),
                  (("Brief sent", "Brief to be sent") if admin else ("Sent to repairers", "To go to repairers"), [3]),
                  (("Estimate received", "Brief to be sent" if admin and now == 3 and (job["amount_cents"] or _is_service(job))
                    else "Estimate to come"), [4]),
                  (("Booked", "To be booked"), [5]),
                  (("Repaired", "Repair to be confirmed" if repaired else "To be repaired"), [6, 7])]
        if _is_service(job):
            groups = [(("Request received", "Request received"), [0, 1, 2]), (groups[3][0], [3, 4])] + groups[4:]
        elif job["amount_cents"]:
            groups[2:4] = [(groups[3][0], [3, 4])]
        else:
            groups = groups[1:]
        stages = [{"label": name_step(names, max(ix) < now),
                   "state": "done" if max(ix) < now else ("now" if now in ix else "")}
                  for names, ix in groups]
    if now >= len(steps) and booked and not booked.get("paid_at"):
        amount = _money_cents(_job_price(booked)) or "for the job"
        payer = _first_name(job.get("name") or "") or "the owner"
        title, text = {
            "owner": ("Repair complete. Time to pay " + biz(booked),
                      f"Pay them {amount} directly. They'll mark it paid once the money arrives. If the van isn't fixed, message Ben first."),
            "repairer": ("Repair complete. Waiting to be paid",
                         f"Once {payer} has paid you {amount}, mark the job paid below."),
        }.get(audience, ("Waiting for payment",
                         f"The repair is complete. {biz(booked)} marks it paid once {payer} pays them."))
    elif now >= len(steps):
        title = "Job complete"
        text = {"owner": "Thanks for using VanPulse. We hope the van is running well.",
                "repairer": "Thanks for doing this job. It's all wrapped up."}.get(
                    audience, "Repaired, confirmed and paid. Nothing more for you to do.")
    else:
        title, text = words[now] or ("", "")
    if job.get("status") == "closed" and audience != "repairer":
        return {"stages": [], "title": "This job is closed",
                "text": ("There's nothing more you need to do. Message Ben any time if something changes."
                         if audience == "owner" else "There's nothing more to do on this job."),
                "facts": _progress_facts(job, refs, audience, None, biz)}
    if cancelled:
        other = (_first_name(job.get("name") or "") or "the owner") if audience == "repairer" else biz(focus0)
        title = "Your booking was cancelled" if audience != "admin" else "This booking was cancelled"
        text = f"The booking with {other} was cancelled, so there's nothing more to do."
        if focus0.get("cancelled_by") == "price":
            fee = _money_cents(focus0["callout_cents"]) if focus0["callout_cents"] else ""
            title = "The job isn't going ahead"
            text = {"owner": f"You said no to {other}'s new price. " + (f"Please pay their {fee} call-out fee." if fee else "You owe them nothing."),
                    "repairer": f"{other[:1].upper() + other[1:]} said no to the new price. "
                    + (f"You can charge your {fee} call-out fee." if fee else "There's nothing to charge them.")}.get(
                        audience, "The owner said no to the new price on the day."
                        + (f" {other} can charge their {fee} call-out fee." if fee else ""))
    focus = ref if (audience == "repairer" and ref is not None) else booked
    return {"stages": stages, "title": title, "text": text,
            "facts": _progress_facts(job, refs, audience, focus, biz)}


def _short_day(iso):
    try:
        d = datetime.date.fromisoformat((iso or "")[:10])
    except ValueError:
        return ""
    return d.strftime("%a ") + str(d.day) + d.strftime(" %b")


def _progress_facts(job, refs, audience, ref, biz):
    """The job's details as plain sentences, spoken to the account viewing it."""
    out = []
    you_owner, you_rep, admin = audience == "owner", audience == "repairer", audience == "admin"
    owner = _first_name(job.get("name") or "") or "the owner"
    if not ref and not you_rep:
        if refs and admin:
            passed = sum(1 for r in refs if r["status"] == "declined")
            out.append(f"You've sent {len(refs)} brief{'s' if len(refs) != 1 else ''}"
                       + (f" and {passed} passed" if passed else "") + ".")
        quotes = [r for r in refs if r["status"] == "quoted"]
        amts = [_quote_amount(r) for r in quotes if _quote_amount(r)]
        if quotes:
            n = f"{len(quotes)} estimate{'s' if len(quotes) != 1 else ''}"
            low = (", from " + _money_cents(min(amts))) if amts else ""
            out.append((f"You have {n}{low}." if you_owner else f"{owner} has {n}{low}."))
    if ref:
        cents = _job_price(ref)
        st = ref["status"]
        appt = None
        if ref.get("appointment_id"):
            appt = con.execute("SELECT * FROM appointments WHERE id = ?", (ref["appointment_id"],)).fetchone()
        when = ""
        if appt:
            when = _short_day(appt["appt_date"])
            if appt["start_time"]:
                when += ", " + _fmt_time(appt["start_time"]) + (
                    "\u2013" + _fmt_time(appt["end_time"]) if appt["end_time"] else "")
        elif ref.get("quote_date") and st == "quoted":
            when = _short_day(ref["quote_date"]) + (", " + _fmt_time(ref["quote_time"]) if ref.get("quote_time") else "")
        rep = biz(ref)
        if st == "quoted" and cents:
            out.append(f"You estimated {_money_cents(cents)}" + (f" for {when}." if when else ".") if you_rep
                       else f"{rep} estimated {_money_cents(cents)}" + (f" for {when}." if when else "."))
        elif st in ("booked", "done") and appt:
            cancelled = appt["status"] == "cancelled"
            price = f" for {_money_cents(cents)}" if cents else ""
            past = (st == "done" or bool(ref.get("repairer_done_at"))
                    or appt["appt_date"] < datetime.date.today().isoformat())
            if cancelled:
                out.append(f"It was booked for {when}" + (f", at {_money_cents(cents)}." if cents else "."))
            else:
                mode = _job_mode(ref)
                if mode == "mobile":
                    out.append(f"Your visit {'was' if past else 'will be'} {when}{price}." if you_rep else
                               f"{rep} {'came' if past else 'will come'} to your van {when}{price}." if you_owner else
                               f"{rep} {'visited' if past else 'will visit'} {owner}'s van {when}{price}.")
                elif mode == "workshop":
                    out.append(f"{owner} {'dropped' if past else 'will drop'} the van at your workshop {when}{price}." if you_rep else
                               (f"You dropped your van at {rep} {when}{price}." if past
                                else f"You'll drop your van at {rep} {when}{price}.") if you_owner else
                               f"{owner} {'dropped' if past else 'will drop'} the van at {rep} {when}{price}.")
                else:
                    out.append(f"The job {'was' if past else 'will be'} on {when}{price}." if you_rep else
                               f"Your booking with {rep} {'was' if past else 'will be'} on {when}{price}." if you_owner else
                               f"{owner}'s booking with {rep} {'was' if past else 'will be'} on {when}{price}.")
        if ref.get("review_at") and st != "done" and not admin:
            out.append(("You asked Ben to review it " if you_rep else
                        ("It went to Ben to review " if you_owner else "They asked you to review it "))
                       + _short_day(ref["review_at"]) + ".")
        if ref.get("paid_at"):
            out.append(("You paid " + rep if you_owner else (owner + " paid you" if you_rep else owner + " paid " + rep))
                       + (f" {_money_cents(cents)}" if cents else "") + " on " + _short_day(ref["paid_at"])
                       + (f", receipt {ref['receipt_no']}" if ref.get("receipt_no") else "") + ".")
        if not you_owner:
            fee = "Your VanPulse fee" if you_rep else "The VanPulse fee"
            if ref.get("fee_waived_at"):
                out.append(f"{fee} was credited.")
            elif ref.get("fee_credit"):
                out.append(f"{fee} was paid on {_short_day(ref['fee_paid_at'])}, and "
                           + ("has come off another fee as a credit." if ref["fee_credit"] == "used"
                              else "will come off the next bill as a credit."))
            elif ref.get("fee_covered_by"):
                out.append(f"{fee} was covered by a credit.")
            elif ref.get("fee_paid_at"):
                out.append(f"{fee} was paid on {_short_day(ref['fee_paid_at'])}.")
            elif ref.get("fee_billed_at"):
                billed = datetime.date.fromisoformat(ref["fee_billed_at"][:10])
                late = (datetime.date.today() - billed).days > FEE_OVERDUE_DAYS
                out.append(f"{fee} was billed on {_short_day(ref['fee_billed_at'])}"
                           + (" and is overdue." if late else "."))
            elif st in ("booked", "done"):
                due = _short_date(_next_invoice_day(datetime.datetime.now(_tz(DEFAULT_TZ)).date()))
                amount = _money_cents(_ref_fee(ref))
                out.append(f"{fee} of {amount} will go on the {due} invoice." if _fees_mode()
                           else f"{fee} is {amount}, not invoiced yet.")
    return out


def _van_location(job):
    try:
        loc = json.loads(job["van_location"] or "{}")
    except (ValueError, TypeError, KeyError, IndexError):
        loc = {}
    return loc if isinstance(loc, dict) else {}


def _maps_url(text="", lat="", lng=""):
    from urllib.parse import quote
    q = f"{lat},{lng}" if lat and lng else text
    return "https://www.google.com/maps/dir/?api=1&destination=" + quote(q) if q else ""


def _where_view(job, ref, audience):
    """Where the job happens, once it is booked: the owner's van (mobile) or
    the repairer's workshop. Only the booked repairer and the owner see it."""
    if not ref or ref["status"] not in ("booked", "done"):
        return None
    ref = dict(ref)
    if ref.get("appointment_id"):
        ap = con.execute("SELECT status FROM appointments WHERE id = ?", (ref["appointment_id"],)).fetchone()
        if ap and ap["status"] == "cancelled":
            return None
    mode = _job_mode(ref)
    rep = db.get_repairer(con, ref["repairer_id"])
    biz = (rep["business"] or rep["name"]) if rep else "the repairer"
    editable = ref["status"] == "booked" and not ref.get("repairer_done_at") and (
        _visit_date(ref) is None or _visit_date(ref) >= datetime.date.today())
    if mode == "workshop":
        addr = (rep["workshop_address"] if rep else "") or ""
        return {"mode": "workshop", "biz": biz, "address": addr,
                "maps": _maps_url(addr), "editable": False}
    if mode == "mobile":
        loc = _van_location(job)
        kind = loc.get("kind") or ""
        lines = []
        if kind == "park":
            lines.append((loc.get("park") or "Caravan park")
                         + (", site " + loc["site"] if loc.get("site") else ""))
        if loc.get("address"):
            lines.append(loc["address"])
        if not lines and loc.get("lat"):
            lines.append("Pinned on the map")
        if not lines and not editable:
            return None
        return {"mode": "mobile", "biz": biz, "loc": loc, "kind": kind, "lines": lines,
                "note": loc.get("note") or "", "set": bool(lines),
                "maps": _maps_url(", ".join(lines), loc.get("lat", ""), loc.get("lng", "")),
                "updated": job["van_location_at"] or "", "editable": editable}
    return None


@app.post("/owner/jobs/<token>/location")
def status_location(token):
    """Owner tells the booked mobile repairer where the van is."""
    job = db.by_token(con, token)
    if not job:
        abort(404)
    if not check_csrf():
        abort(400)
    ref = next((r for r in db.referrals(con, job["id"]) if r["status"] == "booked"), None)
    view = _where_view(job, ref, "owner") if ref else None
    if not view or view["mode"] != "mobile" or not view["editable"]:
        flash("The van's location can't be changed on this job now.", "error")
        return redirect(url_for("status", token=token))
    kind = clean(request.form.get("kind"), 10)
    loc = {"kind": kind if kind in ("home", "park", "other") else "other",
           "address": clean(request.form.get("address"), 200),
           "park": clean(request.form.get("park"), 120) if kind == "park" else "",
           "site": clean(request.form.get("site"), 20) if kind == "park" else "",
           "note": clean(request.form.get("note"), 300)}
    lat, lng = request.form.get("lat", ""), request.form.get("lng", "")
    try:
        if lat and lng:
            loc["lat"], loc["lng"] = f"{float(lat):.6f}", f"{float(lng):.6f}"
    except ValueError:
        pass
    if not (loc["address"] or loc["park"] or loc.get("lat")):
        flash("Add an address, a caravan park, or use your current location.", "error")
        return redirect(url_for("status", token=token) + "#van-location")
    changed = bool(job["van_location"])
    db.update(con, job["id"], van_location=json.dumps(loc), van_location_at=db.now())
    where = (loc["park"] + (", site " + loc["site"] if loc["site"] else "") if loc["kind"] == "park" else loc["address"]) or "pinned location"
    db.log_comm(con, job["id"], "message",
                "owner::" + ("I've updated where the van is: " if changed else "The van will be at: ") + where
                + (". " + loc["note"] if loc["note"] else "."), channel="owner page")
    flash("Thanks. " + view["biz"] + " can now see where the van is.", "ok")
    return redirect(url_for("status", token=token) + "#van-location")


@app.get("/owner/jobs/<token>")
def status(token):
    job = db.by_token(con, token)
    if not job:
        abort(404)
    _mark_messages_read(job["id"], "owner")
    return _owner_page(job)


def _owner_page(job):
    """The owner's one page: this job in full and, when they're logged in,
    their other jobs underneath. Their private job link opens the same page."""
    mine = _scoped_jobs(("owner", "owner", "")) if session.get("owner") else []
    logged_in = any(j["id"] == job["id"] for j in mine)
    others, todo = [], {}
    if logged_in:
        for t in _attention():
            todo.setdefault(t["job_id"], t)
        for j in mine:
            if j["id"] != job["id"]:
                refs = db.referrals(con, j["id"])
                booked = next((_appt_view(a) for a in db.appointments_for_job(con, j["id"]) if a["status"] == "scheduled"), None)
                others.append(dict(j, rank=_owner_rank(j, refs), stage=_job_stage(j, refs), task=todo.get(j["id"]), booked=booked))
        others.sort(key=lambda j: j["rank"])
    files = db.uploads(con, job["id"])
    names = {x["id"]: (x["business"] or x["name"]) for x in db.repairers(con)}
    messages = _job_messages(job["id"], names, job["name"] or "Owner", ("owner", "owner", ""))
    appointments = [_appt_view(r) for r in db.appointments_for_job(con, job["id"])
                    if r["status"] in ("scheduled", "done")]
    all_refs = db.referrals(con, job["id"])
    quotes = [_quote_view(r) for r in all_refs if r["status"] == "quoted"]
    booked_ref = next((_quote_view(r) for r in all_refs
                       if r["status"] in ("booked", "done")), None)
    raw_booked = next((r for r in all_refs if r["status"] in ("booked", "done")), None)
    return render_template("status.html", shares="share_photos" in (job["intake_json"] or ""), job=job, files=files, pretty=pretty,
                           messages=messages, appointments=appointments,
                           service=_service_view(job), quotes=quotes, booked_ref=booked_ref, stage=_job_stage(job, all_refs),
                           where=_where_view(job, raw_booked, "owner"), move=_move_for(job, raw_booked, "owner"),
                           newprice=_new_price_view(raw_booked), rate=_rate_view(raw_booked),
                           prog=job_progress(job, all_refs, "owner"),
                           today_iso=datetime.date.today().isoformat(),
                           price=price_of(job["amount_cents"]),
                           payment_url=os.environ.get("PAYMENT_URL", "").strip(),
                           logged_in=logged_in, others=[j for j in others if j["rank"] < 90],
                           finished_jobs=[j for j in others if j["rank"] >= 90],
                           unread=_unread_messages(job["id"], ("owner", "owner", "")) if logged_in else 0,
                           csrf=csrf_token())


@app.post("/owner/jobs/<token>/messages")
def status_message(token):
    if not check_csrf():
        abort(400, "Bad form token. Go back and try again.")
    job = db.by_token(con, token)
    if not job:
        abort(404)
    text = clean(request.form.get("message_text"), 1000)
    if text:
        db.log_comm(con, job["id"], "message", "owner::" + text,
                    channel="owner page")
        notify_ben(job, "message",
                   "Owner message on job " + job["id"],
                   text + "\n\nJob: " + (job["van"] or job["id"]))
    return redirect(url_for("status", token=token) + "#messages")


@app.post("/owner/jobs/<token>/confirm-booking")
def status_confirm_booking(token):
    if not check_csrf():
        abort(400, "Bad form token. Go back and try again.")
    job = db.by_token(con, token)
    if not job:
        abort(404)
    refs = db.referrals(con, job["id"])
    ref = next((r for r in refs
                if r["id"] == clean(request.form.get("referral_id"), 40)), None)
    if not ref:
        abort(404)
    who = ref["repairer_business"] or ref["repairer_name"]
    booked = next((r for r in refs if r["status"] in ("booked", "done")), None)
    if booked:
        flash(f"This job is already booked with {booked['repairer_business'] or booked['repairer_name']}.", "ok")
        return redirect(url_for("status", token=token) + "#quote")
    if ref["status"] != "quoted":
        flash("There's no estimate to confirm yet.", "error")
        return redirect(url_for("status", token=token) + "#quote")
    # They only ever book at the price on their screen, even if the repairer has
    # changed the quote since the page was opened.
    if request.form.get("quote_seen") != str(_quote_amount(ref) or ""):
        flash(f"This page was out of date, so nothing is booked yet. Check {who}'s estimate below, then confirm.", "error")
        return redirect(url_for("status", token=token) + "#quote")
    appt_date = clean(request.form.get("appt_date"), 12)
    if appt_date:
        try:
            datetime.date.fromisoformat(appt_date)
        except ValueError:
            flash("Pick a valid date, or leave it blank.", "error")
            return redirect(url_for("status", token=token) + "#quote")
        qv0 = _quote_view(ref)
        why = _outside_hours(ref["repairer_id"], appt_date,
                             _hhmm_to_mins(request.form.get("appt_time") or "") ,
                             qv0["proposed_duration_mins"])
        if why:
            flash(why, "error")
            return redirect(url_for("status", token=token) + "#quote")
    qv = _quote_view(ref)
    win = _form_window(qv["proposed_duration_mins"], slot_field="appt_slot")
    _apply_booking(job, ref, "owner", appt_date,
                   _mins_to_hhmm(win[0]) if win else "",
                   win[2] if win else None)
    flash(f"Booking confirmed with {who}.", "ok")
    return redirect(url_for("status", token=token) + "#quote")


def _owner_post(token):
    """The job behind an owner's posted form."""
    if not check_csrf():
        abort(400, "Bad form token. Go back and try again.")
    return db.by_token(con, token) or abort(404)


@app.post("/owner/jobs/<token>/decline-estimate")
def status_decline_estimate(token):
    """The owner says no to one estimate. The others stay open."""
    job = _owner_post(token)
    refs = db.referrals(con, job["id"])
    ref = next((r for r in refs if r["id"] == clean(request.form.get("referral_id"), 40)), None)
    if not ref:
        abort(404)
    who = ref["repairer_business"] or ref["repairer_name"]
    if ref["status"] != "quoted":
        flash(f"{who}'s estimate isn't open any more.", "error")
    else:
        _close_referral(job["id"], ref, "Owner said no to the estimate", f"the owner said no to the estimate from {who}.")
        left = any(r["status"] in ("quoted", "sent") and r["id"] != ref["id"] for r in refs)
        flash(f"Thanks, we've let {who} know." + ("" if left else " Ben will look for another repairer."), "ok")
    return redirect(url_for("status", token=token) + "#quote")


# ---------------------------------------------------------------- the price on the day
# Before starting, the repairer says the price is the same or asks for a new one.
# A higher price needs the owner's yes. If they say no the job doesn't go ahead:
# the repairer can charge only the call-out fee on their estimate, and VanPulse
# credits its own fee. The VanPulse fee always stays on the original estimate.

def _check_due(ref):
    """A booking whose price hasn't been checked, from the booked day on."""
    return bool(ref and ref["status"] == "booked" and not ref["repairer_done_at"] and not ref["owner_done_at"]
                and not ref["check_state"] and _visit_due(ref))


def _new_price_view(ref):
    """A new price waiting on the owner, or None."""
    if not ref or ref["status"] != "booked" or ref["check_state"] != "asked" or _booking_cancelled(ref):
        return None
    return {"old": _money_cents(_quote_amount(ref)) or "the estimate", "new": _money_cents(ref["new_price_cents"]),
            "cents": ref["new_price_cents"], "why": ref["new_price_why"],
            "callout": _money_cents(ref["callout_cents"]) if ref["callout_cents"] else "",
            "biz": ref["repairer_business"] or ref["repairer_name"]}


@app.post("/repairer/jobs/<token>/price")
def repairer_price(token):
    job = _brief_job(token)
    if not check_csrf():
        abort(400, "Bad form token. Go back and try again.")
    ref = next((r for r in db.referrals(con, job["id"]) if r["repairer_id"] == session.get("repairer_id")), None)
    back = redirect(url_for("repairer_job", token=token) + "#price-check")
    if not ref or not (_check_due(ref) or _new_price_view(ref)):
        flash("This price can't be changed now.", "error")
        return back
    who, old = ref["repairer_business"] or ref["repairer_name"], _quote_amount(ref)
    owner = _first_name(job["name"] or "") or "the owner"
    say = lambda words: db.log_comm(con, job["id"], "booking", "repairer:" + ref["repairer_id"] + ": " + words, channel="job page")
    if request.form.get("answer") == "same":
        asked = ref["check_state"] == "asked"
        db.update_referral(con, ref["id"], "booked", ref["outcome"], check_state="same", check_at=db.now(),
                           new_price_cents=None, new_price_why="")
        say(f"{who} " + ("went back to the estimate." if asked else "checked the job. The price is the same."))
        flash(f"Thanks. {_money_cents(old) or 'Your estimate'} it is. You can start.", "ok")
        return redirect(url_for("repairer_job", token=token))
    price = int(re.sub(r"\D", "", clean(request.form.get("new_price"), 9)) or 0) * 100
    why = " ".join(clean(request.form.get("new_price_why"), 300).split())
    if not _check_due(ref):
        flash(f"{owner[:1].upper() + owner[1:]} is already looking at your new price.", "error")
    elif not price or price == old:
        flash("Enter the new price, or tap Price is the same.", "error")
    elif not why:
        flash("Say what's different, so the owner knows why the price changed.", "error")
    else:
        less = bool(old) and price < old
        db.update_referral(con, ref["id"], "booked", ref["outcome"], check_state="less" if less else "asked",
                           check_at=db.now(), new_price_cents=price, new_price_why=why)
        say(f"{who} changed the price from {_money_cents(old) or 'no estimate'} to {_money_cents(price)}: {why}")
        flash(f"Price dropped to {_money_cents(price)}. You can start." if less else
              f"Sent to {owner}. Don't start until they say yes. Give them a call if they're not with you.", "ok")
        if less:
            return redirect(url_for("repairer_job", token=token))
    return back


@app.post("/owner/jobs/<token>/new-price")
def status_new_price(token):
    """The owner says yes or no to a new price on the day."""
    job = _owner_post(token)
    ref = next((r for r in db.referrals(con, job["id"]) if r["status"] == "booked"), None)
    view = _new_price_view(ref)
    back = redirect(url_for("status", token=token))
    if not view or request.form.get("price_seen") != str(view["cents"]):
        flash("That price has changed since you opened the page. Please check it again.", "error")
        return back
    if request.form.get("answer") == "yes":
        db.update_referral(con, ref["id"], "booked", ref["outcome"], check_state="ok", check_at=db.now())
        db.log_comm(con, job["id"], "booking", f"Owner said yes to the new price of {view['new']}.", channel="owner page")
        flash(f"Thanks. {view['biz']} can start.", "ok")
    elif request.form.get("answer") == "no":
        aid = ref["appointment_id"] or db.add_appointment(
            con, job["id"], ref["repairer_id"], datetime.date.today().isoformat(), "am", created_by="owner")
        db.update_appointment(con, aid, status="cancelled")
        db.update_referral(con, ref["id"], "booked", ref["outcome"], check_state="no", check_at=db.now(),
                           appointment_id=aid, cancelled_by="price", cancelled_at=db.now())
        _set_cancel_fee(ref["id"], True)
        _run_fees()
        db.log_comm(con, job["id"], "appointment",
                    f"Booking cancelled: the owner said no to the new price of {view['new']}. {_fee_word(True)}", channel="owner page")
        flash("Thanks. The job won't go ahead." + (f" Please pay {view['biz']} their {view['callout']} call-out fee."
                                                    if view["callout"] else ""), "ok")
    return back


# ---------------------------------------------------------------- ratings

def _can_rate(ref):
    """A finished, paid job the owner hasn't rated, for a month after it's paid."""
    paid = _ts(ref["paid_at"]) if ref and ref["status"] == "done" else None
    return bool(paid and not ref["rating"] and datetime.datetime.now(datetime.timezone.utc) - paid < datetime.timedelta(days=30))


def _rate_view(ref):
    if not ref or not (ref["rating"] or _can_rate(ref)):
        return None
    return {"biz": ref["repairer_business"] or ref["repairer_name"], "stars": ref["rating"] or 0, "note": ref["rating_note"]}


@app.post("/owner/jobs/<token>/rate")
def status_rate(token):
    job = _owner_post(token)
    ref = next((r for r in db.referrals(con, job["id"]) if r["status"] == "done"), None)
    stars = clean(request.form.get("stars"), 1)
    if not _can_rate(ref):
        flash("This job can't be rated now.", "error")
    elif stars not in "12345" or not stars:
        flash("Pick how many stars, then send.", "error")
        return redirect(url_for("status", token=token) + "#rate")
    else:
        note = " ".join(clean(request.form.get("rating_note"), 500).split())
        db.update_referral(con, ref["id"], "done", ref["outcome"], rating=int(stars), rating_note=note, rated_at=db.now())
        who = ref["repairer_business"] or ref["repairer_name"]
        db.log_comm(con, job["id"], "booking", f"Owner rated {who} {stars} out of 5" + (f": {note}" if note else "."), channel="owner page")
        flash(f"Thanks for rating {who}.", "ok")
    return redirect(url_for("status", token=token))


@app.post("/owner/jobs/<token>/complete")
def status_complete(token):
    if not check_csrf():
        abort(400, "Bad form token. Go back and try again.")
    job = db.by_token(con, token)
    if not job:
        abort(404)
    refs = db.referrals(con, job["id"])
    ref = next((r for r in refs if r["status"] in ("booked", "done")), None)
    if not ref:
        flash("There's no booking to complete yet.", "error")
        return redirect(url_for("status", token=token) + "#quote")
    if ref["status"] == "booked":
        if not ref["repairer_done_at"]:
            flash("The repairer hasn't marked this job done yet. "
                  "You'll get the chance to confirm once they do.", "error")
            return redirect(url_for("status", token=token) + "#quote")
        _apply_completion(job, ref, "owner")
        flash(_svc("Thanks, repair confirmed.", job), "ok")
    else:
        flash("This job is already completed.", "ok")
    return redirect(url_for("status", token=token) + "#quote")


@app.post("/owner/jobs/<token>/request-review")
def status_request_review(token):
    if not check_csrf():
        abort(400, "Bad form token. Go back and try again.")
    job = db.by_token(con, token)
    if not job:
        abort(404)
    refs = db.referrals(con, job["id"])
    ref = next((r for r in refs if r["status"] == "booked"), None)
    note = clean(request.form.get("review_note"), 500)
    if not ref or not ref["owner_done_at"] or ref["repairer_done_at"]:
        flash("A review can only be requested once you've confirmed "
              "your side and the repairer side is still missing.", "error")
        return redirect(url_for("status", token=token) + "#quote")
    if not note:
        flash("Please add a short note with your proof.", "error")
        return redirect(url_for("status", token=token) + "#quote")
    _request_review(job, ref, "owner", note)
    flash("Review requested. Ben will look at your proof and sort it.", "ok")
    return redirect(url_for("status", token=token) + "#quote")


@app.post("/owner/jobs/<token>/add")
def status_add(token):
    if not check_csrf():
        abort(400, "Bad form token. Go back and try again.")
    job = db.by_token(con, token)
    if not job:
        abort(404)
    saved = save_uploads(job["id"], request.files.getlist("photos"))
    if saved:
        db.log_comm(con, job["id"], "photos",
                    "Owner added " + str(saved) + " file" + ("" if saved == 1 else "s")
                    + " via the job link.", channel="owner page")
        flash("Added " + str(saved) + " file" + ("" if saved == 1 else "s") + ".", "ok")
    else:
        flash("Nothing was added. Check the file type and try again.", "error")
    return redirect(url_for("status", token=token))


@app.get("/owner/jobs/<token>/report")
def status_report(token):
    job = db.by_token(con, token)
    if not job:
        abort(404)
    if not job["report_ready"]:
        return redirect(url_for("status", token=token))
    return render_report_page(job, readonly=True, only="owner")


@app.get("/owner")
@owner_required
def owner_dashboard():
    """Their most pressing job, in full. Nothing yet: how to get started."""
    jobs = _scoped_jobs(("owner", "owner", ""))
    if not jobs:
        return render_template("owner_dash.html")
    return _owner_page(min(jobs, key=lambda j: _owner_rank(j, db.referrals(con, j["id"]))))


def _conversations(actor):
    names = {x["id"]: (x["business"] or x["name"]) for x in db.repairers(con)}
    out = []
    for j in _scoped_jobs(actor):
        owner_label = _first_name(j.get("name") or "") if actor[0] == "repairer" else (j.get("name") or "Owner")
        msgs = _job_messages(j["id"], names, owner_label, actor)
        if actor[0] == "admin" and not msgs and not db.referrals(con, j["id"]):
            continue
        last = msgs[-1] if msgs else None
        out.append({"job": j, "unread": _unread_messages(j["id"], actor),
                    "last": last, "last_ts": last["ts"] if last else (j.get("created_at") or "")})
    out.sort(key=lambda c: (1 if c["unread"] else 0, c["last_ts"]), reverse=True)
    return out


@app.get("/messages")
def messages_inbox():
    actor = _message_actor()
    if not actor:
        return redirect(url_for("account_login"))
    return render_template("messages.html", actor=actor, conversation=None,
                           job=None, thread=[], conversations=_conversations(actor),
                           pretty=pretty, csrf=csrf_token())


def _thread_actor(job_id):
    """(actor, job) for a conversation: the signed-in account, or an owner
    holding this job's private link (?t=<token>)."""
    job = db.get(con, job_id)
    if not job:
        abort(404)
    t = request.values.get("t") or ""
    if t and hmac.compare_digest(t, job["token"] or ""):
        return ("owner", "owner", ""), job
    actor = _message_actor()
    if not actor:
        return None, job
    if job_id not in {j["id"] for j in _scoped_jobs(actor)}:
        abort(404)
    return actor, job


@app.get("/messages/<job_id>")
def message_thread(job_id):
    actor, job = _thread_actor(job_id)
    if not actor:
        return redirect(url_for("account_login"))
    _mark_messages_read(job_id, actor[1])
    names = {x["id"]: (x["business"] or x["name"]) for x in db.repairers(con)}
    owner_label = _first_name(job["name"] or "") if actor[0] == "repairer" else (job["name"] or "Owner")
    thread = _job_messages(job_id, names, owner_label, actor)
    return render_template("messages.html", actor=actor, conversation=dict(job),
                           job=dict(job), thread=thread, conversations=[], link_token=request.args.get("t") or "",
                           pretty=pretty, csrf=csrf_token())


@app.post("/messages/<job_id>/send")
def message_send(job_id):
    if not check_csrf():
        abort(400, "Bad form token. Go back and try again.")
    actor, job = _thread_actor(job_id)
    if not actor:
        return redirect(url_for("account_login"))
    text = clean(request.form.get("message_text"), 1000)
    if text:
        role, _key, rid = actor
        if role == "admin":
            db.log_comm(con, job_id, "message", "admin::" + text, channel="messages page")
        elif role == "repairer":
            db.log_comm(con, job_id, "message", "repairer:" + rid + "::" + text,
                        channel="messages page")
            notify_ben(job, "message", "Repairer message on job " + job_id,
                       text + "\n\nJob: " + (job["van"] or job_id))
        else:
            db.log_comm(con, job_id, "message", "owner::" + text, channel="messages page")
            notify_ben(job, "message", "Owner message on job " + job_id,
                       text + "\n\nJob: " + (job["van"] or job_id))
    return redirect(url_for("message_thread", job_id=job_id, t=request.values.get("t") or None))


@app.get("/repairer/jobs/<token>/brief")
def brief_page(token):
    """The repairer-facing page: repair brief only, on its own token."""
    job = _brief_job(token)
    refs = db.referrals(con, job["id"])
    if refs:
        read_rid = _viewer_rid()
        if read_rid not in {r["repairer_id"] for r in refs}:
            read_rid = refs[0]["repairer_id"]
        _mark_messages_read(job["id"], "repairer:" + read_rid)
        rid = read_rid
        seen = any(c["kind"] == "referral"
                   and c["message"].startswith("repairer:" + rid + ": Brief opened")
                   for c in db.comms(con, job["id"]))
        if not seen:
            db.log_comm(con, job["id"], "referral",
                        "repairer:" + rid + ": Brief opened by repairer.",
                        channel="brief page")
    return redirect(url_for("repairer_job", token=token) + "#repair-brief")


BRIEF_RIGHT = {"yes": "The brief was right", "partly": "The brief was partly right", "no": "The brief was wrong"}


def _fitted_view(job, ref):
    """The "What did you fit?" card: only for the repairer who did the job, from
    the booked day on. None when it shouldn't show. Jobs finish by themselves once
    the booked time passes, so this is its own card, not part of Mark job done."""
    if not ref or ref["repairer_id"] != session.get("repairer_id") or _booking_cancelled(ref) or _is_service(job):
        return None
    if ref["status"] != "done" and not (ref["status"] == "booked" and ref["check_state"] not in ("", "asked")):
        return None  # the price check comes first
    return {"right": ref["brief_right"], "right_note": ref["brief_note"], "answer": ref["part_fitted"], "name": ref["part_name"], "model": ref["part_model"],
            "owner_said": json.loads(job["intake_json"] or "{}").get("device") or ""}


@app.post("/repairer/jobs/<token>/fitted")
def repairer_fitted(token):
    """The repairer says which part went in, or that no part was needed."""
    job = _brief_job(token)
    if not check_csrf():
        abort(400, "Bad form token. Go back and try again.")
    ref = next((r for r in db.referrals(con, job["id"])
                if r["repairer_id"] == session.get("repairer_id")), None)
    if not _fitted_view(job, ref):
        abort(400)
    back = redirect(url_for("repairer_job", token=token) + "#part-fitted")
    fitted = clean(request.form.get("part_fitted"), 3)
    name = " ".join(clean(request.form.get("part_name"), 120).split())
    model = " ".join(clean(request.form.get("part_model"), 120).split())
    right, right_note = request.form.get("brief_right"), " ".join(clean(request.form.get("brief_note"), 300).split())
    if right not in BRIEF_RIGHT:
        flash("Choose whether the brief was right.", "error")
        return back
    if right == "yes":
        right_note = ""
    if fitted not in ("yes", "no"):
        flash("Choose whether you fitted a part.", "error")
        return back
    if fitted == "yes" and not name:
        flash("Add the part you fitted.", "error")
        return back
    if fitted == "no":
        name = model = ""
    if (ref["brief_right"], ref["brief_note"]) != (right, right_note):
        db.update_referral(con, ref["id"], ref["status"], ref["outcome"] or "", brief_right=right, brief_note=right_note)
        db.log_comm(con, job["id"], "booking", "repairer:" + ref["repairer_id"] + ": " + BRIEF_RIGHT[right]
                    + (f": {right_note}" if right_note else "."), channel="job page")
    if (ref["part_fitted"], ref["part_name"], ref["part_model"]) != (fitted, name, model):
        db.update_referral(con, ref["id"], ref["status"], ref["outcome"] or "",
                           part_fitted=fitted, part_name=name, part_model=model, part_at=db.now())
        db.log_comm(con, job["id"], "booking",
                    "repairer:" + ref["repairer_id"] + ": Part fitted: " + name
                    + ((", " + model) if model else "") + "." if fitted == "yes" else
                    "repairer:" + ref["repairer_id"] + ": Repaired without a new part.",
                    channel="job page")
    flash("Saved. Thanks, that helps the next diagnosis.", "ok")
    return back


def _check_view(ref):
    """The repairer's price check card: due, or waiting on the owner. Else None."""
    if not ref or ref["repairer_id"] != session.get("repairer_id"):
        return None
    waiting = _new_price_view(ref)
    if not waiting and not _check_due(ref):
        return None
    return {"old": _money_cents(_quote_amount(ref)), "waiting": waiting,
            "callout": _money_cents(ref["callout_cents"]) if ref["callout_cents"] else ""}


@app.get("/repairer/jobs/<token>")
def repairer_job(token):
    """The repairer's job page: same layout as the Concierge job page.
    Progress, the quote and reply actions, the visit and messages. The
    brief itself opens from /repairer/jobs/<token>/brief."""
    job = _brief_job(token)
    refs = db.referrals(con, job["id"])
    mine = None
    if _viewer_rid():
        mine = next((r for r in refs if r["repairer_id"] == _viewer_rid()), None)
    if not mine:
        mine = next((r for r in refs if r["status"] in ("sent", "accepted", "quoted", "booked", "done")), None) \
            or (refs[0] if refs else None)
    if mine:
        _mark_messages_read(job["id"], "repairer:" + mine["repairer_id"])
    appt = None
    if mine and mine["appointment_id"]:
        a_ = db.get_appointment(con, mine["appointment_id"])
        if a_ and a_["status"] in ("scheduled", "done"):
            appt = _appt_view(a_)
    actions_html = render_report_page(job, readonly=True, only="repairer",
                                      brief_token=token, actions_only=True)
    prog_ref = mine
    if mine and mine["status"] in ("sent", "quoted") \
            and any(r["status"] in ("booked", "done") for r in refs):
        mine = dict(mine, lost=True)
    if mine and _booking_cancelled(mine):
        mine = dict(mine)
        mine["status"] = "cancelled"
    return render_template(
        "repairer_job.html",
        licence_missing=(_licences_missing(job, mine["repairer_id"])
                         if mine and mine["status"] in ("sent", "quoted") else []), job=job, service=_service_view(job), ref=mine, token=token, appt=appt,
        owner_first=_first_name(job["name"] or ""),
        prog=job_progress(job, refs, "repairer", prog_ref) if mine else None,
        where=_where_view(job, prog_ref, "repairer") if mine else None,
        fitted=_fitted_view(job, prog_ref), photos=_shared_photos(job),
        check=_check_view(prog_ref),
        move=_move_for(job, prog_ref, "repairer") if prog_ref and prog_ref["repairer_id"] == session.get("repairer_id") else None,
        actions_html=Markup(actions_html), pretty=pretty, csrf=csrf_token(),
        brief_js=Markup(open(os.path.join(TOOLS, "report-assemble.js"), encoding="utf-8").read()),
        brief_state=Markup(json.dumps(dict(db.report_state(job), **_report_facts(job), owner=_first_name(job["name"] or ""),
                                           repairerBand=_own_rate_band(job, db.get_repairer(con, _viewer_rid()))
                                           if _viewer_rid() else None),
                                      ensure_ascii=False).replace("</", "<\\/")))


# ---------------------------------------------------------------- changing a booking
# The owner or the repairer suggests a new day and time; the booking only moves
# once the other one accepts. The suggestion sits in the referral's move_* columns.

def _repairer_now(rid):
    rep = db.get_repairer(con, rid)
    return datetime.datetime.now(_tz((rep["timezone"] or _tz_from_place(rep["area"] or "")) if rep else DEFAULT_TZ))


def _time_passed(now, day, hhmm):
    return (day, _hhmm_to_mins(hhmm) or 0) <= (now.date().isoformat(), now.hour * 60 + now.minute)


def _move_view(ref):
    """A booking that can still be changed, with any suggested time; else None."""
    if not ref or ref["status"] != "booked" or ref["repairer_done_at"] or ref["owner_done_at"] or ref["review_at"] \
            or ref["check_state"]:  # they've already looked at the van
        return None
    ap = db.get_appointment(con, ref["appointment_id"]) if ref["appointment_id"] else None
    if not ap or ap["status"] != "scheduled" or not ap["appt_date"]:
        return None
    v, now = _appt_view(ap), _repairer_now(ref["repairer_id"])
    if _time_passed(now, ap["appt_date"], v["start_time"]):
        return None
    dur = (_hhmm_to_mins(v["end_time"]) or 0) - (_hhmm_to_mins(v["start_time"]) or 0)
    dur = dur if dur > 0 else (ap["duration_mins"] or 120)
    out = {"ref_id": ref["id"], "rid": ref["repairer_id"], "appt": ap, "dur": dur, "dur_label": _duration_label(dur),
           "date": ap["appt_date"], "date_label": v["date_label"], "time_label": v["slot_label"],
           "options": _start_options(dur, v["start_time"]), "work": _work_minutes(ref["repairer_id"]),
           "today": now.date().isoformat(), "by": "", "start": v["start_time"]}
    if ref["move_date"] and not _time_passed(now, ref["move_date"], ref["move_time"]):
        win = _valid_window(ref["move_time"], dur)
        if win:
            day = datetime.date.fromisoformat(ref["move_date"])
            out.update(by=ref["move_by"], at=ref["move_at"], note=ref["move_note"] or "", new_date=ref["move_date"],
                       win=win, new_date_label=f"{day:%a} " + day.strftime(DAY_FMT),
                       new_time_label=_window_label(_mins_to_hhmm(win[0]), _mins_to_hhmm(win[1])))
            out["new_label"] = out["new_date_label"] + ", " + out["new_time_label"]
    return out


def _move_waiting(ref, side):
    """The time suggested to this side ("owner" or "repairer"), or ''."""
    if ref["status"] != "booked" or not ref.get("move_date") or ref.get("move_by") == side:
        return ""
    return (_move_view(ref) or {}).get("new_label", "")


def _move_for(job, ref, side):
    """What the change-booking form and card need on that side's job page."""
    mv = _move_view(ref)
    if not mv:
        return None
    rep = db.get_repairer(con, mv["rid"])
    biz = (rep["business"] or rep["name"]) if rep else "The repairer"
    mv["side"] = side
    mv["other"] = (_first_name(job["name"] or "") or "The owner") if side == "repairer" else biz
    if side == "admin":
        mv["asker"], mv["asked"] = ((_first_name(job["name"] or "") or "The owner"), biz)[::1 if mv["by"] == "owner" else -1]
        return mv
    mv["url"] = (url_for("status_change_booking", token=job["token"]) if side == "owner"
                 else url_for("repairer_change_booking", token=ref["brief_token"]))
    if side == "repairer" and mv["by"] == "owner":
        s, e = mv["win"][0], mv["win"][1]
        for a in con.execute("SELECT a.*, j.name AS owner_name FROM appointments a JOIN jobs j ON j.id = a.job_id"
                             " WHERE a.repairer_id = ? AND a.appt_date = ? AND a.status = 'scheduled' AND a.id != ?",
                             (mv["rid"], mv["new_date"], mv["appt"]["id"])):
            v = _appt_view(a)
            if (_hhmm_to_mins(v["start_time"]) or 0) < e and (_hhmm_to_mins(v["end_time"]) or 0) > s:
                mv["clash"] = f"{v['owner_first'] or 'Another owner'}'s job that day, {v['slot_label']}"
                break
    return mv


def _change_booking(job, ref, side):
    """Suggest, accept, keep or withdraw a new time, from the posted form."""
    mv = _move_for(job, ref, side)
    if not mv:
        flash("This booking can't be changed now.", "error")
        return
    other_side = "repairer" if side == "owner" else "owner"
    biz = ref["repairer_business"] or ref["repairer_name"] or "The repairer"
    me, me_first = ("Owner", _first_name(job["name"] or "") or "The owner") if side == "owner" else (biz, biz)
    to = "repairer:" + mv["rid"] if side == "owner" else "owner"
    href = ("/repairer/jobs/" + ref["brief_token"]) if side == "owner" else ("/owner/jobs/" + job["token"])
    van, channel = job["van"] or "van", side + " page"
    clear = dict(move_date="", move_time="", move_by="", move_at="", move_note="")
    step = clean(request.form.get("step"), 12)
    now = _repairer_now(mv["rid"])
    if step == "suggest":
        day, note = clean(request.form.get("move_date"), 12), clean(request.form.get("move_note"), 300)
        win = _valid_window(clean(request.form.get("move_time"), 10), mv["dur"])
        try:
            day = datetime.date.fromisoformat(day).isoformat()
        except ValueError:
            day = ""
        why = ""
        if not day or not win:
            why = "Pick a day and a start time."
        elif _time_passed(now, day, _mins_to_hhmm(win[0])):
            why = "That time has passed. Pick a later one."
        elif (day, _mins_to_hhmm(win[0])) == (mv["date"], mv["start"]):
            why = "That's the time it's already booked for."
        elif any(_work_minutes(mv["rid"])):
            why = _outside_hours(mv["rid"], day, win[0], mv["dur"]) or ""
            if side == "repairer":
                why = why.replace("The repairer doesn't", "You don't").replace("The repairer works", "You work")
        if why:
            flash(why, "error")
            return
        at = datetime.datetime.now(datetime.timezone.utc).isoformat()
        db.update_referral(con, ref["id"], ref["status"], ref["outcome"], move_date=day,
                           move_time=_mins_to_hhmm(win[0]), move_by=side, move_at=at, move_note=note)
        new = _move_view(next(r for r in db.referrals(con, job["id"]) if r["id"] == ref["id"]))["new_label"]
        db.log_comm(con, job["id"], "booking", f"{me} asked to move the booking to {new}"
                    + (f": {note}" if note else "."), channel=channel)
        _post_notice(job["id"], to, "move:" + at,
                     f"{me_first} asked to move the {van} booking to {new}. Accept it, or keep the current time.",
                     href + "#booking-change")
        flash(f"Sent to {mv['other']}. The booking stays as it is until they accept.", "ok")
        return
    # The rest answer one particular suggestion; it may have changed since the page was opened.
    if not mv["by"] or request.form.get("at") != mv["at"]:
        flash("That suggestion has changed. Here is the latest.", "error")
    elif step == "withdraw" and mv["by"] == side:
        db.update_referral(con, ref["id"], ref["status"], ref["outcome"], **clear)
        db.log_comm(con, job["id"], "booking", f"{me} withdrew the request to move the booking.", channel=channel)
        _post_notice(job["id"], to, "moveoff:" + mv["at"],
                     f"{me_first} no longer wants to move the {van} booking. It stays at {mv['date_label']}, {mv['time_label']}.", href)
        flash("Withdrawn. The booking stays as it was.", "ok")
    elif step == "keep" and mv["by"] == other_side:
        db.update_referral(con, ref["id"], ref["status"], ref["outcome"], **clear)
        db.log_comm(con, job["id"], "booking", f"{me} kept the booking at {mv['date_label']}, {mv['time_label']}.", channel=channel)
        _post_notice(job["id"], to, "movekept:" + mv["at"],
                     f"{me_first} can't do {mv['new_label']}. The {van} booking stays at {mv['date_label']}, {mv['time_label']}.", href)
        flash(f"The booking stays at {mv['date_label']}, {mv['time_label']}. We've told {mv['other']}.", "ok")
    elif step == "accept" and mv["by"] == other_side:
        start, end = _mins_to_hhmm(mv["win"][0]), _mins_to_hhmm(mv["win"][1])
        slot = db.slot_for_start(mv["win"][0])
        db.update_appointment(con, mv["appt"]["id"], appt_date=mv["new_date"], slot=slot, start_time=start,
                              end_time=end, duration_mins=mv["win"][2])
        db.update_referral(con, ref["id"], ref["status"], ref["outcome"], quote_date=mv["new_date"], quote_slot=slot,
                           quote_time=start, quote_end_time=end, quote_duration_mins=mv["win"][2], **clear)
        db.log_comm(con, job["id"], "booking", f"{me} accepted the new time. Booking moved to {mv['new_label']}.", channel=channel)
        _post_notice(job["id"], to, "moved:" + mv["at"],
                     f"{me_first} accepted. The {van} booking is now {mv['new_label']}.", href)
        flash(f"Booking moved to {mv['new_label']}. We've told {mv['other']}.", "ok")


@app.post("/owner/jobs/<token>/change-booking")
def status_change_booking(token):
    if not check_csrf():
        abort(400, "Bad form token. Go back and try again.")
    job = db.by_token(con, token)
    if not job:
        abort(404)
    _change_booking(job, next((r for r in db.referrals(con, job["id"]) if r["status"] == "booked"), None), "owner")
    return redirect(url_for("status", token=token))


@app.post("/repairer/jobs/<token>/change-booking")
@repairer_required
def repairer_change_booking(token):
    if not check_csrf():
        abort(400, "Bad form token. Go back and try again.")
    job = _brief_job(token)
    _change_booking(job, next((r for r in db.referrals(con, job["id"]) if r["status"] == "booked"
                               and r["repairer_id"] == session["repairer_id"]), None), "repairer")
    return redirect(url_for("repairer_job", token=token))


@app.post("/repairer/jobs/<token>/respond")
def brief_respond(token):
    """Repairer taps a button on their brief page; status updates itself."""
    job = _brief_job(token)
    action = clean(request.form.get("action"), 30)
    refs = db.referrals(con, job["id"])
    ref = None
    if _viewer_rid():
        ref = next((r for r in refs
                    if r["repairer_id"] == _viewer_rid()), None)
    if not ref and refs:
        ref = refs[0]
    who = (ref["repairer_business"] or ref["repairer_name"]) if ref else "A repairer"
    quote_extra = {}
    if action in ("quote", "decline") and ref and (
            ref["status"] not in ("sent", "accepted", "quoted")
            or any(r["status"] in ("booked", "done") for r in refs)):
        flash("This job isn't open any more.", "error")
        return redirect(url_for("repairer_job", token=token))
    if action == "decline":
        status, label, outcome = "declined", "declined the brief", ref["outcome"] if ref else ""
    elif action == "quote":
        missing = _licences_missing(job, ref["repairer_id"]) if ref else []
        if missing:
            flash(f"This job needs {_licence_words(missing, 'and')}. Upload a current one, then send your estimate.", "error")
            return redirect(url_for("repairer_licences") if session.get("repairer_id") else url_for("repairer_job", token=token))
        price = clean(request.form.get("quote_price"), 40) or "?"
        note = clean(request.form.get("quote_note"), 300)
        price_num = int(re.sub(r"\D", "", price) or 0)
        rng = _quote_range_numbers(job, db.get_repairer(con, ref["repairer_id"]) if ref else None)
        if not price_num or ((rng and not (rng[0] <= price_num <= rng[1])) or not rng) and not note:
            return redirect(url_for("repairer_job", token=token) + "?r=quote-error#brief-actions")
        if re.fullmatch(r"\d+", price):
            price = "$" + f"{price_num:,}"
        outcome = "Quote " + price + ((": " + note) if note else "")
        status, label = "quoted", "sent a quote: " + outcome
        quote_date = clean(request.form.get("quote_date"), 12)
        job_dur = _job_duration_mins(job)
        q_mins = _hhmm_to_mins(clean(request.form.get("quote_time"), 10))
        rep_ = db.get_repairer(con, ref["repairer_id"]) if ref else None
        now_ = datetime.datetime.now(_tz((rep_["timezone"] or _tz_from_place(rep_["area"] or "")) if rep_ else DEFAULT_TZ))
        try:
            q_day = datetime.date.fromisoformat(quote_date)
        except ValueError:
            q_day = None
        # A quote always offers a booking day and time, so the owner can just confirm it.
        if (q_day is None or q_mins is None
                or (q_day, q_mins) < (now_.date(), now_.hour * 60 + now_.minute)
                or (ref and any(_work_minutes(ref["repairer_id"])) and _outside_hours(ref["repairer_id"], quote_date, q_mins, job_dur))):
            return redirect(url_for("repairer_job", token=token) + "?r=quote-time#brief-actions")
        win = _form_window(job_dur, time_field="quote_time",
                           duration_field="quote_duration",
                           slot_field="quote_slot")
        q_start = _mins_to_hhmm(win[0]) if win else ""
        q_end = _mins_to_hhmm(win[1]) if win else ""
        q_dur = win[2] if win else job_dur
        quote_slot = db.slot_for_start(win[0]) if win else "am"
        q_where = clean(request.form.get("quote_where"), 12)
        quote_extra = {"quote_where": q_where if q_where in ("van", "workshop") else "",
                       "quote_amount_cents": price_num * 100,
                       "quoted_at": db.now(), "nudged_at": "",
                       "callout_cents": int(rep_["callout_fee"]) * 100 if rep_ and rep_["callout_fee"] else None,
                       "quote_date": quote_date, "quote_slot": quote_slot,
                       "quote_time": q_start, "quote_end_time": q_end,
                       "quote_duration_mins": q_dur}
        if ref:
            existing = None
            if ref["appointment_id"]:
                cand = db.get_appointment(con, ref["appointment_id"])
                if cand and cand["status"] == "proposed":
                    existing = cand
            if not existing:
                for a in db.appointments_for_job(con, job["id"]):
                    if a["repairer_id"] == ref["repairer_id"] and a["status"] == "proposed":
                        existing = a
                        break
            if existing:
                db.update_appointment(con, existing["id"], appt_date=quote_date,
                                      slot=quote_slot, start_time=q_start,
                                      end_time=q_end, duration_mins=q_dur,
                                      status="proposed")
                quote_extra["appointment_id"] = existing["id"]
            else:
                quote_extra["appointment_id"] = db.add_appointment(
                    con, job["id"], ref["repairer_id"], quote_date, quote_slot,
                    created_by="repairer", status="proposed",
                    start_time=q_start, end_time=q_end, duration_mins=q_dur)
    elif action == "complete":
        if not ref or ref["status"] != "booked":
            abort(400)
        if not _visit_due(ref):
            flash("You can mark this job done from the booked day.", "error")
            return redirect(url_for("repairer_job", token=token) + "#brief-actions")
        if _check_due(ref) or _new_price_view(ref):
            flash("Check the price first, then you can mark the job done." if _check_due(ref)
                  else "The owner hasn't answered your new price yet.", "error")
            return redirect(url_for("repairer_job", token=token) + "#price-check")
        _apply_completion(job, ref, "repairer")
        return redirect(url_for("repairer_job", token=token) + "?r=completed#finish-job")
    elif action == "paid":
        if not ref or ref["status"] != "done" \
                or session.get("repairer_id", ref["repairer_id"]) != ref["repairer_id"]:
            abort(400)
        if not ref["paid_at"]:
            receipt = " ".join(clean(request.form.get("receipt_no"), 40).split())
            agreed = _agreed_price(ref)
            try:
                final = round(float(re.sub(r"[^\d.]", "", clean(request.form.get("final_price"), 12))) * 100)
            except ValueError:
                final = 0
            problem = ("Add the final price." if final <= 0 else
                       f"The owner agreed to {_money_cents(agreed)}, so the final price can't be more than that." if agreed and final > agreed
                       else "Add your receipt or invoice number." if not receipt else "")
            if problem:
                flash(problem, "error")
                return redirect(url_for("repairer_job", token=token) + "#finish-job")
            amount = _money_cents(final)
            db.update_referral(con, ref["id"], "done", ref["outcome"] or "", paid_at=db.now(),
                               final_cents=final, receipt_no=receipt)
            db.log_comm(con, job["id"], "booking", f"{who} marked the job paid: {amount}. Receipt {receipt}.",
                        channel="job page")
            notify_ben(job, "repairer-paid", f"{who} has been paid",
                       (job["van"] or "Van") + " (" + job["id"] + ")\n"
                       + f"{who} marked the job paid: {amount}.")
            flash("Marked paid. That's this job finished.", "ok")
        return redirect(url_for("repairer_job", token=token))
    elif action == "booked":
        if ref:
            win = _form_window(_job_duration_mins(job),
                               time_field="appt_time",
                               duration_field="appt_duration",
                               slot_field="appt_slot")
            _apply_booking(job, ref, "repairer",
                           clean(request.form.get("appt_date"), 12),
                           _mins_to_hhmm(win[0]) if win else "",
                           win[2] if win else None)
            return redirect(url_for("repairer_job", token=token) + "?r=booked#brief-actions")
        status, label, outcome = "booked", "marked the job as booked", ""
    else:
        abort(400)
    if ref:
        db.update_referral(con, ref["id"], status, outcome, **quote_extra)
        db.log_comm(con, job["id"], "referral",
                    "repairer:" + ref["repairer_id"] + ": " + who + " " + label + ".",
                    channel="brief page")
    else:
        db.log_comm(con, job["id"], "referral",
                    who + " " + label + " via brief page.", channel="brief page")
    label = label.replace("a quote: Quote ", "an estimate: ")
    notify_ben(job, "referral-response",
               who + " " + label,
               (job["van"] or "Van") + " (" + job["id"] + ")\n" + label.capitalize() + ".")
    thanks = ("declined" if status == "declined" else "quoted" if status == "quoted"
              else "booked" if status == "booked" else "accepted")
    if action == "quote" and session.get("repairer_id"):
        return redirect(url_for("repairer_briefs") + "#job-" + job["id"])
    return redirect(url_for("repairer_job", token=token) + "?r=" + thanks + "#brief-actions")


@app.post("/repairer/jobs/<token>/request-review")
def brief_request_review(token):
    """Repairer asks Ben to complete the job after showing proof."""
    job = _brief_job(token)
    refs = db.referrals(con, job["id"])
    ref = None
    if _viewer_rid():
        ref = next((r for r in refs
                    if r["repairer_id"] == _viewer_rid()), None)
    if not ref and refs:
        ref = refs[0]
    note = clean(request.form.get("review_note"), 500)
    if (not ref or ref["status"] != "booked" or not ref["repairer_done_at"]
            or ref["owner_done_at"] or not note):
        return redirect(url_for("repairer_job", token=token)
                        + "?r=review-error#finish-job")
    _request_review(job, ref, "repairer", note)
    return redirect(url_for("repairer_job", token=token) + "?r=review#finish-job")


@app.post("/repairer/jobs/<token>/messages")
def brief_message_send(token):
    """Repairer sends a thread message from the bottom of their brief page."""
    job = _brief_job(token)
    refs = db.referrals(con, job["id"])
    chosen = None
    if _viewer_rid():
        chosen = next((x for x in refs
                       if x["repairer_id"] == _viewer_rid()), None)
    if not chosen and refs:
        chosen = refs[0]
    if not chosen:
        abort(404)
    text = clean(request.form.get("message_text"), 1000)
    if text:
        db.log_comm(con, job["id"], "message",
                    "repairer:" + chosen["repairer_id"] + "::" + text,
                    channel="brief page")
        who = chosen["repairer_business"] or chosen["repairer_name"]
        notify_ben(job, "message",
                   "Repairer message on job " + job["id"],
                   text + "\n\nJob: " + (job["van"] or job["id"]))
    return redirect(url_for("repairer_job", token=token) + "#brief-messages")


@app.get("/terms")
def terms():
    return render_template("terms.html", price=price_of(PULSE_PRICE_CENTS))


@app.get("/privacy")
def privacy():
    return render_template("privacy.html", price=price_of(PULSE_PRICE_CENTS))


@app.get("/healthz")
def healthz():
    return {"ok": True, "jobs": db.counts(con)["all"]}


@app.post("/stripe/webhook")
def stripe_webhook():
    """Mark a job paid when Stripe confirms the Payment Link checkout.

    Signature verified with plain HMAC (no Stripe SDK needed). The Payment
    Link carries our job id as client_reference_id (see thanks.html).
    """
    secret = os.environ.get("STRIPE_WEBHOOK_SECRET", "").strip()
    if not secret:
        return {"error": "webhook not configured"}, 503
    payload = request.get_data(cache=True) or b""
    header = request.headers.get("Stripe-Signature", "")
    parts = {}
    sigs = []
    for piece in header.split(","):
        if "=" not in piece:
            continue
        k, v = piece.split("=", 1)
        if k.strip() == "v1":
            sigs.append(v.strip())
        elif k.strip() == "t":
            parts["t"] = v.strip()
    stamp = parts.get("t", "")
    try:
        stamp_int = int(stamp)
    except ValueError:
        return {"error": "bad signature header"}, 400
    if abs(time.time() - stamp_int) > 300:
        return {"error": "stale webhook"}, 400
    expected = hmac.new(secret.encode("utf-8"),
                        stamp.encode("utf-8") + b"." + payload,
                        hashlib.sha256).hexdigest()
    if not any(hmac.compare_digest(expected, s) for s in sigs):
        return {"error": "bad signature"}, 400
    event = request.get_json(silent=True) or {}
    obj = (event.get("data") or {}).get("object") or {}
    ref = obj.get("client_reference_id") or ""
    if ref.startswith("FEES-"):
        if (event.get("type") in ("checkout.session.completed", "checkout.session.async_payment_succeeded")
                and obj.get("payment_status") == "paid"):
            if not _settle_fees(obj.get("id") or "", obj.get("payment_intent") or obj.get("id") or "stripe"):
                return {"error": "unknown fee payment"}, 404  # Stripe retries
    elif event.get("type") == "checkout.session.completed":
        job = db.get(con, ref) if ref else None
        if job and obj.get("payment_status") in (None, "paid") and job["payment_ref"] != str(obj.get("payment_intent") or obj.get("id") or "stripe"):
            pay_ref = obj.get("payment_intent") or obj.get("id") or "stripe"
            db.update(con, job["id"], paid=1, payment_ref=str(pay_ref)[:80])
            db.log_comm(con, job["id"], "payment",
                        "Paid via Stripe webhook · " + str(pay_ref),
                        channel="stripe")
            notify_ben(db.get(con, job["id"]), "paid",
                       "Paid: job " + job["id"],
                       "Stripe confirmed " + money(job["amount_cents"])
                       + " for " + (job["name"] or "?") + " (" + str(pay_ref) + ").")
    return {"ok": True}


# ---------------------------------------------------------------- admin

def _digits(v):
    return re.sub(r"\D", "", v or "")[-9:]


def _owner_jobs(email):
    return con.execute("SELECT * FROM jobs WHERE lower(email) = ? AND email != ''"
                       " ORDER BY created_at DESC", ((email or "").strip().lower(),)).fetchall()


def _sign_in_owner(email):
    session["owner"] = True
    session["owner_email"] = email
    session.pop("test_switch", None)
    session.permanent = True


def _unified_login():
    """One sign-in for everyone: Concierge, repairers and owners.
    Owners have no password until their first sign-in, when they set one
    (checked against the mobile number on their job)."""
    step, email = "signin", ""
    if request.method == "POST":
        email = clean(request.form.get("email"), 120).lower()
        pw = request.form.get("password", "")
        if request.form.get("step") == "set":
            step = "set"
            jobs = _owner_jobs(email)
            mobile_ok = jobs and any(_digits(j["phone"]) and _digits(j["phone"]) == _digits(request.form.get("mobile"))
                                     for j in jobs)
            new, again = request.form.get("new_password", ""), request.form.get("new_password2", "")
            owner = db.get_owner(con, email)
            if not jobs or (owner and owner["password_hash"]):
                flash("Log in with your email and password.", "error")
                step = "signin"
            elif not mobile_ok:
                flash("That mobile number doesn't match the one on your job.", "error")
            elif len(new) < 8:
                flash("Pick a password of at least 8 characters.", "error")
            elif new != again:
                flash("The two passwords don't match.", "error")
            else:
                db.save_owner(con, email, password_hash=generate_password_hash(new[:200]))
                _sign_in_owner(email)
                flash("Password set. Welcome to VanPulse.", "ok")
                return redirect(url_for("owner_dashboard"))
            return render_template("login.html", step=step, email=email)
        want = os.environ.get("ADMIN_PASSWORD", "").strip()
        admin_names = {"concierge", (os.environ.get("ADMIN_EMAIL") or "").strip().lower()} - {""}
        if email in admin_names:
            if want and hmac.compare_digest(want, pw):
                session["admin"] = True
                session.pop("test_switch", None)
                session.permanent = True
                return redirect(safe_next(request.args.get("next")) or url_for("dashboard"))
            flash("Email or password not recognised.", "error")
            return render_template("login.html", step="signin", email=email)
        if CLERK_PUBLISHABLE_KEY:  # the backup login is Concierge's only
            flash("Email or password not recognised.", "error")
            return render_template("login.html", step="signin", email=email)
        r = db.repairer_by_email(con, email)
        if r:
            if (r["active"] and _repairer_approved(r) and r["password_hash"]
                    and check_password_hash(r["password_hash"], pw)):
                session["repairer_id"] = r["id"]
                session.pop("test_switch", None)
                session.permanent = True
                return redirect(url_for("repairer_dashboard"))
            flash("Email or password not recognised. Ring Concierge if you need a hand getting in.", "error")
            return render_template("login.html", step="signin", email=email)
        if _owner_jobs(email):
            owner = db.get_owner(con, email)
            if not owner or not owner["password_hash"]:
                return render_template("login.html", step="set", email=email)
            if check_password_hash(owner["password_hash"], pw):
                _sign_in_owner(email)
                return redirect(url_for("owner_dashboard"))
        flash("Email or password not recognised.", "error")
    return render_template("login.html", step=step, email=email)


def _welcome_text(r):
    return (f"Hi {r['business'] or r['name']}, it's Ben from VanPulse. You're approved. "
            f"Log in here to see your jobs and start sending estimates: {base_url()}{url_for('account_login')}"
            f"\n\nUse {r['email'] or 'the email and password you signed up with'}.\n\nThanks, Ben")


def _email_welcome(r):
    if not _smtp_configured() or not r["email"]:
        return False
    try:
        _send_email(r["email"], "You're approved on VanPulse", _welcome_text(r))
        return True
    except Exception as exc:  # noqa: BLE001
        app.logger.warning("welcome email failed: %s", exc)
        return False


def _clerk_page(mode, email=""):
    nxt = url_for("repairer_signup") if mode == "repairer" else safe_next(request.args.get("next"))
    go = url_for("account_continue", next=nxt)
    return render_template("clerk_auth.html", mode=mode, next_url=go, email=email,
                           stuck=request.args.get("stuck") == "1",
                           other=url_for("account_signup" if mode == "login" else "account_login", next=nxt))


@app.route("/login", methods=["GET", "POST"])
def account_login():
    if request.method == "GET":
        if session.get("admin"):
            return redirect(url_for("dashboard"))
        if session.get("repairer_id"):
            return redirect(url_for("repairer_dashboard"))
        if session.get("owner"):
            return redirect(url_for("owner_dashboard"))
    if CLERK_PUBLISHABLE_KEY and not (request.args.get("backup") and os.environ.get("ADMIN_PASSWORD")):
        return _clerk_page("login")
    return _unified_login()


@app.get("/signup")
def account_signup():
    """An owner's account. ?job=<their private job link> fills in the email they gave us."""
    if not CLERK_PUBLISHABLE_KEY:
        return redirect(url_for("account_login"))
    job = db.by_token(con, clean(request.args.get("job"), 80))
    return _clerk_page("signup", (job["email"] or "") if job else "")


def _owner_rank(job, refs):
    """Where a job sits for its owner, most urgent first. 90+ is complete."""
    booked = next((r for r in refs if r["status"] in ("booked", "done")), None)
    if job["status"] == "closed" or (booked and booked["status"] == "done" and booked["paid_at"]):
        return 90
    if job["amount_cents"] and not job["paid"] and not job["report_ready"]:
        return 1
    if booked and booked["status"] == "booked" and (
            booked["check_state"] == "asked" and not _booking_cancelled(booked)
            or booked["repairer_done_at"] and not booked["owner_done_at"]):
        return 2
    if not booked and any(r["status"] == "quoted" for r in refs):
        return 3
    if booked and booked["status"] == "done":
        return 4
    if job["report_ready"] and not refs:
        return 5
    return 6


# Every status pill, price box and calendar entry takes its colour and words
# from here, so a stage looks the same on every page.
JOB_STAGES = {  # key: (colour, Concierge tile, {audience: words})
    "unpaid": ("red", "new", {"admin": "unpaid", "owner": "payment needed"}),
    "new": ("cyan", "new", {"admin": "new", "owner": "received"}),
    "building": ("violet", "building", {"admin": "building", "owner": "with Ben"}),
    "ready": ("violet", "ready", {"admin": "ready to send", "owner": "with Ben"}),
    "sent": ("slate", "repairers", {"admin": "Pulse Check sent", "owner": "answer ready"}),
    "request": ("cyan", "new", {"admin": "service request", "owner": "received"}),
    "briefed": ("slate", "repairers", {"admin": "briefed", "owner": "getting estimates"}),
    "newbrief": ("cyan", "", {"repairer": "new brief"}),
    "quoted": ("orange", "repairers", {"admin": "estimate in", "owner": "estimate in", "repairer": "estimate sent"}),
    "booked": ("blue", "booked", {"admin": "booked"}),
    "repaired": ("teal", "booked", {"admin": "repaired"}),
    "topay": ("red", "booked", {"admin": "awaiting payment", "owner": "pay repairer", "repairer": "unpaid"}),
    "complete": ("green", "complete", {"admin": "complete"}),
    "cancelled": ("grey", "complete", {"admin": "cancelled"}),
    "closed": ("grey", "complete", {"admin": "closed"}),
    "passed": ("grey", "", {"admin": "passed"}),
    "lost": ("grey", "", {"admin": "not chosen"}),
    "ranout": ("grey", "", {"admin": "ran out"}),
    "noreply": ("grey", "", {"admin": "no reply"}),
}


def stage_colour(stage):
    return "p-" + JOB_STAGES.get(stage, ("grey",))[0]


def stage_label(stage, who="admin"):
    words = JOB_STAGES[stage][2] if stage in JOB_STAGES else {}
    return words.get(who) or words.get("admin") or stage


def stage_pill(stage, who="admin", label=""):
    return Markup('<span class="pill {}">{}</span>').format(stage_colour(stage), label or stage_label(stage, who))


def ref_stage(ref, who="repairer"):
    """The stage of one repairer's part in a job."""
    st = ref["status"]
    if ref.get("lost") if hasattr(ref, "get") else False:
        return "lost"
    if st == "declined":
        return {"refused": "lost"}.get(_closed_why(ref), _closed_why(ref))
    if st == "booked":
        return "cancelled" if _booking_cancelled(ref) else "repaired" if ref["repairer_done_at"] else "booked"
    if st == "done":
        return "complete" if ref["paid_at"] else "topay"
    if st in ("sent", "accepted"):
        return "newbrief" if who == "repairer" else "briefed"
    return st


app.jinja_env.globals.update(stage_pill=stage_pill, stage_label=stage_label, stage_colour=stage_colour, ref_stage=ref_stage)


def _job_stage(job, refs):
    """The one stage a job is at, across the Pulse Check and the repair."""
    done = next((r for r in refs if r["status"] == "done"), None)
    if done:
        return "complete" if done["paid_at"] else "topay"
    if job["status"] == "closed":
        return "closed"
    if job["amount_cents"] and not job["paid"]:
        return "unpaid"
    if job["status"] in ("new", "building", "ready"):
        return job["status"]
    booked = next((r for r in refs if r["status"] == "booked"), None)
    if booked:
        if _booking_cancelled(booked):
            return "cancelled"
        return "repaired" if booked["repairer_done_at"] else "booked"
    if any(r["status"] == "quoted" for r in refs):
        return "quoted"
    if any(r["status"] == "sent" for r in refs):
        return "briefed"
    return "request" if _is_service(job) else "sent"


def _concierge_rank(job, refs):
    """Where a job sits for Concierge: (priority, next step). 90+ is complete."""
    stage = _job_stage(job, refs)
    if stage in ("complete", "closed", "cancelled"):
        return 90, ""
    if stage == "topay":
        return 7, "Repaired, repairer to be paid"
    booked = next((r for r in refs if r["status"] == "booked"), None)
    if booked and booked["review_at"]:
        return 1, "Review the finished job"
    if job["status"] == "ready":
        return 2, "Send the Pulse Check"
    paid = job["paid"] or not job["amount_cents"]
    if job["status"] in ("new", "building") and paid:
        return 3, "Build the Pulse Check"
    if job["status"] == "sent" and (not refs or all(r["status"] == "declined" for r in refs)):
        return 4, "Send the brief to a repairer"
    if not paid:
        return 5, "Waiting for payment"
    if stage == "repaired":
        return 7, "Repaired, owner to confirm"
    if booked:
        return 7, "Booked, waiting for the repair"
    if any(r["status"] == "quoted" for r in refs):
        return 6, "Owner deciding on an estimate"
    if refs:
        return 6, "Waiting for an estimate"
    return 8, "With the owner"


def _time_stats(all_jobs):
    """Median minutes per job stage, for the Jobs page."""
    comms_by_job = {}
    for c in con.execute("SELECT * FROM comms ORDER BY id ASC").fetchall():
        comms_by_job.setdefault(c["job_id"], []).append(c)
    build_times, send_times, reply_times = [], [], []
    for j in all_jobs:
        cs = comms_by_job.get(j["id"], [])
        pub = next((c for c in cs if c["kind"] == "assessment"), None)
        if pub:
            created = datetime.datetime.fromisoformat(j["created_at"])
            published = datetime.datetime.fromisoformat(pub["created_at"])
            build_times.append((published - created).total_seconds() / 60)
            if j["sent_at"]:
                sent = datetime.datetime.fromisoformat(j["sent_at"])
                send_times.append((sent - published).total_seconds() / 60)
        for ref in db.referrals(con, j["id"]):
            resp = next((c for c in cs if c["kind"] == "referral"
                         and c["message"].startswith("repairer:" + ref["repairer_id"] + ":")
                         and ("accepted" in c["message"] or "declined" in c["message"]
                              or "sent a quote" in c["message"])), None)
            if resp:
                reply_times.append(
                    (datetime.datetime.fromisoformat(resp["created_at"])
                     - datetime.datetime.fromisoformat(ref["sent_at"])).total_seconds() / 60)

    def _med(vals):
        return _fmt_mins(statistics.median(vals)) if vals else "–"

    time_stats = {"build": _med(build_times), "send": _med(send_times),
                  "reply": _med(reply_times), "build_n": len(build_times),
                  "send_n": len(send_times), "reply_n": len(reply_times)}
    return time_stats


def _earnings(tzname):
    """What VanPulse has earned, by period.

    A Pulse Check counts when it's paid. A booking fee counts when the booking is
    confirmed and the fee goes on the repairer's account, unless it was credited."""
    paid_at = {}
    for c in con.execute("SELECT job_id, message, created_at FROM comms WHERE kind = 'payment' ORDER BY id"):
        if "unpaid" not in c["message"].lower():
            paid_at[c["job_id"]] = c["created_at"]
    checks = [(_ts(paid_at.get(j["id"]) or j["created_at"]), j["amount_cents"]) for j in con.execute(
        "SELECT id, created_at, amount_cents FROM jobs WHERE paid = 1 AND amount_cents > 0")]
    fees = [(_ts(r["booked_at"]), _ref_fee(r)) for r in con.execute(
        "SELECT booked_at, fee_cents FROM referrals WHERE status IN ('booked', 'done') AND booked_at != ''"
        " AND fee_waived_at = '' AND fee_credit = ''")]
    has_checks = bool(checks or PULSE_PRICE_CENTS)
    periods = []
    for key, label in STAT_PERIODS:
        start = _period_start(key, tzname)
        rows = []
        for name, what in [("Pulse Checks", checks)] * has_checks + [("Booking fees", fees)]:
            got = [cents for t, cents in what if t and t >= start]
            rows.append({"label": name, "n": len(got), "cents": sum(got), "value": _money_cents(sum(got))})
        total = sum(r["cents"] for r in rows)
        for r in rows:
            r["share"] = round(100 * r["cents"] / total) if total else 0
        periods.append({"key": key, "label": label, "rows": rows, "total": _money_cents(total)})
    return {"periods": periods, "checks": has_checks}


def _draft_stats():
    """How often the automatic draft matched what was published. Only Pulse
    Checks that started from a draft count."""
    out = {"n": 0, "first": 0, "listed": 0, "unsure": 0}
    for job in con.execute("SELECT * FROM jobs WHERE report_ready = 1"):
        state = db.report_state(job)
        draft = state.get("draft")
        final = [c for c in state.get("rankedCauses") or [] if c]
        if not isinstance(draft, dict) or not final:
            continue
        if not draft.get("causes"):
            out["unsure"] += 1
            continue
        out["n"] += 1
        out["first"] += draft["causes"][0] == final[0]
        out["listed"] += draft["causes"][0] in final
    return out


def _admin_stats():
    """Everything the dashboard's stats cards show."""
    tzname = os.environ.get("CONCIERGE_TZ", DEFAULT_TZ)
    return dict(totals=_all_periods(_ref_events(), tzname), earnings=_earnings(tzname),
                draft_stats=_draft_stats(),
                time_stats=_time_stats([dict(j) for j in db.listing(con, "all")]))


@app.get("/concierge/repairers/<repairer_id>/stats")
@admin_required
def admin_repairer_stats(repairer_id):
    """One repairer's stats, opened from their card on the Repairers page."""
    r = db.get_repairer(con, repairer_id)
    if not r:
        abort(404)
    events = [e for e in _ref_events() if e["rid"] == repairer_id]
    return render_template("admin_repairer_stats.html", r=r,
                           periods=_all_periods(events, os.environ.get("CONCIERGE_TZ", DEFAULT_TZ)))


@app.get("/concierge/jobs")
@admin_required
def admin():
    """Concierge's jobs, by who they're waiting on. The calendar is a view of this page."""
    reps = [r for r in db.repairers(con, active_only=True) if _repairer_approved(r)]
    picked = next((r for r in reps if r["id"] == request.args.get("r", "")), None)
    calendar = request.args.get("view") == "calendar"
    page = dict(reps=reps, calendar=calendar, csrf=csrf_token(),
                list_rid=picked["id"] if picked else None)
    if calendar:
        # One repairer at a time: several diaries in one week can't be read.
        # Opens on the last one looked at.
        if picked:
            session["cal_repairer"] = picked["id"]
        elif reps:
            picked = next((r for r in reps if r["id"] == session.get("cal_repairer")), reps[0])
        week = _week_data("admin", picked)
        # How busy each repairer is in the week on screen, for the menu.
        busy = {r["repairer_id"]: r["n"] for r in con.execute(
            "SELECT repairer_id, COUNT(*) AS n FROM appointments WHERE appt_date BETWEEN ? AND ?"
            " AND status IN ('scheduled', 'done') GROUP BY repairer_id",
            (week["week_cols"][0]["date"], week["week_cols"][-1]["date"]))}
        _, feed_url, feed_last = _concierge_feed_state()
        return render_template("admin_list.html", picked=picked, busy=busy, busy_word="booking",
                               wk_query="&view=calendar" + ("&r=" + picked["id"] if picked else ""),
                               pick_query={"view": "calendar", "w": week["week_cols"][0]["date"]},
                               feed_url=feed_url, feed_last=feed_last, **page, **week)
    jobs = _admin_job_cards()
    busy = {r["id"]: sum(1 for j in jobs if r["id"] in j["rep_ids"] and j["where"] != "done") for r in reps}
    busy_all = sum(1 for j in jobs if j["where"] != "done")
    if picked:
        jobs = [j for j in jobs if picked["id"] in j["rep_ids"]]
    today = datetime.datetime.now(_tz(_viewer_tz_name())).date()

    def at(where):
        return [j for j in jobs if j["where"] == where]

    done = sorted(at("done"), key=lambda j: j["when"]["sort"], reverse=True)
    tl = {"you": sorted(at("you"), key=lambda j: j["wait"]),
          "others": sorted(at("others"), key=lambda j: j["wait"]),
          "booked": _timeline_groups(sorted(at("booked"), key=lambda j: j["when"]["sort"]), today),
          "done": _timeline_groups([j for j in done if j["when"]["date"]], today, True),
          "no_visit": [j for j in done if not j["when"]["date"]]}
    return render_template("admin_list.html", picked=picked, tl=tl, total=len(jobs), done_n=len(done), busy=busy,
                           busy_all=busy_all, busy_word="open job", pick_query={}, **page)


def _admin_job_cards():
    """Every job as a card for Concierge's Jobs page. where: "you" (on the
    Needs your attention list), "others", "booked" (has a visit) or "done"."""
    todo = {}
    for t in _attention():  # the one list of what's waiting on Concierge
        if t["job_id"]:
            todo.setdefault(t["job_id"], []).append(t)
    refs_by, appts, moved = {}, {}, {}
    for r in con.execute("SELECT r.*, p.business AS repairer_business, p.name AS repairer_name"
                         " FROM referrals r LEFT JOIN repairers p ON p.id = r.repairer_id"):
        refs_by.setdefault(r["job_id"], []).append(r)
    for a in con.execute("SELECT * FROM appointments"):
        appts[a["id"]] = a
    for c in con.execute("SELECT job_id, MAX(created_at) AS at FROM comms"
                         " WHERE kind IN ('referral', 'booking') GROUP BY job_id"):
        moved[c["job_id"]] = c["at"]
    biz = lambda r: r["repairer_business"] or r["repairer_name"] or "the repairer"
    out = []
    for j in db.listing(con, "all"):
        j = dict(j)
        refs = refs_by.get(j["id"], [])
        stage, rank = _job_stage(j, refs), _concierge_rank(j, refs)[0]
        first = _first_name(j["name"] or "") or "the owner"
        hired = next((r for r in refs if r["status"] in ("booked", "done")), None)
        price = _money_cents(_job_price(hired)) if hired else ""
        quotes = [r for r in refs if r["status"] == "quoted"]
        asked = [r for r in refs if r["status"] in ("sent", "accepted")]
        ap = appts.get(hired["appointment_id"]) if hired and hired["appointment_id"] else None
        when = {"colour": stage_colour(stage), "date": "", "time": "", "sort": "", "tile": None, "head": "", "note": ""}
        if ap and ap["appt_date"]:
            v, day = _appt_view(ap), datetime.date.fromisoformat(ap["appt_date"])
            when.update(date=v["date_label"], time=v["slot_label"], sort=ap["appt_date"] + (ap["start_time"] or ""),
                        tile=(f"{day:%a}", day.day, f"{day:%b}"))
        since = moved.get(j["id"]) or j["sent_at"] or j["created_at"]
        tasks = todo.get(j["id"], [])
        cost = f" for {price}" if price else ""
        if tasks:
            where, t = "you", tasks[0]
            since = {1: hired["review_at"] if hired else "", 3: j["created_at"], 4: j["sent_at"] or "",
                     6: min((r["sent_at"] for r in asked), default=""), 7: j["sent_at"] or ""}.get(t["p"]) or since
            when["head"] = t["title"]
            more = f"and {len(tasks) - 1} more to do" if len(tasks) > 1 else ""
            when["note"] = ", ".join(x for x in (f"Waiting since {_since_words(since)}", more) if x)
        elif rank >= 90:
            where = "done"
            when["head"] = {"complete": "Paid, booked" + cost, "cancelled": "Cancelled, was booked" + cost}.get(stage, "Closed")
        elif stage == "booked" and when["date"]:
            where = "booked"
            when["head"] = "Booked" + cost
            mv = _move_view(hired) if hired["move_date"] else None
            if mv and mv["by"]:
                when["note"] = f"{first if mv['by'] == 'owner' else biz(hired)} asked to move it to {mv['new_label']}"
        else:
            where = "others"
            if stage == "unpaid":
                head, since = f"{first} to pay for the Pulse Check", j["created_at"]
            elif stage == "topay":
                head = f"{first} to pay {biz(hired)}" + (f" {price}" if price else "")
            elif stage == "repaired":
                head = f"{first} to confirm the repair"
            elif stage == "booked":
                head = f"{biz(hired)} to set a day"
            elif quotes:
                amounts = [c for c in (_quote_amount(r) for r in quotes) if c]
                if len(quotes) == 1:
                    head = f"{first} to answer " + (f"a {_money_cents(amounts[0])} estimate" if amounts else "an estimate")
                else:
                    head = f"{first} to choose from {len(quotes)} estimates"
                    if amounts:
                        head += f", from {_money_cents(min(amounts))}"
            elif asked:
                head = (biz(asked[0]) if len(asked) == 1 else f"{len(asked)} repairers") + " to send an estimate"
                since = min(r["sent_at"] for r in asked)
            else:
                head = first
            when["head"] = _svc("Waiting on " + head, j)
            when["note"] = f"Since {_since_words(since)}"
        problem = _problem_words(j)
        show = [hired] if hired else quotes + asked
        out.append({"id": j["id"], "van": j["van"], "owner": j["name"], "suburb": j["suburb"],
                    "problem": problem or j["category"], "where": where, "when": when,
                    "wait": (bool(tasks) and tasks[0]["p"] >= 6, since or ""),
                    "cta": tasks[0]["btn"] if tasks else "", "cta_href": tasks[0]["href"] if tasks else "",
                    "reps": [{"id": r["repairer_id"], "name": biz(r)} for r in show],
                    "rep_ids": {r["repairer_id"] for r in refs if r["status"] != "declined"},
                    "find": " ".join(str(x) for x in [j["id"], j["van"], j["name"], j["suburb"], j["category"],
                                                      j["phone"], j["email"]] + [biz(r) for r in show] if x).lower()})
    return out


def _since_words(stamp):
    """A UTC stamp as 'today', 'yesterday' or '14 Dec, 4 days ago', in the viewer's time zone."""
    try:
        when = datetime.datetime.fromisoformat(stamp)
    except (TypeError, ValueError):
        return "recently"
    if when.tzinfo is None:
        when = when.replace(tzinfo=datetime.timezone.utc)
    tz = _tz(_viewer_tz_name())
    day = when.astimezone(tz).date()
    n = (datetime.datetime.now(tz).date() - day).days
    return "today" if n <= 0 else "yesterday" if n == 1 else f"{day.day} {day:%b}, {n} days ago"


def _after_job(ref):
    """What happened on the day and after, as short lines for Concierge's job page."""
    old, new = _money_cents(_quote_amount(ref)), _money_cents(ref["new_price_cents"])
    why = f": {ref['new_price_why']}" if ref["new_price_why"] else "."
    out = [{"same": "Price checked on the day, no change.", "less": f"Price dropped from {old} to {new}{why}",
            "asked": f"Waiting on the owner to answer {new}, up from {old}{why}",
            "ok": f"Owner agreed to {new}, up from {old}{why}",
            "no": f"Owner said no to {new}, up from {old}{why}"}.get(ref["check_state"], "")]
    if ref["brief_right"]:
        out.append(BRIEF_RIGHT[ref["brief_right"]] + (f": {ref['brief_note']}" if ref["brief_note"] else "."))
    if ref["receipt_no"]:
        out.append(f"Paid {_money_cents(_job_price(ref))}, receipt {ref['receipt_no']}.")
    if ref["rating"]:
        out.append(f"Owner's rating: {ref['rating']} out of 5" + (f". {ref['rating_note']}" if ref["rating_note"] else "."))
    return [x for x in out if x]


@app.get("/concierge/jobs/<job_id>")
@admin_required
def admin_job(job_id):
    job = db.get(con, job_id)
    if not job:
        abort(404)
    _mark_messages_read(job_id, "admin")
    files = db.uploads(con, job_id)
    intake = _told(job)
    first = (job["name"] or "there").split()[0]
    status_url = base_url() + url_for("status", token=job["token"])
    if job["status"] == "closed":
        owner_text = ("Hi " + first + ", it's Ben from VanPulse. I just wanted to check "
                      "in after the safety warning on your job page. I hope you and the "
                      "van are safe and sound. If you'd like a hand finding someone to "
                      "look at it, just reply to this text. Take care, Ben")
    elif job["report_ready"]:
        owner_text = _owner_ready_text(job)
    elif job["amount_cents"] and not job["paid"]:
        owner_text = ("Hi " + first + ", it's Ben from VanPulse. Thank you for sending "
                      "everything through. I've got it safe and sound.\n\n"
                      "The next step is the " + money(job["amount_cents"]) + " payment, which you can do here: "
                      + status_url
                      + "\nOnce that's done, I'll get straight on to your Pulse Check. "
                      "If the link gives you any trouble, just reply to this text or "
                      "give me a ring.\n\nThanks, Ben")
    else:
        owner_text = ("Hi " + first + ", it's Ben from VanPulse. I've received your "
                      "answers for the " + (job["van"] or "van") + ", thank you. I'm "
                      "looking through them now and I'll have your Pulse Check ready "
                      "for you soon. No need to do anything else just now; I'll be in "
                      "touch.\n\nBen")
    location_label = _with_state(job["suburb"])
    comms_rows = db.comms(con, job_id)
    # Once it's sent, only a text about the Pulse Check itself counts as texted.
    last_status = next((c["message"] for c in comms_rows if c["kind"] == "status"), "")
    ready_texts = ([c for c in comms_rows if c["created_at"] >= (job["sent_at"] or "")]
                   if job["status"] == "sent" and "owner texted" not in last_status else comms_rows)
    _rep_names = {x["id"]: (x["business"] or x["name"]) for x in db.repairers(con)}
    activity = _activity_items(comms_rows, _rep_names, job["name"] or "Owner")
    repairer_rows = []
    _has_brief = {r["repairer_id"]: r["status"] for r in db.referrals(con, job_id)}
    for r in db.repairers(con, active_only=True):
        if _has_brief.get(r["id"], "declined") != "declined":
            continue  # already has the brief
        d = dict(r)
        d["license_docs"] = _license_docs(d["id"])
        d["license_list"] = _current_licenses(d["license_docs"])
        _words = (d["business"] or d["name"] or "?").split()
        d["initials"] = "".join(w[0] for w in _words[:2]).upper()
        _palette = ["#0d4472", "#1498dd", "#1f6b46", "#b45f12", "#6d4c9f", "#8c3a22"]
        d["logo_color"] = _palette[sum(d["id"].encode()) % len(_palette)]
        d["passed"] = d["id"] in _has_brief
        repairer_rows.append(d)
    state0 = db.report_state(job)
    # The branch Ben settled on wins over what the owner picked.
    _branch = state0.get("branch") or BRANCH.get((job["category"] or "").lower(), "other")
    _words, _cat_label = BRANCH_WORK.get(_branch, (["general"], "General repairs"))
    if _is_service(job):
        _words, _cat_label = SERVICES[job["category"]][1], "Does this servicing"
    _fx = state0.get("fixerType") or state0.get("rateType") or ""
    _fee_overdue = _fee_overdue_ids()
    _job_needs = _job_licences(job)
    for d in repairer_rows:
        score = 0
        reasons = []
        cats = (d["categories"] or "").lower()
        area = (d["area"] or "").lower()
        cat_match = (all if _is_service(job) else any)(w in cats for w in _words)
        if cat_match:
            score += 40
            reasons.append(_cat_label)
        covered = bool(_covers(d, *_job_place(job)))
        d["needs_licence"] = [k for k in _job_needs if k not in d["license_list"]]
        if covered:
            score += 30
            reasons.append("Covers " + _with_state(job["suburb"]))
        if _fx == "mobile" and (d["service_type"] == "Mobile" or "mobile" in (area + " " + cats)):
            score += 10
            reasons.append("Mobile service")
        elif _fx == "workshop" and (d["service_type"] == "Workshop" or "workshop" in (area + " " + cats)):
            score += 10
            reasons.append("Workshop service")
        if not d["phone"]:
            score -= 20
        d["fee_overdue"] = d["id"] in _fee_overdue
        if d["fee_overdue"]:
            score -= 1000
            reasons.insert(0, "Fees overdue")
        if d["passed"]:
            score -= 500
            reasons.insert(0, "Passed on this job")
        if d["needs_licence"]:
            score -= 2000
            reasons.insert(0, "No current " + " or ".join(k.lower() for k in d["needs_licence"]) + " licence")
        d["score"] = score
        d["reason"] = " · ".join(reasons[:3])
        d["recommended"] = bool(cat_match and covered and not d["fee_overdue"] and not d["passed"]
                                and not d["needs_licence"])
    repairer_rows.sort(key=lambda d: (-d["score"], d["business"] or d["name"]))
    referral_rows = []
    _due = {t["contact"]["audience"]: t["contact"] for t in _texts_due(job_id) if t["kind"] == "brief"}
    _emailed = {c["recipient"] for c in comms_rows if c["kind"] == "notice-email" and c["status"] == "sent"
                and c["message"] == _svc(TEXT_WORTHY["repairer"]["brief"], job)}
    for ref in db.referrals(con, job_id):
        d = dict(ref)
        d["text_due"] = _due.get("repairer:" + d["repairer_id"])
        d["emailed"] = "repairer:" + d["repairer_id"] in _emailed
        reminder = ("Hi " + (d["repairer_business"] or d["repairer_name"])
                    + ", Ben from VanPulse here, just following up on the repair brief "
                    "I sent on " + pretty(d["sent_at"]) + " for a "
                    + (job["van"] or "caravan")
                    + ((" in " + _with_state(job["suburb"])) if job["suburb"] else "")
                    + " (" + job["id"] + ").\n\n"
                    "Repair brief: " + brief_url(ref) + "\n\n"
                    "Did you get a chance to look at it? The owner is keen to get it sorted."
                    "\n\nThanks, Ben")
        d["reminder_sms_href"] = (sms_href(d["repairer_phone"], _svc(reminder, job))
                                  if d["repairer_phone"] else "")
        d["texted"] = _texted_state(comms_rows, "repairer:" + d["repairer_id"] + ":")
        referral_rows.append(d)
    _report_notice = next((t["contact"]["notice"] for t in _texts_due(job_id) if t["kind"] == "report"), "")
    return render_template("admin_job.html", job=job, files=files, intake=intake,
                           service=_service_view(job), can_brief=_can_brief(job), stage=_job_stage(job, db.referrals(con, job["id"])),
                           counts=db.counts(con),
                           pretty=pretty, money=money,
                           repairers=repairer_rows, needs_licences=_job_needs, brief_max=BRIEF_MAX, email_on=_smtp_configured(),
                           referrals=referral_rows,
                           prog=job_progress(job, db.referrals(con, job["id"]), "admin"),
                           where=_where_view(job, next((r for r in db.referrals(con, job["id"])
                                                         if r["status"] in ("booked", "done")), None), "admin"),
                           activity=activity,
                           move=_move_for(job, next((r for r in db.referrals(con, job["id"])
                                                     if r["status"] == "booked"), None), "admin"),
                           bookings=[_appt_view(r) for r in db.appointments_for_job(con, job_id)
                                     if r["status"] != "proposed"],
                           cancels={r["appointment_id"]: dict(r, why=CANCEL_REASONS.get(r["cancelled_by"], ("",))[0])
                                    for r in db.referrals(con, job_id) if _booking_cancelled(r)},
                           fitted={r["appointment_id"]: r for r in db.referrals(con, job_id)
                                   if r["part_fitted"] and r["appointment_id"]},
                           cancel_reasons=CANCEL_REASONS, report_notice=_report_notice,
                           after_job={r["appointment_id"]: _after_job(r) for r in db.referrals(con, job_id) if r["appointment_id"]},
                           location_label=location_label,
                           owner_sms_href=sms_href(job["phone"], owner_text),
                           owner_texted=_texted_state(ready_texts, "owner:"),
                           statuses=db.STATUSES, csrf=csrf_token())


@app.post("/concierge/jobs/<job_id>")
@admin_required
def admin_job_post(job_id):
    if not check_csrf():
        abort(400)
    job = db.get(con, job_id)
    if not job:
        abort(404)
    action = request.form.get("action")
    if action == "status":
        status = request.form.get("status")
        if status in db.STATUSES and status != job["status"]:
            fields = {"status": status}
            if status == "sent":
                fields["sent_at"] = db.now()
            db.update(con, job_id, **fields)
            db.log_comm(con, job_id, "status",
                        "Status " + job["status"] + " -> " + status, channel="admin")
    elif action == "paid":
        now_paid = 0 if job["paid"] else 1
        ref = clean(request.form.get("payment_ref"), 80)
        db.update(con, job_id, paid=now_paid, payment_ref=ref)
        db.log_comm(con, job_id, "payment",
                    ("Marked paid" + ((" · " + ref) if ref else "")) if now_paid
                    else "Marked unpaid", channel="admin")
    elif action == "ready":
        was_ready = bool(job["report_ready"])
        db.update(con, job_id, report_ready=1)
        if not was_ready:
            # Publishing sends it: the owner gets it in their inbox, and by email once that's set up.
            if job["status"] not in ("sent", "closed"):
                db.update(con, job_id, status="sent", sent_at=db.now())
                db.log_comm(con, job_id, "status", "Status ready -> sent (sent on publish).", channel="system")
            db.log_comm(con, job_id, "assessment", "Pulse Check published and sent to owner.", channel="admin")
            _email_ready(job)
    elif action == "owner-send":
        if not job["report_ready"]:
            flash("Publish the Pulse Check first.", "error")
        elif job["status"] == "ready":
            emailed = _email_ready(job)
            db.update(con, job_id, status="sent", sent_at=db.now())
            db.log_comm(con, job_id, "status", "Status ready -> sent (sent by Concierge).", channel="system")
            db.log_comm(con, job_id, "assessment", "Pulse Check sent to owner.", channel="admin")
            flash("Pulse Check sent to their VanPulse inbox" + (" and email." if emailed else
                  ". Text them too, so they know it's there." if job["phone"] else "."), "ok")
    elif action == "delete":
        db.update(con, job_id, status="closed")
        db.log_comm(con, job_id, "status", "Job closed.", channel="admin")
    elif action == "note":
        text = clean(request.form.get("note_text"), 1000)
        if text:
            db.log_comm(con, job_id, "note", text, channel="admin")
            flash("Note added.", "ok")
    elif action == "referral-send":
        # The owner agreed to this when they sent the form.
        has = {r["repairer_id"]: r for r in db.referrals(con, job_id)}
        picked = []
        for rid in dict.fromkeys(request.form.getlist("repairer_id")):
            rep = db.get_repairer(con, clean(rid, 40))
            if rep and rep["active"] and _repairer_approved(rep) and (rid not in has or has[rid]["status"] == "declined"):
                picked.append(rep)
        if not _can_brief(job):
            flash("Publish the Pulse Check first, then send the repair brief.", "error")
        elif any(r["status"] in ("booked", "done") for r in has.values()):
            flash("This job already has a repairer.", "error")
        elif not picked:
            flash("Pick a repairer first.", "error")
        elif any(_licences_missing(job, rep["id"]) for rep in picked):
            rep = next(rep for rep in picked if _licences_missing(job, rep["id"]))
            flash(f"This job needs {_licence_words(_job_licences(job), 'and')}, and {rep['business'] or rep['name']} "
                  "has no current one on file. Nothing was sent.", "error")
        elif len(picked) > BRIEF_MAX:
            flash(f"Pick up to {BRIEF_MAX} repairers at a time.", "error")
        else:
            names = []
            for rep in picked:
                # Asking someone who passed earlier: let them be told again.
                for c in con.execute("SELECT id FROM comms WHERE job_id = ? AND kind = 'notice'"
                                     " AND (channel IN ('brief', 'lost', 'ranout', 'noreply') AND recipient = ?"
                                     " OR channel LIKE ? AND recipient = 'owner')",
                                     (job_id, "repairer:" + rep["id"], "quote:" + rep["id"] + ":%")).fetchall():
                    con.execute("DELETE FROM texts WHERE notice_id = ?", (c["id"],))
                    con.execute("DELETE FROM comms WHERE id = ?", (c["id"],))
                db.send_referral(con, job_id, rep["id"], True)
                who = rep["business"] or rep["name"]
                names.append(who)
                db.log_comm(con, job_id, "referral",
                            "Repair brief sent to " + who + ".",
                            channel="inbox", recipient="repairer:" + rep["id"])
            if job["status"] == "ready":
                flash("The owner hasn't been told their Pulse Check is ready yet. Text them too.", "error")
            flash("Brief sent to " + (names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1])
                  + ". Text " + ("them" if len(names) > 1 else "it through") + " below so it's seen sooner.", "ok")
        return redirect(url_for("admin_job", job_id=job_id) + "#repairer")
    elif action == "texted":
        # Ben sends via sms: link from his own phone; this just records it.
        audience = clean(request.form.get("audience"), 60)
        sent = request.form.get("sent") == "1"
        if audience == "owner":
            db.log_comm(con, job_id, "texted",
                        "owner: " + ("Text sent marked by Concierge." if sent
                                     else "Text marked not sent by Concierge."),
                        channel="sms (your phone)", recipient=job["phone"] or "")
            if sent and job["status"] == "ready":
                db.update(con, job_id, status="sent", sent_at=db.now())
                db.log_comm(con, job_id, "status",
                            "Status ready -> sent (owner texted).", channel="system")
            elif not sent and job["status"] == "sent":
                latest = next((c for c in db.comms(con, job_id)
                               if c["kind"] == "status"), None)
                if latest and "owner texted" in latest["message"]:
                    db.update(con, job_id, status="ready", sent_at="")
                    db.log_comm(con, job_id, "status",
                                "Status sent -> ready (text unmarked).", channel="system")
            flash("Owner text marked " + ("sent" if sent else "not sent") + ".", "ok")
    elif action == "message":
        text = clean(request.form.get("message_text"), 1000)
        if text:
            db.log_comm(con, job_id, "message", "admin::" + text, channel="admin")
            flash("Message added.", "ok")
    elif action == "ref-manual-complete":
        refs = db.referrals(con, job_id)
        ref = next((r for r in refs
                    if r["id"] == clean(request.form.get("referral_id"), 40)), None)
        if not ref:
            flash("Pick a referral first.", "error")
        elif ref["status"] != "booked":
            flash("Only a booked job can be completed manually.", "error")
        elif not (ref["repairer_done_at"] or ref["owner_done_at"] or ref["review_at"]):
            flash("One side needs to confirm (or request a review) first.", "error")
        else:
            _apply_manual_completion(job, ref)
            flash("Job completed manually.", "ok")
    elif action == "booking-cancel":
        # Days and times are between the owner and the repairer; Concierge can only cancel.
        aid = clean(request.form.get("booking_id"), 40)
        a = db.get_appointment(con, aid) if aid else None
        who = request.form.get("cancelled_by") or ""
        if a and a["job_id"] == job_id and a["status"] == "scheduled" and who not in CANCEL_REASONS:
            flash("Choose what happened, so the fee is right.", "error")
        elif a and a["job_id"] == job_id and a["status"] == "scheduled":
            rep = db.get_repairer(con, a["repairer_id"]) if a["repairer_id"] else None
            v = _appt_view(a)
            fee = request.form.get("fee")
            credit = fee == "credit" if fee in ("credit", "charge") else CANCEL_REASONS[who][1] == "credit"
            db.update_appointment(con, aid, status="cancelled")
            ref = next((r for r in db.referrals(con, job_id) if r["appointment_id"] == aid), None)
            if ref:
                db.update_referral(con, ref["id"], ref["status"], ref["outcome"],
                                   cancelled_by=who, cancelled_at=db.now())
                _set_cancel_fee(ref["id"], credit)
            _run_fees()
            db.log_comm(con, job_id, "appointment",
                        f"Booking cancelled: {v['date_label']} ({v['slot_label']})"
                        + (f" with {rep['business'] or rep['name']}" if rep else "")
                        + f". {CANCEL_REASONS[who][0]}. {_fee_word(credit)}",
                        channel="admin")
            flash("Booking cancelled. " + _fee_word(credit), "ok")
    elif action == "cancel-fee":
        # Change of mind about the fee on a cancelled booking.
        ref = next((r for r in db.referrals(con, job_id)
                    if r["id"] == request.form.get("referral_id") and _booking_cancelled(r)), None)
        credit = request.form.get("fee") == "credit"
        if ref and _set_cancel_fee(ref["id"], credit):
            _run_fees()
            db.log_comm(con, job_id, "appointment", "Fee on the cancelled booking changed. " + _fee_word(credit),
                        channel="admin")
            _post_notice(job_id, "repairer:" + ref["repairer_id"], "cancel-fee:" + db.now(),
                         f"Fee update for the cancelled {job['van'] or 'van'} booking. "
                         + _cancel_fee_note(_referral(ref["id"])), "/repairer#fees")
            flash(_fee_word(credit), "ok")
        elif ref:
            flash("That credit has already come off a bill, so it can't be changed.", "error")
    spot = {"paid": "#payment", "ready": "#pulse-check", "owner-send": "#pulse-check", "note": "#activity", "referral-send": "#repairer",
            "ref-manual-complete": "#repairer", "booking-cancel": "#booking", "cancel-fee": "#booking",
            "texted": "#pulse-check" if request.form.get("audience") == "owner" else "#repairer"}.get(action, "")
    return redirect(url_for("admin_job", job_id=job_id) + spot)  # back to the card they were using


def _days_since(stamp):
    """Whole days since an ISO stamp, as a short phrase: 'today', '1 day ago'."""
    try:
        when = datetime.datetime.fromisoformat(stamp)
    except (TypeError, ValueError):
        return ""
    now = datetime.datetime.now(when.tzinfo) if when.tzinfo else datetime.datetime.now()
    n = (now.date() - when.date()).days
    return "today" if n <= 0 else ("1 day ago" if n == 1 else f"{n} days ago")


def _last_text(job_id, prefix, after):
    """Most recent 'Text sent' log for this job and audience that came at least
    an hour after `after` (so the original send itself is not a reminder)."""
    try:
        floor = (datetime.datetime.fromisoformat(after)
                 + datetime.timedelta(hours=1)).isoformat()
    except (TypeError, ValueError):
        floor = after or ""
    row = con.execute(
        "SELECT created_at FROM comms WHERE job_id = ? AND kind = 'texted'"
        " AND message LIKE ? AND created_at > ? ORDER BY created_at DESC LIMIT 1",
        (job_id, prefix + ": Text sent%", floor)).fetchone()
    return row["created_at"] if row else None


@app.get("/concierge")
@admin_required
def dashboard():
    return render_template("dashboard.html", tasks=_attention(),
                           pretty=pretty, csrf=csrf_token(), **_admin_stats())


@app.post("/concierge/follow-ups/mark")
@admin_required
def followup_mark():
    """A text or call made from Concierge's own phone. Tapping Text marks it by
    itself (quick=1, answered as JSON so it can be undone in place)."""
    if not check_csrf():
        abort(400)
    job_id = clean(request.form.get("job_id"), 40)
    audience = clean(request.form.get("audience"), 60)
    number = lambda k: int(request.form.get(k) or 0) if (request.form.get(k) or "0").isdecimal() else 0
    notice, undo = number("notice"), number("undo")
    undoing = "undo" in request.form
    quick = request.form.get("quick") == "1"
    job = db.get(con, job_id) if job_id else None
    log = 0
    if audience.startswith("welcome:"):
        db.update_repairer(con, audience.split(":", 1)[1], welcome_due=db.now() if undoing else "")
    elif job and (audience == "owner" or audience.startswith("repairer:")):
        if notice and con.execute("SELECT 1 FROM comms WHERE id = ? AND job_id = ? AND kind = 'notice' AND recipient = ?",
                                  (notice, job_id, audience)).fetchone():
            con.execute("UPDATE texts SET done_at = ? WHERE notice_id = ?", ("" if undoing else db.now(), notice))
            con.commit()
        if undoing:
            con.execute("DELETE FROM comms WHERE id = ? AND job_id = ? AND kind = 'texted'", (undo, job_id))
            con.commit()
            latest = next((c for c in db.comms(con, job_id) if c["kind"] == "status"), None)
            if audience == "owner" and not notice and job["status"] == "sent" and latest and "owner texted" in latest["message"]:
                db.update(con, job_id, status="ready", sent_at="")
                db.log_comm(con, job_id, "status", "Status sent -> ready (text unmarked).", channel="system")
        else:
            rep = db.get_repairer(con, audience.split(":", 1)[1]) if audience != "owner" else None
            log = _orig_log_comm(con, job_id, "texted", audience + ": Text sent marked by Concierge.",
                                 channel="sms (your phone)", recipient=(rep["phone"] if rep else job["phone"]) or "")
            g.setdefault("notice_jobs", set()).add(job_id)
            if audience == "owner" and not notice and job["status"] == "ready" and job["report_ready"]:
                db.update(con, job_id, status="sent", sent_at=db.now())
                db.log_comm(con, job_id, "status", "Status ready -> sent (owner texted).", channel="system")
    else:
        abort(404)
    if quick:
        return {"ok": True, "undo": log}
    flash("Put back on your list." if undoing else "Marked as done.", "ok")
    return redirect(url_for("dashboard"))


BRIEF_MAX = 3  # repairers a brief can go to in one send


# What a repairer pays VanPulse when an owner books them: a share of the quote.
# Last month's bookings set the rate and the minimum for the whole of this month.
FEE_TIERS = ((10, 12, 3000), (20, 10, 2500), (None, 8, 2000))  # (up to this many bookings, percent, minimum)
FEE_MAX_CENTS = 15000
OLD_FLAT_FEE_CENTS = 3000  # bookings from before the fee was a percentage
FEE_DUE_DAYS = 7
FEE_OVERDUE_DAYS = 14


def _rate_for(n):
    """The percent earned by n bookings in a month."""
    return next(rate for top, rate, _ in FEE_TIERS if top is None or n <= top)


def _fee_min(rate):
    return next(low for _, r, low in FEE_TIERS if r == rate)


def _fee_for(quote_cents, rate):
    """The fee on a quote, to the nearest dollar, between the minimum and the cap."""
    return min(max(((quote_cents or 0) * rate + 5000) // 10000 * 100, _fee_min(rate)), FEE_MAX_CENTS)


def _month_start(now=None):
    now = now or datetime.datetime.now(datetime.timezone.utc)
    return now.astimezone(_tz(os.environ.get("CONCIERGE_TZ", DEFAULT_TZ))).replace(
        day=1, hour=0, minute=0, second=0, microsecond=0)


def _month_bookings(rid, back=0):
    """A repairer's bookings confirmed this month (back=0) or last month (back=1).

    Ones credited after a cancellation don't count. Last month's total is settled
    when the month ends, so a later cancellation can't change this month's rate."""
    end = _month_start()
    start = _month_start(end - datetime.timedelta(days=1))
    n = 0
    for r in con.execute(
            "SELECT booked_at, cancelled_at, fee_waived_at, fee_credit FROM referrals"
            " WHERE repairer_id = ? AND status IN ('booked', 'done') AND booked_at != ''", (rid,)):
        booked = _ts(r["booked_at"])
        if not booked or not (start <= booked < end if back else booked >= end):
            continue
        credited = r["fee_waived_at"] or (r["fee_credit"] and (r["cancelled_at"] or r["booked_at"]))
        if not credited or (back and _ts(credited) and _ts(credited) >= end):
            n += 1
    return n


def _fee_rate(rid):
    """The percent this repairer pays on bookings this month, set by last month's."""
    return _rate_for(_month_bookings(rid, back=1))


def _ref_fee(ref):
    """The whole fee on one booking."""
    return OLD_FLAT_FEE_CENTS if ref["fee_cents"] is None else ref["fee_cents"]


def _ref_fee_due(ref):
    """What's left of it after any credit."""
    return _ref_fee(ref) - (ref["fee_off_cents"] or 0)


def _credit_left(ref):
    """What a cancelled booking still has to come off another bill. A fee that was
    paid gives back all of it; an unpaid one only the credit spent on it."""
    if ref["fee_credit"] != "owed":
        return 0
    return (ref["fee_off_cents"] if ref["fee_waived_at"] else _ref_fee(ref)) - (ref["fee_credit_used"] or 0)


def _fee_basis(ref):
    """How a fee was worked out, in a few words."""
    if ref["fee_rate"] is None:
        return "flat fee"
    exact = (ref["quote_amount_cents"] or 0) * ref["fee_rate"] / 100
    if ref["fee_cents"] > exact + 50:
        return "minimum fee"
    if ref["fee_cents"] < exact - 50:
        return "most we charge"
    return f"{ref['fee_rate']}% of {_money_cents(ref['quote_amount_cents'])}"


def _fee_steps(n):
    """Next month's possible fees, marking the one n bookings earns, and how many
    more bookings reach the next one down (0 when already on the lowest)."""
    steps, low = [], 0
    for top, rate, least in FEE_TIERS:
        steps.append({"rate": rate, "min": least, "on": rate == _rate_for(n), "from": low,
                      "words": f"Up to {top}" if not low else f"{low} to {top}" if top else f"{low} or more"})
        low = (top or 0) + 1
    i = next(k for k, s in enumerate(steps) if s["on"])
    nxt = steps[i + 1] if i + 1 < len(steps) else None
    return {"steps": steps, "more": nxt["from"] - n if nxt else 0, "next": nxt}


def _fee_table(quote_cents=50000):
    """The fee rates for the sign-up form, with what each costs on a typical quote."""
    return {"quote": quote_cents, "max": FEE_MAX_CENTS,
            "tiers": [dict(st, example=_fee_for(quote_cents, st["rate"]),
                           width=round(100 * st["rate"] / FEE_TIERS[0][1]))
                      for st in _fee_steps(0)["steps"]]}


app.jinja_env.globals["fee_table"] = _fee_table
app.jinja_env.globals["money"] = lambda cents: _money_cents(cents)


def _no_fees():
    return {"unbilled": [], "billed_unpaid": [], "paid_n": 0, "waived_n": 0, "credits": 0,
            "owed_cents": 0, "unbilled_cents": 0, "credit_cents": 0, "overdue": False}


def _fee_date(value):
    try:
        return datetime.datetime.fromisoformat(
            (value or "").replace("Z", "+00:00")).date()
    except ValueError:
        return None


def _fee_summaries(now=None):
    """Per-repairer VanPulse referral-fee position from booked/done referrals.

    The fee is locked in at owner-confirmed booking and invoiced monthly in
    arrears by _run_fees(). See CANCEL_REASONS for cancelled bookings."""
    by = {}
    rows = con.execute(
        "SELECT r.id, r.repairer_id, r.status, r.booked_at, r.fee_billed_at,"
        " r.fee_paid_at, r.fee_waived_at, r.fee_credit, r.fee_cents, r.fee_rate, r.fee_off_cents,"
        " r.fee_credit_used, r.quote_amount_cents, j.van AS van, j.suburb AS suburb,"
        " j.id AS job_id"
        " FROM referrals r JOIN jobs j ON j.id = r.job_id"
        " WHERE r.status IN ('booked', 'done')"
        " ORDER BY r.booked_at, r.id").fetchall()
    today = (now or datetime.datetime.now(datetime.timezone.utc)).date()
    for row in rows:
        d = dict(row)
        s = by.setdefault(d["repairer_id"], _no_fees())
        d["due_cents"], d["basis"] = _ref_fee_due(d), _fee_basis(d)
        if d.get("fee_credit") == "owed":
            s["credits"] += 1
            s["credit_cents"] += _credit_left(d)
        if d.get("fee_waived_at") or d.get("fee_credit"):
            s["waived_n"] += 1
        elif d.get("fee_paid_at"):
            s["paid_n"] += 1
        elif d.get("fee_billed_at"):
            s["billed_unpaid"].append(d)
            s["owed_cents"] += d["due_cents"]
            billed = _fee_date(d["fee_billed_at"])
            if billed and (today - billed).days > FEE_OVERDUE_DAYS:
                s["overdue"] = True
        else:
            s["unbilled"].append(d)
            s["unbilled_cents"] += d["due_cents"]
    return by


def _fee_overdue_ids():
    return {rid for rid, s in _fee_summaries().items() if s["overdue"]}


def _fees_mode():
    """How repairers pay fees: 'stripe', 'test' (local testing only) or ''."""
    if (os.environ.get("STRIPE_SECRET_KEY", "").strip()
            and os.environ.get("STRIPE_WEBHOOK_SECRET", "").strip()):
        return "stripe"
    return "test" if ACCOUNT_SWITCH else ""


def _fee_day(stamp, tzname):
    t = _ts(stamp)
    return t.astimezone(_tz(tzname)).date() if t else None


def _short_date(d):
    return f"{d.day} {d:%b}" if d else ""


def _next_invoice_day(today):
    return (today.replace(day=1) + datetime.timedelta(days=32)).replace(day=1)


# Why a booking was cancelled, and what that means for the repairer's fee.
# Concierge can choose differently for an exception.
CANCEL_REASONS = {
    "owner": ("The owner cancelled", "credit"),
    "owner-absent": ("The owner wasn't there", "credit"),
    "price": ("The owner said no to a new price on the day", "credit"),
    "repairer": ("The repairer cancelled", "charge"),
    "repairer-went": ("The repairer went, but the job didn't go ahead", "charge"),
}


def _fee_word(credit):
    return "The VanPulse fee is credited." if credit else "The VanPulse fee still applies."


def _referral(ref_id):
    return con.execute("SELECT * FROM referrals WHERE id = ?", (ref_id,)).fetchone()


def _cancel_fee_note(ref):
    """What the repairer is told about the fee on a cancelled booking."""
    if ref["fee_on_cancel"] == "charge":
        return f"The {_money_cents(_ref_fee(ref))} VanPulse fee still applies."
    if ref["fee_credit"] and ref["fee_paid_at"]:
        return f"Your {_money_cents(_ref_fee(ref))} VanPulse fee is credited and comes off what you owe next."
    return f"You won't be charged the {_money_cents(_ref_fee(ref))} VanPulse fee."


def _waive_fee(ref_id, stamp):
    """Drop an unpaid fee. Any credit already put towards it goes back to the repairer."""
    con.execute("UPDATE referrals SET fee_waived_at = ?, fee_credit = CASE WHEN fee_off_cents > 0"
                " AND fee_credit = '' THEN 'owed' ELSE fee_credit END WHERE id = ?", (stamp, ref_id))


def _set_cancel_fee(ref_id, credit):
    """Credit or charge the fee on a cancelled booking. A fee already paid
    becomes a credit against the next one. False if any of that credit is spent."""
    ref = _referral(ref_id)
    if credit:
        if ref["fee_paid_at"]:
            con.execute("UPDATE referrals SET fee_on_cancel = 'credit',"
                        " fee_credit = CASE fee_credit WHEN '' THEN 'owed' ELSE fee_credit END WHERE id = ?", (ref_id,))
        else:
            con.execute("UPDATE referrals SET fee_on_cancel = 'credit' WHERE id = ?", (ref_id,))
            _waive_fee(ref_id, db.now())
    else:
        if ref["fee_credit"] == "used" or ref["fee_credit_used"]:
            return False
        con.execute("UPDATE referrals SET fee_on_cancel = 'charge', fee_credit = '' WHERE id = ?", (ref_id,))
        if ref["fee_waived_at"]:  # charge it after all, on the next bill
            con.execute("UPDATE referrals SET fee_waived_at = '', fee_billed_at = '' WHERE id = ?", (ref_id,))
    con.commit()
    return True


def _use_fee_credits(stamp):
    """Put each credit towards that repairer's oldest unpaid bills. One credit can
    cover part of a fee, or be spread over several."""
    for c in con.execute("SELECT * FROM referrals WHERE fee_credit = 'owed'"
                         " ORDER BY cancelled_at, id").fetchall():
        left = _credit_left(c)
        for owed in con.execute("SELECT * FROM referrals WHERE repairer_id = ? AND status IN ('booked', 'done')"
                           " AND fee_billed_at != '' AND fee_paid_at = '' AND fee_waived_at = ''"
                           " ORDER BY fee_billed_at, booked_at, id", (c["repairer_id"],)).fetchall():
            if left <= 0:
                break
            due = _ref_fee_due(owed)
            take = min(left, due)
            left -= take
            con.execute("UPDATE referrals SET fee_off_cents = fee_off_cents + ? WHERE id = ?", (take, owed["id"]))
            con.execute("UPDATE referrals SET fee_credit_used = fee_credit_used + ? WHERE id = ?", (take, c["id"]))
            if take == due:
                con.execute("UPDATE referrals SET fee_paid_at = ?, fee_covered_by = ? WHERE id = ?",
                            (stamp, c["id"], owed["id"]))
        if left <= 0:
            con.execute("UPDATE referrals SET fee_credit = 'used' WHERE id = ?", (c["id"],))
    con.commit()


def _run_fees(now=None):
    """VanPulse fees look after themselves. Safe to run any number of times.

    Credits cancelled bookings (unless Concierge chose to charge), bills every
    booking made before this month, takes off any credits, and tells the repairer when an invoice is ready or overdue. Billing waits
    until repairers have a way to pay."""
    tzname = os.environ.get("CONCIERGE_TZ", DEFAULT_TZ)
    now = now or datetime.datetime.now(datetime.timezone.utc)
    stamp = now.astimezone(datetime.timezone.utc).isoformat(timespec="seconds")
    for r in con.execute(
        "SELECT id FROM referrals WHERE status = 'booked'"
        " AND fee_waived_at = '' AND fee_paid_at = '' AND repairer_done_at = ''"
        " AND fee_on_cancel = '' AND appointment_id IN (SELECT id FROM appointments WHERE status = 'cancelled')").fetchall():
        _waive_fee(r["id"], stamp)
    con.commit()
    if not _fees_mode():
        return
    month = _month_start(now)
    due = con.execute(
        "SELECT id, repairer_id, job_id, booked_at FROM referrals"
        " WHERE status IN ('booked', 'done') AND booked_at != ''"
        " AND fee_billed_at = '' AND fee_waived_at = '' AND fee_paid_at = ''"
        " ORDER BY booked_at").fetchall()
    bills = {}
    for r in due:
        if _ts(r["booked_at"]) and _ts(r["booked_at"]) < month:
            bills.setdefault(r["repairer_id"], []).append(r)
    for rid, refs in bills.items():
        for r in refs:
            con.execute("UPDATE referrals SET fee_billed_at = ? WHERE id = ? AND fee_billed_at = ''",
                        (stamp, r["id"]))
        con.commit()
    _use_fee_credits(stamp)
    for rid, refs in bills.items():
        n = len(refs)
        after = [_referral(r["id"]) for r in refs]
        off = sum(r["fee_off_cents"] or 0 for r in after)
        due = sum(_ref_fee_due(r) for r in after)
        credit = _money_cents(off)
        bookings = f"{n} booking{'' if n == 1 else 's'}"
        pay_by = now.astimezone(_tz(tzname)).date() + datetime.timedelta(days=FEE_DUE_DAYS)
        _post_notice(refs[-1]["job_id"], "repairer:" + rid, f"fees:{month:%Y-%m}",
                     f"Your {credit} credit covered your VanPulse fees for {bookings}. Nothing to pay." if not due else
                     f"Your VanPulse fees are ready: {_money_cents(due)} for {bookings}"
                     + (f", after a {credit} credit" if off else "") + f". Please pay by {_short_date(pay_by)}.",
                     "/repairer#fees")
    for rid, f in _fee_summaries(now).items():
        if f["overdue"]:
            oldest = f["billed_unpaid"][0]
            _post_notice(oldest["job_id"], "repairer:" + rid, "fees-overdue:" + oldest["id"],
                         f"Your VanPulse fees are overdue: {_money_cents(f['owed_cents'])}."
                         " New briefs pause until they're paid.", "/repairer#fees")


_fees_checked = 0.0


@app.before_request
def _fees_tick():
    """No scheduler needed: normal traffic finishes past bookings and runs the
    fees, at most every 10 minutes."""
    global _fees_checked
    if request.endpoint == "static" or time.time() - _fees_checked < 600:
        return
    _fees_checked = time.time()
    for job in (_finish_past_bookings, _run_fees, _remind_tomorrow, _chase_answers):
        try:
            job()
        except Exception as e:  # never break a page over this
            app.logger.warning("%s failed: %s", job.__name__, e)


def _stripe_checkout(fields):
    """Create a Stripe Checkout session; returns Stripe's JSON."""
    req = urllib.request.Request(
        "https://api.stripe.com/v1/checkout/sessions",
        data=urllib.parse.urlencode(fields).encode("utf-8"),
        headers={"Authorization": "Bearer " + os.environ["STRIPE_SECRET_KEY"].strip()})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode("utf-8"))


def _settle_fees(session_id, payment_ref):
    """Mark the fees in one payment paid, once. Returns the payment row or None."""
    pay = con.execute("SELECT * FROM fee_payments WHERE session_id = ?", (session_id,)).fetchone()
    if not pay:
        return None
    cur = con.execute("UPDATE fee_payments SET paid_at = ?, payment_ref = ?"
                      " WHERE session_id = ? AND paid_at = ''",
                      (db.now(), str(payment_ref)[:80], session_id))
    if not cur.rowcount:
        con.commit()
        return pay
    settled = 0  # cents
    ids = pay["ref_ids"].split(",")
    for fid in ids:
        if con.execute("UPDATE referrals SET fee_paid_at = ? WHERE id = ?"
                       " AND fee_paid_at = '' AND fee_waived_at = ''", (db.now(), fid)).rowcount:
            settled += _ref_fee_due(_referral(fid))
    con.commit()
    ref = con.execute("SELECT job_id FROM referrals WHERE id = ?", (ids[-1],)).fetchone()
    job = db.get(con, ref["job_id"]) if ref else None
    if job:
        rep = db.get_repairer(con, pay["repairer_id"])
        name = (rep["business"] or rep["name"]) if rep else pay["repairer_id"]
        extra = pay["amount_cents"] - settled
        notify_ben(job, "fees-paid", f"Fees paid: {name}",
                   f"{name} paid {_money_cents(pay['amount_cents'])} in VanPulse fees ({payment_ref})."
                   + (" Some of those fees had already been paid or credited, so a refund of"
                      f" {_money_cents(extra)} may be due." if extra > 0 else ""))
    return pay


@app.post("/repairer/fees/pay")
@repairer_required
def repairer_fees_pay():
    if not check_csrf():
        abort(400, "Bad form token. Go back and try again.")
    back = url_for("repairer_dashboard") + "#fees"
    rep = db.get_repairer(con, session.get("repairer_id") or "")
    fees = _fee_summaries().get(rep["id"], _no_fees()) if rep else _no_fees()
    owed, cents = fees["billed_unpaid"], fees["owed_cents"]
    mode = _fees_mode()
    if not owed or not mode:
        flash("You have no fees to pay right now.", "ok")
        return redirect(back)
    if mode == "test":
        sid = "test_" + secrets.token_hex(8)
    else:
        fields = {
            "mode": "payment", "client_reference_id": "FEES-" + rep["id"],
            "line_items[0][quantity]": 1,
            "line_items[0][price_data][currency]": "aud",
            "line_items[0][price_data][unit_amount]": cents,
            "line_items[0][price_data][product_data][name]": f"VanPulse fees for {len(owed)} booking{'' if len(owed) == 1 else 's'}",
            "success_url": base_url() + url_for("repairer_dashboard") + "?fees=paid#fees",
            "cancel_url": base_url() + back,
        }
        if rep["email"]:
            fields["customer_email"] = rep["email"]
        try:
            made = _stripe_checkout(fields)
            sid, pay_url = made["id"], made["url"]
        except (OSError, ValueError, KeyError) as e:
            app.logger.warning("fee checkout failed: %s", e)
            flash("The card page didn't open. Please try again in a minute.", "error")
            return redirect(back)
    con.execute("INSERT INTO fee_payments (session_id, repairer_id, ref_ids, amount_cents, created_at)"
                " VALUES (?, ?, ?, ?, ?)",
                (sid, rep["id"], ",".join(f["id"] for f in owed), cents, db.now()))
    con.commit()
    if mode == "test":
        _settle_fees(sid, sid)
        flash(f"Test payment of {_money_cents(cents)} recorded. No card was charged.", "ok")
        return redirect(back)
    return redirect(pay_url, code=303)


PAYMENT_METHODS = ["Cash", "EFTPOS", "Bank Transfer"]
SIGNUP_CATEGORIES = ["Fridge", "Water pumps and plumbing", "Hot water", "Gas",
                     "12V power and battery", "240V power", "Air-conditioning",
                     "Brakes and running gear", "Chassis servicing", "House servicing", "General repairs"]
LICENSE_TYPES = ["Electrical", "Gas", "Refrigeration", "Plumbing"]
SERVICE_TYPES = ["Mobile", "Workshop"]
LICENSE_DIR = os.path.join(DATA_DIR, "licenses")
# Work a repairer can only offer with a current licence on file: any one of these.
CATEGORY_LICENCES = {"Gas": ["Gas"], "240V power": ["Electrical"], "Air-conditioning": ["Refrigeration", "Electrical"]}
LICENCE_WORDS = {"Electrical": "an electrical licence", "Gas": "a gas licence",
                 "Refrigeration": "a refrigeration licence", "Plumbing": "a plumbing licence"}
RADIUS_KM = (10, 25, 50, 75, 100, 150, 200, 300)
WORKSHOP_KM = 50  # how far an owner is asked to tow to a workshop


def _licence_words(kinds, joiner="or"):
    """"a gas licence", "a refrigeration or electrical licence"."""
    words = [LICENCE_WORDS[k] for k in kinds]
    if len(words) < 2:
        return "".join(words)
    return words[0].replace(" licence", "") + f" {joiner} " + words[1].split(" ", 1)[1]


def _categories_unlicensed(categories, held):
    """The ticked categories that need a licence they don't have."""
    return [c for c in CATEGORY_LICENCES if c in categories and not set(CATEGORY_LICENCES[c]) & set(held)]


def _job_licences(job):
    """The licences this repair needs. The builder works them out from the likely
    cause; Pulse Checks from before it did go by the part of the van."""
    if _is_service(job):
        return []
    state = db.report_state(job)
    if isinstance(state.get("licences"), list):
        return [k for k in LICENSE_TYPES if k in state["licences"]]
    branch = state.get("branch") or BRANCH.get((job["category"] or "").lower(), "other")
    if state.get("diy") == "trade" or branch in ("gas", "240v"):
        return {"gas": ["Gas"], "fridge": ["Gas"], "hotwater": ["Gas"], "aircon": ["Electrical"]}.get(branch, ["Electrical"])
    return []


def _licences_missing(job, repairer_id):
    held = _current_licenses(_license_docs(repairer_id))
    return [k for k in _job_licences(job) if k not in held]


app.jinja_env.globals.update(radius_options=RADIUS_KM, address_search_on=lambda: bool(GEO_KEY),
                             category_licences=CATEGORY_LICENCES, licence_words=_licence_words)


# ---------------------------------------------------------------- addresses
# Geoapify finds addresses as they're typed and gives their map point, which is
# what a mobile repairer's distance is measured from. Its results may be kept.
# Without GEOAPIFY_KEY, addresses are typed in full and matched by region.
GEO_KEY = os.environ.get("GEOAPIFY_KEY", "").strip()
_geo_rest = {"until": 0.0}
_geo_seen = {}


def _geo_get(path, **params):
    """Results from Geoapify, or None when it can't be reached."""
    if not GEO_KEY or time.time() < _geo_rest["until"]:
        return None
    q = urllib.parse.urlencode(dict(params, filter="countrycode:au", lang="en", format="json", apiKey=GEO_KEY))
    try:
        with urllib.request.urlopen("https://api.geoapify.com/v1/geocode/" + path + "?" + q, timeout=4) as resp:
            return json.loads(resp.read(400_000)).get("results") or []
    except (OSError, ValueError) as e:
        _geo_rest["until"] = time.time() + 60  # don't hold pages up while it's down
        app.logger.warning("address search failed: %s", type(e).__name__)
        return None


def _address_signer():
    from itsdangerous import URLSafeSerializer
    return URLSafeSerializer(app.secret_key, salt="address")


def _address_option(x, typed):
    """One search result as a line to pick, or None when it isn't a street address."""
    street, code = x.get("street") or "", x.get("postcode") or ""
    if not street or not code or x.get("lat") is None:
        return None
    number = x.get("housenumber") or ""
    at = typed.lower().find(street.split()[0].lower())
    lead = typed[:at].strip(" ,") if at > 0 else ""
    sure = bool(number)
    # Keep "Unit 3/12" as typed, and a number the map doesn't have yet.
    if lead and re.search(r"\d", lead) and (not number or re.search(r"(?<!\d)" + re.escape(number) + "$", lead, re.I)):
        number = lead
    if not number:
        return None
    place = " ".join(p for p in (x.get("suburb") or x.get("city") or x.get("town") or x.get("village") or x.get("county") or "",
                                 x.get("state_code") or x.get("state") or "", code) if p)
    label = f"{number} {street}, {place}"
    return {"label": label, "pick": _address_signer().dumps(
        {"t": label, "p": place, "y": round(x["lat"], 5), "x": round(x["lon"], 5), "ok": "yes" if sure else "street"})}


@app.post("/address/search")
def address_search():
    """Addresses matching what's been typed so far."""
    if not check_csrf():
        abort(400)
    now, who = time.time(), request.remote_addr or ""
    recent = [t for t in _geo_seen.get(who, []) if now - t < 60]
    if len(_geo_seen) > 500:
        _geo_seen.clear()
    typed = clean(request.form.get("q"), 160)
    if len(typed) < 5 or len(recent) >= 60:
        return {"ok": True, "items": []}
    _geo_seen[who] = recent + [now]
    found = _geo_get("autocomplete", text=typed, limit=8, bias="proximity:153.0,-27.0")
    items = []
    for x in found or []:
        o = _address_option(x, typed)
        if o and o["label"] not in [i["label"] for i in items]:
            items.append(o)
    return {"ok": found is not None, "items": items[:5]}


def _place_point(suburb, postcode=""):
    """(lat, lng) of a suburb, looked up once and kept. None when unknown."""
    code = areas.postcode_of(postcode, suburb)
    name = re.sub(r"\s*\b\d{4}\b", "", areas.plain(suburb)).strip()
    if not code and not areas.locate(suburb):
        return None  # could be anywhere in the country
    key = " ".join(x for x in (name, code) if x)
    if not key:
        return None
    row = con.execute("SELECT * FROM places WHERE place = ?", (key,)).fetchone()
    if row and (row["lat"] is not None or row["at"] > db._days_ago(7)):
        return (row["lat"], row["lng"]) if row["lat"] is not None else None
    found = _geo_get("search", text=key + ("" if code else " QLD"), limit=1)
    if found is None:
        return None
    x = found[0] if found else {}
    con.execute("INSERT OR REPLACE INTO places (place, lat, lng, at) VALUES (?, ?, ?, ?)",
                (key, x.get("lat"), x.get("lon"), db.now()))
    con.commit()
    return (x["lat"], x["lon"]) if x.get("lat") is not None else None


def _km(a, b):
    """Straight-line distance between two (lat, lng) points."""
    la, lb = math.radians(a[0]), math.radians(b[0])
    h = (math.sin((lb - la) / 2) ** 2
         + math.cos(la) * math.cos(lb) * math.sin(math.radians(b[1] - a[1]) / 2) ** 2)
    return 12742 * math.asin(math.sqrt(h))


def _covers(rep, suburb, postcode=""):
    """Whether this repairer takes jobs at this place. None: can't tell."""
    if rep["lat"] is not None and rep["service_type"]:
        point = _place_point(suburb, postcode)
        if point:
            km = _km((rep["lat"], rep["lng"]), point)
            if rep["service_type"] == "Mobile":
                return km <= (rep["radius_km"] or 0)
            if km <= WORKSHOP_KM:
                return True
    return areas.covers(rep["area"] or "", suburb, postcode)


def _address_fields(service_type, was=None):
    """(what to save, error) from the service type part of a repairer form."""
    was = dict(was) if was else {}
    shop = service_type == "Workshop"
    col = "workshop_address" if shop else "service_address"
    text = clean(request.form.get(col), 200)
    radius = int(clean(request.form.get("radius_km"), 5)) if (request.form.get("radius_km") or "").isdigit() else 0
    out = {col: text}
    if not shop:
        out["radius_km"] = radius if radius in RADIUS_KM else 0
    if not text:
        return out, f"Please add {'the workshop' if shop else 'the service'} address."
    try:
        pick = _address_signer().loads(request.form.get(col + "_pick") or "")
    except Exception:  # noqa: BLE001 - none picked, or not one of ours
        pick = None
    if pick and pick.get("t") == text:
        place = pick["p"]
        out.update(lat=pick["y"], lng=pick["x"], address_ok=pick["ok"])
    elif (was.get("area") and text == was.get(col) and was.get("service_type") == service_type
          and (was.get("lat") is not None or not GEO_KEY)):
        place = re.sub(r"^Within \d+ km of ", "", was["area"])
    else:
        tail = text.split(",")[-1].strip() if "," in text else ""
        code = areas.postcode_of(tail, text[-12:])
        if not code:
            return out, "Please pick the address from the list, or include its suburb and postcode."
        place = tail if re.search(r"[A-Za-z]", tail) else " ".join(text.split(",")[-2:]).strip()
        if re.match(r"\d", place) and re.search(r"[A-Za-z]", place):  # typed with no commas: leave the street out
            place = code
        hit = (_geo_get("search", text=text, limit=1) or [{}])[0]
        if hit.get("postcode") == code and hit.get("street") and hit.get("lat") is not None:
            point, ok = (hit["lat"], hit["lon"]), "yes" if hit.get("housenumber") else "street"
        else:
            point, ok = _place_point(place, code), ""
        out.update(lat=point[0] if point else None, lng=point[1] if point else None, address_ok=ok)
    if not shop and not out["radius_km"]:
        return out, "Please choose how far you travel."
    out["area"] = place if shop else f"Within {out['radius_km']} km of {place}"
    return out, ""


ABN_WEIGHTS = (10, 1, 3, 5, 7, 9, 11, 13, 15, 17, 19)


def _clean_abn(value):
    """The 11 digits of a real ABN, or "" when its built-in checksum is wrong."""
    if ACCOUNT_SWITCH:  # testing: any number will do
        return re.sub(r"\D", "", value or "")[:11]
    digits = re.sub(r"[\s.-]", "", value or "")
    if not re.fullmatch(r"[1-9][0-9]{10}", digits):
        return ""
    total = sum((int(d) - (i == 0)) * w for i, (d, w) in enumerate(zip(digits, ABN_WEIGHTS)))
    return digits if total % 89 == 0 else ""


def _format_abn(abn):
    return " ".join((abn[:2], abn[2:5], abn[5:8], abn[8:])).strip() if abn else ""


def _abn_change(typed, current):
    """(abn to save, error) for an edit form. Accounts from before ABNs were asked
    for can leave it blank; once there is one it can be changed but not removed."""
    if not (typed or "").strip():
        return current, "Please add an ABN." if current else ""
    abn = _clean_abn(typed)
    return (abn, "") if abn else (current, "That ABN doesn't look right. Please check the 11 digits.")


app.jinja_env.filters["abn"] = _format_abn


def _clean_rate(value):
    digits = re.sub(r"\D", "", value or "")
    if not digits:
        return ""
    n = int(digits)
    return str(n) if 0 < n <= 999 else ""


def _clean_callout(value):
    """A call-out fee in whole dollars. "0" means they don't charge one, "" means not answered."""
    digits = re.sub(r"\D", "", value or "")
    return str(int(digits)) if digits and int(digits) <= 999 else ""


def _license_status(expires_at):
    exp = (expires_at or "").strip()
    if not exp:
        return "current"
    try:
        d = datetime.date.fromisoformat(exp)
    except ValueError:
        return "current"
    today = datetime.datetime.now(datetime.timezone.utc).date()
    if d < today:
        return "expired"
    if (d - today).days <= 30:
        return "expiring"
    return "current"


def _license_docs(repairer_id):
    docs = []
    for row in db.repairer_licenses(con, repairer_id):
        d = dict(row)
        d["status"] = _license_status(d.get("expires_at"))
        docs.append(d)
    return docs


def _current_licenses(docs):
    """Licence types backed by an uploaded doc that has not expired.
    A repairer is only shown as licensed for these; ticked/declared
    licences without current docs do not count."""
    held = {doc["license_type"] for doc in docs
            if doc.get("license_type") and doc.get("status") != "expired"}
    return [t for t in LICENSE_TYPES if t in held]


def _worst_doc_status(docs):
    for s in ("expired", "expiring", "current"):
        if any(d["status"] == s for d in docs):
            return s
    return ""


def _save_repairer_logo(rid, upload):
    if not upload or not upload.filename:
        return ""
    ext = os.path.splitext(upload.filename)[1].lower()
    if ext not in (".png", ".jpg", ".jpeg", ".webp"):
        return ""
    blob = upload.read(2_000_001)
    if not blob or len(blob) > 2_000_000:
        return ""
    logo_dir = os.path.join(HERE, "static", "img", "repairer-logos")
    os.makedirs(logo_dir, exist_ok=True)
    name = rid + ext
    with open(os.path.join(logo_dir, name), "wb") as f:
        f.write(blob)
    old = db.get_repairer(con, rid)
    if old and old["logo_path"] and old["logo_path"] != name:
        try:
            os.remove(os.path.join(logo_dir, old["logo_path"]))
        except OSError:
            pass
    db.update_repairer(con, rid, logo_path=name)
    return name


@app.get("/concierge/repairers")
@admin_required
def repairer_admin():
    palette = ["#0d4472", "#1498dd", "#1f6b46", "#b45f12", "#6d4c9f", "#8c3a22"]
    fee_by = _fee_summaries()
    rows = []
    applications = []
    for r in db.repairers(con):
        d = dict(r)
        found = areas.regions_in(d["area"] or "")
        d["covers"] = [x for x in areas.REGIONS if x in found]
        d["sms_href"] = (sms_href(d["phone"],
                                  "Hi " + (d["business"] or d["name"])
                                  + ", Ben from VanPulse here.")
                         if d["phone"] else "")
        words = (d["business"] or d["name"] or "?").split()
        d["initials"] = "".join(w[0] for w in words[:2]).upper()
        d["logo_color"] = palette[sum(d["id"].encode()) % len(palette)]
        d["payment_list"] = [p.strip() for p in (d.get("payments") or "").split(",")
                             if p.strip()]
        d["license_docs"] = _license_docs(d["id"])
        d["license_list"] = _current_licenses(d["license_docs"])
        d["doc_status"] = _worst_doc_status(d["license_docs"])
        fee = d["fees"] = fee_by.get(d["id"], _no_fees())
        d["fee_unbilled"] = fee["unbilled"]
        d["fee_billed_unpaid"] = fee["billed_unpaid"]
        d["fee_paid_n"] = fee["paid_n"]
        d["fee_waived_n"] = fee["waived_n"]
        d["fee_credits"] = fee["credits"]
        d["fee_overdue"] = fee["overdue"]
        status = d.get("approval_status") or "approved"
        if status == "pending":
            applications.append(d)
        elif status != "rejected":
            rows.append(d)
    applications.sort(key=lambda d: d.get("created_at") or "")
    _ev = _ref_events()
    _tzn = os.environ.get("CONCIERGE_TZ", DEFAULT_TZ)
    for d in rows:
        st = _stats_for([e for e in _ev if e["rid"] == d["id"]], "month", _tzn)
        rows_by = {x["label"]: x for x in st["rows"]}
        d["month_summary"] = (f'{rows_by["Booked"]["n"]} booked ({rows_by["Booked"]["value"]}) \u00b7 '
                              f'{rows_by["Completed"]["n"]} completed \u00b7 {st["win_rate"]} win rate')
    return render_template("repairers.html", repairers=rows, applications=applications,
                           next_invoice=_short_date(_next_invoice_day(datetime.datetime.now(_tz(_tzn)).date())),
                           fees_mode=_fees_mode(), waiting=_waiting_places(),
                           payment_methods=PAYMENT_METHODS,
                           license_types=LICENSE_TYPES,
                           service_types=SERVICE_TYPES, signup_categories=SIGNUP_CATEGORIES,
                           counts=db.counts(con), csrf=csrf_token())


@app.post("/concierge/repairers")
@admin_required
def repairer_admin_post():
    if not check_csrf():
        abort(400)
    action = request.form.get("action")
    service_type = clean(request.form.get("service_type"), 20)
    fields = {
        "name": clean(request.form.get("name"), 120),
        "business": clean(request.form.get("business"), 120),
        "phone": clean(request.form.get("phone"), 40),
        "email": clean(request.form.get("email"), 120),
        "payments": ", ".join(m for m in PAYMENT_METHODS
                              if m in request.form.getlist("payments")),
        "hourly_rate": _clean_rate(request.form.get("hourly_rate")),
        "callout_fee": _clean_callout(request.form.get("callout_fee")),
        "service_type": service_type if service_type in SERVICE_TYPES else "",
        "licenses": ", ".join(m for m in LICENSE_TYPES
                              if m in request.form.getlist("licenses")),
        "notes": clean(request.form.get("notes"), 500),
    }
    abn_error = where_error = licence_error = ""
    licences = []
    if action in ("add", "edit"):
        was = db.get_repairer(con, clean(request.form.get("repairer_id"), 40)) if action == "edit" else None
        ticked = _ticked_categories(was)
        fields["categories"] = ", ".join(ticked)
        if fields["service_type"]:
            where, where_error = _address_fields(fields["service_type"], was)
            fields.update(where)
        licences, licence_error = _category_licences(ticked, _current_licenses(_license_docs(was["id"])) if was else [])
        fields["abn"], abn_error = _abn_change(request.form.get("abn"), (was["abn"] if was else "") or "")
    new_pw = request.form.get("password") or ""
    if new_pw.strip():
        fields["password_hash"] = generate_password_hash(new_pw[:200])
    if action in ("add", "edit") and not fields["callout_fee"]:
        flash("Please add the repairer's call-out fee, or 0 if they don't charge one.", "error")
    elif action in ("add", "edit") and not fields["hourly_rate"]:
        flash("Please add the repairer's hourly rate. Estimates are worked out from it.", "error")
    elif action == "waiting-done":
        ids = [int(x) for x in (request.form.get("ids") or "").split(",") if x.isdigit()][:500]
        con.executemany("UPDATE waitlist SET told_at = ? WHERE id = ? AND told_at = ''", [(db.now(), i) for i in ids])
        con.commit()
        flash("Taken off the waiting list.", "ok")
    elif action in ("add", "edit") and not fields["service_type"]:
        flash("Please pick how the repairer works: mobile or workshop.", "error")
    elif where_error or licence_error:
        flash(where_error or licence_error, "error")
    elif action in ("add", "edit") and not fields["payments"]:
        flash("Please tick at least one payment type the repairer accepts.", "error")
    elif abn_error:
        flash(abn_error, "error")
    elif action == "add":
        if not fields["name"]:
            flash("A repairer needs a name.", "error")
        else:
            rid = db.add_repairer(con, **fields)
            for licence in licences:
                _save_licence(rid, licence)
            _save_repairer_logo(rid, request.files.get("logo"))
            flash("Repairer added.", "ok")
    elif action == "edit":
        rid = clean(request.form.get("repairer_id"), 40)
        if rid and db.get_repairer(con, rid):
            if not fields["name"]:
                fields["name"] = db.get_repairer(con, rid)["name"]
            db.update_repairer(con, rid, **fields)
            for licence in licences:
                _save_licence(rid, licence)
            _save_repairer_logo(rid, request.files.get("logo"))
            flash("Repairer saved.", "ok")
    elif action == "delete":
        rid = clean(request.form.get("repairer_id"), 40)
        row = db.get_repairer(con, rid) if rid else None
        if row:
            linked = con.execute(
                "SELECT COUNT(*) AS n FROM referrals WHERE repairer_id = ?", (rid,)
            ).fetchone()["n"]
            if linked:
                db.update_repairer(con, rid, active=0)
                flash("That repairer has briefs linked, so it was deactivated "
                      "instead of deleted.", "error")
            else:
                con.execute("DELETE FROM repairers WHERE id = ?", (rid,))
                con.commit()
                flash("Repairer deleted.", "ok")
    elif action == "toggle":
        rid = clean(request.form.get("repairer_id"), 40)
        row = db.get_repairer(con, rid) if rid else None
        if row:
            db.update_repairer(con, rid, active=0 if row["active"] else 1)
    elif action in ("abn-checked", "abn-unchecked"):
        rid = clean(request.form.get("repairer_id"), 40)
        row = db.get_repairer(con, rid) if rid else None
        if row and row["abn"] and row["abn"] == request.form.get("abn_seen"):
            on = action == "abn-checked"
            db.update_repairer(con, rid, abn_checked_at=db.now() if on else "")
            flash("ABN marked as checked." if on else "ABN tick removed.", "ok")
        elif row:
            flash("That ABN has changed. Please look at the new one.", "error")
    elif action in ("approve", "reject"):
        rid = clean(request.form.get("repairer_id"), 40)
        row = db.get_repairer(con, rid) if rid else None
        if row and (row["approval_status"] or "approved") == "pending":
            if action == "approve":
                db.update_repairer(con, rid, approval_status="approved", active=1,
                                   welcome_due=db.now())
                sent = _email_welcome(db.get_repairer(con, rid))
                flash("Repairer approved. " + ("We've emailed them, and the" if sent else "The")
                      + " text to send is in Needs your attention.", "ok")
            else:
                db.update_repairer(con, rid, approval_status="rejected", active=0)
                flash("Application rejected.", "ok")
        else:
            flash("That application is no longer pending.", "error")
    rid = clean(request.form.get("repairer_id"), 40)
    # Back to the card they were using, while it's still there.
    return redirect(url_for("repairer_admin") + (f"#rep-{rid}" if rid and db.get_repairer(con, rid) else ""))


def _alert_signup(data):
    """Best-effort concierge alert for a new repairer application.
    The dashboard attention count is the reliable signal; this is a bonus."""
    subject = "New repairer application: " + (data.get("business") or data.get("name") or "VanPulse")
    body = (f"Business: {data.get('business', '')}\nContact: {data.get('name', '')}\n"
            f"Mobile: {data.get('phone', '')}\nEmail: {data.get('email', '')}\n"
            f"Area: {data.get('area', '')}\nCategories: {data.get('categories', '')}\n"
            f"ABN: {_format_abn(data.get('abn', ''))}\n"
            f"Service: {data.get('service_type', '')} · ${data.get('hourly_rate', '')}/hr\n"
            f"Payments: {data.get('payments', '')}\n"
            f"Notes: {data.get('notes', '')}\n\n"
            "Review and approve on the Repairers page.")
    hook = os.environ.get("NOTIFY_WEBHOOK_URL", "").strip()
    if hook:
        try:
            req = urllib.request.Request(
                hook, data=json.dumps({"kind": "repairer-signup", "subject": subject,
                                       "body": body}).encode("utf-8"),
                headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=5) as resp:
                resp.read(1024)
        except Exception:  # noqa: BLE001 - alerting must never break sign-up
            pass
    to = os.environ.get("BEN_NOTIFY_EMAIL", "").strip() or EMAIL
    if to and _smtp_configured():
        try:
            _send_email(to, subject, body)
        except Exception:  # noqa: BLE001
            pass


@app.route("/repairer/signup", methods=["GET", "POST"])
def repairer_signup():
    if session.get("repairer_id"):
        return redirect(url_for("repairer_dashboard"))
    form, login = {}, None
    if CLERK_PUBLISHABLE_KEY:  # first their login, so the email is proved, then the details
        login = _clerk_account_from_request()
        if not login or not login["email"]:
            return _clerk_page("repairer") if request.method == "GET" else redirect(url_for("repairer_signup"))
        if login["type"] != "Owner":
            return redirect(url_for("account_continue"))
        if login["applied"] in ("pending", "paused"):
            return redirect(url_for("repairer_signup_thanks"))
        form = {"email": login["email"]}
    if request.method == "POST":
        if not check_csrf():
            abort(400, "Bad form token. Go back and try again.")
        if clean(request.form.get("website"), 200):
            return redirect(url_for("repairer_signup_thanks"))
        categories = [c for c in SIGNUP_CATEGORIES
                      if c in request.form.getlist("categories")]
        payments = [m for m in PAYMENT_METHODS
                    if m in request.form.getlist("payments")]
        service_type = clean(request.form.get("service_type"), 20)
        rate = _clean_rate(request.form.get("hourly_rate"))
        form = {
            "business": clean(request.form.get("business"), 120),
            "name": clean(request.form.get("name"), 120),
            "phone": clean(request.form.get("phone"), 40),
            "email": login["email"] if login else clean(request.form.get("email"), 120).lower(),
            "categories": ", ".join(categories),
            "payments": ", ".join(payments),
            "hourly_rate": rate,
            "callout_fee": _clean_callout(request.form.get("callout_fee")),
            "service_type": service_type if service_type in SERVICE_TYPES else "",
            "notes": clean(request.form.get("notes"), 500),
            "abn": _clean_abn(request.form.get("abn")),
            "abn_typed": clean(request.form.get("abn"), 20),
            "agree": bool(request.form.get("agree")),
        }
        where, where_error = _address_fields(form["service_type"]) if form["service_type"] else ({}, "")
        form.update(where)
        for k in ("workshop_address_pick", "service_address_pick"):
            form[k] = clean(request.form.get(k), 600)
        licences, licence_error = _category_licences(categories, [])
        error = ""
        if not form["business"] or not form["name"]:
            error = "Please add your business name and your name."
        elif not form["abn_typed"]:
            error = "Please add your ABN."
        elif not form["abn"]:
            error = "That ABN doesn't look right. Please check the 11 digits."
        elif len(re.sub(r"\D", "", form["phone"])) < 8:
            error = "Please add a valid mobile number."
        elif not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", form["email"]):
            error = "Please add a valid email address."
        elif not form["service_type"]:
            error = "Please pick how you work: mobile or workshop."
        elif where_error:
            error = where_error
        elif not categories:
            error = "Please tick at least one work category."
        elif licence_error:
            error = licence_error
        elif not payments:
            error = "Please tick at least one payment method you accept."
        elif not rate:
            error = "Please add your hourly rate."
        elif not form["callout_fee"]:
            error = "Please add your call-out fee, or 0 if you don't charge one."
        elif not form["agree"]:
            error = "Please tick the booking fee agreement."
        if error:
            flash(error, "error")
            return render_template(
                "repairer_signup.html", form=form, payment_methods=PAYMENT_METHODS,
                service_types=SERVICE_TYPES,
                signup_categories=SIGNUP_CATEGORIES, login=login, csrf=csrf_token())
        existing = db.repairer_by_email(con, form["email"])
        if existing:
            status = existing["approval_status"] or "approved"
            if status == "pending":
                flash("Application already received. Concierge will review it "
                      "and text you when it's approved.", "ok")
                return redirect(url_for("account_login"))
            if status != "rejected":
                flash("That email already has a repairer account. "
                      "Please sign in instead.", "error")
                return redirect(url_for("repairer_signup"))
            db.update_repairer(
                con, existing["id"], business=form["business"], name=form["name"],
                phone=form["phone"], email=form["email"], **where,
                categories=form["categories"], payments=form["payments"],
                hourly_rate=form["hourly_rate"], callout_fee=form["callout_fee"], service_type=form["service_type"],
                notes=form["notes"], password_hash="", active=0,
                abn=form["abn"], abn_checked_at="",
                agreed_at=db.now(), approval_status="pending")
            rid = existing["id"]
        else:
            rid = db.add_repairer(
                con, business=form["business"], name=form["name"],
                phone=form["phone"], email=form["email"], **where,
                categories=form["categories"], payments=form["payments"],
                hourly_rate=form["hourly_rate"], callout_fee=form["callout_fee"], service_type=form["service_type"],
                notes=form["notes"], licenses="", approval_status="pending",
                abn=form["abn"],
                agreed_at=db.now(), active=0, clerk_id=login["userId"] if login else "")
        for licence in licences:
            _save_licence(rid, licence)
        _alert_signup(form)
        return redirect(url_for("repairer_signup_thanks"))
    return render_template("repairer_signup.html", form=form,
                           payment_methods=PAYMENT_METHODS,
                           service_types=SERVICE_TYPES,
                           signup_categories=SIGNUP_CATEGORIES, login=login,
                           csrf=csrf_token())


@app.get("/repairer/signup/thanks")
def repairer_signup_thanks():
    acct = _clerk_account_from_request()
    return render_template("repairer_signup_thanks.html", applied=acct["applied"] if acct else "")


# ------------------------------------------------------- repairer account
# Ben issues each bench repairer an email/password login (set on the
# repairer card). Owners deliberately have no login in the concierge phase:
# their emailed/texted token link is their credential. Accounts for owners
# belong to the future marketplace if it happens.

_PART_BANDS = None
LABOUR_HOURS = {
    "under 30 minutes": (0.25, 0.5),
    "0.5\u20131 hour": (0.5, 1),
    "1\u20131.5 hours": (1, 1.5),
    "2\u20133 hours": (2, 3),
    "half a day or more": (4, 8),
    "not applicable": (0, 0),
}


def _part_bands():
    """Part id -> price band text, read from the report builder's parts list."""
    global _PART_BANDS
    if _PART_BANDS is None:
        with open(os.path.join(TOOLS, "report-assemble.js"), encoding="utf-8") as f:
            js = f.read()
        block = js[js.index("var PARTS = ["):]
        block = block[:block.index("];")]
        _PART_BANDS = {}
        for m in re.finditer(r'\{\s*id:\s*"([^"]+)",\s*label:\s*"([^"]*)".*?band:\s*"([^"]*)"', block, re.S):
            _PART_BANDS[m.group(1)] = m.group(3).encode().decode("unicode_escape")
    return _PART_BANDS


_PART_PRICES = None


def _part_prices():
    """PART_PRICES from report-assemble.js: the one list of part prices."""
    global _PART_PRICES
    if _PART_PRICES is None:
        with open(os.path.join(TOOLS, "report-assemble.js"), encoding="utf-8") as f:
            js = f.read()
        block = js[js.index("var PART_PRICES = ") + len("var PART_PRICES = "):]
        _PART_PRICES = json.loads(block[:block.index("\n  };")] + "}")
    return _PART_PRICES


_CONSUMABLES = None


def _consumables():
    """CONSUMABLES from report-assemble.js: what a job uses up, and what that costs."""
    global _CONSUMABLES
    if _CONSUMABLES is None:
        with open(os.path.join(TOOLS, "report-assemble.js"), encoding="utf-8") as f:
            js = f.read()
        block = js[js.index("var CONSUMABLES = ") + len("var CONSUMABLES = "):]
        _CONSUMABLES = json.loads(block[:block.index("\n  };")] + "}")
    return _CONSUMABLES


def _consumables_price(state):
    """(low, high) allowed for consumables. Same sum as consumablesRange in report-assemble.js."""
    used = [_consumables()[i] for i in state.get("consumables") or [] if i in _consumables()]
    other = 0
    if (state.get("consumablesOther") or "").strip():
        try:
            other = max(0, float(state.get("consumablesOtherCost") or 0))
        except (TypeError, ValueError):
            pass
    return sum(c["low"] for c in used) + other, sum(c["high"] for c in used) + other


def _part_price(state):
    """(low, high) price of the main part, (0, 0) for none, or None if unknown."""
    ranked = [x for x in (state.get("rankedParts") or []) if x]
    pid = ranked[0] if ranked else ("__custom__" if (state.get("partOther") or "").strip()
                                    else (state.get("part") or "none"))
    if pid == "none":
        return (0, 0)
    # As in partPriceRange: the brand's price if the owner named it, else the usual
    # spread. Pulse Checks saved before this keep the price they went out with.
    entry = _part_prices().get(pid) if "device" in state else None
    if entry:
        said = (state.get("device") or "").lower()
        brand = next((k for k in entry.get("brands", {})
                      if re.search(r"(^|[^a-z0-9])" + k + r"([^a-z0-9]|$)", said)), None)
        return tuple(float(x) for x in (entry["brands"][brand] if brand else (entry["low"], entry["high"])))
    band = _part_bands().get(pid)
    if not band:
        return None
    nums = [float(x.replace(",", "")) for x in re.findall(r"\$(\d[\d,]*(?:\.\d+)?)", band)]
    if not nums:
        return None
    if len(nums) == 1 or ";" in band:
        return (nums[0], nums[0])
    return (min(nums), max(nums))


def _general_rates(state):
    """The (low, high) hourly rate behind the report's estimate: RATES in report-assemble.js."""
    try:
        lo, hi = float(state.get("rateLow") or 0), float(state.get("rateHigh") or 0)
        if 0 < lo <= hi:
            return lo, hi
    except (TypeError, ValueError):
        pass
    rates = _report_rates()
    return (rates.get((state.get("fixerType") or "").strip())
            or rates.get((state.get("rateType") or "").strip()) or rates["mobile"])


_REPORT_RATES = None


def _report_rates():
    global _REPORT_RATES
    if _REPORT_RATES is None:
        with open(os.path.join(TOOLS, "report-assemble.js"), encoding="utf-8") as f:
            js = f.read()
        block = js[js.index("var RATES = {"):]
        _REPORT_RATES = {m.group(1): (float(m.group(2)), float(m.group(3))) for m in re.finditer(
            r'id:\s*"([^"]+)".*?range:\s*\[(\d+),\s*(\d+)\]', block[:block.index("};")], re.S)}
    return _REPORT_RATES


def _own_rate_range(job, repairer):
    """(low, high, hourly rate) from labour hours x the repairer's own rate +
    part price + consumables, or None when the rate or hours are unknown. For a part with no
    set price, the part allowance is whatever is left of the report's estimate
    once its labour, at the general rate, is taken off."""
    st = db.report_state(job)
    hrs = LABOUR_HOURS.get((st.get("labour") or "").strip())
    part = None if st.get("partUnset") else _part_price(st)
    if part is not None:
        used = _consumables_price(st)
        part = (part[0] + used[0], part[1] + used[1])
    if part is None and hrs:
        est = [int(x.replace(",", "")) for x in re.findall(
            r"\d[\d,]*", (st.get("bandExact") or st.get("band") or ""))]
        if len(est) >= 2:
            lo_rate, hi_rate = _general_rates(st)
            part = (max(0, min(est) - hrs[0] * lo_rate), max(0, max(est) - hrs[1] * hi_rate))
            part = (min(part), max(part))
    try:
        rate = float(re.sub(r"[^\d.]", "", (repairer["hourly_rate"] if repairer else "") or "") or 0)
    except (ValueError, TypeError, KeyError, IndexError):
        rate = 0
    if hrs and part is not None and rate > 0 and (hrs[1] or part[1]):
        low = int(math.floor((part[0] + hrs[0] * rate) / 5) * 5)
        high = int(math.ceil((part[1] + hrs[1] * rate) / 5) * 5)
        if high > low:
            return low, high, rate
    return None


def _own_rate_band(job, repairer):
    """The same range in words, for the repair brief: it matches their slider."""
    own = _own_rate_range(job, repairer)
    if not own:
        return None
    st = db.report_state(job)
    used = _consumables_price(st)[1]
    first = next((x for x in st.get("rankedParts") or [] if x), st.get("part") or "")
    part = ("for the whole job" if _part_prices().get(first, {}).get("work") else
            ("including the part and consumables" if used else "including the part") if _part_price(st) != (0, 0)
            else "labour and consumables" if used else "labour only")
    return {"text": f"${own[0]:,}\u2013${own[1]:,}", "note": f" at your ${own[2]:,.10g}/hr rate, {part}"}


def _quote_range_numbers(job, repairer=None):
    """(low, high) quote range at the repairer's own rate. Falls back to the
    report's price band when that can't be worked out."""
    own = _own_rate_range(job, repairer)
    if own:
        return own[:2]
    st = db.report_state(job)
    nums = [int(x) for x in re.findall(
        r"\d+", (st.get("bandExact") or st.get("band") or ""))]
    if len(nums) >= 2 and max(nums) > min(nums):
        return min(nums) // 5 * 5, -(-max(nums) // 5) * 5  # the slider moves in $5 steps
    return None


LABOUR_DURATION_MINS = {
    "under 30 minutes": 30,
    "0.5\u20131 hour": 60,
    "1\u20131.5 hours": 90,
    "2\u20133 hours": 180,
    "half a day or more": 480,
}
DAY_START_MINS = 6 * 60
DAY_END_MINS = 20 * 60


def _hhmm_to_mins(value):
    m = re.fullmatch(r"(\d{1,2}):(\d{2})", (value or "").strip())
    if not m:
        return None
    hours, mins = int(m.group(1)), int(m.group(2))
    if hours > 23 or mins > 59:
        return None
    return hours * 60 + mins


def _mins_to_hhmm(mins):
    return f"{mins // 60:02d}:{mins % 60:02d}"


def _fmt_time(value):
    mins = _hhmm_to_mins(value) if isinstance(value, str) else value
    if mins is None:
        return ""
    hour24, minute = divmod(mins, 60)
    suffix = "AM" if hour24 < 12 else "PM"
    hour12 = hour24 % 12 or 12
    return f"{hour12}:{minute:02d} {suffix}" if minute else f"{hour12} {suffix}"


def _duration_label(mins):
    try:
        mins = int(mins)
    except (TypeError, ValueError):
        return ""
    if mins <= 0:
        return ""
    if mins < 60:
        return f"{mins} minutes"
    hours = mins / 60
    return (f"{hours:g} hour" if hours == 1 else f"{hours:g} hours")


def _job_duration_mins(job, default=120):
    """Conservative (high-end) slot length from the report labour estimate."""
    if _is_service(job):
        return SERVICES[job["category"]][3]
    try:
        st = db.report_state(job)
    except Exception:
        return default
    labour = (st.get("labour") or "").strip()
    return LABOUR_DURATION_MINS.get(labour, default)


def _valid_window(start_value, duration_mins):
    """(start_mins, end_mins, duration) clamped to 06:00-20:00, or None."""
    start = _hhmm_to_mins(start_value)
    if start is None or start < DAY_START_MINS or start >= DAY_END_MINS:
        return None
    if start % 30:
        start += 30 - (start % 30)
        if start >= DAY_END_MINS:
            return None
    try:
        duration = int(duration_mins)
    except (TypeError, ValueError):
        duration = 120
    if duration not in db.DURATION_OPTIONS and (duration < 30 or duration % 30):
        duration = min(db.DURATION_OPTIONS, key=lambda d: (abs(d - duration), d))
    end = min(start + duration, DAY_END_MINS)
    return start, end, end - start


def _legacy_window(slot, duration_mins=120):
    start = {"am": 9 * 60, "pm": 13 * 60}.get(slot or "", 9 * 60)
    if (slot or "") == "allday":
        duration_mins = 480
    return _valid_window(_mins_to_hhmm(start), duration_mins)


def _form_window(duration_default=120, time_field="appt_time",
                 duration_field="appt_duration", slot_field="appt_slot"):
    """Window from the current form, falling back to a legacy slot value."""
    duration_raw = clean(request.form.get(duration_field), 10)
    try:
        duration = int(duration_raw) if duration_raw else int(duration_default)
    except ValueError:
        duration = int(duration_default)
    start_raw = clean(request.form.get(time_field), 10)
    win = _valid_window(start_raw, duration) if start_raw else None
    if win is None:
        win = _legacy_window(clean(request.form.get(slot_field), 10), duration)
    return win


def _start_options(duration_mins, selected=""):
    try:
        duration = int(duration_mins)
    except (TypeError, ValueError):
        duration = 120
    sel = _hhmm_to_mins(selected)
    options = []
    mins = DAY_START_MINS
    while mins + 30 <= DAY_END_MINS:
        if mins + duration <= DAY_END_MINS:
            options.append({"value": _mins_to_hhmm(mins),
                            "label": _fmt_time(mins),
                            "selected": sel is not None and mins == sel})
        mins += 30
    return options


def _window_label(start_value, end_value):
    if start_value and end_value:
        return _fmt_time(start_value) + "\u2013" + _fmt_time(end_value)
    return ""


def _period_class(start_value):
    mins = _hhmm_to_mins(start_value)
    if mins is None:
        return "allday"
    if mins < 12 * 60:
        return "am"
    if mins < 17 * 60:
        return "pm"
    return "evening"


def _quote_amount(ref):
    """Quoted amount in cents for a referral (column, else parsed outcome)."""
    if ref["quote_amount_cents"] is not None:
        return ref["quote_amount_cents"]
    m = re.search(r"\$\s*([\d,]+)", ref["outcome"] or "")
    return int(m.group(1).replace(",", "")) * 100 if m else None


def _agreed_price(ref):
    """What the owner has agreed to: the estimate, or the new price on the day."""
    return ref["new_price_cents"] if ref["check_state"] in ("ok", "less") else _quote_amount(ref)


def _job_price(ref):
    """What the job costs the owner: the final price once it's recorded."""
    return _agreed_price(ref) if ref["final_cents"] is None else ref["final_cents"]


def _money_cents(cents):
    if cents is None:
        return ""
    return f"${cents // 100:,}" if cents % 100 == 0 else f"${cents / 100:,.2f}"


def _first_name(name):
    parts = (name or "").split()
    return parts[0] if parts else ""


def _payments_phrase(repairer_id):
    """'cash, EFTPOS or bank transfer' from a repairer's profile."""
    r = db.get_repairer(con, repairer_id)
    ways = [w.strip() for w in ((r["payments"] if r else "") or "").split(",") if w.strip()]
    ways = [w if w.isupper() else w.lower() for w in ways]
    return ", ".join(ways[:-1]) + " or " + ways[-1] if len(ways) > 1 else "".join(ways)


def _quote_view(ref):
    ref = dict(ref)
    cents = _job_price(ref)
    outcome = ref["outcome"] or ""
    m = re.match(r"Quote\s*\$?[\d,]+(?:\s*(?:\u2014|:|\u00b7)\s*(.*))?$", outcome.strip())
    reason = (m.group(1) or "").strip() if m else ""
    appt_date = ref["quote_date"] or ""
    slot = ref["quote_slot"] or "allday"
    q_time = ref.get("quote_time") or ""
    q_end = ref.get("quote_end_time") or ""
    q_dur = ref.get("quote_duration_mins") or 120
    job_row = db.get(con, ref["job_id"])
    if not q_dur or int(q_dur) == 120:
        q_dur = _job_duration_mins(job_row) if job_row else q_dur
    if not appt_date:
        for a in db.appointments_for_job(con, ref["job_id"]):
            if a["repairer_id"] == ref["repairer_id"] and a["status"] == "proposed":
                appt_date, slot = a["appt_date"], a["slot"]
                q_time = a.get("start_time") or q_time
                q_end = a.get("end_time") or q_end
                q_dur = a.get("duration_mins") or q_dur
                break
    if not q_time:
        win = _legacy_window(slot, q_dur)
        if win:
            q_time, q_end, q_dur = _mins_to_hhmm(win[0]), _mins_to_hhmm(win[1]), win[2]
    span = (_hhmm_to_mins(q_end) or 0) - (_hhmm_to_mins(q_time) or 0) if q_time and q_end else 0
    if span > 0:
        q_dur = span  # the quoted window is the length, not the Pulse Check's labour estimate
    time_label = _window_label(q_time, q_end)
    try:
        date_label = datetime.date.fromisoformat(appt_date).strftime("%a " + DAY_FMT) if appt_date else ""
    except ValueError:
        date_label = ""
    business = ref.get("repairer_business") or ref.get("repairer_name") or ""
    if not business:
        rep = db.get_repairer(con, ref["repairer_id"])
        business = (rep["business"] or rep["name"]) if rep else ""
    rep = db.get_repairer(con, ref["repairer_id"])
    return {"id": ref["id"], "repairer_id": ref["repairer_id"],
            "abn_checked": bool(rep and rep["abn"] and rep["abn_checked_at"]),
            "business": business, "status": ref["status"],
            "amount_label": _money_cents(cents), "amount_cents": cents or "",
            "reason": reason,
            "proposed_date": appt_date, "proposed_slot": slot,
            "proposed_time": q_time, "proposed_end_time": q_end,
            "proposed_duration_mins": q_dur, "duration_label": _duration_label(q_dur),
            "time_label": time_label,
            "start_options": _start_options(q_dur, q_time),
            "work": _work_minutes(ref["repairer_id"]),
            "date_label": date_label,
            "slot_label": time_label or SLOT_LABELS.get(slot, "All day"),
            "repairer_done_at": ref.get("repairer_done_at") or "",
            "owner_done_at": ref.get("owner_done_at") or "",
            "review_at": ref.get("review_at") or "",
            "review_by": ref.get("review_by") or "",
            "review_note": ref.get("review_note") or "",
            "payments": _payments_phrase(ref["repairer_id"]),
            "paid_at": ref.get("paid_at") or "", "receipt_no": ref.get("receipt_no") or "",
            "callout": ref.get("callout_cents"),
            "answer_by": _short_day(_answer_by(ref).astimezone(_tz(DEFAULT_TZ)).date().isoformat())
            if ref["status"] == "quoted" and _answer_by(ref) else ""}


def _apply_booking(job, ref, actor, appt_date="", appt_time="",
                   duration_mins=None, appt_slot=""):
    """Mark a referral booked and create/confirm its appointment if dated.

    Closes competing referrals and logs the booking. Returns appointment id
    ('' when the booking has no date yet)."""
    ref = dict(ref)
    rid = ref["repairer_id"]
    rep = db.get_repairer(con, rid)
    who = (rep["business"] or rep["name"]) if rep else "A repairer"
    if duration_mins is None:
        duration_mins = ref.get("quote_duration_mins") or _job_duration_mins(job)
    slot = appt_slot if appt_slot in db.APPOINTMENT_SLOTS else ""
    appt_id = ref["appointment_id"] or ""
    appt = db.get_appointment(con, appt_id) if appt_id else None
    if not appt:
        for a in db.appointments_for_job(con, job["id"]):
            if a["repairer_id"] == rid and a["status"] == "proposed":
                appt, appt_id = a, a["id"]
                break
    date_use = appt_date or (ref["quote_date"] or "")
    start_use = appt_time or (ref.get("quote_time") or "")
    end_use = ""
    if not start_use and appt:
        start_use = appt.get("start_time") or ""
        end_use = appt.get("end_time") or ""
        duration_mins = appt.get("duration_mins") or duration_mins
    if not start_use:
        win = _legacy_window(slot or (ref.get("quote_slot") or "allday"), duration_mins)
    else:
        win = _valid_window(start_use, duration_mins)
    if win:
        start_use = _mins_to_hhmm(win[0])
        end_use = _mins_to_hhmm(win[1])
        duration_mins = win[2]
        slot = db.slot_for_start(win[0])
    elif appt and not date_use:
        date_use, slot = appt["appt_date"], appt["slot"]
    if date_use:
        if appt:
            db.update_appointment(con, appt_id, appt_date=date_use, slot=slot,
                                  start_time=start_use, end_time=end_use,
                                  duration_mins=duration_mins, status="scheduled")
        else:
            appt_id = db.add_appointment(con, job["id"], rid, date_use, slot,
                                         created_by=actor, start_time=start_use,
                                         end_time=end_use, duration_mins=duration_mins)
    quote = _quote_amount(ref)
    fee = {}
    if not (ref["fee_billed_at"] or ref["fee_paid_at"] or ref["fee_waived_at"]):
        rate = _fee_rate(rid)
        fee = {"fee_rate": rate, "fee_cents": _fee_for(quote, rate)}
    db.update_referral(
        con, ref["id"], "booked", ref["outcome"] or "", **fee,
        quote_amount_cents=quote,
        quote_date=ref["quote_date"] or "", quote_slot=ref["quote_slot"] or "",
        quote_time=ref.get("quote_time") or start_use,
        quote_end_time=ref.get("quote_end_time") or end_use,
        quote_duration_mins=duration_mins,
        booked_at=db.now(), booked_by=actor, appointment_id=appt_id)
    for other in db.referrals(con, job["id"]):
        if other["id"] == ref["id"] or other["status"] not in ("sent", "accepted", "quoted"):
            continue
        db.update_referral(con, other["id"], "declined",
                           "Not selected: owner booked another repairer")
        for a in db.appointments_for_job(con, job["id"]):
            if a["repairer_id"] == other["repairer_id"] and a["status"] == "proposed":
                db.update_appointment(con, a["id"], status="cancelled")
        obiz = other["repairer_business"] or other["repairer_name"]
        db.log_comm(con, job["id"], "referral",
                    "repairer:" + other["repairer_id"] + ": " + obiz
                    + " was not selected (owner booked another repairer).",
                    channel="system")
    when_text = ""
    if date_use:
        v = _appt_view(db.get_appointment(con, appt_id))
        when_text = ": " + v["date_label"] + " (" + v["slot_label"] + ")"
    if actor == "owner":
        db.log_comm(con, job["id"], "booking",
                    f"Owner confirmed booking with {who}{when_text}.",
                    channel="owner page")
        db.log_comm(con, job["id"], "message",
                    "owner::Booking confirmed"
                    + (f" for {when_text[2:]}." if when_text else ", date to be arranged."),
                    channel="owner page")
        notify_ben(job, "booking-confirmed",
                   f"Owner confirmed booking: {who}",
                   (job["van"] or "Van") + " (" + job["id"] + ")\n"
                   + f"Owner booked {who}" + when_text + ".")
    elif actor == "repairer":
        db.log_comm(con, job["id"], "booking",
                    f"{who} accepted the booking{when_text}.",
                    channel="brief page")
        notify_ben(job, "booking-confirmed",
                   f"{who} accepted the booking",
                   (job["van"] or "Van") + " (" + job["id"] + ")\n"
                   + f"{who} booked the job" + when_text + ".")
    else:
        db.log_comm(con, job["id"], "booking",
                    f"Booking confirmed with {who} (by concierge){when_text}.",
                    channel="admin")
    return appt_id


def _request_review(job, ref, actor, note):
    """One side has confirmed and the other is missing: log the proof
    (note plus any photo) and flag the referral for concierge review."""
    ref = dict(ref)
    who = ""
    rep = db.get_repairer(con, ref["repairer_id"])
    if rep:
        who = rep["business"] or rep["name"]
    db.update_referral(con, ref["id"], ref["status"], ref["outcome"] or "",
                       review_at=db.now(), review_by=actor, review_note=note)
    if actor == "owner":
        db.log_comm(con, job["id"], "message",
                    "owner::Review requested: " + note, channel="owner page")
        label = "Owner"
    else:
        db.log_comm(con, job["id"], "message",
                    "repairer:" + ref["repairer_id"]
                    + "::Review requested: " + note, channel="brief page")
        label = who or "Repairer"
    saved = save_uploads(job["id"], request.files.getlist("proof"), "proof")
    if saved:
        db.log_comm(con, job["id"], "photos",
                    label + " added " + str(saved) + " proof file"
                    + ("" if saved == 1 else "s") + " with a review request.",
                    channel="owner page" if actor == "owner" else "brief page")
    notify_ben(job, "review-requested",
               "Review requested by " + label,
               (job["van"] or "Van") + " (" + job["id"] + ")\n"
               + label + " asked Concierge to complete the job.\n" + note)


def _apply_manual_completion(job, ref):
    """Concierge completes the job after reviewing one side's proof.
    Fills only the missing side(s), preserving who actually confirmed."""
    fresh = next((r for r in db.referrals(con, job["id"]) if r["id"] == ref["id"]), ref)
    fields = {}
    if not fresh["repairer_done_at"]:
        fields["repairer_done_at"] = db.now()
    if not fresh["owner_done_at"]:
        fields["owner_done_at"] = db.now()
    db.update_referral(con, fresh["id"], "done", fresh["outcome"] or "", **fields)
    for a in db.appointments_for_job(con, job["id"]):
        if a["repairer_id"] == fresh["repairer_id"] and a["status"] == "scheduled":
            db.update_appointment(con, a["id"], status="done")
    via = (" after proof from the owner" if fresh["review_by"] == "owner"
           else " after proof from the repairer" if fresh["review_by"] == "repairer"
           else "")
    db.log_comm(con, job["id"], "booking",
                "Concierge completed the job manually" + via + ".", channel="admin")
    return "done"


def _apply_completion(job, ref, actor):
    """Record one side marking the job completed; done when both have.

    Actor is 'repairer', 'owner' or 'concierge' (concierge counts as the
    repairer side, for phone-confirmed completions). Returns new status."""
    fresh = next((r for r in db.referrals(con, job["id"]) if r["id"] == ref["id"]), ref)
    rid = fresh["repairer_id"]
    rep = db.get_repairer(con, rid)
    who = (rep["business"] or rep["name"]) if rep else "The repairer"
    fields = {}
    if actor == "owner":
        if not fresh["repairer_done_at"]:
            return fresh["status"]
        fields["owner_done_at"] = fresh["owner_done_at"] or db.now()
        log_text = "Owner marked the job as completed."
        channel = "owner page"
    elif actor == "concierge":
        fields["repairer_done_at"] = fresh["repairer_done_at"] or db.now()
        log_text = f"Concierge marked the job completed with {who}."
        channel = "admin"
    else:
        fields["repairer_done_at"] = fresh["repairer_done_at"] or db.now()
        log_text = f"{who} marked the job as completed."
        channel = "brief page"
    repairer_done = fields.get("repairer_done_at") or fresh["repairer_done_at"]
    owner_done = fields.get("owner_done_at") or fresh["owner_done_at"]
    new_status = "done" if (repairer_done and owner_done) else fresh["status"]
    db.update_referral(con, fresh["id"], new_status, fresh["outcome"] or "", **fields)
    if new_status == "done":
        for a in db.appointments_for_job(con, job["id"]):
            if a["repairer_id"] == rid and a["status"] == "scheduled":
                db.update_appointment(con, a["id"], status="done")
    db.log_comm(con, job["id"], "booking", log_text, channel=channel)
    notify_ben(job, "job-completion",
               f"Completion marked ({actor}): {who}",
               (job["van"] or "Van") + " (" + job["id"] + ")\n" + log_text)
    return new_status


def _finish_past_bookings(now=None):
    """Once a booking's finish time has passed (repairer's time zone) the job
    counts as completed, whoever did or didn't press the button. Cancelled bookings are
    left alone. Safe to run any number of times; returns how many it finished."""
    now = now or datetime.datetime.now(datetime.timezone.utc)
    utc = lambda t: t.astimezone(datetime.timezone.utc).isoformat(timespec="seconds")
    n = 0
    for r in con.execute(
            "SELECT r.id, r.job_id, r.outcome, r.repairer_done_at, r.owner_done_at, a.id AS appt,"
            " a.appt_date, a.start_time, a.end_time, p.timezone, p.area"
            " FROM referrals r JOIN appointments a ON a.id = r.appointment_id"
            " JOIN repairers p ON p.id = r.repairer_id"
            " WHERE r.status = 'booked' AND a.status != 'cancelled' AND a.appt_date != ''"
            " AND r.check_state != 'asked'").fetchall():  # a new price is still waiting on the owner
        tzname = r["timezone"] or _tz_from_place(r["area"] or "")
        ended = _local_start(r["appt_date"], r["end_time"] or r["start_time"], tzname)
        if not ended or ended > now:
            continue
        done = r["repairer_done_at"] or utc(ended)
        db.update_referral(con, r["id"], "done", r["outcome"] or "", repairer_done_at=done,
                           owner_done_at=r["owner_done_at"] or max(done, utc(ended)))
        db.update_appointment(con, r["appt"], status="done")
        db.log_comm(con, r["job_id"], "booking",
                    "The booked time has passed, so the job was marked completed.", channel="system")
        _sync_notices(r["job_id"])
        n += 1
    return n


def _problem_words(job):
    """The fault in a line, for job cards. A service says which one, then anything they noticed."""
    first = re.split(r"(?<=[.!?])\s+", (job["story"] or "").strip())[0][:180]
    if _is_service(job):
        return job["category"] + (": " + first if first else "")
    return (db.report_state(job).get("fault") or "").strip() or first


def _brief_info(job_id, repairer_id=""):
    """(problem, likely fix, estimated quote) for a brief item, at the repairer's own rate."""
    job = db.get(con, job_id)
    if not job:
        return "", "", ""
    st = db.report_state(job)
    problem = _problem_words(job)
    fix = (st.get("cause") or "").strip()
    own = _own_rate_band(job, db.get_repairer(con, repairer_id) if repairer_id else None)
    est = own["text"] if own else (st.get("bandExact") or st.get("band") or "").strip()
    labour = (st.get("labour") or "").strip()
    if est and labour:
        est = est + " · " + labour
    return problem, fix, est


def _repairer_view():
    """(repairer dict, licence docs) for the signed-in repairer, or None."""
    r = db.get_repairer(con, session["repairer_id"])
    if not r:
        return None
    d = dict(r)
    docs = _license_docs(r["id"])
    d["payment_list"] = [p.strip() for p in (d.get("payments") or "").split(",")
                         if p.strip()]
    d["license_list"] = _current_licenses(docs)
    d["licenses"] = ", ".join(d["license_list"])
    _words = (d["business"] or d["name"] or "?").split()
    d["initials"] = "".join(w[0] for w in _words[:2]).upper()
    _palette = ["#0d4472", "#1498dd", "#1f6b46", "#b45f12", "#6d4c9f", "#8c3a22"]
    d["logo_color"] = _palette[sum(d["id"].encode()) % len(_palette)]
    return d, docs


@app.get("/repairer")
@repairer_required
def repairer_dashboard():
    view = _repairer_view()
    if view is None:
        session.pop("repairer_id", None)
        return redirect(url_for("account_login"))
    d, docs = view
    my_tz = d.get("timezone") or _tz_from_place(d.get("area") or "")
    today = datetime.datetime.now(_tz(my_tz)).date()
    my_stats = _all_periods([e for e in _ref_events() if e["rid"] == d["id"]], my_tz)
    fees = _fee_summaries().get(d["id"], _no_fees())
    for f in fees["unbilled"] + fees["billed_unpaid"]:
        f["booked_label"] = _short_date(_fee_day(f["booked_at"], my_tz))
    oldest = _fee_day(fees["billed_unpaid"][0]["fee_billed_at"], my_tz) if fees["billed_unpaid"] else None
    fee_by = _short_date(oldest + datetime.timedelta(days=FEE_DUE_DAYS)) if oldest else ""
    month_n, rate = _month_bookings(d["id"]), _fee_rate(d["id"])
    if request.args.get("fees") == "paid" and fees["billed_unpaid"]:
        flash("Thanks. Your payment can take a minute to show here.", "ok")
    return render_template("repairer_dash.html", repairer=d, my_stats=my_stats,
                           booked_this_month=month_n, booked_last_month=_month_bookings(d["id"], back=1),
                           fee_rate=rate, fee_min=_fee_min(rate), fee_max=FEE_MAX_CENTS, fee_steps=_fee_steps(month_n),
                           fees=fees, fee_by=fee_by, fees_mode=_fees_mode(),
                           next_invoice=_short_date(_next_invoice_day(today)),
                           tasks=_attention(),
                           pretty=pretty, csrf=csrf_token())


def _repairer_job_cards(d, aggregate=False):
    """(active, completed) jobs ready for _job_card.html."""
    refs = [dict(x) for x in (db.referrals_all(con) if aggregate
                             else db.referrals_for_repairer(con, d["id"]))]
    for ref in refs:
        ref["problem"], ref["fix"], ref["estimate"] = _brief_info(ref["job_id"], ref["repairer_id"])
        ref["quote"] = _quote_view(ref)
        ref["owner_first"] = _first_name(ref.get("owner_name") or "")
        ref["cta"] = _repairer_cta(ref)
        ref["cta_spot"] = _cta_spot(ref)
    refs, completed_refs = _split_repairer_refs(refs)
    today = datetime.datetime.now(_tz(d.get("timezone") or _tz_from_place(d.get("area") or ""))).date()
    soon = {today.isoformat(): "Today", (today + datetime.timedelta(days=1)).isoformat(): "Tomorrow"}
    for ref in refs + completed_refs:
        ref["when"] = _card_when(ref)
        if ref["when"]["date"]:
            day = datetime.date.fromisoformat(ref["when"]["sort"][:10])
            ref["when"]["tile"] = (f"{day:%a}", day.day, f"{day:%b}")
            ref["when"]["tag"] = soon.get(day.isoformat(), "") if ref["status"] == "booked" else ""
    # Within the same next step, soonest visit first; finished jobs newest first.
    refs.sort(key=lambda r: (r["cta"][0], r["when"]["sort"] or "9999"))
    completed_refs.sort(key=lambda r: r["when"]["sort"], reverse=True)
    return refs, completed_refs


def _timeline_groups(jobs, today, by_month=False):
    """Jobs (already in date order) under date headings, one tile per day."""
    sunday = today + datetime.timedelta(days=6 - today.weekday())

    def heading(day):
        month = f"{day:%B}" + (f" {day.year}" if day.year != today.year else "")
        if by_month:
            return month
        if day < today:
            return "Earlier, still open"
        if day == today:
            return "Today"
        if day == today + datetime.timedelta(days=1):
            return "Tomorrow"
        if day <= sunday:
            return "This week"
        if day <= sunday + datetime.timedelta(days=7):
            return "Next week"
        return f"Later in {day:%B}" if (day.year, day.month) == (today.year, today.month) else month

    out = []
    for job in jobs:
        day = datetime.date.fromisoformat(job["when"]["sort"][:10])
        if not out or out[-1]["label"] != heading(day):
            out.append({"label": heading(day), "days": []})
        days = out[-1]["days"]
        if not days or days[-1]["date"] != day:
            days.append({"date": day, "tile": job["when"]["tile"], "today": day == today, "refs": []})
        days[-1]["refs"].append(job)
    return out


def _job_timeline(d, refs, completed):
    """The repairer's Jobs page: jobs waiting on them first, then the rest by
    visit day, then finished jobs by month."""
    today = datetime.datetime.now(_tz(d.get("timezone") or _tz_from_place(d.get("area") or ""))).date()
    waiting = [r for r in refs if not r["cta"][1]]
    dated = sorted((r for r in waiting if r["when"]["date"]), key=lambda r: r["when"]["sort"])
    return {"reply": [r for r in refs if r["cta"][1]],
            "coming": _timeline_groups(dated, today),
            "undated": [r for r in waiting if not r["when"]["date"]],
            "done": _timeline_groups([r for r in completed if r["when"]["date"]], today, True),
            "not_booked": [r for r in completed if not r["when"]["date"]]}


def _split_repairer_refs(refs):
    """Sorted by next step; finished (and paid), passed and lost jobs go to Completed."""
    taken = {r["job_id"]: r["repairer_id"] for r in con.execute(
        "SELECT job_id, repairer_id FROM referrals WHERE status IN ('booked', 'done')")}
    active, completed = [], []
    for r in refs:
        if _booking_cancelled(r):
            r["status"] = "cancelled"
            r["cta"] = (8, "")
    for r in sorted(refs, key=lambda x: x["cta"][0]):
        lost = r["job_id"] in taken and taken[r["job_id"]] != r["repairer_id"] \
            and r["status"] not in ("booked", "done")
        r["lost"] = lost and r["status"] != "declined"  # a brief they passed on stays "passed"
        over = r["status"] in ("declined", "cancelled") or (r["status"] == "done" and r.get("paid_at"))
        (completed if lost or over else active).append(r)
    return active, completed


def _card_when(ref):
    """The coloured strip on a job card: where the job is up to with its price
    (head), then the visit (date, time) if there is one, and a sort key."""
    q, stage = ref["quote"], ref_stage(ref)
    price = q["amount_label"] or ""
    was = f", you estimated {price}" if price else ""
    out = {"colour": stage_colour(stage), "maybe": stage == "quoted", "date": "", "time": "", "sort": "", "note": ""}
    if stage == "newbrief":
        est = (ref.get("estimate") or "").split(" \u00b7 ")[0]
        out["head"] = ("New job" if ref["status"] == "sent" else "Ready for your estimate") + (f", price guide {est}" if est else "")
        return out
    if stage == "passed":
        return dict(out, head="You passed on this job")
    if stage in ("lost", "ranout", "noreply"):
        return dict(out, head={"lost": "Not chosen", "ranout": "No answer in time"}.get(stage, "Brief closed, no reply")
                    + (was if stage != "noreply" else ""))
    booked = f"ooked for {price}" if price else "ooked"
    out["head"] = {"quoted": f"You estimated {price}", "booked": "B" + booked,
                   "repaired": "Repair done, b" + booked, "topay": "Unpaid, b" + booked,
                   "complete": "Paid, b" + booked, "cancelled": "Cancelled, was b" + booked}.get(stage, price)
    date, time, sort = q["date_label"], q["slot_label"], (q["proposed_date"] or "") + (q["proposed_time"] or "")
    ap = con.execute("SELECT * FROM appointments WHERE id = ?",
                     (ref["appointment_id"],)).fetchone() if stage != "quoted" and ref.get("appointment_id") else None
    if ap:  # the appointment itself, in case it was moved after the quote
        v = _appt_view(ap)
        date, time, sort = v["date_label"], v["slot_label"], ap["appt_date"] + (ap["start_time"] or "")
        mv = _move_view(ref) if ref.get("move_date") else None
        if mv and mv["by"]:
            who = "You" if mv["by"] == "repairer" else _first_name(ref.get("owner_name") or "") or "The owner"
            out["note"] = f"{who} asked to move it to {mv['new_label']}"
    if date:
        out.update(date=date, time=time, sort=sort)
    return out


def _job_mode(ref):
    """mobile, workshop or '' (not set) for the repairer on a job."""
    get = ref.get if hasattr(ref, "get") else (lambda k, d=None: ref[k] if k in ref.keys() else d)
    where = (get("quote_where") or "").strip()
    if where == "van":
        return "mobile"
    if where == "workshop":
        return "workshop"
    rid = get("repairer_id")
    r = db.get_repairer(con, rid) if rid else None
    t = ((r["service_type"] if r else "") or "").strip().lower()
    return t if t in ("mobile", "workshop") else ""


def _visit_date(ref):
    """The booked visit day for a referral, as a date (None if unknown)."""
    try:
        get = ref.get if hasattr(ref, "get") else (lambda k, d=None: ref[k] if k in ref.keys() else d)
        aid = get("appointment_id") or ""
        if aid:
            row = con.execute("SELECT appt_date FROM appointments WHERE id = ?", (aid,)).fetchone()
            if row and row["appt_date"]:
                return datetime.date.fromisoformat(row["appt_date"])
        qd = get("quote_date") or ""
        return datetime.date.fromisoformat(qd) if qd else None
    except (ValueError, KeyError, TypeError):
        return None


def _booking_cancelled(ref):
    """True when a booked job's appointment was cancelled."""
    if not ref or ref["status"] != "booked" or not ref["appointment_id"]:
        return False
    ap = con.execute("SELECT status FROM appointments WHERE id = ?",
                     (ref["appointment_id"],)).fetchone()
    return bool(ap and ap["status"] == "cancelled")


def _visit_due(ref):
    """A repairer can mark a job done from the visit day on."""
    if _booking_cancelled(ref):
        return False
    d = _visit_date(ref)
    return d is None or d <= datetime.date.today()


app.jinja_env.globals["visit_due"] = _visit_due



# ---------------------------------------------------------------- repairer stats
STAT_PERIODS = [("today", "Today"), ("week", "This week"), ("month", "This month"), ("year", "This year")]


def _ts(v):
    """A stored timestamp as an aware UTC datetime, or None."""
    if not v:
        return None
    try:
        d = datetime.datetime.fromisoformat(v)
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=datetime.timezone.utc)


def _local_start(date_iso, time_hhmm, tzname):
    try:
        d = datetime.date.fromisoformat(date_iso)
    except (TypeError, ValueError):
        return None
    mins = _hhmm_to_mins(time_hhmm or "") or 9 * 60
    return datetime.datetime(d.year, d.month, d.day, mins // 60, mins % 60, tzinfo=_tz(tzname))


def _period_start(period, tzname):
    now = datetime.datetime.now(_tz(tzname))
    day = now.replace(hour=0, minute=0, second=0, microsecond=0)
    if period == "week":
        return day - datetime.timedelta(days=day.weekday())
    if period == "month":
        return day.replace(day=1)
    if period == "year":
        return day.replace(month=1, day=1)
    return day


def _fmt_span(mins):
    if mins is None:
        return "\u2013"
    m = max(0, int(round(mins)))
    if m < 60:
        return f"{m} min"
    if m < 48 * 60:
        h, r = divmod(m, 60)
        return f"{h}h {r:02d}m" if r else f"{h}h"
    d = m / 1440
    return f"{d:.1f} days".replace(".0 days", " days")


# Short names for the stats, so a fault counts once whether the job has its old or new name.
TYPE_NAMES = {"12v": "12V / battery", "fridge": "Fridge", "water": "Water", "hotwater": "Hot water", "gas": "Gas",
              "brakes": "Brakes / running gear", "leaks": "Leaks and body"}


def _type_name(category):
    return TYPE_NAMES.get(BRANCH.get((category or "").lower())) or category or "Other"


def _ref_events():
    """Every referral with the times of each step, for stats."""
    comms = {}
    for c in con.execute("SELECT job_id, kind, message, created_at FROM comms"
                         " WHERE kind IN ('referral', 'appointment') ORDER BY id"):
        comms.setdefault(c["job_id"], []).append(c)
    jobs = {j["id"]: j for j in con.execute("SELECT id, category, report_json FROM jobs")}
    appts = {a["id"]: a for a in con.execute("SELECT * FROM appointments")}
    reps = {r["id"]: r for r in con.execute("SELECT * FROM repairers")}
    out = []
    for r in con.execute("SELECT * FROM referrals").fetchall():
        r = dict(r)
        rid, cs = r["repairer_id"], comms.get(r["job_id"], [])
        pre = "repairer:" + rid + ":"
        quoted = next((_ts(c["created_at"]) for c in cs if c["kind"] == "referral"
                       and c["message"].startswith(pre) and "sent a quote" in c["message"]), None)
        passed = next((_ts(c["created_at"]) for c in cs if c["kind"] == "referral"
                       and c["message"].startswith(pre)
                       and ("passed on the brief" in c["message"] or "declined the brief" in c["message"])), None)
        ap = appts.get(r["appointment_id"] or "")
        cancelled = None
        if r["status"] == "booked" and ap and ap["status"] == "cancelled":
            cancelled = next((_ts(c["created_at"]) for c in cs if c["kind"] == "appointment"
                              and "cancelled" in c["message"]), None) \
                or _local_start(ap["appt_date"], ap["start_time"], DEFAULT_TZ) or _ts(r["booked_at"])
        booked = _ts(r["booked_at"]) if (r["status"] in ("booked", "done") or cancelled) else None
        if r["status"] in ("booked", "done") and not booked and ap:
            booked = _ts(ap["created_at"])
        done = None
        if r["status"] == "done":
            done = max([t for t in (_ts(r["repairer_done_at"]), _ts(r["owner_done_at"])) if t] or [None],
                       key=lambda t: t or datetime.datetime.min.replace(tzinfo=datetime.timezone.utc))
        if quoted is None and r["status"] in ("quoted", "booked", "done") and r["quote_amount_cents"]:
            quoted = _ts(r["sent_at"])
        job = jobs.get(r["job_id"])
        rep = reps.get(rid)
        rng = _quote_range_numbers(job, rep) if job else None
        quote_c = r["quote_amount_cents"]
        out.append({
            "rid": rid, "job_id": r["job_id"], "status": r["status"],
            "category": _type_name(job["category"] if job else ""),
            "sent": _ts(r["sent_at"]), "quoted": quoted, "passed": passed,
            "booked": booked, "cancelled": cancelled, "done": done,
            "repairer_done": _ts(r["repairer_done_at"]), "paid": _ts(r["paid_at"]),
            "review": _ts(r["review_at"]), "visit": (_local_start(ap["appt_date"], ap["start_time"],
                                                                (rep["timezone"] if rep else "") or DEFAULT_TZ)
                                                   if ap else None),
            "quote_cents": quote_c, "agreed_cents": _job_price(r),
            "lost": (r["outcome"] or "").startswith("Not selected"),
            "rating": r["rating"], "rated": _ts(r["rated_at"]), "right": r["brief_right"],
            "range": rng,
            "fee_billed": _ts(r["fee_billed_at"]), "fee_paid": _ts(r["fee_paid_at"]),
        })
    return out


def _median_mins(pairs):
    vals = [(b - a).total_seconds() / 60 for a, b in pairs if a and b and b >= a]
    return statistics.median(vals) if vals else None


def _stats_for(events, period, tzname):
    """Counts, values and times for one set of referrals in one period."""
    start = _period_start(period, tzname)
    now = datetime.datetime.now(datetime.timezone.utc)
    inp = lambda t: bool(t) and start <= t <= now
    money = lambda xs: sum(x or 0 for x in xs)
    q = [e for e in events if inp(e["quoted"])]
    b = [e for e in events if inp(e["booked"])]
    d = [e for e in events if inp(e["done"])]
    x = [e for e in events if inp(e["passed"])]
    c = [e for e in events if inp(e["cancelled"])]
    sent = [e for e in events if inp(e["sent"])]
    answered = [e for e in sent if e["quoted"] or e["passed"]]
    rows = [
        ("Estimated", len(q), money(e["quote_cents"] for e in q)),
        ("Booked", len(b), money(e["agreed_cents"] for e in b)),
        ("Completed", len(d), money(e["agreed_cents"] for e in d)),
        ("Declined", len(x), None),
        ("Cancelled", len(c), money(e["agreed_cents"] for e in c)),
    ]
    pos = {"below": 0, "within": 0, "above": 0}
    for e in q:
        if e["range"] and e["quote_cents"]:
            v = e["quote_cents"] / 100
            pos["below" if v < e["range"][0] else "above" if v > e["range"][1] else "within"] += 1
    cats = {}
    for e in d:
        cats[e["category"]] = cats.get(e["category"], 0) + 1
    won = [e for e in q if e["booked"]]
    stars = [e["rating"] for e in events if e["rating"] and inp(e["rated"])]
    right = [e["right"] for e in d if e["right"]]
    return {
        "rows": [{"label": l, "n": n, "value": (_money_cents(v) if v else ("$0" if v == 0 else "\u2013"))}
                 for l, n, v in rows],
        "win_rate": f"{round(100 * len(won) / len(q))}%" if q else "\u2013",
        "response_rate": f"{round(100 * len(answered) / len(sent))}%" if sent else "\u2013",
        "avg_value": _money_cents(money(e["agreed_cents"] for e in d) // len(d)) if d else "\u2013",
        "times": [
            ("Reply to a brief", _fmt_span(_median_mins((e["sent"], e["quoted"] or e["passed"])
                                                       for e in events if inp(e["quoted"] or e["passed"])))),
            ("Estimate to booking", _fmt_span(_median_mins((e["quoted"], e["booked"]) for e in b))),
            ("Booked ahead", _fmt_span(_median_mins((e["booked"], e["visit"]) for e in b))),
            ("Booked day to done", _fmt_span(_median_mins((e["visit"], e["repairer_done"]) for e in d))),
            ("Done to paid", _fmt_span(_median_mins((e["repairer_done"], e["paid"])
                                                   for e in events if inp(e["paid"])))),
        ],
        "estimate": pos,
        "rating": f"{sum(stars) / len(stars):.1f}" if stars else "\u2013", "rated": len(stars),
        "right": {k: right.count(k) for k in BRIEF_RIGHT} if right else None,
        "reviews": sum(1 for e in events if inp(e["review"])),
        "categories": sorted(cats.items(), key=lambda kv: -kv[1]),
        "fees_billed": sum(1 for e in events if inp(e["fee_billed"])),
        "fees_paid": sum(1 for e in events if inp(e["fee_paid"])),
    }


def _all_periods(events, tzname):
    return [{"key": k, "label": l, **_stats_for(events, k, tzname)} for k, l in STAT_PERIODS]


def _repairer_cta(ref):
    """The step only the repairer can take on a job: (priority, button)."""
    st = ref["status"]
    if st == "sent":
        return (2, "Reply")
    if st == "accepted":
        return (3, "Send estimate")
    if _move_waiting(ref, "repairer"):
        return (1, "Reply")
    if _check_due(ref):
        return (2, "Check price")
    if st == "booked" and not ref.get("repairer_done_at") and _visit_due(ref) and ref["check_state"] != "asked":
        return (4, "Mark job done")
    if st == "done" and not ref.get("paid_at"):
        return (4, "Mark paid")
    return ({"quoted": 5, "booked": 6, "done": 7}.get(st, 8), "")


def _cta_spot(ref):
    """Where on the job page a job's button lives: the part of the link after the page."""
    if not ref["cta"][1]:
        return ""
    if ref["status"] in ("sent", "accepted"):
        return "#brief-actions"
    return {"Reply": "#booking-change", "Check price": "#price-check"}.get(ref["cta"][1], "#finish-job")


@app.get("/repairer/jobs")
@repairer_required
def repairer_briefs():
    view = _repairer_view()
    if view is None:
        session.pop("repairer_id", None)
        return redirect(url_for("account_login"))
    d, docs = view
    aggregate = bool(session.get("test_switch"))
    refs, completed_refs = _repairer_job_cards(d, aggregate)
    calendar = request.args.get("view") == "calendar"
    extra = {}
    if calendar:
        feed_token, feed_url, feed_last = _repairer_feed_state(d)
        extra = dict(_week_data("repairer", d, offers=[r for r in refs if r["status"] == "quoted"]),
                     feed_url=feed_url, feed_last=feed_last, wk_query="&view=calendar",
                     undated=sum(1 for r in refs if not r["when"]["date"]))
    return render_template("repairer_briefs.html", repairer=d, refs=refs,
                           completed_refs=completed_refs, aggregate=aggregate, calendar=calendar,
                           tl=_job_timeline(d, refs, completed_refs),
                           pretty=pretty, csrf=csrf_token(), **extra)


SLOT_LABELS = {"am": "Morning", "pm": "Afternoon", "allday": "All day"}

def _job_place(job):
    """Where the van is, as (suburb, postcode)."""
    try:
        code = json.loads(job["intake_json"] or "{}").get("postcode") or ""
    except (ValueError, KeyError, IndexError):
        code = ""
    return job["suburb"] or "", code


def _repairers_near(suburb, postcode="", licences=()):
    """Whether any repairer who can take briefs covers this place, with the
    licences a job needs: True, False, or None when we can't tell where it is."""
    overdue = _fee_overdue_ids()
    found = [_covers(r, suburb, postcode)
             for r in db.repairers(con, active_only=True) if r["id"] not in overdue
             and not set(licences) - set(_current_licenses(_license_docs(r["id"])) if licences else ())]
    if True in found:
        return True
    return None if areas.locate(suburb, postcode) is None else False


def _brief_promise(job):
    """What happens next, in Ben's words.
    Only promises quotes when there's a repairer near the van."""
    if _repairers_near(*_job_place(job), licences=_job_licences(job)) is False:
        return ("There are no VanPulse repairers near you yet, so I've made a repair brief you can "
                "give to any repairer.")
    return ("Next, I'll send it to recommended repairers in your area so they can send an estimate. You don't have "
            "to book anyone. If you don't want estimates, just message me on your job page.")


def _same_area(a, b):
    """Whether two suburbs are close enough to group in one trip."""
    na, nb = areas.plain(a), areas.plain(b)
    return bool(na and nb and (na == nb or (areas.locate(a) or set()) & (areas.locate(b) or set())))


def _repairer_area_tip(job, repairer_id):
    """Earliest upcoming scheduled booking of this repairer in the same
    area as this job, or None. Used to recommend grouping the visit."""
    job = dict(job)
    if not repairer_id or not (job.get("suburb") or "").strip():
        return None
    today = datetime.date.today().isoformat()
    rows = con.execute(
        "SELECT a.appt_date, a.start_time, a.end_time, a.duration_mins,"
        " j.suburb AS suburb"
        " FROM appointments a JOIN jobs j ON j.id = a.job_id"
        " WHERE a.repairer_id = ? AND a.status = 'scheduled'"
        " AND a.appt_date >= ? AND a.job_id != ?"
        " ORDER BY a.appt_date, a.start_time",
        (repairer_id, today, job["id"])).fetchall()
    matches = [r for r in rows if _same_area(job["suburb"], r["suburb"])]
    if not matches:
        return None
    first_date = matches[0]["appt_date"]
    same_day = [r for r in matches if r["appt_date"] == first_date]
    first = same_day[0]
    duration = _job_duration_mins(job)
    suggest = ""
    win = _valid_window(first["end_time"] or "", duration)
    if win and win[1] <= 18 * 60:
        suggest = _mins_to_hhmm(win[0])
    try:
        date_label = datetime.date.fromisoformat(first_date).strftime("%a " + DAY_FMT)
    except ValueError:
        return None
    return {"date": first_date, "date_label": date_label,
            "suburb": (first["suburb"] or "").strip(),
            "time_label": _window_label(first["start_time"] or "", first["end_time"] or ""),
            "suggest_time": suggest, "count": len(same_day)}


def _appt_view(row):
    d = dict(row)
    try:
        day = datetime.date.fromisoformat(d["appt_date"])
        d["date_label"] = day.strftime("%a " + DAY_FMT)
        d["tile"], d["is_today"] = (f"{day:%a}", day.day, f"{day:%b}"), day == datetime.date.today()
    except ValueError:
        d["date_label"] = d.get("appt_date") or ""
    start_time = d.get("start_time") or ""
    end_time = d.get("end_time") or ""
    if not start_time:
        win = _legacy_window(d.get("slot") or "allday", d.get("duration_mins") or 120)
        if win:
            start_time, end_time = _mins_to_hhmm(win[0]), _mins_to_hhmm(win[1])
            d["duration_mins"] = win[2]
    d["start_time"] = start_time
    d["end_time"] = end_time
    d["time_label"] = _window_label(start_time, end_time) or SLOT_LABELS.get(d.get("slot") or "allday", "All day")
    d["slot_label"] = d["time_label"]
    d["period"] = _period_class(start_time)
    d["duration_label"] = _duration_label(d.get("duration_mins") or 120)
    d["slot_short"] = _fmt_time(start_time) or {"am": "AM", "pm": "PM"}.get(d.get("slot") or "allday", "All day")
    d["business"] = d.get("repairer_business") or d.get("repairer_name") or ""
    d["owner_first"] = _first_name(d.get("owner_name") or "")
    d["van_short"] = " ".join((d.get("van") or "").split()[:2])
    return d


def _calendar_data(repairer_id=None, owner_email=None):
    import calendar as _cal
    today = datetime.date.today()
    try:
        year = int(request.args.get("y", today.year))
        month = int(request.args.get("m", today.month))
    except (TypeError, ValueError):
        year, month = today.year, today.month
    if not 1 <= month <= 12:
        month = today.month
    if not 2000 <= year <= 2100:
        year = today.year
    first = datetime.date(year, month, 1)
    last = datetime.date(year, month, _cal.monthrange(year, month)[1])
    where = "WHERE a.appt_date BETWEEN ? AND ? AND a.status IN ('scheduled', 'done')"
    params = [first.isoformat(), last.isoformat()]
    if repairer_id:
        where += " AND a.repairer_id = ?"
        params.append(repairer_id)
    if owner_email:
        where += " AND lower(j.email) = ?"
        params.append(owner_email)
    rows = con.execute(
        "SELECT a.*, p.business AS repairer_business, p.name AS repairer_name,"
        " j.van AS van, j.category AS category, j.suburb AS suburb, j.name AS owner_name,"
        " (SELECT r.brief_token FROM referrals r WHERE r.job_id = a.job_id AND r.repairer_id = a.repairer_id)"
        " AS brief_token, j.token AS job_token"
        " FROM appointments a"
        " LEFT JOIN repairers p ON p.id = a.repairer_id"
        " JOIN jobs j ON j.id = a.job_id " + where +
        " ORDER BY a.appt_date, a.start_time, a.slot", params).fetchall()
    by_date = {}
    for r in rows:
        by_date.setdefault(r["appt_date"], []).append(_appt_view(r))
    cell0 = first - datetime.timedelta(days=first.weekday())
    weeks = []
    for wi in range(len(_cal.monthcalendar(year, month))):
        week = []
        for di in range(7):
            day = cell0 + datetime.timedelta(days=wi * 7 + di)
            week.append({"date": day.isoformat(), "day": day.day,
                         "in_month": day.month == month, "is_today": day == today,
                         "appts": by_date.get(day.isoformat(), [])})
        weeks.append(week)
    prev_y, prev_m = (year - 1, 12) if month == 1 else (year, month - 1)
    next_y, next_m = (year + 1, 1) if month == 12 else (year, month + 1)
    return {"weeks": weeks, "month_label": first.strftime("%B %Y"),
            "prev_y": prev_y, "prev_m": prev_m, "next_y": next_y, "next_m": next_m}


@app.get("/owner/bookings")
@owner_required
def owner_calendar():
    """Bookings are on the dashboard now. Keeps old links working."""
    return redirect(url_for("owner_dashboard"))


SLOT_PX = 26  # height of one 30 minute row in the weekly calendar


def _week_data(view, repairer=None, owner_email=None, offers=()):
    """One week of visits for the weekly calendar.
    view: admin, repairer or owner (decides where a pill links).
    offers: the repairer's own quotes still waiting on an answer, shown at the time offered.
    Rows are 30 minutes across the hours the repairer works (repairer view)
    or across every repairer's hours (other views); times outside a
    repairer's hours are shaded on their own calendar."""
    today = datetime.date.today()
    try:
        start = datetime.date.fromisoformat(request.args.get("w", ""))
    except ValueError:
        start = today
    monday = start - datetime.timedelta(days=start.weekday())
    days = [monday + datetime.timedelta(days=i) for i in range(7)]
    keys = [d for d, _ in WEEK_DAYS]

    if repairer is not None:
        hour_sets = [_repairer_hours(repairer)]
    else:
        hour_sets = [_repairer_hours(r) for r in db.repairers(con, active_only=True)] \
            or [dict(DEFAULT_HOURS)]
    spans = [(_hhmm_to_mins(h[0]), _hhmm_to_mins(h[1]))
             for hs in hour_sets for h in hs.values() if h]
    lo = min((a for a, _ in spans), default=7 * 60)
    hi = max((b for _, b in spans), default=17 * 60)

    where = "WHERE a.appt_date BETWEEN ? AND ? AND a.status IN ('scheduled', 'done')"
    params = [days[0].isoformat(), days[-1].isoformat()]
    if repairer is not None:
        where += " AND a.repairer_id = ?"
        params.append(repairer["id"])
    if owner_email:
        where += " AND lower(j.email) = ?"
        params.append(owner_email)
    rows = con.execute(
        "SELECT a.*, j.van AS van, j.name AS owner_name, j.token AS job_token,"
        " r.brief_token AS brief_token, p.business AS business,"
        " r.quote_amount_cents AS quote_amount_cents, r.outcome AS outcome,"
        " r.check_state AS check_state, r.new_price_cents AS new_price_cents, r.final_cents AS final_cents,"
        " r.status AS ref_status,"
        " r.repairer_done_at AS repairer_done_at, r.paid_at AS paid_at"
        " FROM appointments a JOIN jobs j ON j.id = a.job_id"
        " LEFT JOIN repairers p ON p.id = a.repairer_id"
        " LEFT JOIN referrals r ON r.job_id = a.job_id AND r.repairer_id = a.repairer_id "
        + where + " ORDER BY a.appt_date, a.start_time", params).fetchall()

    by_day = {d.isoformat(): [] for d in days}
    for r in rows:
        st = _hhmm_to_mins(r["start_time"]) if r["start_time"] else (
            12 * 60 if r["slot"] == "pm" else 8 * 60)
        en = _hhmm_to_mins(r["end_time"]) if r["end_time"] else st + (r["duration_mins"] or 120)
        if en <= st:
            en = st + 60
        lo, hi = min(lo, st - st % 30), max(hi, en + (-en) % 30)
        cents = None
        if r["quote_amount_cents"] is not None or r["outcome"]:
            cents = _job_price(r)
        if view == "owner":
            href = url_for("status", token=r["job_token"])
        elif view == "repairer":
            href = url_for("repairer_job", token=r["brief_token"]) if r["brief_token"] else ""
        else:
            href = url_for("admin_job", job_id=r["job_id"])
        by_day[r["appt_date"]].append({
            "st": st, "en": en, "href": href,
            "stage": (("complete" if r["paid_at"] else "topay") if r["ref_status"] == "done"
                      else "complete" if r["status"] == "done"
                      else "repaired" if r["repairer_done_at"] else "booked"),
            "owner": ((r["business"] or "Your repairer") if view == "owner"
                      else _first_name(r["owner_name"] or "")), "van": r["van"] or r["job_id"],
            "quote": _money_cents(cents) if cents else "",
            "business": r["business"] or "", "time": _fmt_time(st) + "\u2013" + _fmt_time(en)})

    for r in offers:
        q = r["quote"]
        st, en = _hhmm_to_mins(q["proposed_time"]), _hhmm_to_mins(q["proposed_end_time"])
        if q["proposed_date"] not in by_day or st is None or en is None or en <= st:
            continue
        lo, hi = min(lo, st - st % 30), max(hi, en + (-en) % 30)
        by_day[q["proposed_date"]].append({
            "st": st, "en": en, "stage": r["status"],
            "href": url_for("repairer_job", token=r["brief_token"]) if r["brief_token"] else "",
            "owner": r["owner_first"], "van": r["van"] or r["job_id"], "business": "",
            "quote": q["amount_label"],
            "time": _fmt_time(st) + "\u2013" + _fmt_time(en)})

    slots = list(range(lo, hi, 30))
    cols = []
    for i, d in enumerate(days):
        pills = sorted(by_day[d.isoformat()], key=lambda p: p["st"])
        ends = []  # side-by-side lanes for visits that overlap
        for p in pills:
            lane = next((k for k, e in enumerate(ends) if e <= p["st"]), None)
            if lane is None:
                ends.append(p["en"])
                lane = len(ends) - 1
            else:
                ends[lane] = p["en"]
            p["lane"] = lane
        for p in pills:
            p["lanes"] = max(1, len(ends))
            p["top"] = (p["st"] - lo) // 30 * SLOT_PX
            p["height"] = max(1, (p["en"] - p["st"]) // 30) * SLOT_PX - 3
        off = []
        if repairer is not None:
            h = hour_sets[0].get(keys[i])
            a, b = (_hhmm_to_mins(h[0]), _hhmm_to_mins(h[1])) if h else (None, None)
            off = [m for m in slots if a is None or m < a or m >= b]
        cols.append({"date": d.isoformat(), "dow": d.strftime("%a"), "day": d.day,
                     "is_today": d == today, "pills": pills, "off": set(off),
                     "day_off": repairer is not None and not hour_sets[0].get(keys[i])})
    label = (f"{days[0].day} {days[0]:%b} \u2013 {days[-1].day} {days[-1]:%b %Y}"
             if days[0].month != days[-1].month else f"{days[0].day}\u2013{days[-1].day} {days[-1]:%B %Y}")
    return {"week_cols": cols, "week_slots": [(m, _fmt_time(m) if m % 60 == 0 else "") for m in slots],
            "week_label": label, "slot_px": SLOT_PX,
            "prev_w": (monday - datetime.timedelta(days=7)).isoformat(),
            "next_w": (monday + datetime.timedelta(days=7)).isoformat(),
            "this_w": (today - datetime.timedelta(days=today.weekday())).isoformat(),
            "is_this_week": monday == today - datetime.timedelta(days=today.weekday())}


def _ics_escape(text):
    return (text or "").replace("\\", "\\\\").replace(";", "\\;") \
        .replace(",", "\\,").replace("\n", "\\n")


def _ics_event_lines(appt, job, business="", include_owner=False):
    try:
        day = datetime.date.fromisoformat(appt["appt_date"])
    except ValueError:
        return None
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    start_time = appt.get("start_time") or ""
    end_time = appt.get("end_time") or ""
    if start_time:
        sm = _hhmm_to_mins(start_time)
        em = _hhmm_to_mins(end_time) if end_time else None
        if em is None:
            em = min((sm or 540) + int(appt.get("duration_mins") or 120), DAY_END_MINS)
        start_dt = datetime.datetime(day.year, day.month, day.day, sm // 60, sm % 60)
        end_dt = datetime.datetime(day.year, day.month, day.day, em // 60, em % 60)
        start = f"DTSTART:{start_dt:%Y%m%dT%H%M%S}"
        end = f"DTEND:{end_dt:%Y%m%dT%H%M%S}"
    elif appt.get("slot") == "allday":
        start = f"DTSTART;VALUE=DATE:{day:%Y%m%d}"
        end = f"DTEND;VALUE=DATE:{day + datetime.timedelta(days=1):%Y%m%d}"
    else:
        hour = 9 if appt.get("slot") == "am" else 13
        start_dt = datetime.datetime(day.year, day.month, day.day, hour)
        end_dt = start_dt + datetime.timedelta(hours=2)
        start = f"DTSTART:{start_dt:%Y%m%dT%H%M%S}"
        end = f"DTEND:{end_dt:%Y%m%dT%H%M%S}"
    summary = (job["van"] or "VanPulse job") + ((" · " + business) if business else "")
    desc_parts = [job["category"] or "", f"Job {job['id']}"]
    if include_owner and job.get("name"):
        desc_parts.append("Owner: " + _first_name(job["name"]))
    return ["BEGIN:VEVENT", f"UID:{appt['id']}@vanpulse", f"DTSTAMP:{stamp}",
            start, end, f"SUMMARY:{_ics_escape(summary)}",
            f"DESCRIPTION:{_ics_escape(' \u00b7 '.join(x for x in desc_parts if x))}",
            f"LOCATION:{_ics_escape(job['suburb'] or '')}",
            "END:VEVENT"]


def _ics_calendar(events):
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//VanPulse//Bookings//EN",
             "CALSCALE:GREGORIAN", "METHOD:PUBLISH"]
    for ev in events:
        if ev:
            lines.extend(ev)
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"


def _feed_rows(repairer_id=None):
    today = datetime.date.today().isoformat()
    horizon = (datetime.date.today() + datetime.timedelta(days=180)).isoformat()
    where = ("WHERE a.appt_date BETWEEN ? AND ? AND a.status = 'scheduled'")
    params = [today, horizon]
    if repairer_id:
        where += " AND a.repairer_id = ?"
        params.append(repairer_id)
    return con.execute(
        "SELECT a.*, p.business AS repairer_business, p.name AS repairer_name,"
        " j.van AS van, j.category AS category, j.suburb AS suburb, j.name AS owner_name,"
        " j.id AS job_pk"
        " FROM appointments a"
        " LEFT JOIN repairers p ON p.id = a.repairer_id"
        " JOIN jobs j ON j.id = a.job_id " + where +
        " ORDER BY a.appt_date, a.start_time, a.slot", params).fetchall()


def _feed_events(repairer_id=None):
    events = []
    for r in _feed_rows(repairer_id):
        d = dict(r)
        job = {"id": d["job_id"], "van": d.get("van"), "category": d.get("category"),
               "suburb": d.get("suburb"), "name": d.get("owner_name")}
        business = d.get("repairer_business") or d.get("repairer_name") or ""
        events.append(_ics_event_lines(d, job, business, include_owner=False))
    return events


def _hash_token(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _repairer_feed_state(repairer):
    """(plain token or '', last sync label) for the signed-in repairer view.

    The plain token is only held in the session after generation/rotation;
    otherwise the hashed copy in the DB cannot be shown again."""
    token = session.get("cal_feed_token") or ""
    if token and _hash_token(token) != (repairer.get("calendar_feed_token_hash") or ""):
        token = ""
    feed_url = (base_url() + url_for("calendar_feed", token=token)) if token else ""
    last = repairer.get("calendar_last_sync_at") or ""
    last_label = pretty(last) if last else ""
    return token, feed_url, last_label


def _concierge_feed_state():
    token = session.get("cal_feed_token_concierge") or ""
    stored = db.get_setting(con, "concierge_calendar_token_hash")
    if token and _hash_token(token) != stored:
        token = ""
    feed_url = (base_url() + url_for("calendar_feed", token=token)) if token else ""
    last_label = pretty(db.get_setting(con, "concierge_calendar_last_sync_at")) \
        if db.get_setting(con, "concierge_calendar_last_sync_at") else ""
    return token, feed_url, last_label


@app.get("/bookings/<appointment_id>.ics")
def appointment_ics(appointment_id):
    appt = db.get_appointment(con, appointment_id)
    if not appt:
        abort(404)
    job = db.get(con, appt["job_id"])
    ok = (session.get("admin")
          or session.get("repairer_id") == appt["repairer_id"]
          or (job and request.args.get("t") == job["token"]))
    if not ok or not job:
        abort(404)
    business = ""
    rep = db.get_repairer(con, appt["repairer_id"]) if appt["repairer_id"] else None
    if rep:
        business = rep["business"] or rep["name"]
    ev = _ics_event_lines(dict(appt), dict(job), business, include_owner=True)
    if not ev:
        abort(404)
    body = _ics_calendar([ev])
    filename = f"vanpulse-booking-{appt['appt_date']}.ics"
    return Response(body, mimetype="text/calendar",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@app.post("/repairer/calendar-link")
@repairer_required
def repairer_feed_token():
    if not check_csrf():
        abort(400)
    rid = session.get("repairer_id") or ""
    token = secrets.token_urlsafe(32)
    con.execute("UPDATE repairers SET calendar_feed_token_hash = ? WHERE id = ?",
                (_hash_token(token), rid))
    con.commit()
    session["cal_feed_token"] = token
    flash("New calendar link created. Your phone will need to re-add it.", "ok")
    return redirect(url_for("repairer_briefs", view="calendar") + "#cal-sync")


@app.post("/concierge/calendar-link")
@admin_required
def concierge_feed_token():
    if not check_csrf():
        abort(400)
    token = secrets.token_urlsafe(32)
    db.set_setting(con, "concierge_calendar_token_hash", _hash_token(token))
    session["cal_feed_token_concierge"] = token
    flash("New calendar link created. Your phone will need to re-add it.", "ok")
    return redirect(url_for("admin", view="calendar") + "#cal-sync")


@app.get("/calendar-feed/<token>.ics")
def calendar_feed(token):
    hashed = _hash_token(token or "")
    rep = con.execute("SELECT * FROM repairers WHERE calendar_feed_token_hash = ?",
                      (hashed,)).fetchone()
    if rep:
        con.execute("UPDATE repairers SET calendar_last_sync_at = ? WHERE id = ?",
                    (db.now(), rep["id"]))
        con.commit()
        body = _ics_calendar(_feed_events(rep["id"]))
    elif hashed and hmac.compare_digest(hashed, db.get_setting(con, "concierge_calendar_token_hash") or ""):
        db.set_setting(con, "concierge_calendar_last_sync_at", db.now())
        body = _ics_calendar(_feed_events(None))
    else:
        abort(404)
    return Response(body, mimetype="text/calendar; charset=utf-8",
                    headers={"Cache-Control": "no-store"})


@app.get("/repairer/licences")
@repairer_required
def repairer_licences():
    view = _repairer_view()
    if view is None:
        session.pop("repairer_id", None)
        return redirect(url_for("account_login"))
    d, docs = view
    return render_template("repairer_licences.html", repairer=d,
                           license_docs=docs, license_types=LICENSE_TYPES,
                           csrf=csrf_token())


WEEK_DAYS = [("mon", "Monday"), ("tue", "Tuesday"), ("wed", "Wednesday"),
             ("thu", "Thursday"), ("fri", "Friday"), ("sat", "Saturday"), ("sun", "Sunday")]
DEFAULT_HOURS = {d: ("07:00", "17:00") if d in ("mon", "tue", "wed", "thu", "fri") else None
                 for d, _ in WEEK_DAYS}


def _repairer_hours(r):
    """A repairer's working days and hours: {day: (start, end) or None}.
    Not set yet means Monday to Friday, 7 to 5."""
    raw = ""
    try:
        raw = r["hours"] or ""
    except (KeyError, IndexError, TypeError):
        raw = ""
    try:
        data = json.loads(raw) if raw else None
    except ValueError:
        data = None
    if not isinstance(data, dict):
        return dict(DEFAULT_HOURS)
    out = {}
    for d, _ in WEEK_DAYS:
        v = data.get(d)
        out[d] = (v[0], v[1]) if isinstance(v, list) and len(v) == 2 else None
    return out


def _work_minutes(rid):
    """Mon..Sun [start, end] minutes for a repairer, None for days off."""
    r = db.get_repairer(con, rid) if rid else None
    if not r:
        return [None] * 7
    hh = _repairer_hours(r)
    return [[_hhmm_to_mins(hh[d][0]), _hhmm_to_mins(hh[d][1])] if hh[d] else None
            for d, _ in WEEK_DAYS]


def _outside_hours(rid, date_iso, start_mins, dur):
    """A plain reason when a visit falls outside the repairer's hours, else None."""
    try:
        day = datetime.date.fromisoformat(date_iso)
    except (TypeError, ValueError):
        return None
    w = _work_minutes(rid)[day.weekday()]
    if not w:
        return f"The repairer doesn't work on {day:%A}s. Pick another day."
    end = (start_mins or 0) + (dur or 0)
    if (dur or 0) > w[1] - w[0]:  # longer than the whole day: it only has to start in hours
        end = (start_mins or 0) + 30
    if start_mins is not None and (start_mins < w[0] or end > w[1]):
        return (f"The repairer works {_fmt_time(w[0])} to {_fmt_time(w[1])} on {day:%A}s. "
                "Pick a time inside those hours.")
    return None


def _half_hour_options(first=5 * 60, last=21 * 60):
    return [(_mins_to_hhmm(m), _fmt_time(m)) for m in range(first, last + 1, 30)]


@app.get("/repairer/profile")
@repairer_required
def repairer_profile():
    view = _repairer_view()
    if view is None:
        session.pop("repairer_id", None)
        return redirect(url_for("account_login"))
    d, docs = view
    return render_template("repairer_profile.html", repairer=d,
                           timezones=TIMEZONES, signup_categories=SIGNUP_CATEGORIES,
                           tz_now=(d.get("timezone") or _tz_from_place(d.get("area") or "")),
                           hours=_repairer_hours(d), week_days=WEEK_DAYS,
                           time_options=_half_hour_options(),
                           payment_methods=PAYMENT_METHODS,
                           service_types=SERVICE_TYPES,
                           csrf=csrf_token())


def _read_licence(file_field, kind, expiry_field):
    """((type, contents, extension, file name, expiry), error) from a form."""
    upload = request.files.get(file_field)
    ext = os.path.splitext(upload.filename)[1].lower() if upload and upload.filename else ""
    if ext not in (".pdf", ".png", ".jpg", ".jpeg", ".webp"):
        return None, "Please choose a PDF or photo of the licence (max 5 MB)."
    blob = upload.read(5_000_001)
    if not blob or len(blob) > 5_000_000:
        return None, "That file is too large (max 5 MB)."
    expires_at = clean(request.form.get(expiry_field), 12)
    try:
        datetime.date.fromisoformat(expires_at)
    except ValueError:
        return None, "Please add the licence's expiry date."
    return (kind if kind in LICENSE_TYPES else "", blob, ext, upload.filename, expires_at), ""


def _save_licence(rid, licence):
    kind, blob, ext, name, expires_at = licence
    os.makedirs(LICENSE_DIR, exist_ok=True)
    stored = rid + "_" + secrets.token_hex(6) + ext
    with open(os.path.join(LICENSE_DIR, stored), "wb") as f:
        f.write(blob)
    db.add_repairer_license(con, rid, kind, stored, name, expires_at)


def _ticked_categories(was=None):
    """The work ticked on a form, with any older wording they already had."""
    mine = (was["categories"] or "").split(", ") if was else []
    ticked = request.form.getlist("categories")
    return [c for c in SIGNUP_CATEGORIES + [m for m in mine if m and m not in SIGNUP_CATEGORIES] if c in ticked]


def _category_licences(categories, held):
    """(licences uploaded beside the work categories, error). Every ticked
    category that needs a licence must have a current one."""
    held, got = list(held), []
    for i, (cat, kinds) in enumerate(CATEGORY_LICENCES.items()):
        upload = request.files.get(f"licfile_{i}")
        if cat not in categories or not (upload and upload.filename):
            continue
        kind = kinds[0] if len(kinds) == 1 else clean(request.form.get(f"lictype_{i}"), 40)
        if kind not in kinds:
            return [], f"Please pick which licence you have for {cat.lower()}."
        licence, error = _read_licence(f"licfile_{i}", kind, f"licexp_{i}")
        if error:
            return [], error
        if _license_status(licence[4]) == "expired":
            return [], f"That {kind.lower()} licence has expired. Please upload a current one."
        got.append(licence)
        held.append(kind)
    missing = _categories_unlicensed(categories, held)
    if missing:
        return [], (f"{missing[0]} work needs {_licence_words(CATEGORY_LICENCES[missing[0]])}. "
                    "Please upload a current one, or untick it.")
    return got, ""


@app.post("/repairer/licences")
@repairer_required
def repairer_license_upload():
    if not check_csrf():
        abort(400)
    rid = session["repairer_id"]
    licence, error = _read_licence("license_file", clean(request.form.get("license_type"), 40), "expires_at")
    if error:
        flash(error, "error")
        return redirect(url_for("repairer_licences"))
    _save_licence(rid, licence)
    flash("Licence uploaded. Thanks!", "ok")
    return redirect(url_for("repairer_licences"))


@app.post("/repairer/licences/delete")
@repairer_required
def repairer_license_delete():
    if not check_csrf():
        abort(400)
    lid = clean(request.form.get("license_id"), 40)
    row = db.get_repairer_license(con, lid) if lid else None
    if row and row["repairer_id"] == session["repairer_id"]:
        try:
            os.remove(os.path.join(LICENSE_DIR, row["stored"]))
        except OSError:
            pass
        db.delete_repairer_license(con, lid)
        flash("Licence removed.", "ok")
    return redirect(url_for("repairer_licences"))


@app.post("/repairer/profile")
@repairer_required
def repairer_profile_update():
    if not check_csrf():
        abort(400)
    rid = session["repairer_id"]
    r = db.get_repairer(con, rid)
    if not r:
        session.pop("repairer_id", None)
        return redirect(url_for("account_login"))
    service_type = clean(request.form.get("service_type"), 20)
    fields = {
        "name": clean(request.form.get("name"), 120) or r["name"],
        "business": clean(request.form.get("business"), 120),
        "phone": clean(request.form.get("phone"), 40),
        "email": clean(request.form.get("email"), 120),
        "categories": ", ".join(_ticked_categories(r)),
        "payments": ", ".join(m for m in PAYMENT_METHODS
                              if m in request.form.getlist("payments")),
        "hourly_rate": _clean_rate(request.form.get("hourly_rate")),
        "callout_fee": _clean_callout(request.form.get("callout_fee")),
        "service_type": service_type if service_type in SERVICE_TYPES else "",
        "timezone": next((t[0] for t in TIMEZONES if t[0] == request.form.get("timezone")), ""),
    }
    hours = {}
    for day, _ in WEEK_DAYS:
        st = _hhmm_to_mins(request.form.get(f"hours_{day}_start") or "")
        en = _hhmm_to_mins(request.form.get(f"hours_{day}_end") or "")
        if request.form.get(f"hours_{day}_on") and st is not None and en is not None and en > st \
                and st % 30 == 0 and en % 30 == 0:
            hours[day] = [_mins_to_hhmm(st), _mins_to_hhmm(en)]
        else:
            hours[day] = None
    if any(request.form.get(f"hours_{d}_start") for d, _ in WEEK_DAYS):
        fields["hours"] = json.dumps(hours)
    fields["abn"], abn_error = _abn_change(request.form.get("abn"), r["abn"] or "")
    if abn_error:
        flash(abn_error, "error")
        return redirect(url_for("repairer_profile") + "#p-abn")
    if not fields["hourly_rate"]:
        flash("Please add your hourly rate. Your price range is worked out from it.", "error")
        return redirect(url_for("repairer_profile") + "#p-hourly")
    if not fields["callout_fee"]:
        flash("Please add your call-out fee, or 0 if you don't charge one.", "error")
        return redirect(url_for("repairer_profile") + "#p-callout")
    if not fields["service_type"]:
        flash("Please pick how you work: mobile or workshop.", "error")
        return redirect(url_for("repairer_profile") + "#p-service")
    where, error = _address_fields(fields["service_type"], r)
    if error:
        flash(error, "error")
        return redirect(url_for("repairer_profile") + "#p-service")
    fields.update(where)
    licences, error = _category_licences(_ticked_categories(r), _current_licenses(_license_docs(rid)))
    if error:
        flash(error, "error")
        return redirect(url_for("repairer_profile") + "#p-categories")
    if not fields["payments"]:
        flash("Please tick at least one payment type you accept.", "error")
        return redirect(url_for("repairer_profile") + "#p-payments")
    db.update_repairer(con, rid, **fields)
    for licence in licences:
        _save_licence(rid, licence)
    _save_repairer_logo(rid, request.files.get("logo"))
    flash("Profile saved.", "ok")
    return redirect(url_for("repairer_profile"))


@app.get("/repairer/licences/<license_id>")
@repairer_required
def repairer_license_file(license_id):
    row = db.get_repairer_license(con, license_id)
    if not row or row["repairer_id"] != session["repairer_id"]:
        abort(404)
    return send_from_directory(LICENSE_DIR, row["stored"])


@app.get("/concierge/repairers/<repairer_id>/licences/<license_id>")
@admin_required
def admin_license_file(repairer_id, license_id):
    row = db.get_repairer_license(con, license_id)
    if not row or row["repairer_id"] != repairer_id:
        abort(404)
    return send_from_directory(LICENSE_DIR, row["stored"])


@app.get("/concierge/jobs/<job_id>/preview")
@admin_required
def admin_preview(job_id):
    """Both report pages, read-only, for the builder's Preview button."""
    job = db.get(con, job_id)
    if not job:
        abort(404)
    return render_report_page(job, readonly=True)


@app.get("/concierge/jobs/<job_id>/brief")
@admin_required
def admin_brief(job_id):
    job = db.get(con, job_id)
    if not job:
        abort(404)
    if _is_service(job):  # the request is on the job page itself
        return redirect(url_for("admin_job", job_id=job_id) + "#service")
    return render_report_page(job, readonly=True, only="repairer")


@app.get("/concierge/jobs/<job_id>/report")
@admin_required
def admin_report(job_id):
    job = db.get(con, job_id)
    if not job:
        abort(404)
    if _is_service(job):  # no Pulse Check to build
        return redirect(url_for("admin_job", job_id=job_id) + "#service")
    page = render_report_page(job)
    return page


@app.post("/concierge/jobs/<job_id>/report")
@admin_required
def admin_report_save(job_id):
    job = db.get(con, job_id)
    if not job:
        abort(404)
    state = request.get_json(silent=True) or {}
    db.set_report(con, job_id, state)
    if job["status"] == "new":
        db.update(con, job_id, status="building")
        db.log_comm(con, job_id, "status",
                    "Status new -> building (draft started).", channel="system")
    return {"ok": True}


@app.get("/concierge/files/<upload_id>")
@admin_required
def admin_upload(upload_id):
    row = con.execute("SELECT * FROM uploads WHERE id = ?", (upload_id,)).fetchone()
    if not row:
        abort(404)
    return send_from_directory(UPLOAD_DIR, row["stored"], mimetype=row["mime"] or None)


@app.get("/owner/jobs/<token>/files/<upload_id>")
def status_upload(token, upload_id):
    """An owner's own photo or video, via their job link."""
    job = db.by_token(con, token)
    row = con.execute("SELECT * FROM uploads WHERE id = ?", (upload_id,)).fetchone()
    if not job or not row or row["job_id"] != job["id"]:
        abort(404)
    return send_from_directory(UPLOAD_DIR, row["stored"], mimetype=row["mime"] or None)


def _shared_photos(job):
    """The photos repairers may see. Only from owners who agreed to it: earlier
    ones were promised theirs wouldn't be passed on."""
    try:
        agreed = json.loads(job["intake_json"] or "{}").get("share_photos")
    except ValueError:
        agreed = False
    return [u for u in db.uploads(con, job["id"])
            if u["kind"] == "photo" and u["mime"] in ("image/jpeg", "image/png")] if agreed else []


def _without_place(blob):
    """A JPEG without its hidden details. Phones store where a photo was taken,
    and repairers are only told the suburb. Keeps which way up it goes."""
    if blob[:2] != b"\xff\xd8":
        return blob
    out, i, turn = [], 2, 1
    while i + 4 <= len(blob) and blob[i] == 0xFF and blob[i + 1] != 0xDA:
        kind, size = blob[i + 1], 2 + int.from_bytes(blob[i + 2:i + 4], "big")
        seg = blob[i:i + size]
        if kind == 0xE1 and seg[4:10] == b"Exif\0\0":
            t = seg[10:]
            order = "little" if t[:2] == b"II" else "big"
            at = int.from_bytes(t[4:8], order)
            for k in range(int.from_bytes(t[at:at + 2], order)):
                e = t[at + 2 + 12 * k:at + 14 + 12 * k]
                if int.from_bytes(e[:2], order) == 0x0112:
                    turn = int.from_bytes(e[8:10], order)
        # Colour profiles stay. Every other app segment and comment goes.
        elif not (0xE1 <= kind <= 0xEF or kind == 0xFE) or kind == 0xEE or seg[4:15] == b"ICC_PROFILE":
            out.append(seg)
        i += size
    end = blob.find(b"\xff\xd9", i)  # some phones tack a second picture on the end
    exif = b""
    if 1 < turn <= 8:
        exif = (b"Exif\0\0MM\0*\0\0\0\x08\0\x01\x01\x12\0\x03\0\0\0\x01\0"
                + bytes([turn]) + b"\0\0\0\0\0\0")
        exif = b"\xff\xe1" + (len(exif) + 2).to_bytes(2, "big") + exif
    return b"\xff\xd8" + exif + b"".join(out) + blob[i:end + 2 if end >= 0 else len(blob)]


@app.get("/repairer/jobs/<token>/photos/<upload_id>")
def brief_photo(token, upload_id):
    """One of the owner's photos, for a repairer who has the brief."""
    job = _brief_job(token)
    row = next((u for u in _shared_photos(job) if u["id"] == upload_id), None)
    path = os.path.join(UPLOAD_DIR, row["stored"]) if row else ""
    if not row or not os.path.exists(path):
        abort(404)
    with open(path, "rb") as f:
        resp = Response(_without_place(f.read()), mimetype=row["mime"])
    resp.headers["Cache-Control"] = "private, max-age=3600"
    return resp


def tidy_text(value):
    """Light-touch tidy of the customer's own words: spacing, capitalisation,
    basic punctuation and common contractions. Wording is left untouched."""
    t = re.sub(r"\s+", " ", value or "").strip()
    if not t:
        return t
    t = re.sub(r"\s+([,.!?;:%])", r"\1", t)
    t = re.sub(r"([,.!?;:])([A-Za-z])", r"\1 \2", t)
    contractions = {
        "dont": "don't", "cant": "can't", "wont": "won't", "didnt": "didn't",
        "doesnt": "doesn't", "isnt": "isn't", "arent": "aren't",
        "havent": "haven't", "couldnt": "couldn't", "wouldnt": "wouldn't",
        "im": "I'm", "ive": "I've", "ill": "I'll", "id": "I'd",
    }
    for wrong, right in contractions.items():
        t = re.sub(r"(?i)\b" + wrong + r"\b", right, t)
    t = re.sub(r"(?i)\bi\b", "I", t)
    t = re.sub(r"(^|[.!?]\s+)([a-z])",
               lambda m: m.group(1) + m.group(2).upper(), t)
    if t and t[-1] not in ".!?":
        t += "."
    return t


_CHROME_CSS = {"mtime": None, "css": ""}


def _shared_chrome_css():
    """The site header and tab-bar styles, cut from style.css between the
    @shared-chrome markers, so report pages use exactly the same chrome."""
    path = os.path.join(app.static_folder, "style.css")
    mtime = os.path.getmtime(path)
    if _CHROME_CSS["mtime"] != mtime:
        text = open(path, encoding="utf-8").read()
        parts = re.findall(r"/\* @shared-chrome-start[^*]*\*/(.*?)/\* @shared-chrome-end \*/",
                           text, re.S)
        _CHROME_CSS["css"] = "\n".join(parts)
        _CHROME_CSS["mtime"] = mtime
    return ("<style>\n:root { --line-soft: #eae6df; --radius: 12px; --accent-soft: #e6f9fc; --ink-soft: #3d444a; --page-w: 1040px; }\n"
            ".site-head, .loggedin-bottomnav { font-size: 15px; line-height: 1.55; }\n"
            ".site-head .wrap-wide { width: 100%; max-width: var(--page-w); margin: 0 auto; }\n"
            + _CHROME_CSS["css"]
            + "\n@media (min-width: 821px) and (max-width: 1239px) { body:has(.loggedin-bottomnav) .stage { padding-left: 120px; } }\n"
            "</style>")


def _report_facts(job):
    """What the Pulse Check's wording depends on: what they sent, and if they paid."""
    kinds = {u["kind"] for u in db.uploads(con, job["id"])}
    return {"ownerVideo": "video" in kinds, "ownerPhotos": "photo" in kinds,
            "briefPhotos": len(_shared_photos(job)), "price": price_of(job["amount_cents"])}


def render_report_page(job, readonly=False, only=None, brief_token="", actions_only=False):
    """The builder, with this job's data baked in, exactly as the standalone file.
    actions_only: just the repairer's quote/respond card, for their job page."""
    with open(os.path.join(TOOLS, "brief-actions.partial.html" if actions_only
                           else "report-page.template.html"), encoding="utf-8") as f:
        page = f.read()
    with open(os.path.join(TOOLS, "report-assemble.js"), encoding="utf-8") as f:
        assemble = f.read()

    story = (job["story"] or "").strip()
    sentences = re.split(r"(?<=[.!?])\s+", story) if story else []
    told_trim = tidy_text(story)
    fault_trim = sentences[0][:180] if sentences else ""
    intake = _told(job)
    cat = (job["category"] or "").lower()
    today = datetime.datetime.now().strftime(DAY_FMT)
    defaults = {
        "branch": BRANCH.get(cat, "other"),
        "ref": job["id"],
        "date": today,
        "van": " \u00b7 ".join(x for x in (job["van"], intake.get("device")) if x),
        "owner": (_first_name(job["name"]) if only == "repairer" else job["name"]) or "",
        "toldYou": told_trim,
        "cause": "", "confidence": "", "settle": "", "why": "",
        "safety": "", "safetyExtra": "", "checks": [], "checksOther": "",
        "part": "none", "partOther": "", "labour": "", "labourNote": "",
        "band": "", "bandExact": "", "higherIf": "", "diy": "", "diyWhy": "",
        "fault": fault_trim, "confirmed": "", "suspected": "",
        "located": job["suburb"] or "", "moving": "", "change": "",
    }
    answers = []
    for k, v in intake.items():
        if not v or k == "safety":
            continue
        if only == "repairer":
            if k in ("email", "phone"):
                continue
            if k == "name":
                v = _first_name(v)
        answers.append({"q": pretty_label(k), "a": v})
    data = {
        "meta": {"id": job["id"], "label": "Job " + job["id"], "pdf": "",
                 "photos": len(db.uploads(con, job["id"])),
                 "readonly": bool(readonly), "only": only or "",
                 "briefToken": brief_token or "",
                 "jobUrl": (url_for("admin_job", job_id=job["id"]) if session.get("admin")
                            else url_for("status", token=job["token"]) if only == "owner" else ""),
                 "jobWords": "\u2190 Back to job" if session.get("admin") else "",
                 "published": bool(job["report_ready"])},
        "defaults": defaults,
        "saved": dict(db.report_state(job),
                      **_report_facts(job)),
        "answers": answers,
        "questions": [] if readonly else TRIAGE.get(defaults["branch"], []),
        "triage": {} if readonly else (json.loads(job["intake_json"] or "{}").get("triage") or {}),
        "device": intake.get("device") or "",
        "media": ([] if readonly else [
            {"url": url_for("admin_upload", upload_id=u["id"]),
             "kind": u["kind"], "name": u["original"]}
            for u in db.uploads(con, job["id"])]),
    }
    if only == "repairer":
        saved = dict(data["saved"] or {})
        if saved.get("owner"):
            saved["owner"] = _first_name(saved["owner"])
        if _viewer_rid():
            saved["repairerBand"] = _own_rate_band(job, db.get_repairer(con, _viewer_rid()))
        data["saved"] = saved
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    page = page.replace("__TITLE__", ("Repair brief " if only == "repairer" else "Pulse Check ")
                        + (job["id"] if not only else "\u00b7 " + (job["van"] or "your van")))
    page = page.replace("__ASSEMBLE__", assemble)
    page = page.replace("__SITE_CHROME__",
                        render_template("_icons.html") + render_template("_site_header.html")
                        + render_template("_loggedin_bottomnav.html"))
    page = page.replace("__SITE_CHROME_CSS__", _shared_chrome_css())
    page = page.replace("__DATA__", payload)
    page = page.replace("__BRIEF_TOKEN__", brief_token or "")
    rng = (_quote_range_numbers(job, db.get_repairer(con, _viewer_rid())
                                if _viewer_rid() else None)
           if only == "repairer" else None)
    page = page.replace("__QUOTE_RANGE_LOW__", str(rng[0]) if rng else "")
    page = page.replace("__QUOTE_RANGE_HIGH__", str(rng[1]) if rng else "")
    job_dur = _job_duration_mins(job)
    page = page.replace("__QUOTE_DURATION_MINS__", str(job_dur))
    page = page.replace("__QUOTE_DURATION_LABEL__", _duration_label(job_dur))
    time_opts = "".join(
        f'<option value="{escape(o["value"])}"{" selected" if o["selected"] else ""}>{escape(o["label"])}</option>'
        for o in _start_options(job_dur, "09:00"))
    page = page.replace("__QUOTE_TIME_OPTIONS__", time_opts)
    if actions_only and _is_service(job):  # no estimate to explain; owners compare what they get
        page = page.replace("Reason for this price", "What's included in your price?")
    busy = []
    if only == "repairer" and brief_token:
        rid = _viewer_rid()
        if not rid:
            own = next((x for x in db.referrals(con, job["id"])
                        if x["status"] in ("sent", "accepted", "quoted")), None)
            rid = own["repairer_id"] if own else None
        if rid:
            for a_ in con.execute(
                    "SELECT appt_date, start_time, end_time, duration_mins, slot FROM appointments"
                    " WHERE repairer_id = ? AND job_id != ? AND status IN ('scheduled', 'proposed')"
                    " AND appt_date >= ?", (rid, job["id"], datetime.date.today().isoformat())):
                st = _hhmm_to_mins(a_["start_time"]) if a_["start_time"] else (
                    DAY_START_MINS if a_["slot"] == "am" else 12 * 60)
                en = _hhmm_to_mins(a_["end_time"]) if a_["end_time"] else st + (a_["duration_mins"] or 120)
                busy.append({"d": a_["appt_date"], "s": st, "e": en})
    work = [None] * 7
    if only == "repairer" and brief_token and rid:
        work = _work_minutes(rid)
    page = page.replace("__HOURS_JSON__", json.dumps(work))
    rate = _fee_rate(rid) if only == "repairer" and brief_token and rid else FEE_TIERS[0][1]
    page = page.replace("__FEE_JSON__", json.dumps(
        {"rate": rate, "min": _fee_min(rate) // 100, "max": FEE_MAX_CENTS // 100}))
    where_html = ""
    if only == "repairer" and brief_token and rid:
        rep_w = db.get_repairer(con, rid)
        stype = ((rep_w["service_type"] if rep_w else "") or "").strip().lower()
        if stype in ("mobile", "workshop"):
            where_html = (f'<input type="hidden" name="quote_where" value="{"van" if stype == "mobile" else "workshop"}">')
    page = page.replace("__QUOTE_WHERE_HTML__", where_html)
    callout_html = ""
    if only == "repairer" and brief_token and rid and rep_w:
        fee_w = rep_w["callout_fee"]
        callout_html = ('<p class="brief-fee">' + (
            f"Your ${fee_w} call-out fee shows on your estimate too. The owner only pays it if they say no to a new price on the day."
            if fee_w and fee_w != "0" else "You don't charge a call-out fee." if fee_w
            else f'<a href="{escape(url_for("repairer_profile"))}#p-callout">Add your call-out fee</a>, so it shows on your estimate.') + "</p>")
    page = page.replace("__CALLOUT_HTML__", callout_html)
    page = page.replace("__BUSY_JSON__", json.dumps(busy))
    area_tip_html = ""
    if only == "repairer" and brief_token:
        tip_refs = db.referrals(con, job["id"])
        tip_ref = None
        if _viewer_rid():
            tip_ref = next((x for x in tip_refs
                            if x["repairer_id"] == _viewer_rid()), None)
        if not tip_ref and tip_refs:
            tip_ref = tip_refs[0]
        if tip_ref:
            tip = _repairer_area_tip(job, tip_ref["repairer_id"])
            if tip:
                when = (f" ({escape(tip['time_label'])})" if tip["time_label"] else "")
                area_tip_html = (
                    f'<p class="brief-area-tip">You are already booked in '
                    f'{escape(_with_state(tip["suburb"]))} on <b>{escape(tip["date_label"])}</b>{when}. '
                    f'<button type="button" class="brief-area-use" '
                    f'data-area-date="{escape(tip["date"])}" '
                    f'data-area-time="{escape(tip["suggest_time"])}">'
                    f'Use {escape(tip["date_label"])}</button></p>')
    page = page.replace("__QUOTE_AREA_TIP__", area_tip_html)
    messages_html = ""
    if only == "repairer" and brief_token:
        refs = db.referrals(con, job["id"])
        chosen = None
        if _viewer_rid():
            chosen = next((x for x in refs
                           if x["repairer_id"] == _viewer_rid()), None)
        if not chosen and refs:
            chosen = refs[0]
        if chosen:
            names = {x["id"]: (x["business"] or x["name"]) for x in db.repairers(con)}
            rkey = "repairer:" + chosen["repairer_id"]
            msgs = _job_messages(job["id"], names, _first_name(job["name"]) or "Owner",
                                 ("repairer", rkey, chosen["repairer_id"]))
            parts = []
            if msgs:
                m = msgs[-1]
                label = "You" if (m["role"] == "repairer" and m["rid"] == chosen["repairer_id"]) else m["label"]
                parts.append(f'<p class="brief-msg role-{m["role"]}"><b>{escape(label)}:</b> {escape(m["body"])} '
                             f'<span>{escape(m["when"])}</span></p>')
            else:
                parts.append('<p class="brief-msgs-empty">No messages yet.</p>')
            parts.append(f'<a class="brief-btn ghost brief-open-thread" href="{escape(url_for("message_thread", job_id=job["id"]))}">'
                         'Open conversation</a>')
            messages_html = "".join(parts)
    page = page.replace("__BRIEF_MESSAGES_HTML__", messages_html)
    booked_note = ""
    if only == "repairer" and brief_token:
        refs = db.referrals(con, job["id"])
        chosen = None
        if _viewer_rid():
            chosen = next((x for x in refs
                           if x["repairer_id"] == _viewer_rid()), None)
        if not chosen and refs:
            chosen = refs[0]
        if chosen and chosen["status"] in ("booked", "done"):
            biz = chosen["repairer_business"] or chosen["repairer_name"]
            booked_note = f"Owner has confirmed this booking with {biz}."
            appt = db.get_appointment(con, chosen["appointment_id"]) \
                if chosen["appointment_id"] else None
            if appt and appt["status"] == "scheduled":
                v = _appt_view(appt)
                booked_note += f" Visit: {v['date_label']} ({v['slot_label']})."
            else:
                booked_note += " Date to be arranged."
            if chosen["status"] == "done":
                booked_note = f"Job complete. Thanks, {biz}."
        elif chosen and chosen["status"] == "declined":
            booked_note = "You passed on this job. Nothing more to do."
        elif chosen and any(x["status"] in ("booked", "done") for x in refs):
            booked_note = ("The owner went with another repairer for this one. "
                           "Thanks for taking a look.")
    page = page.replace("__BOOKED_NOTE__", booked_note)
    progress_html = ""
    if only == "repairer" and brief_token:
        refs_p = db.referrals(con, job["id"])
        mine = None
        if _viewer_rid():
            mine = next((x for x in refs_p if x["repairer_id"] == _viewer_rid()), None)
        if not mine:
            mine = next((x for x in refs_p if x["brief_token"] == brief_token), None) \
                if refs_p and "brief_token" in refs_p[0].keys() else None
        if not mine and refs_p:
            mine = refs_p[0]
        if mine:
            progress_html = render_template(
                "_job_progress.html", prog=job_progress(job, refs_p, "repairer", mine))
    page = page.replace("__JOB_PROGRESS__", progress_html)
    completion_html = ""
    if only == "repairer" and brief_token:
        refs = db.referrals(con, job["id"])
        chosen_c = None
        if _viewer_rid():
            chosen_c = next((x for x in refs
                             if x["repairer_id"] == _viewer_rid()), None)
        if not chosen_c and refs:
            chosen_c = refs[0]
        if chosen_c and _booking_cancelled(chosen_c):
            chosen_c = None  # cancelled booking: nothing to complete
        if chosen_c and chosen_c["status"] == "booked" and chosen_c["repairer_done_at"] and not chosen_c["owner_done_at"]:
            inner = ('<p class="muted" style="margin:0 0 8px">You have marked this completed. '
                     'Waiting for the owner to confirm.</p>')
            if chosen_c["review_by"] == "repairer":
                inner += ('<p class="muted" style="margin:0 0 8px"><b>Review requested.</b> '
                          'Concierge has your proof.</p>')
                completion_html = inner
            else:
                review_action = str(escape(url_for("brief_request_review", token=brief_token)))
                completion_html = (
                    inner
                    + '<form method="post" action="' + review_action + '" enctype="multipart/form-data">'
                    + '<label for="brief-review-note" style="display:block;font-weight:700;font-size:.92em;margin:8px 0 5px">'
                    + 'Ask Concierge to complete this job: proof note (required)</label>'
                    + '<textarea id="brief-review-note" name="review_note" rows="3" required '
                    + 'placeholder="e.g. Job finished Tue, invoice #1234 sent, owner collected van" '
                    + 'style="width:100%;box-sizing:border-box;min-height:56px;border:1.5px solid #c9d4df;'
                    + 'border-radius:12px;padding:10px;font:inherit;font-size:16px"></textarea>'
                    + '<label for="brief-review-proof" style="display:block;font-weight:700;font-size:.92em;margin:10px 0 5px">'
                    + 'Proof photo (optional)</label>'
                    + '<input type="file" id="brief-review-proof" name="proof" accept="image/*">'
                    + '<button type="submit" class="brief-btn ghost" style="margin-top:10px">Request Concierge Review</button></form>')
        elif chosen_c and chosen_c["status"] == "booked":
            inner = ""
            if chosen_c["owner_done_at"]:
                inner = ('<p class="muted" style="margin:0 0 8px">Owner has confirmed this. '
                         'Your confirmation finishes it.</p>')
            vday = _visit_date(chosen_c)
            if not _visit_due(chosen_c):
                completion_html = ('<p class="muted" style="margin:0">You can mark this job done from the booked day, '
                                   + str(escape(f"{vday:%A} {vday.day} {vday:%B}")) + '.</p>')
            elif chosen_c["check_state"] in ("", "asked"):
                completion_html = ""  # the price check comes first, in its own card
            else:
              completion_html = (
                inner
                + '<form method="post" action="'
                + str(escape(url_for("brief_respond", token=brief_token)))
                + '"><input type="hidden" name="action" value="complete">'
                + '<button type="submit" class="brief-btn ghost">Mark job done</button></form>')
        elif chosen_c and chosen_c["status"] == "done":
            amount = str(escape(_money_cents(_job_price(chosen_c))))
            if chosen_c["paid_at"]:
                completion_html = ('<p class="brief-thanks" style="margin:0">Job completed \u2713</p>'
                                   '<p class="muted" style="margin:6px 0 0">Paid by owner ' + amount
                                   + (", receipt " + str(escape(chosen_c["receipt_no"])) if chosen_c["receipt_no"] else "") + '.</p>')
            else:
                cents_c = _job_price(chosen_c)
                completion_html = ('<p class="muted" style="margin:0 0 10px">Once the owner has paid you '
                                   + (amount or "for the job") + ', mark it paid to finish the job.</p>'
                                   '<form method="post" class="paid-form" action="'
                                   + str(escape(url_for("brief_respond", token=brief_token)))
                                   + '"><input type="hidden" name="action" value="paid">'
                                   '<div class="field"><label for="final-price">Final price ($)</label>'
                                   '<input id="final-price" type="number" name="final_price" min="1" step="0.01" inputmode="decimal" required'
                                   + (f' max="{cents_c / 100:g}" value="{cents_c / 100:g}"' if cents_c else "") + '>'
                                   + ('<p class="help">The owner agreed to ' + amount + ". It can be less, but not more.</p>" if amount else "")
                                   + '</div><div class="field"><label for="receipt-no">Receipt or invoice number</label>'
                                   '<input id="receipt-no" type="text" name="receipt_no" maxlength="40" autocomplete="off" required></div>'
                                   '<button type="submit" class="brief-btn primary">Mark paid</button></form>')
    page = page.replace("__COMPLETION_HTML__", completion_html)
    quoted_note = ""
    existing_quote = existing_date = existing_time = ""
    if only == "repairer" and brief_token:
        refs = db.referrals(con, job["id"])
        chosen_q = None
        if _viewer_rid():
            chosen_q = next((x for x in refs
                             if x["repairer_id"] == _viewer_rid()), None)
        if not chosen_q and refs:
            chosen_q = refs[0]
        if chosen_q and chosen_q["status"] == "quoted":
            qv = _quote_view(chosen_q)
            quoted_note = "Your estimate: " + (qv["amount_label"] or "not priced")
            if qv["reason"]:
                quoted_note += ": " + qv["reason"]
            if qv["proposed_date"]:
                quoted_note += f" · Proposed: {qv['date_label']} ({qv['slot_label']})"
            cents = _quote_amount(chosen_q)
            if cents:
                existing_quote = str(cents // 100)
            if (qv["proposed_date"] or "") >= datetime.date.today().isoformat():
                existing_date, existing_time = qv["proposed_date"], qv["proposed_time"]
    page = page.replace("__QUOTED_NOTE__", quoted_note)
    page = page.replace("__EXISTING_QUOTE__", existing_quote)
    page = page.replace("__EXISTING_DATE__", str(escape(existing_date)))
    page = page.replace("__EXISTING_TIME__", str(escape(existing_time)))

    nav_html = ""
    if _local_account():
        nav_html = render_template("_loggedin_bottomnav.html", counts=db.counts(con))
    page = page.replace("__ADMIN_BOTTOMNAV__", nav_html)
    acct = _local_account()
    if acct:
        glyph = ('<svg class="nav-user-glyph" viewBox="0 0 24 24" fill="none" '
                 'stroke="currentColor" stroke-width="2" stroke-linecap="round" '
                 'stroke-linejoin="round" aria-hidden="true">'
                 '<circle cx="12" cy="7.8" r="3.3"/>'
                 '<path d="M5 19.6c1.3-3.5 3.9-5.2 7-5.2s5.7 1.7 7 5.2"/></svg>')
        initial = (acct.get("name") or "?").strip()[:1].upper() or "?"
        page = page.replace(
            glyph,
            f'<span class="nav-user-initial" aria-hidden="true">{escape(initial)}</span>')
        type_color = {"Concierge": "#2c7a58", "Owner": "#dd7f24"}.get(acct.get("type") or "")
        if type_color:
            page = page.replace(
                'class="nav-user-link"',
                f'class="nav-user-link" style="border-color:{type_color};color:{type_color}"', 1)
        endpoint = _home_for_type(acct.get("type") or "")
        if endpoint:
            page = page.replace('id="top-brand" href="#"',
                                f'id="top-brand" href="{url_for(endpoint)}"')
    if not acct:
        page = page.replace('href="/logout"', 'href="/login"')
        page = page.replace(">Log out<", ">Log in<")
    if not readonly:
        hook = ("<script>window.REPORT_SAVE_URL = "
                + json.dumps(url_for("admin_report_save", job_id=job["id"]))
                + ";window.REPORT_PUBLISH_URL = "
                + json.dumps(url_for("admin_job_post", job_id=job["id"]))
                + ";window.REPORT_CSRF = "
                + json.dumps(csrf_token())
                + ";</script>\n</body>")
        page = page.replace("</body>", hook)
    return page


LABELS = {
    "name": "Name", "phone": "Mobile", "email": "Email", "suburb": "Where the van is", "postcode": "Postcode",
    "van": "Van", "category": "What's not working",
    "device": "Brand and model", "story": "In their words",
}


@app.after_request
def no_cache_reports(response):
    if request.path.startswith("/owner/jobs/") or "/report" in request.path:
        response.headers["Cache-Control"] = "no-store"
    return response


def _backfill_notices():
    """Post notices for every job's current step (safe to repeat: each step posts once)."""
    with app.app_context():
        _finish_past_bookings()
        for j in con.execute("SELECT id FROM jobs").fetchall():
            try:
                _sync_notices(j["id"])
            except Exception as e:
                app.logger.warning("notice backfill failed for %s: %s", j["id"], e)


_backfill_notices()


def _error_page(code, heading, text):
    if session.get("admin"):
        home, label = url_for("dashboard"), "Back to your dashboard"
    elif session.get("repairer_id"):
        home, label = url_for("repairer_dashboard"), "Back to your dashboard"
    elif session.get("owner"):
        home, label = url_for("owner_dashboard"), "Back to your dashboard"
    else:
        home, label = url_for("index"), "Back to VanPulse"
    try:
        return render_template("error.html", code=code, heading=heading, text=text,
                               home=home, home_label=label), code
    except Exception:
        return f"{heading}. {text}", code


@app.errorhandler(404)
def _not_found(e):
    return _error_page(404, "We can't find that page",
                       "The link may be old or mistyped. If it came from a text or email, "
                       "log in and you'll find your jobs on your dashboard.")


@app.errorhandler(500)
def _server_error(e):
    return _error_page(500, "Something went wrong",
                       "That's on us, not you. Try again in a minute, or message Ben if it keeps happening.")


def pretty_label(key):
    if key.endswith("?"):  # a tap question, already in plain words
        return key
    return LABELS.get(key, key.replace("_", " ").title())


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8099"))
    if not os.environ.get("ADMIN_PASSWORD"):
        print("WARNING: ADMIN_PASSWORD is not set, so the admin cannot log in.")
    # HOST=0.0.0.0 lets phones on the same Wi-Fi reach a local test server.
    app.run(host=os.environ.get("HOST", "127.0.0.1"), port=port, debug=False)
