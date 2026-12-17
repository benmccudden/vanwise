#!/usr/bin/env python3
"""Reading Tally, in one place.

The prefill script and the report builder both need the same three things: call
the API, turn option uuids into words, and find an answer by its question title.
Keeping them here means one fix when Tally changes something.

Reads TALLY_API_KEY from the environment (never printed).
"""

import datetime
import json
import os
import urllib.error
import urllib.request

API = "https://api.tally.so"


def key():
    return os.environ.get("TALLY_API_KEY", "").strip()


def api(path, token=None):
    token = token or key()
    req = urllib.request.Request(
        API + path,
        headers={"Authorization": "Bearer " + token},
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        body = e.read().decode()
        raise SystemExit(f"Tally API error {e.code} on {path}: {body[:300]}")


def option_map(blocks):
    """option uuid -> option text. Tally stores choice answers as uuids."""
    out = {}
    for b in blocks:
        if b["type"] in ("MULTIPLE_CHOICE_OPTION", "CHECKBOX", "DROPDOWN_OPTION"):
            out[b["uuid"]] = b["payload"].get("text", b["uuid"])
    return out


def flat_text(payload):
    """Rich text arrives as safeHTMLSchema once Tally has stored it."""
    if payload.get("html"):
        return payload["html"]
    parts = []

    def walk(node):
        if isinstance(node, str):
            parts.append(node)
        elif isinstance(node, list):
            for x in node:
                walk(x)

    walk(payload.get("safeHTMLSchema") or [])
    return " ".join(parts)


def readable(answer, labels):
    if answer is None or answer == "":
        return ""
    if isinstance(answer, list):
        parts = [readable(item, labels) for item in answer]
        return ", ".join(p for p in parts if p)
    if isinstance(answer, dict):
        return answer.get("name") or answer.get("url") or ""
    if isinstance(answer, str):
        return labels.get(answer, answer).strip()
    return str(answer)


def answers(body, submission, labels):
    """lowercased question title -> answer, for one submission."""
    titles = {q["id"]: q.get("title", "") for q in body.get("questions", [])}
    out = {}
    for r in submission.get("responses", []):
        title = titles.get(r.get("questionId"), "")
        if not title:
            continue
        out[title.lower()] = readable(r.get("answer"), labels)
    return out


def look(ans, fragment, default=""):
    for title, value in ans.items():
        if fragment in title:
            return value or default
    return default


def all_answers(body, submission, labels):
    """Ordered (question, answer) pairs, for showing the owner's submission."""
    titles = {q["id"]: q.get("title", "") for q in body.get("questions", [])}
    order = [q["id"] for q in body.get("questions", [])]
    got = {}
    for r in submission.get("responses", []):
        got[r.get("questionId")] = readable(r.get("answer"), labels)
    out = []
    for qid in order:
        title = titles.get(qid, "")
        value = got.get(qid, "")
        if title and value and not title.startswith("Before anything else"):
            out.append({"q": title, "a": value})
    return out


def age(stamp):
    """How long ago, in the units you think in."""
    if not stamp:
        return "?"
    try:
        when = datetime.datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    except ValueError:
        return stamp[:16]
    delta = datetime.datetime.now(datetime.timezone.utc) - when
    minutes = int(delta.total_seconds() // 60)
    if minutes < 1:
        return "now"
    if minutes < 60:
        return f"{minutes}m"
    hours = minutes // 60
    if hours < 24:
        return f"{hours}h"
    return f"{hours // 24}d"


def submissions(form_id, token=None):
    """Form blocks, the submission list, and the option labels, in one call."""
    form = api(f"/forms/{form_id}", token)
    body = api(f"/forms/{form_id}/submissions?limit=50&filter=all", token)
    return form, body, option_map(form.get("blocks", []))
