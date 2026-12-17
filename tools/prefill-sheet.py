#!/usr/bin/env python3
"""Turn an owner's submission into a pre-filled report sheet link.

Reads TALLY_API_KEY from the environment (never printed). Pulls the submission
from Tally, maps the owner's answers onto the sheet's hidden fields, and prints
a link that opens the sheet with the job ref, van, location, story and the
submission PDF link already in it.

Usage:
  TALLY_API_KEY=... python3 tools/prefill-sheet.py                # newest submission
  TALLY_API_KEY=... python3 tools/prefill-sheet.py 6DaEGgN        # a specific one
  TALLY_API_KEY=... python3 tools/prefill-sheet.py 6DaEGgN --ref T-014
  TALLY_API_KEY=... python3 tools/prefill-sheet.py --list         # recent submissions

Nothing is written and nothing is sent: it prints a link.
"""

import os
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tally_read as t  # noqa: E402

INTAKE = "1WrpWQ"          # the customer form
SHEET = "NqAjJl"           # the private report sheet
BASE = "https://tally.so/r/" + SHEET

# hidden field name -> question title fragment
MAP = {
    "van": "van make and model",
    "where": "where is the van",
    "story": "tell me what's happening",
}


def args():
    """One bare submission id, plus the two flags. Both of these work:
         prefill-sheet.py 6DaEGgN
         prefill-sheet.py --id 6DaEGgN --ref T-014
    The bare form is the one you type; the flag stays for scripts."""
    out = {"list": False, "id": None, "ref": None}
    rest = sys.argv[1:]
    i = 0
    while i < len(rest):
        a = rest[i]
        if a == "--list":
            out["list"] = True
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
                raise SystemExit("two submission ids given: " + out["id"] + " and " + a)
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
    ids = ", ".join(s.get("id", "?") for s in subs[:8])
    raise SystemExit(f"No submission {wanted} in the last {len(subs)}. Known: {ids}")


def main():
    if not t.key():
        print("No TALLY_API_KEY in the environment.")
        return 1

    form, body, labels = t.submissions(INTAKE)
    opts = args()

    if opts["list"]:
        for s in body.get("submissions", []):
            ans = t.answers(body, s, labels)
            who = t.look(ans, "van make and model", "?")
            where = t.look(ans, "where is the van", "?")
            done = "done" if s.get("isCompleted") else "PARTIAL"
            print(f"{s.get('id'):10} {t.age(s.get('submittedAt')):>4}  {done:8} "
                  f"{who} · {where}")
        return 0

    sub = pick(body, opts["id"])
    ans = t.answers(body, sub, labels)

    fields = {"ref": opts["ref"] or sub.get("id", "")}
    for name, fragment in MAP.items():
        fields[name] = t.look(ans, fragment)
    fields["pdf"] = sub.get("pdfUrl") or sub.get("previewUrl") or ""

    print("submission", sub.get("id"), "·", sub.get("submittedAt", "")[:16],
          "·", "completed" if sub.get("isCompleted") else "PARTIAL")
    print()
    for name, label in (("ref", "job ref"), ("van", "van and system"),
                        ("where", "where they are"), ("story", "section 1")):
        value = fields.get(name, "")
        print(f"  {label:16} {value if value else '(not answered)'}")
    branch = t.look(ans, "what's not working")
    if branch:
        print(f"  {'branch hint':16} {branch}")
    print(f"  {'pdf':16} {'link carried' if fields['pdf'] else '(no pdf url)'}")
    print()

    params = {k: v for k, v in fields.items() if v}
    print(BASE + "?" + urllib.parse.urlencode(params))
    print()
    print("Open that link: the Job page arrives filled, then pick the branch and go.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
