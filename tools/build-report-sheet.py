#!/usr/bin/env python3
"""Build the report sheet – the second form, filled by Ben after reading a submission.

Private form. Branch question first, then one page per report section, with the
branch-specific pages jumped over. Every choice has a free-text override next to it,
and the override wins.

Reads TALLY_API_KEY from the environment (never printed).

Usage:
  TALLY_API_KEY=... python3 tools/build-report-sheet.py            # create + publish
  TALLY_API_KEY=... python3 tools/build-report-sheet.py --dry      # print block count
  TALLY_API_KEY=... python3 tools/build-report-sheet.py --update ID --publish

Layout traps already paid for (see tools/build-tally-form.py):
  * jumpToPage counts the title screen as page 1, so target = page index + 2
  * a rule fires when the respondent leaves the page it sits on, so rules are inline
  * branch exits are keyed on a radio (text IS_NOT_EMPTY exits never fired)
  * PATCH blocks saves a draft; publishing is a separate status change
"""

import json
import os
import sys
import urllib.request
import urllib.error
import uuid
from uuid import UUID

NS = UUID("11111111-2222-4333-8444-555555555555")
FORM_NAME = "Report sheet – caravan triage"


def u(key: str) -> str:
    return str(uuid.uuid5(NS, key))


blocks = []


def add(b):
    blocks.append(b)


def page(name, index, first=False, last=False, thankyou=False):
    key = "page:" + name
    add({
        "uuid": u(key),
        "type": "PAGE_BREAK",
        "groupUuid": u(key),
        "groupType": "PAGE_BREAK",
        "payload": {
            "index": index,
            "isFirst": first,
            "isLast": last,
            "isThankYouPage": thankyou,
            "name": name,
        },
    })


def form_title(text):
    add({
        "uuid": u("form:title"),
        "type": "FORM_TITLE",
        "groupUuid": u("g:form:title"),
        "groupType": "TEXT",
        "payload": {"html": text, "title": text},
    })


def text_block(key, html):
    add({
        "uuid": u("text:" + key),
        "type": "TEXT",
        "groupUuid": u("g:text:" + key),
        "groupType": "TEXT",
        "payload": {"html": html, "isHidden": False},
    })


def heading(key, html, level=2):
    t = {1: "HEADING_1", 2: "HEADING_2", 3: "HEADING_3"}[level]
    add({
        "uuid": u("head:" + key),
        "type": t,
        "groupUuid": u("g:head:" + key),
        "groupType": t,
        "payload": {"html": html},
    })


def question(qkey, html):
    add({
        "uuid": u("q:" + qkey),
        "type": "TITLE",
        "groupUuid": u("g:q:" + qkey),
        "groupType": "QUESTION",
        "payload": {"html": html, "isHidden": False, "isFolded": False},
    })


OPT = {
    "MULTIPLE_CHOICE_OPTION": "MULTIPLE_CHOICE",
    "CHECKBOX": "CHECKBOXES",
    "DROPDOWN_OPTION": "DROPDOWN",
}


def options(kind, qkey, items, required=True):
    n = len(items)
    for i, text in enumerate(items):
        add({
            "uuid": u(f"opt:{qkey}:{i}"),
            "type": kind,
            "groupUuid": u("g:opt:" + qkey),
            "groupType": OPT[kind],
            "payload": {
                "index": i,
                "isFirst": i == 0,
                "isLast": i == n - 1,
                "isRequired": required,
                "text": text,
            },
        })


def choice(qkey, html, items, required=True):
    question(qkey, html)
    options("MULTIPLE_CHOICE_OPTION", qkey, items, required)


def checks(qkey, html, items, required=False):
    question(qkey, html)
    options("CHECKBOX", qkey, items, required)


def upload(qkey, html, multi=True, required=False):
    """File upload. Tally's free plan takes 10MB per file, which is more than a
    submission PDF or a handful of phone screenshots."""
    question(qkey, html)
    add({
        "uuid": u("in:" + qkey),
        "type": "FILE_UPLOAD",
        "groupUuid": u("g:in:" + qkey),
        "groupType": "FILE_UPLOAD",
        "payload": (
            {
                "isRequired": required,
                "hasMultipleFiles": True,
                "hasMaxFiles": True,
                "maxFiles": 5,
            }
            if multi
            else {"isRequired": required}
        ),
    })


