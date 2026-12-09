# Bob account usage

Screenshots of the IBM Bob admin pages for the second Bob trial account used to build Heard.
Captured 2026-12-08 16:42 EST from bob.ibm.com/admin (Subscription and API keys pages).
The account email is covered with a gray box in both images; an OCR check finds no part of it.

## Account 2 (organization bob-001, United States East, Trial plan)

- Monthly Bobcoin usage: 50 spent of a 50 Bobcoin budget. The budget renews and the trial
  expires on January 7, 2027.
- One API key, heard-build-3, scope Inference, created Dec 8, 2026, 1:31 PM. It ran every
  headless Bob Shell task from that time on.

## Checked against our own receipts

Each headless task writes a receipt (bob_sessions/receipts/) whose result line carries the
session cost Bob reports. The 36 receipts written after the heard-build-3 key was created add
up to 50.046 Bobcoins, which matches the dashboard total of 50. The small overrun comes from
tasks that passed their cost cap by a few hundredths before Bob stopped them.

The 37 receipts written before that key (account 1) add up to 47.529 Bobcoins; 2 of those
receipts have no cost line. No account 1 dashboard screenshot was taken.

## Account 3 (organization bob-001, United States East, Pro plan, first month free)

Captured 2026-12-08 19:51 and 19:52 EST from bob.ibm.com/admin (Subscription and API keys
pages, the second API keys image after the key was revoked). The account name, the
"Created by" email and the signed-in user card are covered with gray boxes; an OCR check
finds no part of them.

- Monthly Bobcoin usage: 50 spent of a 50 Bobcoin budget.
- One API key, heard-build-4, scope Inference, created Dec 8, 2026, 5:07 PM. It ran every
  headless Bob Shell task from B35 to B47d, then was revoked.
- The 30 receipts written with that key add up to 49.982 Bobcoins, which matches the
  dashboard total of 50.

## Account 2, Pro plan month (organization bob-001, United States East)

The second account's IBMid later took a Pro plan month (first month free) after its trial
budget was spent. Captured 2026-12-09 00:00 to 00:01 EST from bob.ibm.com/admin (Subscription
page, API keys page, and the API keys page again after the key was revoked). The signed-in
user card and the "Created by" email are covered with gray boxes; an OCR check finds no part
of them.

- Monthly Bobcoin usage: 50 spent of a 50 Bobcoin budget. The budget renews on January 7,
  2027.
- One new API key, heard-build-5, scope Inference, created Dec 8, 2026, 8:03 PM. It ran every
  headless Bob Shell task from B45 to B62, then was revoked; a probe after revoking gets
  "Invalid or expired API key".
- The 31 receipts written with that key add up to 49.904 Bobcoins, which matches the
  dashboard total of 50.
- Cancelled 2026-12-09 by 00:15 EST on myIBM after the coins were spent. The banner
  reads "Cancellation in progress: IBM Bob Pro plan. Your plan will be set to end on
  January 8, 2027." (bob-account2-pro-cancelled-20261209.png; no personal details on it).

## Account 1, Pro plan month (organization bob-001, United States East)

Screenshots: bob-account1-pro-subscription-20261209.png, bob-account1-pro-apikeys-20261209.png,
bob-account1-pro-apikeys-revoked-20261209.png, bob-account1-pro-cancelled-20261209.png
(account name, user card and "Created by" emails blacked out).

- Monthly Bobcoin usage: 50 spent of a 50 Bobcoin budget.
- API key heard-build-6, scope Inference, created Dec 9, 2026, 12:21 AM, ran every headless
  Bob Shell task from that point to B76. The 20 receipts written from 20261209-0022 on add up
  to 50.022 Bobcoins, which matches the dashboard total of 50.
- heard-build-6 and heard-build-2 were revoked on 2026-12-09 after the coins were spent; the
  API keys page then showed 3 keys, 0 active, 3 revoked.
- Cancelled 2026-12-09 on myIBM. The banner reads "Cancellation in progress: IBM Bob Pro plan.
  Your plan will be set to end on January 8, 2027."
- Product fixes after this point are Claude fallback tasks, listed in docs/CLAUDE-TASKS.md.
