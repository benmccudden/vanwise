# Accounts and log in (Clerk)

Everyone signs up and logs in with their email and a password they choose
(8 characters or more). Clerk emails a code at sign-up to prove the address is
theirs. Google and other sign-in buttons are off.

## Who gets which account

The account type comes from the proved email, decided in `site/app.py`:

- `ADMIN_EMAIL` is **Concierge**.
- An approved repairer's email is **Repairer**. The first login ties that Clerk
  account to the repairer (`repairers.clerk_id`), so nobody else can take it and
  it keeps working if either email changes later.
- A repairer still waiting for approval sees "Application received".
- Anyone else is an **Owner**, and sees the jobs made with that email. Owners
  don't have to sign up: their private job link still works.

## Pages

- `/login`, `/signup` (`?job=<private job link code>` fills in the email),
  `/repairer/signup` (step 1 login, step 2 business details), `/logout`.
- `/account/continue` is where Clerk sends people, and it picks their dashboard.
- `/login?backup=1` is the Concierge password login (`ADMIN_PASSWORD`), in case
  Clerk is down. It doesn't work for anyone else.

## Settings

- `CLERK_PUBLISHABLE_KEY` turns it all on. It's public. Without it the site
  falls back to its own passwords.
- `ADMIN_EMAIL` is the email Concierge signs up with.
- `CLERK_SECRET_KEY` isn't needed, because the session token carries the email:
  in Clerk the session claims must be
  `{"email": "{{user.primary_email_address}}", "email_verified": "{{user.email_verified}}"}`.
- `PUBLIC_BASE` must be the live address, so tokens from other sites are refused.

The page loads `@clerk/clerk-js@6` and `@clerk/ui@1` from Clerk. Clerk refuses
sign-ins from old major versions, so test a login if these numbers change.

## Going live

The test keys (`pk_test_`) show "Development mode" and are limited. For launch:

1. Create the production instance of the VanPulse app in Clerk and add the DNS
   records it gives you to the domain.
2. Copy the same settings across: email and password only, email code at sign-up
   ("Verify at sign-up" must be on), "Device trust" on,
   8 character minimum, and the session claims above.
3. Set the `pk_live_` key, `ADMIN_EMAIL` and `PUBLIC_BASE` on the server.
4. Accounts made on the test keys don't carry over. If the database does, clear
   `repairers.clerk_id` first, or those repairers can't log in.

## Testing

    python tools/test-clerk.py

It signs made-up tokens with a throwaway key, so it needs no Clerk account.
`ACCOUNT_SWITCH=1` adds Switch Account (Testing) with no passwords, and accepts
emails nobody has confirmed, so made-up accounts can sign up.
**Never set `ACCOUNT_SWITCH` in production.**

So no codes are asked for while testing, two settings are off in Clerk's test
setup (since 2026-12-19). **Both must be on before launch:**

- "Verify at sign-up" (`auth_email.verify_at_sign_up`). Without it, every real
  sign-up stops at "We couldn't finish logging you in".
- "Device trust" (`auth_password.device_trust.enabled`): the code asked for when
  logging in on a new device.