HIDDEN = [
    # name, what the prefill link puts in it
    ("ref", "submission id, becomes the job ref"),
    ("van", "van make and model"),
    ("where", "suburb or park"),
    ("story", "what they told you, their words"),
    ("pdf", "link to the submission PDF"),
]


def hidden_fields():
    """One block of hidden fields, captured from URL parameters of the same name.
    Tally reads ?van=... into a hidden field called van, and any input whose
    default answer points at that field arrives already filled."""
    add({
        "uuid": u("hidden"),
        "type": "HIDDEN_FIELDS",
        "groupUuid": u("g:hidden"),
        "groupType": "HIDDEN_FIELDS",
        "payload": {
            "hiddenFields": [
                {"uuid": u("hf:" + name), "name": name} for name, _ in HIDDEN
            ],
        },
    })


def hidden_ref(name):
    return {
        "uuid": u("hf:" + name),
        "type": "HIDDEN_FIELD",
        "questionType": "HIDDEN_FIELDS",
        "blockGroupUuid": u("g:hidden"),
        "title": name,
    }


def prefilled(payload, default):
    if default:
        payload["hasDefaultAnswer"] = True
        payload["defaultAnswer"] = hidden_ref(default)
    return payload


def text_input(qkey, html, placeholder="", required=True, long=False, default=None):
    question(qkey, html)
    btype, gtype = ("TEXTAREA", "TEXTAREA") if long else ("INPUT_TEXT", "INPUT_TEXT")
    add({
        "uuid": u("in:" + qkey),
        "type": btype,
        "groupUuid": u("g:in:" + qkey),
        "groupType": gtype,
        "payload": prefilled(
            {"isRequired": required, "placeholder": placeholder}, default),
    })


def link_input(qkey, html, placeholder="", required=False, default=None):
    """A URL field. Carries the submission PDF link, because Tally cannot
    prefill a file upload block."""
    question(qkey, html)
    add({
        "uuid": u("in:" + qkey),
        "type": "INPUT_LINK",
        "groupUuid": u("g:in:" + qkey),
        "groupType": "INPUT_LINK",
        "payload": prefilled(
            {"isRequired": required, "placeholder": placeholder}, default),
    })


# --- logic helpers --------------------------------------------------------

def plain(html):
    import re
    return re.sub(r"<[^>]+>", "", html).strip()


def q_text(qkey):
    for b in blocks:
        if b["uuid"] == u("q:" + qkey) and b["type"] == "TITLE":
            return plain(b["payload"]["html"])
    return qkey


def radio_field(qkey):
    """Group-uuid reference for a single-answer question. The plural group type is
    rejected by the API and the option-uuid reference never matches a live answer."""
    group_uuid = u("g:opt:" + qkey)
    return {
        "uuid": group_uuid,
        "type": "INPUT_FIELD",
        "questionType": "MULTIPLE_CHOICE_OPTION",
        "blockGroupUuid": group_uuid,
        "title": q_text(qkey),
    }


def single(key, field, comparison, value=None):
    payload = {"field": field, "comparison": comparison}
    if value is not None:
        payload["value"] = value
    return {"uuid": u("cond:" + key), "type": "SINGLE", "payload": payload}


def group(key, conds, op="OR"):
    return {
        "uuid": u("cond:" + key),
        "type": "GROUP",
        "payload": {"logicalOperator": op, "conditionals": conds},
    }


def action(key, atype, **payload):
    a = {"uuid": u("act:" + key), "type": atype}
    if payload:
        a["payload"] = payload
    return a


def logic(key, conditionals, actions, op="OR"):
    add({
        "uuid": u("logic:" + key),
        "type": "CONDITIONAL_LOGIC",
        "groupUuid": u("logic:" + key),
        "groupType": "CONDITIONAL_LOGIC",
        "payload": {
            "conditionals": conditionals,
            "actions": actions,
            "logicalOperator": op,
            "updateUuid": None,
        },
    })


