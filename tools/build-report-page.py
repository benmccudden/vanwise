#!/usr/bin/env python3
"""Build one job's report page: the local one-page builder.

Reads TALLY_API_KEY from the environment (never printed), pulls the owner's
submission, fills in everything the owner already told us, and writes a single
self-contained HTML file to jobs/. Open that file in a browser: choose the
judgement calls, then print or save as PDF.

Usage:
  TALLY_API_KEY=... python3 tools/build-report-page.py            # newest submission
  TALLY_API_KEY=... python3 tools/build-report-page.py 6DaEGgN    # a specific one
  TALLY_API_KEY=... python3 tools/build-report-page.py 6DaEGgN --ref T-014
  TALLY_API_KEY=... python3 tools/build-report-page.py --open     # newest, then open

No AI, no server, no network once the file is written. The page works offline.
"""

import datetime
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import tally_read as t  # noqa: E402

INTAKE = "1WrpWQ"
TEMPLATE = os.path.join(HERE, "report-page.template.html")
ASSEMBLE = os.path.join(HERE, "report-assemble.js")
OUTDIR = os.path.join(ROOT, "jobs")

# The intake's category answer picks the branch. Anything unlisted is "other".
BRANCH = {
    "power and battery": "12v",
    "fridge not cooling": "fridge",
}


def args():
    out = {"id": None, "ref": None, "open": False}
    rest = sys.argv[1:]
    i = 0
    while i < len(rest):
        a = rest[i]
        if a == "--open":
            out["open"] = True
            i += 1
        elif a in ("--id", "--ref"):
            if i + 1 >= len(rest):
                raise SystemExit(a + " needs a value")
            out[a[2:]] = rest[i + 1]
            i += 2
        elif a.startswith("-"):
            raise SystemExit("unknown option " + a)
        else:
            if out["id"]:
                raise SystemExit("two submission ids given")
            out["id"] = a
            i += 1
    return out


def pick(body, wanted):
    subs = body.get("submissions", [])
    if not subs:
        raise SystemExit("No submissions on form " + INTAKE)
    if not wanted:
        return subs[0]
    for s in subs:
        if s.get("id") == wanted:
            return s
    raise SystemExit("No submission " + wanted + " in the last " + str(len(subs)))


def branch_for(whats_broken):
    return BRANCH.get((whats_broken or "").strip().lower(), "other")


def van_line(van, system):
    van = (van or "").strip()
    system = (system or "").strip()
    if van and system and system.lower() not in van.lower():
        return van + " \u2013 " + system
    return van or system


def today():
    now = datetime.datetime.now()
    return now.strftime("%-d %b") if os.name != "nt" else now.strftime("%d %b").lstrip("0")


def build(sub, body, labels, ref_override=None):
    ans = t.answers(body, sub, labels)
    ref = ref_override or sub.get("id", "draft")
    broken = t.look(ans, "what's not working")
    system = t.look(ans, "fridge make and model")
    story = t.look(ans, "tell me what's happening")
    where = t.look(ans, "where is the van")

    defaults = {
        "branch": branch_for(broken),
        "ref": ref,
        "date": today(),
        "van": van_line(t.look(ans, "van make and model"), system),
        "toldYou": story,
        "cause": "",
        "confidence": "",
        "settle": "",
        "why": "",
        "safety": "",
        "safetyExtra": "",
        "checks": [],
        "checksOther": "",
        "part": "none",
        "partOther": "",
        "labour": "",
        "labourNote": "",
        "band": "",
        "bandExact": "",
        "higherIf": "",
        "diy": "",
        "diyWhy": "",
        "fault": "",
        "confirmed": "",
        "suspected": "",
        "located": where,
        "moving": "",
        "change": "",
    }

    data = {
        "meta": {
            "id": sub.get("id", ""),
            "label": "From submission " + sub.get("id", "") + " \u00b7 " +
                     broken or "no category",
            "submitted": sub.get("submittedAt", ""),
            "pdf": sub.get("pdfUrl") or sub.get("previewUrl") or "",
        },
        "defaults": defaults,
        "answers": t.all_answers(body, sub, labels),
    }
    return data, ans, broken


def write_page(data, ref):
    with open(TEMPLATE, encoding="utf-8") as f:
        page = f.read()
    with open(ASSEMBLE, encoding="utf-8") as f:
        assemble = f.read()

    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    title = "Triage report \u2013 " + ref
    page = page.replace("__TITLE__", title)
    page = page.replace("__ASSEMBLE__", assemble)
    page = page.replace("__DATA__", payload)
    page = page.replace("__ADMIN_BOTTOMNAV__", "")

    if "__ASSEMBLE__" in page or "__DATA__" in page or "__TITLE__" in page or "__ADMIN_BOTTOMNAV__" in page:
        raise SystemExit("Template placeholders left unsubstituted")

    os.makedirs(OUTDIR, exist_ok=True)
    safe = re.sub(r"[^A-Za-z0-9._-]", "-", ref) or "draft"
    path = os.path.join(OUTDIR, "report-" + safe + ".html")
    with open(path, "w", encoding="utf-8") as f:
        f.write(page)
    return path


def main():
    opts = args()

    if not os.path.exists(TEMPLATE) or not os.path.exists(ASSEMBLE):
        print("Missing template or assembly module.")
        return 1
    if not t.key():
        print("No TALLY_API_KEY in the environment.")
        return 1

    form, body, labels = t.submissions(INTAKE)
    sub = pick(body, opts["id"])
    data, ans, broken = build(sub, body, labels, opts["ref"])
    ref = data["defaults"]["ref"]
    path = write_page(data, ref)

    size = os.path.getsize(path)
    print("submission", sub.get("id"), "\u00b7", t.age(sub.get("submittedAt")),
          "\u00b7", "completed" if sub.get("isCompleted") else "PARTIAL")
    print("branch     ", data["defaults"]["branch"],
          "(" + (broken or "no category") + ")")
    print("van        ", data["defaults"]["van"] or "(not answered)")
    print("story      ", (data["defaults"]["toldYou"] or "(not answered)")[:70])
    print("answers    ", len(data["answers"]), "questions carried into the page")
    print("page       ", path, f"({size // 1024} KB)")
    print()
    print("Open it: it works offline, saves a draft in the browser, and")
    print("Print / Save PDF gives you the one page at A4.")

    if opts["open"]:
        try:
            subprocess.Popen(["xdg-open", path], stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)
        except OSError:
            print("(could not open a browser here; open the path yourself)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
