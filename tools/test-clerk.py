#!/usr/bin/env python3
"""Clerk backend checks with throwaway keys (no Clerk account needed).

Generates an RSA keypair, points CLERK_JWT_KEY at the public half, signs
Clerk-shaped session tokens and verifies /account/me type resolution plus
the admin/repairer session bridges.

    python tools/test-clerk.py

Runs on a temporary empty database.
"""

import datetime
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "site"))

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
import jwt as pyjwt

key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
priv_pem = key.private_bytes(
    serialization.Encoding.PEM,
    serialization.PrivateFormat.PKCS8,
    serialization.NoEncryption(),
)
pub_pem = key.public_key().public_bytes(
    serialization.Encoding.PEM,
    serialization.PublicFormat.SubjectPublicKeyInfo,
).decode("utf-8")

os.environ["DATA_DIR"] = tempfile.mkdtemp()
os.environ["CLERK_JWT_KEY"] = pub_pem
os.environ["CLERK_PUBLISHABLE_KEY"] = "pk_test_dummy"
os.environ.pop("CLERK_SECRET_KEY", None)
os.environ["ADMIN_EMAIL"] = "ben-clerk@example.com"

import app as site_app  # noqa: E402
import db  # noqa: E402

FAILED = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + (("  " + detail) if detail else ""))
    if not ok:
        FAILED.append(name)


def token(email="", name="", exp_s=120, signing_key=None, sub="", verified=True):
    sub = sub or "user_" + email
    now = int(datetime.datetime.now(datetime.timezone.utc).timestamp())
    claims = {"sub": sub, "iat": now, "exp": now + exp_s}
    if email:
        claims["email"] = email
        claims["email_verified"] = verified
    if name:
        claims["name"] = name
    return pyjwt.encode(claims, signing_key or priv_pem,
                        algorithm="RS256", headers={"kid": "testkey1"})


con2 = db.init(site_app.DB_PATH)
rid = db.add_repairer(con2, name="Clerk Test", business="Clerk Test Repairs",
                      email="clerkrep@example.com", phone="0400 999 888",
                      area="Bargara", categories="Fridge")
try:
    client = site_app.app.test_client()
    r = client.get("/account/me")
    check("no token rejected", r.status_code == 401 and not r.get_json()["signedIn"])

    r = client.get("/account/me", headers={
        "Authorization": "Bearer " + token("someone@example.com", "Olivia Owner")})
    j = r.get_json() or {}
    check("owner token resolves to Owner",
          r.status_code == 200 and j.get("type") == "Owner"
          and j.get("name") == "Olivia Owner", str(j))

    r = client.get("/account/me", headers={
        "Authorization": "Bearer " + token("clerkrep@example.com")})
    j = r.get_json() or {}
    check("repairer email resolves to Repairer",
          r.status_code == 200 and j.get("type") == "Repairer"
          and j.get("repairerId") == rid
          and j.get("name") == "Clerk Test Repairs", str(j))

    r = client.get("/account/me", headers={
        "Authorization": "Bearer " + token("ben-clerk@example.com")})
    j = r.get_json() or {}
    check("admin email resolves to Concierge",
          r.status_code == 200 and j.get("type") == "Concierge", str(j))

    r = client.get("/account/me", headers={
        "Authorization": "Bearer " + token("someone@example.com", exp_s=-60)})
    check("expired token rejected", r.status_code == 401)

    other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    other_pem = other.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption())
    r = client.get("/account/me", headers={
        "Authorization": "Bearer " + token("someone@example.com", signing_key=other_pem)})
    check("wrong-key token rejected", r.status_code == 401)

    c2 = site_app.app.test_client()
    c2.set_cookie("__session", token("clerkrep@example.com"))
    r = c2.get("/repairer")
    check("clerk repairer bridge opens dashboard",
          r.status_code == 200 and b"Clerk Test Repairs" in r.data)

    c3 = site_app.app.test_client()
    c3.set_cookie("__session", token("ben-clerk@example.com"))
    r = c3.get("/concierge")
    check("clerk admin bridge opens dashboard",
          r.status_code == 200 and b"Dashboard" in r.data)

    def go_on():
        c = site_app.app.test_client()
        c.set_cookie("__session", token("newowner@example.com", verified=False))
        return c.get("/account/continue").headers["Location"]
    was = site_app.ACCOUNT_SWITCH
    site_app.ACCOUNT_SWITCH = False
    check("unconfirmed email is refused on the real site", go_on().endswith("/login?stuck=1"))
    site_app.ACCOUNT_SWITCH = True
    check("unconfirmed email can log in while testing", go_on().endswith("/owner"))
    site_app.ACCOUNT_SWITCH = was
finally:
    con2.execute("DELETE FROM repairers WHERE id = ?", (rid,))
    con2.execute("DELETE FROM referrals WHERE repairer_id = ?", (rid,))
    con2.commit()

print("FAILED:", FAILED) if FAILED else print("all clerk checks passed")
sys.exit(1 if FAILED else 0)
