#!/usr/bin/env python3
"""Read Tally submissions in plain words.

Tally stores choice answers (radio/checkbox/dropdown) as option UUIDs, and for
this API-built form neither the dashboard table nor the Google Sheet translates
them back to the option text. This script fetches the form blocks (to map each
option UUID to its label) and the submissions, then writes a readable CSV plus,
with --verbose, a readable printout.

Usage: TALLY_API_KEY=... python3 tools/read-submissions.py [--verbose] [--form 1WrpWQ]
Output: submissions-readable.csv in the current directory.
"""
import csv
import json
import os
import re
import sys
import urllib.request

FORM_ID = "1WrpWQ"
OUT = "submissions-readable.csv"


def api(path, key):
    req = urllib.request.Request(
        "https://api.tally.so" + path,
        headers={"Authorization": "Bearer " + key},
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def plain(html):
    return re.sub(r"<[^>]+>", "", html or "").strip()


def option_map(form_blocks):
    """option uuid -> option text, from the live form blocks."""
    out = {}
    for b in form_blocks:
        if b["type"] in ("MULTIPLE_CHOICE_OPTION", "CHECKBOX", "DROPDOWN_OPTION"):
            out[b["uuid"]] = b["payload"].get("text", b["uuid"])
    return out


def readable(answer, labels):
    if answer is None or answer == "":
        return ""
    if isinstance(answer, list):
        parts = []
        for item in answer:
            if isinstance(item, dict):  # file upload
                parts.append(item.get("name") or item.get("url") or str(item))
            else:
                parts.append(labels.get(item, item))
        return ", ".join(parts)
    if isinstance(answer, dict):
        return answer.get("name") or answer.get("url") or json.dumps(answer)
    # A bare UUID we recognise becomes its label; anything else stays as typed.
    return labels.get(answer, answer)


def main():
    key = os.environ.get("TALLY_API_KEY", "").strip()
    if not key:
        print("No TALLY_API_KEY in the environment.")
        return 1
    verbose = "--verbose" in sys.argv
    form_id = FORM_ID
    if "--form" in sys.argv:
        form_id = sys.argv[sys.argv.index("--form") + 1]

    form = api(f"/forms/{form_id}", key)
    labels = option_map(form.get("blocks", []))
    data = api(f"/forms/{form_id}/submissions", key)

    questions = {q["id"]: q.get("title") or q["id"] for q in data.get("questions", [])}
    submissions = sorted(
        data.get("submissions", []), key=lambda s: s.get("submittedAt") or ""
    )

    # Union of question ids across submissions (older submissions may carry
    # questions from previous form versions).
    qids = []
    for sub in submissions:
        for r in sub.get("responses", []):
            if r["questionId"] not in qids:
                qids.append(r["questionId"])
    headers = ["Submitted"] + [questions.get(q, f"removed question {q}") for q in qids]

    rows = []
    for sub in submissions:
        by_q = {r["questionId"]: r.get("answer") for r in sub.get("responses", [])}
        row = [sub.get("submittedAt", "")]
        for qid in qids:
            row.append(readable(by_q.get(qid), labels))
        rows.append(row)
        if verbose:
            print(f"\n=== {sub.get('submittedAt')} (id {sub.get('id')}) ===")
            for name, val in zip(headers[1:], row[1:]):
                if val:
                    print(f"{name}: {val}")

    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(headers)
        w.writerows(rows)

    print(f"{len(rows)} submission(s) -> {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
