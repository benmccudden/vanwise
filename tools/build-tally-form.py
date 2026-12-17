#!/usr/bin/env python3
"""Create the caravan triage intake form in Tally via the API.

Reads TALLY_API_KEY from the environment (never printed). Creates a DRAFT form,
then reads it back and prints an outline so the structure can be checked.

Usage:  TALLY_API_KEY=... python3 tools/build-tally-form.py
"""

import json
import os
import sys
import urllib.request
import urllib.error
import uuid
from uuid import UUID

NS = UUID("11111111-2222-4333-8444-555555555555")

NAME = "Ben"
PHONE = "0490 828 476"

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

def text_block(key, html, hidden=False):
    add({
        "uuid": u("text:" + key),
        "type": "TEXT",
        "groupUuid": u("g:text:" + key),
        "groupType": "TEXT",
        "payload": {"html": html, "isHidden": hidden},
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

def dropdown(qkey, html, items, required=True):
    question(qkey, html)
    options("DROPDOWN_OPTION", qkey, items, required)

def text_input(qkey, html, placeholder="", required=True, long=False, number=False):
    question(qkey, html)
    if number:
        btype, gtype = "INPUT_NUMBER", "INPUT_NUMBER"
    elif long:
        btype, gtype = "TEXTAREA", "TEXTAREA"
    else:
        btype, gtype = "INPUT_TEXT", "INPUT_TEXT"
    payload = {"isRequired": required, "placeholder": placeholder}
    add({
        "uuid": u("in:" + qkey),
        "type": btype,
        "groupUuid": u("g:in:" + qkey),
        "groupType": gtype,
        "payload": payload,
    })

def upload(qkey, html, multi=True, kind="both", required=True):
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
                "maxFiles": 10,
            }
            if multi
            else {"isRequired": required}
        ),
    })

def payment(amount_cents=3900):
    add({
        "uuid": u("payment"),
        "type": "PAYMENT",
        "groupUuid": u("g:payment"),
        "groupType": "PAYMENT",
        "payload": {
            "isRequired": True,
            "amount": amount_cents,
            "currency": "AUD",
            "isConfigured": False,
        },
    })

# --- field references for logic -------------------------------------------

def plain(html):
    import re
    return re.sub(r"<[^>]+>", "", html).strip()


def q_text(qkey):
    for b in blocks:
        if b["uuid"] == u("q:" + qkey) and b["type"] == "TITLE":
            return plain(b["payload"]["html"])
    return qkey


def opt_text(qkey, index):
    for b in blocks:
        if b["uuid"] == u(f"opt:{qkey}:{index}"):
            return b["payload"]["text"]
    return ""


def opt_field(qkey, index):
    """Field reference to an option question, for use in a condition.

    The field is the question: uuid and blockGroupUuid are the options' shared
    group uuid. The condition value carries the individual option uuid.
    questionType is the single-answer form of the group type. (The first version
    pointed uuid at the option block, which validated but never matched.)"""
    kind = "MULTIPLE_CHOICE_OPTION"
    for b in blocks:
        if b["uuid"] == u(f"opt:{qkey}:{index}"):
            kind = b["type"]
    group_uuid = u("g:opt:" + qkey)
    if kind == "CHECKBOX":
        # Group-uuid reference: the shape that passes PATCH validation for
        # checkbox questions (the B shape, CHECKBOXES + IS_ANY_OF + array, is
        # rejected by PATCH with "value type is not allowed").
        return {
            "uuid": group_uuid,
            "type": "INPUT_FIELD",
            "questionType": "CHECKBOX",
            "blockGroupUuid": group_uuid,
            "title": q_text(qkey),
        }
    if kind == "MULTIPLE_CHOICE_OPTION":
        # Group-uuid reference with the singular enum questionType. The plural
        # group form ("MULTIPLE_CHOICE") is rejected by PATCH validation, and
        # the option-uuid reference never matches a live answer.
        return {
            "uuid": group_uuid,
            "type": "INPUT_FIELD",
            "questionType": "MULTIPLE_CHOICE_OPTION",
            "blockGroupUuid": group_uuid,
            "title": q_text(qkey),
        }
    # Dropdowns: PATCH validation rejects the group-uuid reference
    # ("value type is not allowed for this comparison"), so keep the
    # option-uuid reference the validator accepts.
    return {
        "uuid": u(f"opt:{qkey}:{index}"),
        "type": "INPUT_FIELD",
        "questionType": kind,
        "blockGroupUuid": group_uuid,
        "title": opt_text(qkey, index),
    }