def jump_on_radio(key, qkey, n, target):
    """Leave this page to `target` whenever any option of a radio is answered.
    Keyed on a radio because that is the shape that has fired reliably."""
    conds = [
        single(f"{key}:{i}", radio_field(qkey), "IS", u(f"opt:{qkey}:{i}"))
        for i in range(n)
    ]
    logic(key, [group(f"{key}:group", conds, op="OR")],
          [action(f"{key}:a", "JUMP_TO_PAGE", jumpToPage=target)], op="AND")


# =========================================================================
# CONTENT
# =========================================================================

CAUSE_12V = [
    "Fuse, isolator or main earth – dead on 12V, fine on 240V",
    "One circuit only – fuse or wiring to that device",
    "A termination or cable under load – dims, warm, intermittent",
    "Battery at end of life – charges fast, dies, 4+ years old",
    "Charging from the car – DC-DC, ignition signal, cable",
    "Charging from solar – PV volts, shade, controller",
    "Charging from 240V – charger, lead, profile",
    "Monitor reads wrong – shunt bypassed or never synced",
    "Device error code – decode from component-db",
    "Inverter cuts out at high load – cable, fuse, voltage sag",
    "Water ingress or damaged / DIY wiring",
    "Lithium BMS shutdown – low temp, over-current, imbalance",
    "Something else – write it",
]

CAUSE_FRIDGE = [
    "12V element failed",
    "12V feed – fuse, D+ signal or tow pin",
    "Cooling unit – fails on every source",
    "Gas burner, jet or ignition",
    "Level or blocked ventilation",
    "Control board or thermistor",
    "240V element or inlet",
    "Something else – write it",
]

CHECK_12V = [
    "Fuse and isolator continuity",
    "Voltage at the device, under load",
    "Voltage drop, positive side",
    "Voltage drop, earth side",
    "Wiggle test at each terminal and plug",
    "Heat check after 10 minutes under load",
    "Charger input volts with engine running",
    "Solar PV volts vs battery at the controller",
    "240V charger output volts and amps at the battery",
    "BMS app event log",
    "Other check – write it",
]

CHECK_FRIDGE = [
    "12V fuse in the van panel",
    "Voltage at the fridge terminal block, engine running",
    "Test on gas",
    "Test on 240V",
    "Level the van and retest",
    "Vents clear, top and bottom",
    "D+ signal present with engine running",
    "Error code from the display",
    "Other check – write it",
]

EVIDENCE = [
    "Photo of the fault",
    "Photo of the model or rating plate",
    "Video of it happening",
    "Measured voltage or current",
    "Error code on the device",
    "Owner's description only",
    "Something else – write it",
]

SAFETY = [
    "Safe to use",
    "Safe with limits",
    "Stop – get it looked at before you move",
]

PARTS = [
    "No part – repair only",
    "Fuse, terminal or plug kit",
    "Cable or Anderson plug",
    "DC-DC / solar / charger (unit)",
    "Inverter (unit)",
    "Battery",
    "Dometic 12V element 2890170521",
    "Dometic board or cooling unit",
    "Thetford element 691125 / 691193",
    "Thetford thermistor or board 692341 / 692248",
    "Engel fuse or cord 12VFUSE / JCORD",
    "Something else – write it",
]

PART_PRICE = ["Under $20", "$20-$100", "$100-$250", "$250-$500", "Over $500",
              "No part"]
LABOUR = ["Under 30 min", "0.5-1 hour", "1-1.5 hours", "2-3 hours",
          "Half day or more", "Not applicable"]
BAND = ["Under $200", "$200-$400", "$400-$700", "$700-$1,000", "$1,000-$1,500",
        "Over $1,500", "Quote only"]
DIY = ["Owner DIY – steps in the video",
       "Guided DIY – I check your photos",
       "Licensed or mobile repairer"]

