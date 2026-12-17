# Report sheet – the second form

The intake form collects the owner's words, photos and video. This form turns them into
a finished report by asking you, section by section, what the answer is. You choose; you
can always type your own.

**It is not a customer form.** Private link, you only. Filled after the photos are in,
never before. Everything the owner already told you arrives pre-filled, so the only typing
is your judgement.

- Live form: **https://tally.so/r/NqAjJl** (share link, keep it out of the customer flow)
- Dashboard: https://tally.so/forms/NqAjJl
- Published 15 Dec 2026: 212 blocks, 11 pages, 6 jump rules, one hidden-fields block,
  one file upload. No payment block. Prefilled by `tools/prefill-sheet.py`.

The form is built by `tools/build-report-sheet.py`. This file is the readable version of
what it asks, and the place the option lists are edited from. Read a built form back with
`tools/inspect-tally-form.py FORM_ID`.

---

## How to use it

1. Run `TALLY_API_KEY=... python3 tools/prefill-sheet.py`. It prints the owner's answers
   and a link. `--list` shows the recent submissions, `--id` picks one, `--ref T-014`
   overrides the job ref (the default is the submission id).
2. Open the link. The Job page arrives **already filled**: job ref, van, location, the
   owner's own words, and a clickable link to their submission PDF. Nothing to retype.
   The link carries a personal token, so send it to yourself, not around.
3. Pick the branch, then answer each page. Every page has a list and a free-text
   override – the override wins. That is the only typing left in the sheet.
4. The sheet's own submission is the job record: the owner's values, what you chose, and
   why, with the PDF link attached to it.
5. Paste the finished lines into the Canva one-pager. The fixed paragraphs (safety, DIY,
   guarantee, disclaimer) live in `triage/report-template.md` and are copied, not retyped.

**Why the lists exist:** they stop the report drifting. A price band always comes with a
part, a cause always comes with a check, and "what would change my mind" never gets
skipped because it is a page you cannot pass.

---

## Flow

Eleven pages: the title screen, then Job, then three branch pages, then five shared pages
and Done. The branch question jumps straight to the branch you picked and that branch
jumps back to Why, so you never see the other two.

| Page | What it holds |
|---|---|
| Start | title, and the four rules for using it |
| Job | the owner's PDF upload, ref, branch, van, location, and section 1 in their words |
| 12V | 2 and 5: cause, your override, checks, confidence, what would settle it |
| Fridge | same five questions, fridge causes and checks |
| Other | same five questions, free-text cause |
| Why | 3: what you are pointing at, and the sentence |
| Safety | 4: verdict, plus anything extra for this van |
| Fix | 6: part, price, labour, fitted band, could go higher if |
| DIY | 7: verdict, and the reason |
| Brief | 8: the four blanks |
| Change | 9: the finding that would point elsewhere |
| Done | what to do next |

The Job page starts with a hidden-fields block: `ref`, `van`, `where`, `story`, `pdf`.
The six inputs that carry owner data point their default answer at one of those fields, so
a URL like `?van=2015+Jayco+Silverline` fills them. That is Tally's documented prefill
mechanism (hidden field plus default answer), not a hack. Two limits come with it: a file
upload cannot be prefilled, which is why the PDF travels as a link instead of an
attachment, and the fields stay editable, so a wrong answer can be fixed in place.

Nothing else is conditional: the branch jump is the only rule. The "what would settle it"
box is shown on every branch page rather than only when confidence is Unclear, because
Tally's show and hide actions are the one part of the API not worth guessing at blind. It
is optional, so skipping it costs a tab.

---

## Cause options

**12V branch** (tick one or two, then an optional override)

- Fuse, isolator or main earth – dead on 12V, fine on 240V
- One circuit only – fuse or wiring to that device
- A termination or cable under load – dims, warm, intermittent
- Battery at end of life – charges fast, dies, 4+ years old
- Charging from the car – DC-DC, ignition signal, cable
- Charging from solar – PV volts, shade, controller
- Charging from 240V – charger, lead, profile
- Monitor reads wrong – shunt bypassed or never synced
- Device error code – decode from `component-db.md`
- Inverter cuts out at high load – cable, fuse, voltage sag
- Water ingress or damaged / DIY wiring
- Lithium BMS shutdown – low temp, over-current, imbalance
- Something else – write it

**Fridge branch**

- 12V element failed
- 12V feed – fuse, D+ signal or tow pin
- Cooling unit – fails on every source
- Gas burner, jet or ignition
- Level or blocked ventilation
- Control board or thermistor
- 240V element or inlet
- Something else – write it

**Other branch**

Free text only.

---

## Checks (section 5)

**12V**

- Fuse and isolator continuity
- Voltage at the device, under load
- Voltage drop, positive side
- Voltage drop, earth side
- Wiggle test at each terminal and plug
- Heat check after 10 minutes under load
- Charger input volts with engine running
- Solar PV volts vs battery at the controller
- 240V charger output volts and amps at the battery
- BMS app event log

**Fridge**

- 12V fuse in the van panel
- Voltage at the fridge terminal block, engine running
- Test on gas
- Test on 240V
- Level the van and retest
- Vents clear, top and bottom
- D+ signal present with engine running
- Error code from the display

---

## Fix page (section 6)

- **Part** – from the branch list, or "no part, repair only"
- **Part price** – under $20 / $20–$100 / $100–$250 / $250–$500 / over $500 / no part
- **Labour** – under 30 min / 0.5–1 h / 1–1.5 h / 2–3 h / half day or more / n/a
- **Fitted band** – under $200 / $200–$400 / $400–$700 / $700–$1,000 / $1,000–$1,500 /
  over $1,500 / quote only
- **Exact band to print** – optional, when it differs from the rung
- **Could go higher if** – free text

Parts come from `triage/parts-prices.md`. If it is not in that list, it does not go in
the report with a number.

---

## Worked outputs

The two jobs from `triage/report-template.md`, run through the sheet.

**Fridge job (T-014, Bargara)**

| Page | Answer |
|---|---|
| Cause | 12V element failed + 12V feed (two ticks) |
| Override | "The 12V element, or the 12V feed to the fridge is not reaching it." |
| Confidence | Likely |
| Why | photo 3, measured volts at the terminal block |
| Safety | Safe with limits |
| Checks | 12V fuse / voltage at terminal block / test on gas |
| Part | Dometic 12V element 2890170521, $100–$250 |
| Labour | 1–1.5 h |
| Band | $200–$400, exact "$250–$450" |
| DIY | Licensed or mobile repairer |
| Change | if it also fails on gas, the cooling unit is suspect |

**12V job (tow plug)**

| Page | Answer |
|---|---|
| Cause | A termination or cable under load |
| Confidence | Likely |
| Why | photo 4, video at 0:14, voltage 10.2V at the fridge |
| Safety | Safe with limits |
| Checks | voltage at device under load / wiggle test / heat check |
| Part | 12-pin plug kit, $20–$100 |
| Labour | 0.5–1 h |
| Band | under $200, exact "$120–$180" |
| DIY | Licensed or mobile repairer |
| Change | if a re-pinned plug still will not cool, the element is next |

Both read back as the filled examples, which is the test that matters: if a sheet answer
does not survive the paste, the option is written badly.

---

## Deliberately not automated

Section 1 and the "why" sentence reference specific photos. They stay free text because
a template cannot see the van, and a report that sounds templated is the thing the $39 is
meant to avoid.

The guarantee, disclaimer and the three safety paragraphs are fixed text in the report
template. They are never a question, because a question invites a variation.
