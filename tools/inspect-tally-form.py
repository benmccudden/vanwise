#!/usr/bin/env python3
"""Print a Tally form as a readable outline: pages, questions, options, rules.

Reads TALLY_API_KEY from the environment (never printed).

Usage:  TALLY_API_KEY=... python3 tools/inspect-tally-form.py FORM_ID
"""

import json
import os
import sys
import urllib.request
import urllib.error

FORM = sys.argv[1] if len(sys.argv) > 1 else ""


def api(path, key):
    req = urllib.request.Request(
        "https://api.tally.so" + path,
        headers={"Authorization": "Bearer " + key},
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


def clean(html):
    import re
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html or "")).strip()


def flatten(node, out):
    """safeHTMLSchema is a nested list of strings and attribute pairs."""
    if isinstance(node, str):
        out.append(node)
    elif isinstance(node, list):
        for x in node:
            flatten(x, out)
    return out


def text_of(p):
    """Tally stores rich text as safeHTMLSchema on read, html on write."""
    if p.get("html"):
        return clean(p["html"])
    if p.get("safeHTMLSchema"):
        return clean("".join(flatten(p["safeHTMLSchema"], [])))
    return ""


def main():
    key = os.environ.get("TALLY_API_KEY", "").strip()
    if not key or not FORM:
        print("usage: TALLY_API_KEY=... python3 tools/inspect-tally-form.py FORM_ID")
        return 1
    st, body = api("/forms/" + FORM, key)
    if st != 200:
        print("FAILED", st, str(body)[:300])
        return 1

    blocks = body.get("blocks", [])
    print("form:", clean(body.get("name") or ""), "| status:", body.get("status"))
    print("blocks:", len(blocks))

    page = "(title screen)"
    group = None
    opt_count = 0
    for b in blocks:
        t = b["type"]
        p = b.get("payload", {})
        if t == "PAGE_BREAK":
            if group:
                print(f"      ({opt_count} options)")
                group, opt_count = None, 0
            page = p.get("name", "?")
            flags = []
            if p.get("isFirst"):
                flags.append("first")
            if p.get("isLast"):
                flags.append("last")
            if p.get("isThankYouPage"):
                flags.append("thank-you")
            print(f"\n--- page {p.get('index')}: {page} " +
                  ("[" + ", ".join(flags) + "]" if flags else ""))
        elif t == "FORM_TITLE":
            print("  TITLE:", text_of(p)[:100])
        elif t in ("HEADING_1", "HEADING_2", "HEADING_3"):
            print("  ##", text_of(p)[:100])
        elif t == "TEXT":
            print("  text:", text_of(p)[:110])
        elif t == "TITLE":
            if group:
                print(f"      ({opt_count} options)")
                group, opt_count = None, 0
            group = b.get("groupUuid")
            opt_count = 0
            print("  Q:", text_of(p)[:120])
        elif t in ("MULTIPLE_CHOICE_OPTION", "CHECKBOX", "DROPDOWN_OPTION"):
            opt_count += 1
            print(f"      - {clean(p.get('text'))[:110]}")
        elif t in ("INPUT_TEXT", "TEXTAREA", "INPUT_NUMBER", "INPUT_EMAIL",
                   "INPUT_PHONE_NUMBER", "INPUT_LINK", "INPUT_DATE"):
            if group:
                print(f"      ({opt_count} options)")
                group, opt_count = None, 0
            req = "required" if p.get("isRequired") else "optional"
            ph = clean(p.get("placeholder"))
            print(f"  [{t} {req}]" + (" placeholder: " + ph[:60] if ph else ""))
        elif t == "FILE_UPLOAD":
            print("  [FILE_UPLOAD]")
        elif t == "PAYMENT":
            print(f"  [PAYMENT] {p.get('amount')} {p.get('currency')} "
                  f"configured={p.get('isConfigured')}")
        elif t == "CONDITIONAL_LOGIC":
            acts = p.get("actions", [])
            tgt = [a.get("payload", {}).get("jumpToPage") for a in acts]
            types = sorted({a.get("type", "") for a in acts})
            print(f"  rule on [{page}] -> {tgt or types}")
        else:
            print("  ?", t)
    if group:
        print(f"      ({opt_count} options)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