CHANGE_12V = [
    "If voltage at the device is correct, the device is next",
    "If it also fails on a second power source, it is the device not the feed",
    "If the fault returns with the engine off, it is the battery or BMS",
    "If nothing reproduces under load, it is a setting or software",
    "Other – write it",
]

CHANGE_FRIDGE = [
    "If it also fails on gas, the cooling unit is suspect",
    "If it works on every source when level, it is ventilation or installation",
    "If the element tests good, the board is next",
    "Other – write it",
]


def branch_page(index, name, cause_q, cause_items, check_q, check_items,
                extra_cause_text):
    page(name, index)
    heading(f"h-{name}", "2 and 5 – cause and checks")
    checks(cause_q, "What do you think it is? (tick one or two)", cause_items)
    text_input(f"{cause_q}-own",
               "Your own wording (overrides the ticks above)",
               placeholder="The 12V element, or the 12V feed is not reaching it.",
               long=True, required=False)
    checks(check_q, "Which checks belong in section 5? (tick two or three)",
           check_items)
    text_input(f"{check_q}-own", "Any other check, or a note on one of them",
               placeholder="Optional", long=True, required=False)
    choice(f"{name}-conf", "How confident are you in that cause?",
           ["Likely", "Possible", "Unclear from the photos"])
    text_input(f"{name}-settle",
               "If it is Unclear, what would settle it?",
               placeholder="e.g. voltage at the fridge terminal with the engine running",
               required=False)
    if extra_cause_text:
        text_block(f"{name}-note", extra_cause_text)


# =========================================================================
# FORM
# =========================================================================

form_title(FORM_NAME)

text_block(
    "intro",
    "<p><strong>Private. Not a customer form.</strong> Fill this in after the owner's "
    "photos and video are in, never before.</p>"
    "<p>First page: <strong>upload the owner's submission PDF</strong> (or screenshots "
    "of it) next to the job ref, so the sheet and the job stay together.</p>"
    "<p>Every page gives you a list and a box to write your own answer. <strong>Your "
    "wording wins.</strong></p>"
    "<p>The fixed paragraphs – safety, DIY, guarantee, disclaimer – are copied from "
    "<em>triage/report-template.md</em>. They are never a question here, because a "
    "question invites a variation.</p>"
    "<p>About four minutes. The submission PDF becomes the job record: what you chose, "
    "and why.</p>",
)

# --- job + section 1 ------------------------------------------------------

page("Job", 0, first=True)

hidden_fields()

link_input("R0b", "The owner's submission PDF (prefilled, opens in a new tab)",
           placeholder="Filled by tools/prefill-sheet.py", default="pdf")
upload("R0",
       "0 \u2013 A copy of the submission, if you want it attached to this sheet",
       required=False)
text_input("R1", "Job ref", placeholder="T-014", default="ref")
choice("R2", "Which branch?", ["12V / charging", "Fridge", "Something else"])
text_input("R3", "Van and system", placeholder="2018 Jayco Silverline, Dometic RMD 8555",
           default="van")
text_input("R4", "Where they are, and when they move",
           placeholder="Bargara, travelling Friday", required=False, default="where")
text_input("R5", "1 – What they told you (two lines, their words)",
           placeholder="Three-way fridge. Works on 240V at the park, won't cool on 12V "
                       "while driving. Freezer seems okay.",
           long=True, default="story")

# Branch jumps: index 1/2/3 -> targets 3/4/5 (index + 2).
for _i, _target in [(0, 3), (1, 4), (2, 5)]:
    logic(f"branch-{_i}",
          [single(f"branch-{_i}:c", radio_field("R2"), "IS", u(f"opt:R2:{_i}"))],
          [action(f"branch-{_i}:a", "JUMP_TO_PAGE", jumpToPage=_target)],
          op="AND")

# --- branch pages (2 and 5 together) --------------------------------------

branch_page(1, "12V", "C12", CAUSE_12V, "K12", CHECK_12V,
            "<p><em>Rule: do not name a device until the correct voltage is confirmed "
            "at its terminals, under load.</em></p>")
jump_on_radio("exit-12v", "12V-conf", 3, 6)

