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
| Dometic 12V heater, 170W | RMD8501/8505/8551/8555, RML8555 | **2890170521** (supersedes 289081569 / 289081570) | **$159** | everythingcaravans.com.au | 19 Dec 2026 |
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
  Australia; the Dometic 170W is $159, and often a backorder item. That is the argument for testing the element before replacing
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
| 12-pin flat trailer plug (other kinds in section 4) | Fridge feed at the tow plug | – | Trade price | Your supplier | – |
| Crimp lugs, heatshrink, cable | All 12V work | – | Trade price | Your supplier | – |
| Replacement inverter / DC-DC / charger | Unit swap | Model-specific | Quote at time of job | Distributor | – |

The averages for these parts are in section 4. Your trade price will be lower than retail.

---

## 3. Water pumps and hot water (indicative)

Sourced prices are in section 4. Replace each with your invoice price as water jobs come in.

| Part | Fits | Number | Price seen | Where | Checked |
|---|---|---|---|---|---|
| 12V water pump unit | Seaflo/Shurflo-type diaphragm pumps | – | See section 4 | – | 19 Dec 2026 |
| Pump pressure switch | Pressure pumps | – | See section 4 | – | 19 Dec 2026 |
| Water pipe repair parts (joiners, clamps, hose, pump strainer) | All water systems | – | **$25–$50 indicative** | – | Not sourced |
| Hot water element or thermostat | Suburban/Swift-type HWS (240V, licensed) | – | See section 4 | – | 19 Dec 2026 |

---

## 4. Every part in the builder (checked 19 Dec 2026)

This is the table behind the prices the site shows. They live in `PART_PRICES` in
`tools/report-assemble.js`; change both together.

**How it works**

- The owner named a brand we have a price for: the Pulse Check shows that brand's range.
- No brand, or one we have no price for: it shows the average and the usual range.
- The estimate and the repairer's quote slider use the whole range, so they aren't built
  on one number.
- Pulse Checks saved before 19 Dec 2026 keep the estimate they went out with.

The average is the plain average of the listings in the last column. Most come from the
public price lists of Award RV, Everything Caravans, Suncoast Caravan Service, Campervan
Builders and CaravanMods; the rest from retailer listings in search results, so open the
page before relying on one for a big job.

Brakes and bearings are for both wheels on one axle (Ben, 20 Dec 2026), so their average and
range are twice the listings beside them.

**Thin evidence, check these first:** the reversing valve price is an estimate with no listing. Compressor
fridge regas uses Ben's air-conditioner figures. edge moulding, changeover switch, 13-pin plug and
gas heater parts rest on one or two listings. Air-conditioner fan motors and soft starters
vary a lot by model, so confirm the model first. Coleman-Mach fan motors on Amazon are left
out because many are 115V, which is wrong for Australian vans. Window and hatch seals are Clark Rubber's price by the metre,
multiplied out. "Earlier working range" means no listing was found.

