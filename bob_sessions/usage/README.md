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