def input_field(qkey, btype="TEXTAREA"):
    return {
        "uuid": u("in:" + qkey),
        "type": "INPUT_FIELD",
        "questionType": btype,
        "blockGroupUuid": u("g:in:" + qkey),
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

# =========================================================================
# FORM
# =========================================================================

PAGES = [
    "Safety", "Your van and the problem", "Power and battery", "Fridge",
    "Photos", "Payment", "Your details",
    "Stop – smell of gas", "Stop – smoke and fire", "Stop – sparks and hot cables", "Stop – battery", "Done",
]

form_title("Caravan triage – $39 remote diagnosis")

text_block(
    "intro",
    "<p><strong>Photos and a short video get you a diagnosis.</strong> I'll tell you "
    "what I think is wrong, whether you can keep travelling, and what it should cost – "
    "same business day, $39.</p>"
    "<p>About three minutes to fill in. If your van is unsafe right now, the first question is "
    "the only one that matters.</p>",
)

page("Safety", 0, first=True)

choice(
    "Q1",
    "Before anything else – is any of this happening right now? (pick one)",
    [
        "Smell of gas",
        "Smoke or burning smell",
        "Sparks or hot wires",
        "Battery hot, swollen or hissing",
        "None of these",
    ],
    required=True,
)

# Safety gate: clicking Next on this page with a danger option picked jumps to that
# problem's stop page at the end of the form (jumpToPage 9-12, counting the title
# screen as page 1). Each stop page hides its own Next button, so the form cannot be
# continued to payment from there. Q1 is single-select, so exactly one rule matches.
for _i, _slug in enumerate(["gas", "fire", "sparks", "battery"]):
    _target = 9 + _i
    logic(
        f"safety-jump-{_slug}",
        [single(f"safety-jump-{_slug}:c", opt_field("Q1", _i), "IS", u(f"opt:Q1:{_i}"))],
        [action(f"safety-jump-{_slug}:a", "JUMP_TO_PAGE", jumpToPage=_target)],
        op="AND",
    )

page("Your van and the problem", 1)

text_input("Q2", "Van make and model", placeholder="Jayco Silverline", required=False)
choice(
    "Q6",
    "What's not working?",
    [
        "Power and battery",
        "Fridge not cooling",
        "Water, pumps and plumbing",
        "Something else",
        "Not sure",
    ],
)
text_input(
    "Q7",
    "Tell me what's happening, in your own words (only if you can)",
    placeholder="e.g. Lights go dim at night, started last week and getting worse",
    long=True,
    required=False,
)

# Branch on Q6 (on this page). jumpToPage counts the title screen as page 1:
# 4 = Power, 5 = Fridge, 6 = Photos.
logic("topower", [single("topower:c", opt_field("Q6", 0), "IS", u("opt:Q6:0"))],
      [action("topower:a", "JUMP_TO_PAGE", jumpToPage=4)], op="AND")
logic("tofridge", [single("tofridge:c", opt_field("Q6", 1), "IS", u("opt:Q6:1"))],
      [action("tofridge:a", "JUMP_TO_PAGE", jumpToPage=5)], op="AND")
for _i, _slug in [(2, "water"), (3, "other"), (4, "notsure")]:
    logic(
        f"tophotos-{_slug}",
        [single(f"tophotos-{_slug}:c", opt_field("Q6", _i), "IS", u(f"opt:Q6:{_i}"))],
        [action(f"tophotos-{_slug}:a", "JUMP_TO_PAGE", jumpToPage=6)],
        op="AND",
    )

# --- Power and battery branch ---------------------------------------------

page("Power and battery", 2)

choice(
    "V10",
    "Does everything work on park power (240V)?",
    ["Yes", "No", "Not sure"],
)
choice(
    "V12a",
    "What sort of battery do you have?",
    ["Lithium", "Lead acid, AGM or gel", "Not sure"],
)
text_input(
    "V13m",
    "Any numbers or words on the battery screen? (type none if you don't have one)",
    placeholder="e.g. 68% and 12.4V, or none",
    long=True,
)

# Exit the Power branch to Photos. Keyed on the battery-type radio (the shape
# proven to fire live) rather than the screen-numbers text box, whose
# IS_NOT_EMPTY exit never fired and fell through to the Fridge page.
logic("v12aexit",
      [group("v12aexit:group", [single(f"v12aexit:{i}", opt_field("V12a", i), "IS", u(f"opt:V12a:{i}")) for i in range(3)], op="OR")],
      [action("v12aexit:a", "JUMP_TO_PAGE", jumpToPage=6)], op="AND")

# --- Fridge branch ----------------------------------------------------------

page("Fridge", 3)

text_input(
    "F10",
    "Fridge make and model (a photo of the plate inside the door is just as good)",
    placeholder="Dometic RMD 8555",
    required=False,
)
checks(
    "F11",
    "Which power sources does your fridge have? (tick all you know)",
    ["Park power (240V)", "Driving (12V)", "Gas"],
    required=False,
)
choice(
    "F12",
    "Where does it work?",
    ["On park power", "While driving", "On gas", "None of them"],
)
choice(
    "F13",
    "Is the freezer cold but the fridge warm?",
    ["Yes, freezer is cold", "No, both are warm", "Not sure"],
)
text_input(
    "F16",
    "Any error code or flashing light? (type none if there isn't one)",
    placeholder="e.g. E3, or a light flashing twice",
    long=True,
)

# Exit the Fridge branch to Photos, keyed on the freezer-cold radio for the
# same reason as the Power exit above.
logic("f13exit",
      [group("f13exit:group", [single(f"f13exit:{i}", opt_field("F13", i), "IS", u(f"opt:F13:{i}")) for i in range(3)], op="OR")],
      [action("f13exit:a", "JUMP_TO_PAGE", jumpToPage=6)], op="AND")

# --- photos -----------------------------------------------------------------

page("Photos", 4)

text_block(
    "photoshelp",
    "<p><strong>Photos help most.</strong> Add clear photos of the problem, and of any "
    "label, screen or flashing light.</p>"
    "<p><strong>A short video is a bonus, not a must.</strong> If you film, keep it under "
    "20 seconds at 720p or 1080p (not 4K) – big files may not upload. Talk while you film "
    "and hold still on the reading.</p>",
)
upload("Q17", "Photos (straight from your phone)")
upload("Q18", "Video (optional, under 20 seconds)", multi=False, required=False)
text_input(
    "Q18link",
    "Video too big to upload? Paste a Google Drive or Dropbox link instead (optional)",
    placeholder="https://...",
    required=False,
)

# --- payment --------------------------------------------------------------

page("Payment", 5)

text_block(
    "paynote",
    "<p><strong>$39, charged on submission.</strong> If I can't give you a clear next step, "
    "the $39 is refunded. If the job is routed to a repairer, they quote and invoice you "
    "directly – I never hold repair money.</p>",
)
checks(
    "Q24",
    "Before you pay",
    [
        "I agree to pay $39 for this diagnosis check. I understand it's a remote opinion "
        "from my photos and description, not an inspection or a certificate."
    ],
    required=True,
)
payment(3900)

# --- contact details --------------------------------------------------------

page("Your details", 6)

text_input("Q22a", "Your name")
text_input("Q22b", "Mobile", placeholder="04XX XXX XXX")
text_input("Q21", "Where is the van? Suburb or caravan park name", placeholder="e.g. Nobby Beach", required=False)
question("Q22c", "Email for the report (optional)")
add({
    "uuid": u("in:Q22c"),
    "type": "INPUT_EMAIL",
    "groupUuid": u("g:in:Q22c"),
    "groupType": "INPUT_EMAIL",
    "payload": {"isRequired": False, "placeholder": "you@example.com"},
})

# Normal flow must not walk through the stop pages (they sit after Details so the
# safety jumps can target them): leaving Details jumps straight to Done (page 13,
# counting the title screen). Anyone answering a danger option never reaches
# Payment or Details - they jump from page 1 to a stop page and cannot continue.
logic("payexit", [single("payexit:c", opt_field("Q1", 4), "IS", u("opt:Q1:4"))],
      [action("payexit:a", "JUMP_TO_PAGE", jumpToPage=13)], op="AND")

# --- stop pages -------------------------------------------------------------
# One warning page per danger option, reached by jumping from page 1 when Next is
# clicked with that option picked. Each page hides its own Next button, so there is
# no way through to the thank-you page or back into the paid flow.

page("Stop – smell of gas", 7)

text_block(
    "stop-gas",
    "<p><strong>Stop – smell of gas.</strong></p>"
    "<p>Don't switch anything electrical on or off, and keep flames and sparks well away. "
    "If you can do it safely, turn the gas off at the bottle (clockwise) and get everyone "
    "out of the van. Move well away from the van.</p>"
    "<p><strong>If the smell is strong, you can hear gas hissing, or you feel unwell:</strong> "
    "call 000.</p>"
    f"<p><strong>I don't charge for safety.</strong> Call Ben on {PHONE} for free advice on "
    "what to do next. If you ticked this by mistake, go back, untick it, and the form will "
    "continue normally.</p>",
)

logic(
    "stop-gas-hide",
    [single("stop-gas-hide:c", opt_field("Q1", 0), "IS", u("opt:Q1:0"))],
    [action("stop-gas-hide:a", "HIDE_BUTTON_TO_DISABLE_COMPLETION")],
    op="AND",
)

page("Stop – smoke and fire", 8)

text_block(
    "stop-fire",
    "<p><strong>Stop – burning smell, smoke or scorch marks.</strong></p>"
    "<p>Turn the battery isolator off only if you can reach it without going near smoke or "
    "heat. Don't use the van's 12V or gas systems.</p>"
    "<p><strong>If there is smoke or fire:</strong> get everyone out and call 000. Use an "
    "extinguisher only on a small fire, only if you are safe.</p>"
    f"<p><strong>I don't charge for safety.</strong> Call Ben on {PHONE} for free advice on "
    "what to do next. If you ticked this by mistake, go back, untick it, and the form will "
    "continue normally.</p>",
)

logic(
    "stop-fire-hide",
    [single("stop-fire-hide:c", opt_field("Q1", 1), "IS", u("opt:Q1:1"))],
    [action("stop-fire-hide:a", "HIDE_BUTTON_TO_DISABLE_COMPLETION")],
    op="AND",
)

page("Stop – sparks and hot cables", 9)

text_block(
    "stop-sparks",
    "<p><strong>Stop – sparks, or a hot cable or terminal.</strong></p>"
    "<p>Don't touch the cable or terminal again, and don't keep switching things on and off "
    "to test it – that can draw more sparks. Turn the battery isolator off only if the switch "
    "is away from the hot part and you can reach it without touching anything hot.</p>"
    "<p>Don't use the van's 12V system until this is checked.</p>"
    f"<p><strong>I don't charge for safety.</strong> Call Ben on {PHONE} for free advice on "
    "what to do next. If you ticked this by mistake, go back, untick it, and the form will "
    "continue normally.</p>",
)

logic(
    "stop-sparks-hide",
    [single("stop-sparks-hide:c", opt_field("Q1", 2), "IS", u("opt:Q1:2"))],
    [action("stop-sparks-hide:a", "HIDE_BUTTON_TO_DISABLE_COMPLETION")],
    op="AND",
)

page("Stop – battery", 10)

text_block(
    "stop-battery",
    "<p><strong>Stop – swollen, hot, leaking or hissing battery.</strong></p>"
    "<p>Don't touch it, don't charge it, and don't undo or move anything around it. Turn the "
    "isolator off only if the switch is away from the battery and you can reach it without "
    "going near heat, leak or smell.</p>"
    "<p><strong>If it is hissing, smoking or on fire:</strong> get everyone out, stay well "
    "away, and call 000. A lithium battery fire is not put out with water.</p>"
    f"<p><strong>I don't charge for safety.</strong> Call Ben on {PHONE} for free advice on "
    "what to do next. If you ticked this by mistake, go back, untick it, and the form will "
    "continue normally.</p>",
)

logic(
    "stop-battery-hide",
    [single("stop-battery-hide:c", opt_field("Q1", 3), "IS", u("opt:Q1:3"))],
    [action("stop-battery-hide:a", "HIDE_BUTTON_TO_DISABLE_COMPLETION")],
    op="AND",
)

# --- thank you ------------------------------------------------------------

page("Done", 11, last=True, thankyou=True)
text_block(
    "thanks",
    "<p><strong>Got it. You'll hear from me by 6pm today, or 9am tomorrow if you've ordered "
    "after 2pm.</strong></p>"
    "<p>What happens now: I go through your photos and video, work out what I think is going "
    "on, and record a short video for you. You'll get that plus a one-page report with a "
    "brief you can hand to any repairer.</p>"
    "<p>If you're in a caravan park and moving soon, reply and tell me the date – it changes "
    "what I recommend.</p>"
    f"<p>Ben, 0490 828 476</p>",
)

# --- logic ----------------------------------------------------------------
# All CONDITIONAL_LOGIC blocks are inserted inline above, on the page they belong to.
# Do not append them here: Tally fires a rule when the respondent leaves the page the
# rule sits on, so end-of-form rules only took effect on the Payment page.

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

def reorder():
    """Return blocks in authored order. Logic blocks are placed inline on their page
    (see the logic section note); relocating them to the end of the form was the
    safety-gate bug, so nothing is moved here."""
    return list(blocks)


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
    page_name = "(before first page)"
    for b in items:
        if b["type"] == "PAGE_BREAK":
            page_name = b["payload"].get("name", "?")
        elif b["type"] == "CONDITIONAL_LOGIC":
            print(f"   on [{page_name}]", [a["type"] for a in b["payload"].get("actions", [])])
        elif b["type"] == "TEXT" and b["payload"].get("isHidden"):
            print(f"   hidden TEXT on [{page_name}]: {(b['payload'].get('html') or '')[:60]}")


def readback(form_id, key):
    st, body = api("GET", f"/forms/{form_id}", key=key)
    if st != 200:
        print("READBACK FAILED", st, str(body)[:300])
        return
    items = body.get("blocks", [])
    print("\nreadback ok: https://tally.so/forms/" + form_id + " | status: " + str(body.get("status")))
    outline(items)


def main():
    key = os.environ.get("TALLY_API_KEY", "").strip()
    if not key:
        print("No TALLY_API_KEY in the environment.")
        return 1
    if "--dry" in sys.argv:
        b = reorder()
        print(f"{len(b)} blocks")
        return 0

    if "--inspect" in sys.argv:
        fid = sys.argv[sys.argv.index("--inspect") + 1]
        st, body = api("GET", f"/forms/{fid}", key=key)
        if st != 200:
            print("INSPECT FAILED", st, str(body)[:300])
            return 1
        print("name:", body.get("name"), "| status:", body.get("status"))
        print("payments:", json.dumps(body.get("payments")))
        items = body.get("blocks", [])
        for b in items:
            if b["type"] == "PAYMENT":
                print("payment block:", json.dumps(b["payload"]))
            if b["type"] == "FILE_UPLOAD":
                print("upload:", json.dumps(b["payload"]))
            if b["type"] == "CONDITIONAL_LOGIC":
                for a in b["payload"]["actions"]:
                    print("action:", a["type"], json.dumps(a.get("payload")))
        # required flags on one question
        for b in items:
            if b["type"] == "CHECKBOX" and b["payload"].get("isRequired"):
                print("required checkbox sample:", b["payload"].get("text")[:40])
                break
        return 0

    payload_blocks = reorder()
    update_id = None
    if "--update" in sys.argv:
        update_id = sys.argv[sys.argv.index("--update") + 1]

    created = None
    if update_id:
        st, body = api("PATCH", f"/forms/{update_id}", {"blocks": payload_blocks}, key)
        print("patch blocks", st)
        if st in (200, 201):
            created = update_id
            if "--publish" in sys.argv:
                # PATCHing blocks only saves a draft. Publishing is a separate
                # status change with no blocks, per Tally's API docs.
                st2, body2 = api("PATCH", f"/forms/{update_id}", {"status": "PUBLISHED"}, key)
                print("publish", st2)
                if st2 not in (200, 201):
                    print(str(body2)[:2000])
        else:
            print(str(body)[:2000])

    if update_id and not created:
        print("UPDATE FAILED - not creating a replacement form")
        return 1

    if not created:
        st, body = api("POST", "/forms", {"status": "DRAFT", "blocks": payload_blocks}, key)
        if st not in (200, 201):
            print("CREATE FAILED", st)
            print(body if isinstance(body, str) else json.dumps(body)[:4000])
            return 1
        created = body["id"]
        print("created:", created)
        old = None
        for i, a in enumerate(sys.argv):
            if a == "--trash" and i + 1 < len(sys.argv):
                old = sys.argv[i + 1]
        if old:
            st2, _ = api("DELETE", f"/forms/{old}", key=key)
            print("trashed", old, st2)

    print("dashboard: https://tally.so/forms/" + created)
    print("share after publishing: https://tally.so/r/" + created)
    readback(created, key)
    return 0


if __name__ == "__main__":
    sys.exit(main())
