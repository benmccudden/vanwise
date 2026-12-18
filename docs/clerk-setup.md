# Clerk setup (account icon dropdown)

The man icon in the navbar opens an account dropdown showing the signed-in
name, email and account type (Concierge / Repairer / Owner). It works with two
identity sources, in this order of precedence in the panel:

1. **Clerk** (`@clerk/clerk-js`, template API: `Clerk.load()`,
   `Clerk.openSignIn()`, `Clerk.mountUserButton()`, `Clerk.signOut()`),
   resolved server-side by `GET /account/me`.
2. **Local logins** (existing admin password and repairer email/password),
   shown immediately from the Flask session.

Until Clerk keys are set, the dropdown shows the local logins only and the
Clerk script is not loaded.

## Turn it on

1. Create an application at clerk.com and copy its keys:
   - `CLERK_PUBLISHABLE_KEY=pk_test_...` (or `pk_live_...`)
   - `CLERK_SECRET_KEY=sk_test_...` (server-only; used to look up the
     Clerk user behind a session token)
2. Set `ADMIN_EMAIL=...` to Ben's Clerk email. A Clerk session with that
   email resolves to type **Concierge** and also opens `/concierge` (the local
   admin password keeps working as a fallback).
3. Bench repairers: sign in with Clerk using the same email as their
   repairer record and they resolve to type **Repairer** (business name
   shown); they also land on their repairer dashboard. Their local
   password login keeps working too.
4. Everyone else signed in with Clerk resolves to **Owner**. Owners are
   not forced to sign in: the emailed/texted token link flow is unchanged,
   and owner accounts are for the future marketplace.

Optional roles: Clerk `publicMetadata` may carry `{"role": "admin"}` or
`{"role": "repairer"}`; an explicit repairer email match wins over the
metadata for the Repairer type.

## How verification works

- The browser sends Clerk's short-lived session JWT (the `__session`
  cookie, or the `Authorization: Bearer` token the dropdown fetches via
  `Clerk.session.getToken()`).
- `site/app.py` verifies RS256 signatures against the instance JWKS at
  `https://<frontend-domain>/.well-known/jwks.json` (domain decoded from
  the publishable key, keys cached 5 minutes), or against `CLERK_JWT_KEY`
  (PEM public key from the Clerk dashboard) when that is set. The `azp`
  claim is checked against `PUBLIC_BASE` when present.
- `GET /account/me` returns `{name, email, type, repairerId}` and a 401
  when the token is missing/invalid. Type is resolved server-side, never
  trusted from the client.

## Verify locally

    python3 tools/test-clerk.py

This generates a throwaway RSA key, signs Clerk-shaped session tokens and
exercises `/account/me` plus the admin/repairer Clerk bridges against the
test client. It needs PyJWT + cryptography (in `requirements.txt`).

## Test-only account switcher

With `ACCOUNT_SWITCH=1`, the account dropdown gains a “Switch Account
(Testing)” section with Concierge / Repairer / Owner type buttons that
sign you in with one click and no password, for local testing (Repairer
uses your current repairer account if you have one, otherwise the first
active repairer). The endpoint 404s and the section is hidden when the
flag is unset. **Never enable it in production.**