branch_page(2, "Fridge", "CFR", CAUSE_FRIDGE, "KFR", CHECK_FRIDGE,
            "<p><em>If it fails on every source with the freezer still cold, the "
            "cooling unit is the suspect, and on an RMD 8xxx that is a new fridge.</em></p>")
jump_on_radio("exit-fridge", "Fridge-conf", 3, 6)

page("Other", 3)
heading("h-other", "2 and 5 – cause and checks")
text_input("COT", "What do you think it is?", long=True)
checks("KOT", "Which checks belong in section 5? (tick two or three)",
       ["Voltage at the device, under load", "Continuity or fuse check",
        "Visual inspection of the wiring", "Owner test – describe it",
        "Other check – write it"])
choice("Other-conf", "How confident are you in that cause?",
       ["Likely", "Possible", "Unclear from the photos"])
text_input("Other-settle", "If it is Unclear, what would settle it?", required=False)
jump_on_radio("exit-other", "Other-conf", 3, 6)

# --- section 3 ------------------------------------------------------------

page("Why", 4)
heading("h-why", "3 – Why I think that")
checks("W1", "What are you pointing at?", EVIDENCE)
text_input("W2", "The sentence (cite photo numbers, and the video timestamp)",
           placeholder="In your photo 3 the terminal block is dry and undamaged, so I "
                       "would look at the element or the supply.",
           long=True)

# --- section 4 ------------------------------------------------------------

page("Safety", 5)
heading("h-safety", "4 – Safety and travel")
text_block("safety-note",
           "<p>Copy the matching paragraph from the report template. Do not rewrite "
           "it – the wording is the liability cover.</p>")
choice("S1", "Safety verdict", SAFETY)
text_input("S2", "Anything extra for this van (optional)", long=True, required=False)

# --- section 6 ------------------------------------------------------------

page("Fix", 6)
heading("h-fix", "6 – What it'll take to fix")
choice("F1", "Likely part", PARTS)
text_input("F2", "Exact part or number, if the list is too coarse (optional)",
           placeholder="Dometic 2890170521", required=False)
choice("F3", "Part price", PART_PRICE)
choice("F4", "Labour", LABOUR)
choice("F5", "Fitted band", BAND)
text_input("F6", "Exact band to print, if it differs from the rung (optional)",
           placeholder="$250-$450", required=False)
text_input("F7", "Could go higher if", placeholder="the feed has to be re-run",
           long=True, required=False)
text_block("fix-note",
           "<p>Parts and numbers come from <em>triage/parts-prices.md</em>. If it is not "
           "in that list, it does not go in the report with a number.</p>")

# --- section 7 ------------------------------------------------------------

page("DIY", 7)
heading("h-diy", "7 – DIY or licensed?")
choice("D1", "Verdict", DIY)
text_input("D2", "Why, in one or two lines (optional)", long=True, required=False)
text_block("diy-note",
           "<p>Scope is owner-safe 12V only. Never gas or 240V beyond isolate and call.</p>")

# --- section 8 ------------------------------------------------------------

page("Brief", 8)
heading("h-brief", "8 – Your brief")
text_block("brief-note",
           "<p>The rest of the brief is fixed. Fill these four, then paste:</p>"
           "<p><em>[van]. [system]. Fault: [symptom]. Confirmed: [ruled out]. "
           "Suspected: [cause]. Likely part: [part]. Photos and video available. "
           "Located [suburb], [travelling / stationary]. Please quote supply and fit "
           "as one fitted price.</em></p>")
text_input("B1", "Van and system", placeholder="2018 Jayco Silverline, Dometic RMD 8555",
           default="van")
text_input("B2", "Confirmed (what you ruled out)",
           placeholder="gas circuit and cooling unit working on 240V", long=True)
text_input("B3", "Suspected (cause and part)",
           placeholder="12V element or 12V supply / fuse", long=True)
text_input("B4", "Located, and moving when",
           placeholder="Bargara, travelling Friday", default="where")

# --- section 9 ------------------------------------------------------------

page("Change", 9)
heading("h-change", "9 – What would change my mind")
text_block("change-note",
           "<p>One line. This is the most credibility-building sentence in the report.</p>")
