# IBM Bob accounts used for Heard

Heard was built with IBM Bob Shell in headless runs. Each run's receipt is in
`receipts/`, and `docs/BOB-TASKS.md` has one row per task with its cost.

## Account 1: trial, United States (East)

- Used for tasks B00 to B21b on 2026-12-08 (see `docs/BOB-TASKS.md`).
- Bobcoins: 48 of the 50-Bobcoin trial budget spent, read on the account's
  Subscription page on 2026-12-08 at about 1:25 PM EST
  (`screenshots/account1-usage-2026-12-08.png`). The committed receipts add up to
  47.64; the rest is one-turn key checks, which save no receipt.
- API keys (`screenshots/account1-api-keys-2026-12-08.png`, account email removed):
  - `heard-build` (Inference scope), created 2026-12-08 1:22 AM. From about
    4:23 AM EST every call failed with "Invalid or expired API key", and the key
    page shows it as Revoked. IBM's notice that the service was restored (posted
    to the challenge Discord on 2026-12-08) said that keys issued before the
    disruption no longer work and new keys were needed. We did not revoke it.
    While it was rejected, Claude built the tasks listed in `docs/CLAUDE-TASKS.md`.
  - `heard-build-2` (Inference scope), created 2026-12-08 1:03 PM, used for B18
    (web page), B20 and B20b (MCP server and its tests), B21a (design tokens) and
    B21b (page footer and newest-answer guard).

## Account 2: trial, United States (East)

- Started on 2026-12-08 when account 1 ran out of Bobcoins, as the challenge
  organizers allow ("you can activate a new trial with a different email", BeMyApp
  admin, 2026-11-06). Used for the tasks after B21b.
- Bobcoins at the start: 0 of the 50-Bobcoin trial budget spent, read on the
  account's Subscription page on 2026-12-08 at about 1:30 PM EST. The trial ends
  on 2027-01-07.
- API key: `heard-build-3` (Inference scope, team default, expires 2026-12-31),
  created 2026-12-08 at about 1:31 PM EST. A one-turn key check at 1:32 PM EST
  answered OK.

## Account 3: Pro plan, first month free, United States (East)

- Started on 2026-12-08 at about 5 PM EST, when account 2 ran out of Bobcoins and
  new free trials were not available (bob.ibm.com/trial sent new sign-ups to the
  pricing page). It is a Pro plan bought through the IBM store with the first month
  free (order total $0), on a different IBMid; the owner is not named here.
- Used for tasks B35 to B47d (see `docs/BOB-TASKS.md`).
- Bobcoins: 50 of the 50-Bobcoin monthly budget spent, read on the account's
  Subscription page on 2026-12-08 at 19:51 EST
  (`usage/bob-account3-subscription-20261208.png`). The 30 receipts written with
  this account's key add up to 49.982 Bobcoins.
- API key: `heard-build-4` (Inference scope), created 2026-12-08 5:07 PM
  (`usage/bob-account3-apikeys-20261208.png`). Revoked on 2026-12-08 after the last
  task (`usage/bob-account3-apikeys-revoked-20261208.png`); a one-turn key check at
  19:52 EST was refused with "Invalid or expired API key".
- The plan was cancelled on 2026-12-08 so it does not renew; access ends on
  2027-01-07. After its last coins ran out, Claude finished B47d item 2 (see
  `docs/CLAUDE-TASKS.md`).