| Part | Average | Usual range | Listings |
|---|---|---|---|
| Fuse, terminal or plug kit | $12 | $5 to $20 | Award RV $5; Award RV $6.95; Award RV $8.95; Award RV $16.95; Campervan Builders $19.95 |
| 12-pin flat trailer plug | $31 | $25 to $40 | Everything Caravans $25; Supercheap $25; HardKorr $29.99; KT Cables $35; Repco $40 |
| 7-pin flat trailer plug | $23 | $15 to $40 | Bunnings $15.39; Repco $18; Supercheap $18.99; KT Cables $20; Repco $22; OEX metal $30; HardKorr $39.99 |
| 7-pin large round trailer plug | $23 | $17 to $35 | Supercheap $16.99; OEX metal $18; Supercheap metal $22.99; HardKorr $34.99 |
| 7-pin small round trailer plug | $22 | $15 to $32 | TAG $15; Supercheap $15.99; Supercheap metal $22.99; OEX $23; HardKorr $31.99 |
| 13-pin Euro trailer plug | $39 | $25 to $54 | Cheapest seen $25; MaxiPARTS $53.71 |
| Trailer plug with built-in 50A Anderson | $65 | $40 to $79 | Ark $40; Ark $62.30; Hulk $69; Hulk 12-pin $79 |
| Cable or Anderson plug | $25 | $5 to $65 | Award RV $5; Award RV $7; Award RV $12; Award RV $18; Everything Caravans $21; Award RV $24.95; Award RV $29.95; Everything Caravans $43; Everything Caravans $65 |
| DC-DC / solar / charger (unit) | $405 | $229 to $570 | Award RV $229; Outback $299; Campervan Builders $329; Everything Caravans $344; Award RV $330; Campervan Builders $380; Kogan $398.88; Everything Caravans $439.95; Suncoast Caravan Service $466; Everything Caravans $525; Award RV $549; Everything Caravans $570 |
| Inverter (unit) | $800 | $387 to $1250 | Campervan Builders $387.12; Award RV $411; Award RV $549; Campervan Builders $689; Award RV $699; Award RV $950; Suncoast Caravan Service $1049; My Generator $1209; Suncoast Caravan Service $1250 |
| Battery | $555 | $199 to $1199 | Jaycar $199; BCF $219.99; Award RV $249; Wiltronics $269; MyDeal $359.25; Award RV $395; Award RV $414.77; BCF $449; Award RV $629; Altronics $725; Bunnings $749.25; Award RV $779; Award RV $1100; Everything Caravans $1199 |
| Dometic 12V element, 170W | about $159 | one price | Everything Caravans $159 |
| Dometic main board or cooling unit | $320 | $198 to $469 | Everything Caravans $197.50; Everything Caravans $209; Everything Caravans $317.90; Everything Caravans $399; Everything Caravans $469 |
| Thetford 12V element, 205W | $99 | $98 to $99 | Suncoast Caravan Service $98; Caravan Repair Specialists $98.95 |
| Thetford 240V element, 300W | about $99 | one price | Everything Caravans $99; Everything Caravans $99 |
| Thetford thermistor or power board | $135 | $51 to $174 | Everything Caravans $51; Everything Caravans $153; Everything Caravans $169; Everything Caravans $174 |
| Engel thermal fuse or DC cord | $47 | $13 to $87 | Everything Caravans $12.70; Engel $12.50; 12 Volt $74.99; Everything Caravans $86.70 |
| 12V water pump unit | $150 | $119 to $199 | Award RV $119; Award RV $129; Everything Caravans $129; Suncoast Caravan Service $139; CaravanMods $139.86; Everything Caravans $146.50; Award RV $179; Award RV $199 |
| Pump pressure switch | $55 | $40 to $70 | Award RV $39.95; Everything Caravans $55.50; Award RV $69.95 |
| Water pipe repair parts (joiners, clamps, hose, pump strainer) | $31 | $17 to $50 | Award RV $16.95; Earlier working range $25; Earlier working range $50 |
| Hot water element or thermostat (licensed work) | $95 | $55 to $133 | Award RV $55; Everything Caravans $58.90; Everything Caravans $69.90; Suncoast Caravan Service $73.95; Everything Caravans $94.45; Everything Caravans $104.95; Everything Caravans $119; Everything Caravans $129; Everything Caravans $133 |
| Main battery fuse or breaker | $23 | $7 to $52 | Award RV $6.95; Award RV $8.95; Award RV $12.95; Award RV $16.95; Campervan Builders $19.95; Award RV $29.95; Campervan Builders $39.95; Everything Caravans $52 |
| Battery isolator switch | $60 | $45 to $70 | Award RV $44.95; Award RV $59.95; Award RV $69.95 |
| Anderson plug, 50A | $15 | $5 to $25 | Award RV $5; Award RV $7; Everything Caravans $13.50; Narva $15; Everything Caravans $17.90; Narva $18; Award RV $21.95; Award RV $24.95 |
| AGM battery, 100Ah | $330 | $199 to $471 | Jaycar $199; BCF $219.99; Jaycar $239; Wiltronics $269; Award RV $395; Award RV $414.77; Wiltronics $429; Solar 4 RVs $471.27 |
| Lithium battery, 100Ah | $745 | $249 to $1199 | Award RV $249; MyDeal $359.25; BCF $449; Campervan Builders $548.35; Altronics $725; Bunnings $749.25; Award RV $779; Campervan Builders $899; Award RV $1100; Everything Caravans $1149; Everything Caravans $1199 |
| DC-DC charger, 25A (Redarc BCDC1225D or similar) | $530 | $399 to $679 | Kogan $398.88; Autocave $467.50; AutoPro $543.20; Award RV $549; AutoPro $679 |
| Solar controller | $155 | $80 to $309 | Award RV $80; Award RV $89.95; MyDeal $93.59; Campervan Builders $104.94; Award RV $110; Award RV $119.95; Outback $139; Campervan Builders $143.06; Award RV $175; Everything Caravans $179; Campervan Builders $206.64; Campervan Builders $279; Suncoast Caravan Service $309 |
| Solar panel | $240 | $99 to $360 | Award RV $99; Award RV $130; Everything Caravans $179; Everything Caravans $199; Everything Caravans $225; Award RV $249; Suncoast Caravan Service $270; Award RV $279; Award RV $289; Campervan Builders $341; Award RV $360 |
| 240V battery charger | $315 | $118 to $689 | Everything Caravans $118.32; Award RV $179; Award RV $239; Award RV $299; Suncoast Caravan Service $359; Campervan Builders $688.85 |
| 12V control panel or board | $320 | $70 to $865 | Award RV $70; Award RV $79.95; Award RV $89.95; Award RV $249.95; Batteries Direct $563; Everything Caravans $865 |
| LED light fitting | $49 | $29 to $85 | Campervan Builders $28.95; Award RV $35; Everything Caravans $39.90; Award RV $44.95; Award RV $59; Everything Caravans $85 |
| Safety switch or circuit breaker | $39 | $35 to $43 | eBay Caboolture $34.69; Bunnings $43.11 |
| Power inlet, 15A | about $50 | one price | BCF $49.99; Supercheap Auto $49.99 |
| Power inlet with built-in safety switch, 15A | $175 | $129 to $220 | Award RV $129; Everything Caravans $135; Campervan Builders $180; Award RV $199; Award RV $219.95 |
| Power point | $25 | $16 to $39 | Award RV $16; Award RV $18; Everything Caravans $19; Bunnings $19.28; Suncoast Caravan Service $24; Award RV $29.95; Award RV $34.95; Award RV $39 |
| Power lead, 15A | $60 | $44 to $76 | Award RV $44; Award RV $59; Award RV $76 |
| Inverter and mains changeover switch | about $525 | one price | Solar 4 RVs $524.70 |
| Fridge thermocouple or flame sensor | $110 | $99 to $134 | Everything Caravans $99; Everything Caravans $104; Everything Caravans $112; Everything Caravans $112.50; Everything Caravans $134 |
| Fridge igniter or electrode | $46 | $23 to $65 | Everything Caravans $22.50; Everything Caravans $39.90; Everything Caravans $49; Everything Caravans $49.90; Everything Caravans $50.50; Everything Caravans $65 |
| Fridge gas jet | $50 | $45 to $59 | Everything Caravans $44.95; Everything Caravans $49.50; Everything Caravans $58.95 |
| Fridge vent fan kit | $60 | $40 to $87 | Everything Caravans $39.90; Everything Caravans $43; Award RV $47; Everything Caravans $58.95; Everything Caravans $61.50; Award RV $69; Everything Caravans $78.95; Everything Caravans $87 |
| Fridge door seal | $65 | $35 to $125 | Everything Caravans $34.95; Suncoast Caravan Service $39.95; Everything Caravans $43.50; Everything Caravans $46.95; Everything Caravans $59; Everything Caravans $84; Everything Caravans $84.50; Everything Caravans $85.50; Everything Caravans $125 |
| Fridge door latch or hinge | $41 | $16 to $73 | Suncoast Caravan Service $15.95; Everything Caravans $22.50; Everything Caravans $29; Everything Caravans $39.90; Everything Caravans $67.50; Suncoast Caravan Service $72.95 |
| Fridge temperature sensor | $49 | $27 to $69 | Everything Caravans $27; Everything Caravans $36; Everything Caravans $43; Everything Caravans $51; Everything Caravans $55.90; Everything Caravans $58.95; Everything Caravans $68.95 |
| Compressor fridge control board | $320 | $97 to $429 | Everything Caravans $97; Everything Caravans $317.90; Everything Caravans $338; Everything Caravans $355; Camping Australia $395; Everything Caravans $429 |
| Fridge (whole unit) | $1740 | $799 to $2899 | Everything Caravans $799; Award RV $899.95; Everything Caravans $1037; Award RV $1149.95; Award RV $1399.95; Everything Caravans $1495; Award RV $1580; Everything Caravans $1630; Award RV $1950; Everything Caravans $2398.95; Award RV $2639; Everything Caravans $2740; Everything Caravans $2899 |
| Tank level sender or gauge | $75 | $45 to $145 | Award RV $44.95; Award RV $49.95; Award RV $59.95; Award RV $62; Award RV $69.95; Everything Caravans $72.50; Everything Caravans $86.50; Everything Caravans $98; Suncoast Caravan Service $145 |
| Fresh or grey water tank | $150 | $84 to $330 | Everything Caravans $84; Award RV $85; Award RV $119; Everything Caravans $129; Award RV $139.95; Everything Caravans $144.50; Award RV $149.95; Award RV $169.95; Award RV $329.95 |
| Mixer tap | $100 | $45 to $169 | Award RV $45; A2Z Mart $73.50; Award RV $75; Award RV $76.95; Award RV $99; Caravan RV Camping $129; Award RV $135; Caravan RV Camping $169 |
| Mains water inlet with non-return valve | $75 | $47 to $99 | Award RV $47; Award RV $59.95; Suncoast Caravan Service $89.95; Everything Caravans $98.50 |
| Mains water pressure limiter | $65 | $53 to $80 | Award RV $53; Suncoast Caravan Service $54; Award RV $59.95; CaravanMods $62.34; Award RV $65; Everything Caravans $73.46; Suncoast Caravan Service $73.50; Suncoast Caravan Service $79.95 |
| Water filter cartridge | $48 | $18 to $139 | Award RV $18; Award RV $22; Award RV $28; Award RV $36.95; Award RV $42; Award RV $139 |
| Drain trap and hose | $37 | $19 to $50 | Suncoast Caravan Service $18.50; Suncoast Caravan Service $22; Award RV $44.95; Award RV $49.95; CaravanMods $49.99 |
| Truma UltraRapid element, 240V 1415W | $385 | $370 to $399 | Suncoast Caravan Service $370; Everything Caravans $399 |
| Suburban hot water thermostat | $125 | $119 to $133 | Everything Caravans $119; Everything Caravans $133 |
| Hot water igniter or flame sensor | $85 | $16 to $177 | Everything Caravans $15.90; Suncoast Caravan Service $69; Everything Caravans $72; Everything Caravans $88.50; Everything Caravans $99; Everything Caravans $177 |
| Hot water control board | $395 | $290 to $499 | Everything Caravans $289.95; Everything Caravans $335.61; Everything Caravans $359; Everything Caravans $486.99; Everything Caravans $499 |
| Suburban hot water wall switch | $60 | $60 to $63 | Outback $60; Outback $63 |
| Hot water pressure relief valve | $95 | $20 to $150 | Award RV $19.95; Everything Caravans $64.45; Everything Caravans $84.50; Everything Caravans $89; Suncoast Caravan Service $147.95; Everything Caravans $149.90 |
| Suburban hot water anode | $25 | $18 to $30 | Award RV $18; Award RV $26; CaravanMods $26.50; Jayco $30 |
| Hot water heater, gas and 240V (whole unit) | $925 | $849 to $999 | My Generator $849; My Generator $934; Suncoast Caravan Service $999 |
| Gas regulator kit, twin bottle | $155 | $113 to $201 | Plumber Supplies $113.44; Caravan RV Camping $139; Cass Brothers $173; Cass Brothers $201 |
| Gas bottle hose (pigtail) | $29 | $23 to $39 | Everything Caravans $22.50; Suncoast Caravan Service $23.95; Everything Caravans $27; Suncoast Caravan Service $27.95; Everything Caravans $29; Award RV $29.95; Award RV $34.95; Everything Caravans $39 |
| Gas hose or fitting | $37 | $22 to $55 | Suncoast Caravan Service $21.95; Everything Caravans $29.90; Suncoast Caravan Service $31.95; Award RV $39; Suncoast Caravan Service $44.95; Award RV $55 |
| Cooktop gas tap | $150 | $99 to $223 | Everything Caravans $99; Everything Caravans $133.90; Everything Caravans $223.34 |
| Outdoor gas outlet | $45 | $30 to $80 | Everything Caravans $29.90; Award RV $30.95; Award RV $39.95; Award RV $79.95 |
| Cooktop, oven or grill thermocouple | $65 | $39 to $90 | Everything Caravans $38.50; Everything Caravans $41.50; Everything Caravans $57.50; Everything Caravans $61.50; Everything Caravans $78.50; Everything Caravans $82.50; Everything Caravans $89; Everything Caravans $89.90 |
| Cooktop spark igniter | $75 | $32 to $131 | Everything Caravans $31.50; Everything Caravans $49.50; Everything Caravans $54.50; Everything Caravans $64; Everything Caravans $75.95; Everything Caravans $87.50; Everything Caravans $92; Everything Caravans $130.50 |
| Cooktop burner or cap | $85 | $59 to $119 | Everything Caravans $59; Everything Caravans $80.21; Everything Caravans $85; Everything Caravans $89.90; Everything Caravans $119 |
| Cooktop or oven (whole unit) | $790 | $390 to $1599 | Suncoast Caravan Service $390; Suncoast Caravan Service $445; Suncoast Caravan Service $465; Award RV $514; Award RV $599; Suncoast Caravan Service $649; Award RV $820; Award RV $1179; Everything Caravans $1259; Award RV $1599 |
| Gas alarm, 12V | $65 | $35 to $99 | Award RV $35; My Generator $60; Suncoast $99 |
| Carbon monoxide alarm | $55 | $40 to $95 | Everything Caravans $39.50; Suncoast Caravan Service $39.95; Award RV $48; Suncoast Caravan Service $95 |
| Diesel heater service kit | $70 | $57 to $109 | eBay $56.59; Everything Caravans $56.89; eBay $61.96; Everything Caravans $109 |
| Diesel heater glow plug | $80 | $37 to $169 | Everything Caravans $36.75; Everything Caravans $58; Bunnings $59.90; Everything Caravans $168.95 |
| Diesel heater fuel pump | $185 | $58 to $451 | Everything Caravans $58; Bunnings $89.90; Everything Caravans $148.95; Everything Caravans $450.79 |
| Gas heater igniter, fan or sensor | $265 | $177 to $351 | Everything Caravans $177; Everything Caravans $351.49 |
| Air-conditioner filters | $38 | $19 to $94 | Everything Caravans $18.95; Suncoast Caravan Service $20.50; Everything Caravans $27.85; Everything Caravans $29.45; Everything Caravans $34.98; Everything Caravans $39; Everything Caravans $93.90 |
| Air-conditioner capacitor | $50 | $29 to $105 | Everything Caravans $28.95; Everything Caravans $34.95; Everything Caravans $42.50; Everything Caravans $43.95; Everything Caravans $49.90; Raptor $54.03; Everything Caravans $55; Everything Caravans $105 |
| Air-conditioner control board | $370 | $295 to $526 | Everything Caravans $295; Everything Caravans $299; Everything Caravans $353; Everything Caravans $526.46 |
| Air-conditioner remote | $115 | $58 to $199 | Everything Caravans $57.50; Everything Caravans $59.90; Award RV $69.95; Everything Caravans $135; Suncoast Caravan Service $159; Suncoast Caravan Service $199 |
| Air-conditioner temperature sensor | $95 | $62 to $129 | Everything Caravans $62; Everything Caravans $129 |
| Air-conditioner fan motor | $360 | $158 to $661 | The Caravan Shop $158; Everything Caravans $298.95; Caravans Plus $315; Caravans Plus $347.35; Caravans Plus $370; Furrion $661 |
| Air-conditioner roof seal | $105 | $85 to $128 | Everything Caravans $84.50; Everything Caravans $128 |
| Air-conditioner soft starter | $405 | $135 to $680 | Caravan RV Camping $135; eBay $299; eBay $328.57; eBay $350; Everything Caravans $635; Air Repairs $680 |
| Find and repair the refrigerant leak, then regas | $400 | $200 to $600, plus labour | Ben, 20 Dec 2026: regas $200 to $600. Each repairer adds their own labour for finding and fixing the leak |
| Replace the reversing valve, then regas | $550 | $300 to $800, plus labour | Estimate, no listing found: the regas above plus $100 to $200 for a valve |
| Roof air-conditioner (whole unit) | $2155 | $1615 to $2800 | Award RV $1615; Carac $1745; Award RV $1899.95; Award RV $1999; Everything Caravans $2249; Award RV $2299.95; Award RV $2629; BCF $2800 |
| Brake magnets, both wheels, 10 inch | $60 | $38 to $88 | Couplemate $18.50; Couplemate $29.50; Award RV $29.95; Supercheap Auto $43.99 |
| Brake shoes, both wheels, 10 inch | about $58 | one price | Couplemate $28.95 |
| Complete brake assemblies, both wheels, 10 inch | $360 | $278 to $450 | Couplemate $139; Caravan RV Camping $225 |
| Brake drums, both wheels, 10 inch | $340 | $298 to $386 | Couplemate $149; Couplemate $193 |
| Brake controller (Redarc Tow-Pro Elite) | $370 | $330 to $415 | AutoPro $329.99; Redarc $415 |
| Wheel bearing kits, both wheels, LM or parallel | $86 | $50 to $158 | Award RV $24.95; Couplemate $25; Couplemate $78.50 |
| Wheel bearing kits, both wheels, 2 to 3 tonne | $300 | $220 to $370 | Couplemate $110; Couplemate $185 |
| Handbrake cable or lever | $60 | $34 to $87 | Couplemate $34.30; Couplemate $42.50; Everything Caravans $49; Everything Caravans $54.35; Everything Caravans $79.90; Everything Caravans $85; Everything Caravans $86.50 |
| Breakaway kit with battery and switch | $105 | $72 to $138 | Vic Offroad $71.96; Couplemate $138.25 |
| Breakaway switch | about $20 | one price | Couplemate $19.50 |
| Tail, brake or indicator light | $48 | $27 to $85 | Award RV $26.95; Award RV $37.95; Award RV $39.95; Everything Caravans $46; Award RV $54.95; Award RV $84.95 |
| Tyre | $230 | $105 to $350 | Tyre shops $104.50; Tyre shops $179; Tyre shops $187; Tyre shops $211; Tyre shops $213; Tyre shops $268; Tyre shops $329.99; Tyre shops $349.99 |
| Leaf or coil spring | $90 | $70 to $116 | Couplemate $69.50; Couplemate $115.50 |
| Suspension bushes and shackles | $41 | $38 to $44 | Couplemate $38; Couplemate $43.50 |
| Shock absorber | $160 | $135 to $190 | Suncoast Caravan Service $135; Couplemate $140; Couplemate $185; Suncoast Caravan Service $190 |
| Tow coupling | $305 | $100 to $499 | Everything Caravans $99.90; Everything Caravans $165; Award RV $179.95; Award RV $249; Award RV $295; Award RV $469; Everything Caravans $475; Suncoast Caravan Service $499 |
| Jockey wheel or clamp | $115 | $27 to $239 | Award RV $26.95; Everything Caravans $59.95; Award RV $64.95; Everything Caravans $84.95; Award RV $109.95; Award RV $149.95; Award RV $179.95; Everything Caravans $239 |
| Stabiliser leg | $130 | $79 to $195 | Everything Caravans $79; Suncoast Caravan Service $92; Award RV $99; Suncoast Caravan Service $110; Award RV $129.95; Everything Caravans $144; Everything Caravans $155; Award RV $169; Award RV $194.95 |
| Caravan sealant, to reseal the joint | $25 | $19 to $38 | Everything Caravans $18.90; Everything Caravans $18.95; Everything Caravans $37.50 |
| Roof hatch seal | $25 | $13 to $38 | Clark Rubber $13; Clark Rubber $37.90 |
| Roof hatch, 400 x 400 mm | $350 | $299 to $399 | Caravan RV Camping $299; My Generator $399 |
| Roof hatch, 600 mm or larger | $510 | $480 to $541 | Camec shops $480; Camec shops $541 |
| Roof hatch fan | $50 | $28 to $129 | Suncoast Caravan Service $27.95; Suncoast Caravan Service $29.95; Everything Caravans $31.50; Award RV $39; Everything Caravans $129 |
| Window seal | $70 | $34 to $100 | Clark Rubber $34; Clark Rubber $75.80; My Generator $100 |
| Window (whole unit) | $275 | $165 to $512 | Award RV $165; Award RV $199; Everything Caravans $199.50; Award RV $225; Everything Caravans $245; Award RV $265; Everything Caravans $299; Award RV $349.95; Everything Caravans $512 |
| Window winder, stay or catch | $55 | $17 to $109 | Suncoast Caravan Service $16.50; Everything Caravans $28.90; Suncoast Caravan Service $31.95; Everything Caravans $42; Everything Caravans $66; Everything Caravans $94.95; Everything Caravans $109 |
| Edge moulding and screws | about $18 | one price | The Caravan Shop $18 |
| Wall, roof or floor panel | $155 | $149 to $165 | Sunrise $149; Sunrise $165 |
| Door or boot seal | $35 | $25 to $43 | Suncoast Caravan Service $25; Everything Caravans $37.85; Clark Rubber $42.50 |
| Dust-proof or pressure vent | $415 | $46 to $759 | Everything Caravans $46; Award RV $49; Everything Caravans $58; Award RV $599; Everything Caravans $689; Award RV $699; Everything Caravans $759 |
| Entry door lock | $140 | $99 to $225 | Everything Caravans $98.50; Award RV $119.95; Suncoast Caravan Service $126.95; Roadtech $129; Award RV $129.95; Everything Caravans $154; My Generator $225 |
| Boot or roof latch | $28 | $12 to $45 | Suncoast Caravan Service $11.95; Campervan Builders $14.95; Suncoast Caravan Service $25; Award RV $31.95; Everything Caravans $36.90; Campervan Builders $45 |
| Door hinge | $13 | $4 to $20 | Suncoast Caravan Service $3.50; Everything Caravans $11.25; Award RV $17.95; Award RV $19.95 |
| Screen door or mesh | $55 | $16 to $108 | Award RV $16; Everything Caravans $47.50; eBay $108.40 |
| Blind or flyscreen | $145 | $79 to $212 | Everything Caravans $79; Everything Caravans $109; Everything Caravans $133; Everything Caravans $155; Award RV $179; Everything Caravans $211.72 |
| Awning fabric | $415 | $255 to $531 | Award RV $255; Award RV $359; Award RV $375; Award RV $400; Award RV $404; Award RV $475; Award RV $503; Award RV $531 |
| Awning track or rope | $44 | $25 to $60 | Award RV $24.95; CaravanMods $27.99; Everything Caravans $49.50; CaravanMods $57.99; Everything Caravans $60 |
| Awning arm or strut | $75 | $46 to $188 | Suncoast Caravan Service $46; Everything Caravans $52; Award RV $55; Everything Caravans $59.90; Award RV $65; Everything Caravans $67.50; Everything Caravans $188 |
| Awning roller spring | $265 | $191 to $389 | Jayco $191.44; Everything Caravans $199.90; Everything Caravans $244; Award RV $302.95; Everything Caravans $389 |
| Awning slider catch (Dometic 8300 to 9000) | about $45 | one price | Everything Caravans $44.95 |
| Awning top bracket (Dometic 8300 to 8700) | about $90 | one price | Everything Caravans $89.90 |
| Electric awning motor or switch | $255 | $90 to $419 | Everything Caravans $89.85; Jayco $217.82; Jayco $289; Everything Caravans $419 |
| Awning winding handle or gearbox | $165 | $125 to $209 | Caravan RV Camping (Fiamma handle) $125; eBay (Fiamma F45 winch) $208.90 |
| Awning roller tube | $1,045 | $739 to $1,210 | Dyers Online (US, tube only) $739; Off Grid Touring (Carefree, listed as fitted) $1,180; $1,210. Rough: no Australian supply-only price found |
| Awning rafter or anti-flap kit | $150 | $55 to $275 | My Generator (rafter) $55; $80; Bunnings (kit) $198.95; My Generator (kit) $275 |
| Annex or awning pole | $28 | $18 to $35 | Bunnings $18.04; Jayco $28.24; CaravanMods $29.95; Freddy's $34.90 |
| Canvas repair or new zip, sewn by a canvas shop | $165 | $120 to $220 | What people on forums paid: $120; $150; $220. Rough |
| Annex wall kit | $1,635 a set | $1,570 to $1,729 | Caravan RV Camping $1,570; $1,600; $1,729; My Generator $1,640 |
| Draught skirt | $220 | $124 to $329 | eBay $123.88; My Generator $200; Jayco $329 |
| Entry step | $270 | $76 to $480 | Suncoast Caravan Service $76; CaravanMods $77.86; Suncoast Caravan Service $87; Campervan Builders $190; Everything Caravans $319.95; Bunnings $365; My Generator $371; Campervan Builders $450; Outback $479.99 |
| Gas strut or lifter | $44 | $27 to $80 | Award RV $26.95; Award RV $29.95; Suncoast Caravan Service $36; Everything Caravans $41.50; Suncoast Caravan Service $45; Everything Caravans $49.90; Everything Caravans $79.90 |
| Screws, brackets and fixings | $21 | $7 to $49 | Everything Caravans $6.50; Award RV $9.95; Everything Caravans $17.73; Everything Caravans $48.95 |
| Cassette lip seal | $30 | $27 to $35 | Suncoast Caravan Service $26.50; Everything Caravans $27.50; Suncoast Caravan Service $28.95; Suncoast Caravan Service $32.95; Award RV $34.95 |
| Cassette blade or handle | $35 | $22 to $84 | Everything Caravans $22; Suncoast Caravan Service $22.95; Suncoast Caravan Service $23.95; Award RV $24.95; Everything Caravans $30.50; Award RV $31.95; Award RV $37.95; Suncoast Caravan Service $84 |
| Toilet flush pump (Thetford) | $80 | $80 to $81 | Award RV $79.95; Bunnings $80.85 |
| Toilet sensor switch (Thetford C250) | $85 | $54 to $120 | Everything Caravans $54; Parts360 $119.95 |
| Toilet control panel | $80 | $50 to $105 | Everything Caravans $49.90; Everything Caravans $84; Award RV $89.95; Award RV $104.95 |
| Toilet water valve | $100 | $69 to $195 | Suncoast Caravan Service $69; Everything Caravans $69.90; Everything Caravans $69.95; Suncoast Caravan Service $195 |
| Cassette tank (Thetford) | $230 | $205 to $240 | Award RV $205; Everything Caravans $239; Award RV $239.95 |
| Macerator or black tank valve | $140 | $64 to $279 | Everything Caravans $64; Award RV $99; Freshway $115; Award RV $279 |
| Toilet (whole unit) | $705 | $599 to $799 | Award RV $599; Award RV $629; Award RV $799; Award RV $799 |
| TV antenna or booster | $210 | $42 to $349 | Everything Caravans $42.45; Campervan Builders $81.90; Award RV $199.95; Award RV $260; Everything Caravans $275; Suncoast Caravan Service $279; Award RV $349 |
| 12V fan | $90 | $39 to $149 | Award RV $39; Award RV $45; Suncoast Caravan Service $90; Campervan Builders $105; Campervan Builders $115; Award RV $149 |
| USB or 12V outlet | $34 | $9 to $55 | Award RV $9; Award RV $21; Everything Caravans $25.90; Award RV $30; Award RV $39.95; Campervan Builders $41.99; Award RV $49.95; Suncoast Caravan Service $54.95 |
| Stereo or speakers | $105 | $30 to $300 | Award RV $30; Award RV $35; Award RV $45; My Generator $119; BCF $299.99 |
| Reversing camera or cable | $230 | $134 to $399 | Everything Caravans $133.50; Everything Caravans $144; CaravanMods $160; Award RV $225; Award RV $270; Award RV $289.95; Award RV $399 |
| Smoke alarm | $29 | $20 to $39 | Award RV $19.95; Suncoast Caravan Service $39 |
| Washing machine pump or hose | $110 | $80 to $147 | Bunnings $79.95; Everything Caravans $96.95; Everything Caravans $146.95 |
| Microwave | $245 | $180 to $350 | Award RV $179.95; Award RV $219; Award RV $239.95; Award RV $239.95; Award RV $249; Award RV $349.95 |
| Rangehood fan or switch | $44 | $14 to $84 | Suncoast Caravan Service $13.95; Everything Caravans $33.50; Everything Caravans $39; Everything Caravans $48.50; Everything Caravans $83.50 |
| Tank, battery or tyre monitor | $155 | $45 to $239 | Award RV $44.95; Award RV $69.95; Everything Caravans $122; Award RV $149; Campervan Builders $179; Award RV $208; Award RV $229; Everything Caravans $239 |