checks("M1", "Pick the finding that would point somewhere else",
       ["If it also fails on gas, the cooling unit is suspect",
        "If voltage at the device is correct, the device is next",
        "If it also fails on a second source, it is the device not the feed",
        "If the fault returns with the engine off, it is the battery or BMS",
        "If nothing reproduces under load, it is a setting or software",
        "Other – write it"])
text_input("M2", "Your wording (optional, overrides the ticks)", long=True,
           required=False)

# --- done -----------------------------------------------------------------

page("Done", 10, last=True, thankyou=True)
text_block(
    "thanks",
    "<p><strong>Sheet done.</strong> The submission PDF is the job record – save it "
    "next to the photos.</p>"
    "<p>Now paste into the Canva one-pager, in order: 1 story, 2 cause and confidence, "
    "3 why, 4 safety, 5 checks, 6 fix, 7 DIY, 8 brief, 9 change. The safety, DIY, "
    "guarantee and disclaimer paragraphs come from the template, not from this sheet.</p>"
    "<p>Say the DIY verdict out loud in the video at 1:20. That is the line the customer "
    "repeats to the repairer.</p>",
)


# =========================================================================

def api(method, path, body=None, key=None):
    req = urllib.request.Request(
        "https://api.tally.so" + path,
        method=method,
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
        data=json.dumps(body).encode() if body is not None else None,
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


def outline(items):
    counts = {}
    for b in items:
        counts[b["type"]] = counts.get(b["type"], 0) + 1
    print("blocks:", len(items), "|", json.dumps(counts, sort_keys=True))
    for b in items:
        if b["type"] == "PAGE_BREAK":
            p = b["payload"]
            print(f"  page {p.get('index')}: {p.get('name')} ty={p.get('isThankYouPage')}")
    rules = [b for b in items if b["type"] == "CONDITIONAL_LOGIC"]
    print("logic rules:", len(rules))
    page_name = "(title screen)"
    for b in items:
        if b["type"] == "PAGE_BREAK":
            page_name = b["payload"].get("name", "?")
        elif b["type"] == "CONDITIONAL_LOGIC":
            acts = b["payload"].get("actions", [])
            targets = [a.get("payload", {}).get("jumpToPage") for a in acts]
            print(f"   on [{page_name}] -> page {targets}")


def readback(form_id, key):
    st, body = api("GET", f"/forms/{form_id}", key=key)
    if st != 200:
        print("READBACK FAILED", st, str(body)[:300])
        return
    items = body.get("blocks", [])
    print("\nreadback ok: https://tally.so/forms/" + form_id +
          " | status: " + str(body.get("status")))
    outline(items)


def main():
    if "--dry" in sys.argv:
        print(f"{len(blocks)} blocks")
        outline(blocks)
        return 0

    key = os.environ.get("TALLY_API_KEY", "").strip()
    if not key:
        print("No TALLY_API_KEY in the environment.")
        return 1

    update_id = None
    if "--update" in sys.argv:
        update_id = sys.argv[sys.argv.index("--update") + 1]

    created = None
    if update_id:
        st, body = api("PATCH", f"/forms/{update_id}", {"blocks": blocks}, key)
        print("patch blocks", st)
        if st in (200, 201):
            created = update_id
            if "--publish" in sys.argv:
                st2, body2 = api("PATCH", f"/forms/{update_id}",
                                 {"status": "PUBLISHED"}, key)
                print("publish", st2)
                if st2 not in (200, 201):
                    print(str(body2)[:2000])
        else:
            print(str(body)[:2000])

    if not created:
        st, body = api("POST", "/forms", {"status": "DRAFT", "blocks": blocks}, key)
        if st not in (200, 201):
            print("CREATE FAILED", st)
            print(body if isinstance(body, str) else json.dumps(body)[:4000])
            return 1
        created = body["id"]
        print("created:", created)

    print("dashboard: https://tally.so/forms/" + created)
    readback(created, key)
    return 0


if __name__ == "__main__":
    sys.exit(main())
