# AWDA | One-stall, 30-day reorder pilot

**Status: kit, not results.** No stall is enrolled by this document. A real seller and a volunteer operator must run it. The question is narrow: **of the unique on-site purchasers who agree to join, how many make a matched, paid AWDA reorder after they leave, within 30 days?** A stamp, Keep, chat, first purchase or order draft does not count.

## Before opening the stall

- Get permission from one willing stall owner. Agree on one first-visit recruitment window (for example, two consecutive stall days), who reconciles payments, who holds the private sheets, when withdrawals close and when private records will be destroyed. Write the choices below **before** collecting data. Use UAE time (UTC+4) throughout.
- Copy [enrollments.csv](enrollments.csv), [orders.csv](orders.csv) and [tally.py](tally.py) into a **restricted, non-synced folder outside this repository**. Both worksheets should contain only a header. These codes are pseudonymous, not anonymous. Never fill the sheets in the GitHub web editor, upload a completed workbook or share the folder. A locked paper copy is also fine. For a rehearsal, start in a separate disposable folder; never mix test and real rows.
- **Print pilot slips:** [download the blank offline slip generator](slips.html). In GitHub, open the file, choose **Download raw file**, then open the saved `slips.html` in a browser. Generate a fresh batch, print privately and fill in the withdrawal deadline before sharing one slip per buyer who opts in. The file is bilingual and never saves codes; check the batch against earlier stock and don’t hand out duplicate print copies.
- Or prepare unlinked random buyer slips: `B-` plus 12 uppercase hex characters. To generate one locally: `python -c "import secrets; print('B-'+secrets.token_hex(6).upper())"`. Make a fresh code for each person, check it hasn't been used, and regenerate collisions. Do not use a phone number, passport ID, receipt number, name or browser ID.
- Stall owner agreed: ____ · Recruitment start/end: ____ / ____ · Final cutoff (at least 30 days after last visit): ____ · Custodian role: ____ · Destruction date and withdrawal channel: ____. Keep this private; do not publish the seller's identity.

## At the stall: consent is separate from Keep

Invite every eligible unique purchaser during the fixed window, not just enthusiastic customers or people who tap **Keep**. Ask whether they already joined; use their original code, not a second enrollment. Never make consent or Keep a condition of buying.

> May we give you a random code to count paid reorders within 30 days? It’s optional and won’t affect your purchase. We won’t put your name, phone number or messages in the pilot sheet. You can ask the stall to remove your entry with this code before the records are destroyed.

If they decline, do not create a row. If they agree, give them the slip and record one row in the **private** enrollment copy. Ask them to quote the slip code only if they voluntarily reorder through their AWDA stall link after leaving. A visitor may keep the code without keeping the stall in the app. The code must not be sent to a third-party survey or used to initiate marketing.

| Enrollment column | What to enter |
|---|---|
| buyer_code | Random slip code. No identifying crosswalk. |
| visit_end_uae | End of first purchase/visit, local `YYYY-MM-DDTHH:MM` (24-hour). |
| consent | `yes` only, after an affirmative response. Delete the row and linked orders if consent is withdrawn. |
| kept | `yes`, `no` or `unknown`; all three count equally in the denominator. |
| coverage | `open` until reconciliation; `complete` only after the full window is over and the seller checked all pilot records. If records are missing or the seller cannot confirm coverage, use `unknown`. |

## When an order comes back

1. The seller confirms it was a **new order placed after the visitor left**, through AWDA, with the same buyer code. This is a human check, not automatic payment verification. Do not copy chats, screenshots, customer IDs, receipt details or payment links into any worksheet.
2. Check payment and refund status in the seller's existing business records. Make one **unlinked private order code** per actual transaction (`O-` plus 12 uppercase hex characters, generated like a buyer slip); don't log deposit and balance as separate sales. Always update the existing row if a status changes. Multiple legitimate purchases by one buyer are separate orders, not separate converted buyers.
3. Use the time payment settled (not chat/draft time). The time must be strictly **after** the visit and at or before visit + 30 × 24 hours. A same-minute payment that cannot be proven later is excluded. The original in-person purchase, a draft, an unpaid intent, and payments for pre-visit orders are never eligible.

| Order column | What to enter |
|---|---|
| order_code, buyer_code | Unique private order code and existing buyer slip code. If no match, don't guess: exclude and keep an anonymous unmatched count for the limitations note. |
| paid_at_uae | UAE local payment time, same minute format as the visit. If date or attribution cannot be established, do not invent it; mark the buyer's coverage `unknown` when it could change the result. |
| awda_source | `yes` only for seller-confirmed AWDA-originated orders made after leaving; `no` or `unknown` otherwise. |
| status | `settled` only for seller-confirmed payment with **no refund** at cutoff. Otherwise use `refunded`, `partial_refund` or `unresolved`. No draft, unpaid or cancelled order is logged as settled. |
| amount_aed | Amount actually paid, positive numeric AED to 2 decimals, without currency symbols/commas. For refunds retain the original amount; those rows never count. If unresolved only, amount may be blank. |

The existing [team log](../../site/log.html) is a private draft helper. It is **not** a second data source to add to the pilot totals. No worksheet feeds the public ledger.

## Close, count, report

Freeze a snapshot at the chosen cutoff and reconcile each mature buyer, **including people who did not Keep**. If someone withdraws before the deadline, remove their buyer and all linked order rows before tallying. Keep only an aggregate count of withdrawals. No code/identity crosswalk should survive. To deal with a later refund before publication, update the status and rerun as of the revised cutoff. A later material correction to published totals should be disclosed without revealing rows.

From the private folder run (replace the quoted placeholder with the actual cutoff):

```text
python tally.py --as-of "YYYY-MM-DDTHH:MM"
```

The tool reads the two files locally and prints **private** totals only; it does not send data or alter either file. If it says **No report**, fix the indicated row privately, then rerun. Or count manually:

- **Y** = distinct still-consenting buyers whose individual visit + 30 days has elapsed. **X** = distinct members of Y with ≥1 eligible order. Report **X/Y**; separately count unique eligible orders and total their settled AED once per order (no double counting).
- Two empty sheets give **no active enrollments**, not a rate. Use the separate private run note (whether recruitment started and how many withdrew) to distinguish not started, nobody opted in, and every participant withdrew. If no mature buyers, a participant is still in-window, or follow-up is incomplete, withhold the final rate: report mature, pending and incomplete counts and label confirmed totals **provisional**. Missing is not zero. When all are mature and fully reconciled, `0/Y` and AED 0 are valid measured results.
- Final aggregate sentence: *At one consenting stall, ____ unique purchasers enrolled; ____ withdrew; ____ remained at close. Of ____ fully followed purchasers, ____ made a confirmed AWDA reorder after leaving (____ distinct orders; AED ____). Unmatched orders: ____. Cutoff: ____. Missing data or limitations: ____.* Intake sheets delete withdrawn rows, so **total initially enrolled = remaining + withdrawals**. If still pending use the status and counts, not this final sentence.
- Report post-**visit**, not necessarily post-**festival**. This observes coded repeat orders at one stall, not every possible sale or the effect of AWDA versus no AWDA. A 30-day outcome cannot be claimed by a nearer submission deadline. For a public pitch, use only non-identifying totals with permission; suppress even totals if the person/stall could be identified. Never publish rows, sheets, slips or screenshots. Destroy private sheets, exports and slips under the agreed schedule and keep only allowed aggregate results.

### Offline self-check (synthetic only)

Run `python test_tally.py` beside `tally.py` to exercise the calculation on in-memory fictional inputs. These checks are not research evidence.