Prices are for one item unless the builder says otherwise (each, a pair, a kit). The
builder adds one part plus labour, so for jobs that need several (brake magnets on both
axles, two batteries), type your own price.

**Brand prices**

| Part | Brand ranges |
|---|---|
| 12-pin flat trailer plug | Narva $25 to $40; Hardkorr $30 |
| 7-pin flat trailer plug | Narva $15 to $22; Oex $18 to $30; Hardkorr $40 |
| 7-pin large round trailer plug | Oex $18; Hardkorr $35 |
| 7-pin small round trailer plug | Oex $23; Hardkorr $32 |
| Trailer plug with built-in 50A Anderson | Hulk $69 to $79 |
| DC-DC / solar / charger (unit) | Victron $229 to $516; Redarc $399 to $679; Renogy $279 to $347; Enerdrive $466 to $570; Bmpro $440 to $525; Projecta $239 to $299 |
| Inverter (unit) | Victron $950 to $1300; Projecta $411 to $699; Enerdrive $1049 to $1649; Renogy $387 to $979; Bmpro $1250 to $1450 |
| Battery | Century $415 to $629; Victron $395 to $1100; Renogy $548 to $899; Enerdrive $1349; Bmpro $1199; Solar King $779 to $849 |
| 12V water pump unit | Shurflo $129 to $189; Seaflo $139 to $147; Flojet $179 to $199 |
| Pump pressure switch | Shurflo $40 to $70 |
| Hot water element or thermostat (licensed work) | Suburban $55 to $133; Swift $59 to $129; Atwood $68 to $105; Truma $370 to $399 |
| Main battery fuse or breaker | Victron $7 to $20; Blue Sea $30 |
| Battery isolator switch | Narva $45; Blue Sea $60; Victron $70 |
| AGM battery, 100Ah | Century $415 to $629; Victron $395 |
| Lithium battery, 100Ah | Renogy $548 to $899; Victron $1100; Enerdrive $1349; Bmpro $1199; Solar King $779 to $849 |
| DC-DC charger, 25A (Redarc BCDC1225D or similar) | Redarc $399 to $679; Victron $229 to $380; Projecta $239 to $299; Renogy $279 to $329; Enerdrive $466 to $570; Bmpro $440 to $525 |
| Solar controller | Victron $80 to $207; Renogy $279 to $297; Enerdrive $309; Solar King $90 to $120; Topray $90 to $104 |
| Solar panel | Victron $249 to $254; Exotronic $279 to $360; Enerdrive $135 to $270; Renogy $341; Camec $99; Topray $130; Solar King $199 to $225 |
| 240V battery charger | Projecta $239 to $299; Enerdrive $359 to $689; Oricom $179 |
| 12V control panel or board | Bmpro $563 to $886; Narva $250 |
| LED light fitting | Narva $45 to $85; Supex $31 to $40 |
| Power inlet with built-in safety switch, 15A | Cms $129 to $135 |
| Power point | Cms $24 to $50; Clipsal $43 to $120; Hpm $19 |
| Inverter and mains changeover switch | Victron $525 |
| Fridge thermocouple or flame sensor | Dometic $99 to $134; Electrolux $99 to $134; Thetford $40 |
| Fridge igniter or electrode | Dometic $23 to $51; Electrolux $23 to $51; Thetford $40 to $65 |
| Fridge gas jet | Dometic $45 to $59; Electrolux $45 to $59 |
| Fridge vent fan kit | Dometic $40 to $62; Valterra $43 to $79 |
| Fridge door seal | Dometic $40 to $125; Electrolux $40 to $59; Waeco $84 to $86; Freucamp $35 to $47 |
| Fridge door latch or hinge | Dometic $23 to $73; Electrolux $23 to $40; Thetford $16 to $99 |
| Fridge temperature sensor | Dometic $36 to $56; Waeco $43; Thetford $51; Engel $27; Evakool $59 to $69 |
| Compressor fridge control board | Dometic $97 to $429; Waeco $105 to $429; Nova Kool $338 |
| Fridge (whole unit) | Dometic $2899 to $3399; Thetford $2639 to $2740; Vitrifrigo $900 to $1782; Bushman $1400 to $1495; Freucamp $799 to $1950; Evakool $2399 |
| Tank level sender or gauge | Bmpro $62 to $87; Topargee $98 to $145; Redarc $149; Rv Electronics $45 to $115 |
| Fresh or grey water tank | Camec $85 to $145; Jayco $150 |
| Mixer tap | Camec $45 to $190 |
| Mains water inlet with non-return valve | Jayco $90 to $105; Seaflo $60 |
| Mains water pressure limiter | Shurflo $53 to $80; Seaflo $60; Jayco $62 |
| Water filter cartridge | Best $139 to $155 |
| Hot water igniter or flame sensor | Suburban $69 to $72; Swift $16 to $89; Atwood $99; Truma $177 |
| Hot water control board | Suburban $359 to $499; Atwood $290; Truma $336 to $487 |
| Hot water pressure relief valve | Suburban $148 to $150; Swift $85; Truma $89; Girard $20; Duoetto $64 |
| Hot water heater, gas and 240V (whole unit) | Truma $849 to $934; Suburban $999 |
| Cooktop gas tap | Swift $99; Thetford $134; Dometic $223; Smev $223 |
| Cooktop, oven or grill thermocouple | Swift $39 to $42; Thetford $58 to $83; Dometic $62 to $90; Smev $89 to $90 |
| Cooktop spark igniter | Swift $32 to $88; Thetford $50 to $131; Dometic $64 to $139; Smev $64 to $125 |
| Cooktop burner or cap | Dometic $59 to $90; Smev $59 to $90; Thetford $80 to $122 |
| Cooktop or oven (whole unit) | Thetford $390 to $1450; Dometic $465 to $1599; Smev $599; Swift $1179 to $1797; Nce $399 |
| Carbon monoxide alarm | Quell $40 to $95 |
| Diesel heater service kit | Eberspacher $57 to $109; Webasto $57 |
| Diesel heater glow plug | Webasto $37; Autoterm $169 |
| Diesel heater fuel pump | Autoterm $149; Eberspacher $58 to $451 |
| Gas heater igniter, fan or sensor | Truma $177 to $351 |
| Air-conditioner filters | Dometic $19 to $53; Coleman $28 to $39; Truma $94 to $129 |
| Air-conditioner capacitor | Dometic $29 to $50; Aircommand $29 to $35; Furrion $18 to $55; Coleman $105 |
| Air-conditioner control board | Dometic $299 to $353; Furrion $295; Truma $526 to $1099 |
| Air-conditioner remote | Dometic $58 to $135; Truma $159 to $279 |
| Air-conditioner temperature sensor | Dometic $62; Truma $129 |
| Air-conditioner fan motor | Dometic $158 to $370; Aircommand $299 to $315; Ibis $299 to $315; Furrion $661 |
| Air-conditioner roof seal | Dometic $85; Truma $128 |
| Air-conditioner soft starter | Dometic $135; Coleman $635 |
| Roof air-conditioner (whole unit) | Dometic $1999 to $2800; Truma $2249; Houghton $1615; Mycoolman $1900 to $1940 |
| Brake controller (Redarc Tow-Pro Elite) | Redarc $330 to $415; Elecbrakes $699 |
| Handbrake cable or lever | Cruisemaster $43 to $87; Al-Ko $54 |
| Tail, brake or indicator light | Narva $27 to $85 |
| Tyre | Kumho $211; Nankang $213; Hankook $268; Bridgestone $350; Bf Goodrich $330 |
| Shock absorber | Cruisemaster $135 to $190; Al-Ko $140 to $330 |
| Tow coupling | Al-Ko $100 to $389; Ark $249 to $295; Cruisemaster $439 to $615 |
| Jockey wheel or clamp | Al-Ko $27 to $239; Ark $65 to $399 |
| Stabiliser leg | Al-Ko $79 to $155; Ark $169 to $195 |
| Roof hatch fan | Jensen $30; Ventline $28 to $32; Fantastic $129 |
| Window (whole unit) | Camec $165 to $265; Coast $200 to $319; Dometic $399 to $679; Seitz $399; Eurovision $350 to $440 |
| Window winder, stay or catch | Camec $17 to $30; Dometic $95 to $114; Seitz $95 to $114; Wow $29 to $32; Coast $66; Ranger $42 |
| Door or boot seal | Camec $25 to $38 |
| Dust-proof or pressure vent | Dometic $599 to $759; Milenco $689; Ozvent $49 |
| Entry door lock | Camec $99 to $225; Milenco $154 to $160; Aussie Traveller $127 |
| Boot or roof latch | Jayco $12 to $25 |
| Door hinge | Camec $4 to $20; Coast $11 |
| Blind or flyscreen | Coast $79 to $133; Dometic $109 to $465; Seitz $109 to $465 |
| Awning fabric | Dometic $255 to $359 |
| Awning arm or strut | Dometic $68 to $619; Fiamma $89 to $188; Aussie Traveller $52 |
| Awning roller spring | Dometic $200 to $244; Carefree $191 to $389 |
| Electric awning motor or switch | Carefree $90 to $419 |
| Entry step | Thule $603 to $784; Aussie Traveller $371 to $650 |
| Gas strut or lifter | Jayco $80; Stabilus $30 to $50 |
| Cassette lip seal | Thetford $27 to $35; Dometic $33 |
| Cassette blade or handle | Thetford $22 to $84; Dometic $74 to $195 |
| Toilet control panel | Thetford $50 to $105 |
| Toilet water valve | Thetford $69 to $70; Dometic $195 |
| Macerator or black tank valve | Shurflo $279; Valterra $64 to $129 |
| Toilet (whole unit) | Thetford $599 to $799 |
| TV antenna or booster | Winegard $279 to $489; Cowfish $349; Aussievan $23 to $200; Glomex $275 |
| 12V fan | Caframo $90 to $115; Sirocco $90 to $115; Fantastic $32 to $48; Explore $45 to $59; Nce $149 |
| USB or 12V outlet | Narva $30 to $45; Enerdrive $4 to $26 |
| Stereo or speakers | Aussie Traveller $119 to $300; Rv Media $35 to $45 |
| Reversing camera or cable | Safety Dave $134 to $195; Oricom $225 to $270 |
| Smoke alarm | Quell $39 |
| Washing machine pump or hose | Dometic $97 to $147; Simpson $80 |
| Microwave | Camec $180 to $345; Sphere $219; Nce $240 to $350; Aussie Traveller $240; Dometic $849 |
| Rangehood fan or switch | Camec $14; Sphere $34 to $49; Swift $84 |
| Tank, battery or tyre monitor | Victron $122 to $229; Renogy $179; Oricom $239 to $389; Bmpro $63 to $280 |

