# Parts and prices – supply only

The report says "likely part". This file turns that into a part number and a price band,
without guessing. It is a lookup table, not a judgement call: no AI, no estimates dressed
as facts.

**Three rules**

1. **Every price carries a date and a source.** A band you can defend beats a number you
   cannot. "Checked Dec 2026" ages honestly; a bare price does not.
2. **Supply only, never fitted.** The fitted band lives in the report's price line
   (part + labour). Mixing them is how a $99 element becomes a "quote" of $99.
3. **No part on a provisional diagnosis.** If the cause is "element or feed", price both,
   or price neither. A wrong part number costs more trust than a missing one.

**Report line**

```
Likely part: [name] · [OEM number] · typically [$X–$Y], supply only
Labour: [hours]
Price band: [$A–$B] fitted
Could go higher if: [...]
```

Under the price band, one line: *Part prices are indicative retail at [month]; supply only,
freight extra.*

---

## 1. Fridges – the rows that carry money

Prices are Australian retail unless marked. "Checked" is the date the listing was seen.

| Part | Fits | OEM number | Price seen | Where | Checked |
|---|---|---|---|---|---|
| Dometic 12V heater, 170W | RMD8501/8505/8551/8555, RML8555 | **2890170521** (supersedes 289081569 / 289081570) | No AU listing found. EU: £89.86 inc VAT; €82–€86 | swordcrowncaravans.com; mon-camping-car.com | 15 Dec 2026 |
| Dometic 240V heater, 250W | RMD 8xxx | Confirm from the model's parts list – 289081511 appears on RMD8555 listings but the rating needs checking | Not sourced in AU. Comparable: RMD10.5XS 250W element **$129** | everythingcaravans.com.au | 15 Dec 2026 |
| Dometic cooling unit | RMD8551 / RMD8555 | 2890384197 | **$1,599 – no longer available** | everythingcaravans.com.au | 15 Dec 2026 |
| Dometic main PCB | RMD8555 / RMDX | (see model's parts list) | **$399** | everythingcaravans.com.au | 15 Dec 2026 |
| Thetford 12V heater, 205W | N4141/4142/4145/4150/4170/4175, N4208, N3185 | **691125** (replaces 690875) | **$98.95** | caravanrepairspecialists.com.au | 15 Dec 2026 |
| Thetford 240V heater, 300W | Same range | **691193** (confirm listing) | **$99.00** | everythingcaravans.com.au | 15 Dec 2026 |
| Thetford thermistor cable | N4000 | **692341** | Not priced – dealer order | Thetford AU spare part list | 15 Dec 2026 |
| Thetford power board | N4000 | **692248** | Not priced – dealer order | Thetford AU spare part list | 15 Dec 2026 |
| Thetford burner assembly | N4000 | **690861** (N4208: 692396) | Not priced – licensed gas work | Thetford AU spare part list | 15 Dec 2026 |
| Thetford spark electrode | N4000 | **690840** | Not priced | Thetford AU spare part list | 15 Dec 2026 |
| Thetford gas valve | N4000 | **691195** | Not priced – licensed gas work | Thetford AU spare part list | 15 Dec 2026 |
| Engel thermal fuse, 12V | MT / DPLUG cords, MT45F | **12VFUSE** | **$12.50 RRP**, $11.99 street | engelaustralia.com.au; 12volt.com.au | 15 Dec 2026 |
| Engel DC cord with DPLUG | MT45F and MT series | **JCORD** | **$74.99** | 12volt.com.au | 15 Dec 2026 |
| Dometic CFX3 (45/55) | Compressor cooler | – | No user-serviceable parts sold retail. Warranty or replace | – | 15 Dec 2026 |

**What these numbers change in the advice**

- **RMD8555 is discontinued and its cooling unit is gone.** A failed cooling unit on an
  8-series Dometic is not a repair any more, it is a new fridge. Say that in section 6 and
  in section 9, because the price band goes from hundreds to thousands and the customer
  needs to hear it before they spend on a diagnosis. The successor is the RMD10.5XS / XP.
- **Both fridge elements are a fraction of a new fridge.** The Thetford 205W is $99 in
  Australia; the Dometic 170W is roughly double that (EU £90, no AU listing found), and
  often a backorder item. That is the argument for testing the element before replacing
  the fridge, with the caveat that freight and lead time can beat price on the day.
- **Engel's $12.50 fuse is the cheapest real fix in the whole file.** A dead MT45F with a
  blown thermal fuse in the plug looks identical to a dead compressor. Test continuity
  before anything else.

---

## 2. Charging, solar and inverters

No consumable parts on these beyond fuses and terminals, which is the point: a failed
Victron, Redarc, Renogy or iTechWorld unit is a swap, not a repair. So the report quotes a
unit price at the time, and this table stays mostly empty on purpose.

| Part | Fits | Number | Price seen | Where | Checked |
|---|---|---|---|---|---|
| MIDI / MR fuse | DC-DC output, inverter feed | – | Trade price – fill from your invoice | Your supplier | – |
| Blade fuse assortment | Fridge, DC-DC ignition, monitor | – | Trade price | Your supplier | – |
| Anderson plug, 50A | Tow charge, portable panels | – | Trade price | Your supplier | – |
| 12-pin plug, pin and housing kit | Fridge feed at the tow plug | – | Trade price | Your supplier | – |
| Crimp lugs, heatshrink, cable | All 12V work | – | Trade price | Your supplier | – |
| Replacement inverter / DC-DC / charger | Unit swap | Model-specific | Quote at time of job | Distributor | – |

**Why generic hardware has no band here:** your trade price and the retail price differ by
enough to mislead a customer, and the numbers move with copper. Quote the fitted band and
let the repairer own the hardware line. The one exception is when the part is the whole
story (a $12 Engel fuse, a $99 element), and those rows are above.

---

## 3. Water pumps and hot water (indicative)

No source checked yet &mdash; these are working indicative retail ranges so the builder
can price a fitted band. Replace each with your invoice price as water jobs come in.

| Part | Fits | Number | Price seen | Where | Checked |
|---|---|---|---|---|---|
| 12V water pump unit | Seaflo/Shurflo-type diaphragm pumps | – | **$140–$220 indicative** | – | Not sourced |
| Pump pressure switch | Pressure pumps | – | **$40–$70 indicative** | – | Not sourced |
| Hose and fitting kit (strainer, clamps, joins) | All water systems | – | **$25–$50 indicative** | – | Not sourced |
| Hot water element or thermostat | Suburban/Swift-type HWS (240V, licensed) | – | **$70–$130 indicative** | – | Not sourced |

---

## 4. The wider library (checked 18 Dec 2026)

Every part in the builder that isn't listed below has no sourced price yet. It prints
"quoted at the time" and the builder asks for a typed price. Don't fill one in from memory:
add a row here first. Prices came from retailer listings in search results, so open the page
before you rely on one for a big job.

| Part | Band in the builder | Seen at |
|---|---|---|
| 12V water pump | $140 to $220 (unchanged) | Bunnings (Shurflo 4009 pack $212.95), My Generator ($140 to $149), CaravanMods (Seaflo $139) |
| Mixer tap | $75 to $170 | A2Z Mart $73.50, Caravan RV Camping $129 to $169 |
| AGM battery, 100Ah | $200 to $470 | Jaycar $199 to $239, BCF $219.99, Wiltronics $269 to $429, Solar 4 RVs $471.27 |
| Lithium battery, 100Ah | $360 to $750 | MyDeal $359.25, BCF $449, Altronics $725, Bunnings $749.25 |
| DC-DC charger, 25A (Redarc BCDC1225D) | $400 to $680 | Kogan $398.88, Autocave $467.50, Award RV $549, AutoPro $543.20 to $679 |
| Power inlet, 15A | about $50 | BCF and Supercheap Auto $49.99 |
| Power inlet with safety switch | $180 to $220 | Campervan Builders $180, Award RV $219.95 |
| Truma UltraRapid element, 70020-00272 | about $399 | Everything Caravans |
| Suburban thermostat | about $133 | Everything Caravans |
| Suburban wall switch | $60 to $63 | Outback Equipment |
| Suburban anode | $18 to $30 | Award RV $18, CaravanMods $26.50, Jayco $30 |
| Hot water heater, whole unit (Truma UltraRapid) | $850 to $935 | My Generator $849 to $934 |
| Gas regulator kit, twin bottle | $115 to $200 | Plumber Supplies $113.44, Caravan RV Camping $139, Cass Brothers $173 to $201 |
| Cooktop thermocouple | $58 to $95 | Everything Caravans $57.50 to $94.50 |
| Gas alarm, 12V | $60 to $99 | My Generator, Caravan RV Camping, Suncoast Caravan Service |
| Roof air-conditioner, whole unit | $1,745 to $2,800 | Carac, My Generator, Everything Caravans, BCF |
| Brake magnet, 10 inch | $19 to $44 each | Couplemate $18.50 to $29.50, Supercheap Auto $43.99 |
| Brake shoes, 10 inch | about $29 a pair | Couplemate $28.95 |
| Complete brake assembly, 10 inch | $139 to $225 a wheel | Couplemate $139, Caravan RV Camping $225 |
| Brake drum, 10 inch | $149 to $193 each | Couplemate |
| Brake controller (Tow-Pro Elite) | $330 to $415 | AutoPro $329.99, Redarc $415 |
| Wheel bearing kit, LM or parallel | $25 to $80 a kit | Couplemate $25 to $78.50 |
| Wheel bearing kit, 2 to 3 tonne | $110 to $185 a kit | Couplemate |
| Breakaway kit | $70 to $140 | Vic Offroad $71.96, Couplemate $138.25 |
| Breakaway switch | about $20 | Couplemate $19.50 |
| Roof hatch, 400 x 400 mm | $299 to $399 | Caravan RV Camping, My Generator |
| Roof hatch, 600 mm or larger | $480 to $541 | Camec Four Seasons, several retailers |
| Awning slider catch / top bracket | about $45 / about $90 | Everything Caravans $44.95 / $89.90 |
| Toilet flush pump (Thetford) | about $81 | Bunnings marketplace $80.85 |
| Toilet sensor switch (C250) | about $120 | Parts360 $119.95 |
| Cassette tank (Thetford) | $205 to $240 | Award RV $205 to $239.95, Everything Caravans $239 |

Prices are for one item. The builder adds one part plus labour, so for jobs that need
several (brake magnets on both axles, two batteries), type your own price.

---

## 5. Keeping it true

- **Recheck quarterly**, or before any month where you write more than ten reports. Update
  the date, not the whole row.
- **Add what you actually paid.** After each job, put your invoice price and supplier in
  the row. After ten jobs your bands stop being retail research and become your own cost
  base, which is the version no competitor can copy.
- **Watch the discontinued list.** RMD8555: discontinued, cooling unit NLA. When a model
  goes, the advice changes from repair to replace, and that is worth knowing before the
  customer asks.
- **Lead time is part of the price.** In SEQ, a two-week backorder on a $99 element can
  make a $300 fridge job into a "buy a new fridge" conversation. If you cannot get it
  locally this week, say so in section 6.

---

## Sources

- Dometic 8-series operating manual (parts ordered through the dealer network; model and
  product number from the rating plate inside the fridge).
- Thetford N4000 Australian spare part list, May 2025 – thetford.com.
- Everything Caravans (Dometic and Thetford parts, AU retail).
- Caravan Repair Specialists (Thetford 691125, AU retail).
- Engel Australia and 12 Volt Warehouse (thermal fuse, DC cords).
- Sword Crown Caravans and Mon Camping-Car (EU retail, used only where no AU listing was
  found – marked as such).

**Not yet sourced:** Dometic CFX3 parts, Redarc and Enerdrive board-level spares, and any
AU retail price for the Dometic 170W 12V element. Those stay blank rather than guessed.
