# AWDA — a festival passport designed for return visits

**Tatweer Hackathon Edition 2 · Track 2: Community**

> Hundreds of thousands of people visit Liwa every winter. When they leave, the relationship with the producers they met leaves too.
> AWDA helps visitors keep in touch with producers and uses sample rewards to show what an off-season visit could look like.

*Awda (عودة) means "return".*

**Live app:** https://maazkhan-spec.github.io/awda-festival-passport/ · **Try it:** follow [Sidr honey](https://maazkhan-spec.github.io/awda-festival-passport/s.html?p=demo-honey) → [Liwa dates](https://maazkhan-spec.github.io/awda-festival-passport/s.html?p=demo-dates) → [Sadu weaving](https://maazkhan-spec.github.io/awda-festival-passport/s.html?p=demo-sadu) in the same browser tab, then see the sample ticket in [your passport](https://maazkhan-spec.github.io/awda-festival-passport/passport.html). No feedback form or WhatsApp message is needed. · **Pitch deck (8 slides):** https://maazkhan-spec.github.io/awda-festival-passport/pitch.html ([draft proposal PDF](site/deck.pdf); suggested terms, not operating payouts) · **Judges:** [current evidence and public ledger](https://maazkhan-spec.github.io/awda-festival-passport/impact.html#evidence) · [live demo walkthrough](docs/PITCH.md)