---

## 5. Consumables

What a job uses up. The price in the builder (`CONSUMABLES` in `tools/report-assemble.js`)
is **what one job uses**, not the whole can or roll, so it is our estimate worked from the
shelf prices below. Checked 19 Dec 2026, from retailers' listings.

| Consumable | Allowed on a job | Shelf price seen |
|---|---|---|
| Roof and seam sealant | $19 to $38 | Same as the Caravan sealant part, one tube |
| Silicone | $7 to $18 | Parfix 300g $6.99, Selleys 300g $17.45 (Bunnings) |
| Butyl tape | $9 to $19 | 20mm x 10m roll $18.70 (The Boat Warehouse); 13mm strip roll $17.70 (Everything Caravans) |
| Bearing and coupling grease | $5 to $10 | 450g: Nulon $14.99 (Bunnings), Penrite $30.99 (Supercheap Auto) |
| Grease seals | $10 to $30 | $4.95 to $25.85 each (Couplemate) |
| Split pins and dust caps | $5 to $20 | Dust caps $4 to $9.35 each (Hunts Marine, Couplemate); split pins $9.99 a pack (BCF) |
| Brake cleaner | $10 to $18 | SCA 400g $9.99, Bendix 400g $15.99, CRC 350g $17.99 (Supercheap Auto) |
| Spray lubricant, silicone spray | $4 to $8 | WD-40 Specialist silicone 300g $13.95 (Bunnings) |
| Thread locker | $2 to $5 | Loctite 243 10ml $17.40 (Bunnings) |
| Contact cleaner | $4 to $9 | 350g: $17.95 (Altronics), $24.95 (Jaycar), $32.99 (Autopro) |
| Water pipe joiners | $9 to $18 | John Guest 12mm joiner $9 (Caravan Camping Sales), tee $8.50 (Harvok) |
| Water tank sanitiser | $19 to $27 | Camec Tank Cleen 200g $18.90 (Outback Equipment), $25.99 (BCF) |
| Hot water descaler | $8 to $49 | Truma tablets $48 to $49 (Sunrise International, My Generator); the low end, plain citric acid, is an estimate |
| Gas thread sealant | $2 to $5 | Yellow gas tape $4.75 to $7 (Double Bay Hardware, Road Tech, Tucker) |
| Gas leak detection fluid | $3 to $6 | Tradeflame 125ml $9.95 (Bunnings) |
| Coil cleaner | $12 to $30 | 500ml $43.95 to $74.95 (HVACShop) |
| Awning rope or beading | $5 to $15 | 8mm rope $1.35 to $2.70 a metre (Road Tech); no price found for beading |

**No shelf price found, so these are estimates:** sealant remover, backing rod, screws and
rivets, spare fuses, crimp terminals and heat shrink, cable and conduit, battery terminal
protector, thread tape, hose clamps, short hose, O-rings, copper olives, foil tape, thermal
paste, seal adhesive, canvas cleaner and waterproofer, toilet seal lubricant, smoke alarm battery, waste disposal, workshop
sundries. Replace them with what you and your repairers actually pay.

---

## 6. Keeping it true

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

**Not yet sourced:** Dometic CFX3 parts, and Redarc and Enerdrive board-level spares. Those stay blank rather than guessed.