[![AWDA home: a festival passport with stamps from Liwa producers](docs/img/hero.jpg)](https://maazkhan-spec.github.io/awda-festival-passport/)

---

## 1. The problem

- Liwa International Festival drew **more than 700,000 visitors** in its last edition (Abu Dhabi Media Office). The next edition runs **11 December 2026 – 2 January 2027**.
- Productive families, date farms and small makers sell at the stall — then lose the customer. No name, no number, no reorder.
- Rewards and offers are all **during** the season, **on** the festival grounds. The rest of Al Dhafra (Mirfa, Dalma, Ruwais, Ghayathi, Sila, the Liwa villages) and the other ten months get little of the value.
- Young people of the region have few paid roles in the visitor economy outside festival weeks.

## 2. What AWDA does

| Piece | What happens |
|---|---|
| **Stall card** | A producer, or a Rafeeq helping them, enters the stall's name, WhatsApp number, products, prices and a short story. The form creates a bilingual stall page and a printable QR poster without an AWDA account. |
| **The stamp** | A visitor scans the QR at the stall. No app: a web passport opens, the stamp lands, and the visitor chooses to *keep* this producer. |
| **Reorder after leaving** | Open a kept producer’s stall page to draft a reorder. For a stall with a WhatsApp contact, the order button opens a draft message. The producer confirms if delivery or pickup is available. |
| **Awda tickets (the core idea)** | The demo unlocks sample tickets for **outside festival season and outside the festival grounds**: gahwa at a café in Mirfa, a date-farm visit in Liwa, or a sunset dune walk. These offers are examples, not confirmed partners or bookings. |
| **Rafeeq (youth layer)** | In the proposed youth program, Rafeeq help producers and host experiences. A local referral code can travel with a draft; AWDA does not verify payment, automatically attribute completed sales, or make payouts. |
| **Public field ledger** | Designed to report reviewed field activity, such as confirmed paid reorders after a visit. No field results are recorded in the ledger yet. |

## 3. Who AWDA is designed to help

- **Producers and productive families:** a way for visitors to reach them again after leaving.
- **Young people:** proposed paid roles helping producers get started, telling stall stories and hosting experiences.
- **Towns beyond the festival grounds:** sample tickets illustrate reasons to return in quieter months.
- **Regional planners:** a way to measure repeat purchases at one stall, not a region-wide estimate.

**First field measure:** The [one-stall pilot](docs/one-stall-pilot/README.md) would report how many unique, consenting on-site buyers make at least one matched AWDA reorder within 30 days after leaving. Count only reorders the seller confirms were paid and not refunded. The pilot kit is not a result.

## 4. Proof

**Tested with real people, online.** The team could not travel to Liwa during the build window, so the first tests ran online with the [test page](https://maazkhan-spec.github.io/awda-festival-passport/test.html), with consent and without names. Two visitors tried it: one collected all three demo stamps and unlocked a first Awda ticket; the other's stamps opened in a different browser, so the demo stalls now open inside the test page. Both rated it 4/5 for ease and both would keep a producer on WhatsApp to reorder. Asked whether an Awda ticket would bring them back to Al Dhafra: one yes, one maybe. Log: [proof/user-tests/](proof/user-tests/).

**Not yet, and not invented.** Real producers at the festival, reorders after visitors leave, tickets used and Rafeeq earnings. The [public ledger](https://maazkhan-spec.github.io/awda-festival-passport/impact.html) has no field entries yet, so there is no measured field result to report. Any producer can make their own stall and QR poster today at [join.html](https://maazkhan-spec.github.io/awda-festival-passport/join.html), with no help from us.

Logs and photos: [proof/](proof/).

### Earlier concept footage (not submission evidence)

The [archive video](video/demo.mp4) and [original captions](video/demo.srt) show an earlier concept and staged sample flows. Its statements about off-season visits, earnings, fees, or funding describe proposals, not recorded outcomes. No paid reorders, completed returns, or Rafeeq payouts are recorded in the public ledger, and ticket hosts shown in the samples are not confirmed partners. Use the current pitch and evidence page above when assessing results.

## 5. Why it is new

The official Liwa festival app, Visit Abu Dhabi, tourist passes, Instagram/WhatsApp Business and experience marketplaces all exist. AWDA combines a direct connection **at the stall for the producer** with rewards designed for the quieter months and the wider region. The proposed Rafeeq role would give local youth a way to take part in building the network. No Rafeeq payouts have been recorded. Full comparison: [docs/PRIOR_ART.md](docs/PRIOR_ART.md).

## 6. Sustainability

- Proposed: an 8% fee on eligible AWDA reorders, with 5 percentage points going to the Rafeeq. The prototype does not collect fees or pay shares.
- Proposed: businesses sponsor off-season tickets if they opt in. Listed offers are samples, not confirmed funding.
- Hosted as static files on GitHub Pages. The app needs no application server or hosted database. The source is open for a municipality or the festival to adapt.

## 7. How it is built

AWDA uses **no application server or hosted database**:

| Part | How | Why |
|---|---|---|
| Stall page | The stall's name, products, prices, story and WhatsApp number are encoded **inside its own QR link** (`s.html#d=…`). | The form makes a stall link and printable poster without an AWDA account or admin approval. |
| Visitor passport | Stamps, kept producers and tickets live in the visitor's own browser (`localStorage`). | Privacy by design: AWDA keeps no list of visitors. |
| Keep and reorder | Buttons open WhatsApp to the producer with a pre-filled message carrying the visitor's passport code and, if any, the Rafeeq code. | Visitors can contact the producer directly. A click, chat, or order draft is not proof of a paid reorder. |
| Awda tickets | Unlocked at 3, 5 and 8 distinct stamps. Each sample code has a check-sum and can be checked on `verify.html`. The intended window is 1 Feb – 31 Oct. | A code check does not confirm a host, booking, or redemption. |
| Value that stayed | A public `data/ledger.csv`. Each row is a real event (reorder, ticket used, producer joined) with an evidence file in `proof/evidence/`. | Recorded events and their amounts are traceable to ledger entries. The separately labelled Rafeeq share is an estimate under the proposed terms, not a payout. |
| Offline | A service worker caches the app. | The festival grounds can have weak signal. |

Bilingual Arabic/English with right-to-left layout. Vanilla HTML/CSS/JS, no build step.

**Sample ticket codes:** the checker verifies format and checksum only. An existing malformed tier‑1 demo code can show a **Repair sample code** button after the three original sample stamps. It only fixes the code on this device after you press the button, without changing dates or claiming a booking. Unrecognized codes are not changed.

**Run it locally**

```powershell
python -m http.server 8411 --directory site
```

Then open http://localhost:8411.

**Deploy:** the `site/` folder is published to GitHub Pages from the `gh-pages` branch (`scripts/deploy.ps1`).

**Review real results:** use the [team field log](site/log.html). For paid reorders after a real visit, record only producer-confirmed payments that were not refunded or already counted. Reorder drafts stay on the device unless copied for private team review. Do not add raw chats, receipts, names, or visitor IDs to the repository. Keep only anonymous evidence references for reviewed results and report consented totals.

**Run a one-stall pilot:** [30-day protocol, blank worksheets and offline tally](docs/one-stall-pilot/README.md). Measure real, consented paid reorders after visitors leave; do not upload completed worksheets. This kit is not field evidence.

## 8. Repository map

```
awda/
  README.md            this file
  docs/PLAN.md         timeline, milestones, check-in drafts
  docs/PRIOR_ART.md    what already exists and how AWDA differs
  docs/PITCH.md        8-slide deck outline + 3-minute demo script
  docs/AI_TOOLS.md     AI tools used
  proof/               field logs, consent, partnership letters, photos
  site/                the web app (GitHub Pages)
  video/               demo video, its storyboard and the script that builds it
  scripts/             deploy helper
```

## Team

Names removed for submission, per hackathon rules. Every commit comes from a registered team member.
