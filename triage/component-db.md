# Component database – 12V gear

One row per model, one section per model. This is the lookup table behind the intake
form's auto-fill, the branch's "what is it showing?" question, and any error-code page
you write later.

**Why it's a lookup table and not a branch library:** a DC-DC from three different brands
fails in the same handful of ways. Build the branch per *device type*; use this table only
to supply the codes, settings and thresholds inside it.

**Copyright:** error codes, thresholds and specifications are facts. Manufacturer
troubleshooting prose is not. Summarise, don't paste.

**The AU caveat:** the Redarc RS manual available publicly is the North American variant.
Protection thresholds and LED logic carry across; AC output specs (voltage, frequency,
compliance) do not. The AU product listing for the R-12-3000RS confirms 240V AC output
and 10.5-16.5V DC input for the Australian unit – see section 5. BCDC fault tables below
come from REDARC Australia's own support articles.

---

## Status

| Model | Category | Manual sourced | Owner-readable signal | Your failure modes |
|---|---|---|---|---|
| Victron Orion-Tr Smart 12/12-30 | DC-DC charger | Yes | Green/blue LED, app status | TODO |
| Victron Orion XS 12/12-50 | DC-DC charger | Yes | 3 stage LEDs, app errors | TODO |
| Victron SmartSolar MPPT 75/15 | Solar controller | Yes | App "why is it off", error no. | TODO |
| Victron SmartSolar MPPT 100/30 | Solar controller | Yes | App reason, error no. | TODO |
| Victron Blue Smart IP22 12/30 (230V) | AC charger | Yes | Stage LEDs; all-blink = app error | TODO |
| Victron SmartShunt 500A | Battery monitor | Yes | SoC, V, signed amps | TODO |
| Victron BMV-712 | Battery monitor | Yes | Same, plus display + midpoint | TODO |
| Victron MultiPlus-II 12/3000/120-32 | Inverter/charger | Yes | LED bank, VE.Bus codes in app | TODO |
| Enerdrive DC2DC+ EN3DC40+ | DC-DC charger | Yes | LCD: CH2/CH3 icons, E01-E08, A01-A02 | TODO |
| Enerdrive MPPT EN43520/30/40 | Solar controller | Yes | LCD fault icons (frame blink) | TODO |
| Enerdrive Inverter-Charger 3000/100 EN230100-12 | Inverter/charger | Yes | Display E01-E21 | TODO |
| REDARC BCDC Classic/Core | DC-DC charger | Yes (AU support) | 7 LEDs; flash-count faults | TODO |
| Redarc R-12-3000RS (Touring) | Inverter | Partial – AU output specs confirmed, LED detail from RS manual | LED colour only | TODO |
| REDARC RS3 R-12-3000RS3 | Inverter | Yes | Display/LED faults, RCBO | TODO |
| Renogy DC-DC 50A RBC50D1S (DCC50S) | DC-DC charger | Yes | App/LED protections, no numeric codes | TODO |
| Renogy Rover Li MPPT 20/30/40 | Solar controller | Yes | LCD icons, troubleshooting table | TODO |
| Renogy Pure Sine 3000W RNG-INVT-3000-12V-P2 | Inverter | Yes | LED/beeper faults | TODO |
| Battery – all brands (chemistry table, section 0) | Battery | n/a – settings are per chemistry, not per brand | Label + selected charger profile + BMS app | TODO |
| iTechWorld iTECHDCDC25/40 | DC-DC charger | Yes | LED combos (see fault table) | TODO |
| iTechWorld 3000W Pure Sine (STD range) | Inverter | Yes | Fault LED flash count 1-5 | TODO |
| iTechWorld iTECH120X PRO 120Ah | Lithium battery (worked example in section 25) | Yes (AU product specs) | Bluetooth app cell data | TODO |
| Dometic RMD 8xxx absorption (8555) | Fridge | Yes | Display fault bars + beeper | TODO |
| Thetford N4000 (AU) | Fridge | Yes | LCD/LED error codes 1-13, 18 | TODO |
| Thetford N3000 | Fridge | Yes (service TS docs) | Error codes, heater current check | TODO |
| Engel MT45F | Compressor fridge | Yes | Display E-codes via MODE dot | TODO |
| Dometic CFX3 45/55 | Compressor fridge | Yes | Display warnings 01-35, alerts | TODO |

Coverage target: 20-30 models, being the ones actually seen in SEQ vans – not a
bestseller list. Batteries are the exception: covered once by chemistry in section 25,
because the settings are the same across brands and only the battery type changes. The gap that matters most is the van's own system: BMPRO, Projecta,
Redarc RedVision, Jayco Drifter. Those are fitted to more vans than any aftermarket
brand and their manuals are the hardest to find.

---

## 0. Battery chemistry – the only battery reference you need

Every charger, solar controller and combi in this file is the same box underneath: a
switch-mode converter trying to hit a voltage window. The windows come from the battery
chemistry, not the brand. Victron, Enerdrive, REDARC, Renogy and iTechWorld all quote
the same numbers, give or take a tenth of a volt, and every one of them ships roughly
the same five profiles.

| Chemistry | Absorption | Float | Equalise | Temp comp | The failure it causes when mismatched |
|---|---|---|---|---|---|
| Flooded / wet lead-acid | 14.6–14.8V | 13.4–13.6V | 15.5V, periodic | Yes | Sulphates on a lithium or gel profile; never gets full |
| AGM | 14.4–14.7V | 13.4–13.6V | No | Yes | Over-voltage dries the glass mat – permanent capacity loss |
| Gel | 14.1–14.4V | 13.5–13.8V | No | Yes | The most voltage-sensitive lead type; an AGM or calcium profile cooks it |
| Calcium (CAL) | 15.3V | 13.6V | – | Yes | Needs the high absorption; on a normal profile it never reaches full |
| LiFePO4 | 14.2–14.6V | 13.5V, or none | No | No | Lead profile = stuck around 80%; over-voltage = BMS cuts charging mid-drive; below 0°C = charge must stop |

Exact values differ by charger generation and are adjustable on most of these units. The
chemistry table is what the profile is *trying* to do; the charger's own table is what it
actually does, and that is what you quote in a report.

**What actually varies by brand:** only three things.

1. How you select the profile, and what it is called (STD / GEL / AGM / CAL / Li, or
   LI-ON, or a numbered user mode).
2. What error or LED it shows when the battery sits outside the window.
3. Lithium only: the BMS cutoffs, whether there is an app, and whether low-temperature
   charge protection is fitted.

So do not collect battery manuals per brand. Collect three photos: the battery label
(chemistry, Ah, date), the selected profile on the charger, and for lithium the BMS app
screen.

**The mismatch faults, in triage order**

- Owner says *"it never gets above about 80%, or the charger backs off early"* – lead
  profile on lithium, or a lithium profile with float set too high. Settings photo first.
- Owner says *"the charger keeps stopping and starting"* – over-voltage: lithium profile
  or a high equalise on a sealed battery, hitting the BMS or the charger's own cutoff.
- Owner says *"the battery was fine, now it's flat every morning"* – chemistry is right,
  but the bank is undersized, aged, or one battery in a parallel pair has failed. Chem
  profile will not show this; measured volts under load will.
- Owner says *"it charges on solar but not on the alternator"* (or the reverse) – not a
  battery problem at all. Go to the charger section for that input.

**Brand notes that do matter (lithium)**

| Item | What to expect |
|---|---|
| BMS charge cutoff | Around 15.0V on iTechWorld's 120X PRO; most drop charge at 14.6–15.0V |
| BMS low-voltage cutoff | 10.5V on current iTech listings (older kits quote 8.5–9V) – check the unit's app, not the website |
| App | iTechWorld, Renogy, Victron all Bluetooth; cell spread under load is the single best evidence |
| Low-temp charge | Not universal. A lithium that accepts charge below 0°C is a safety issue, not a settings issue |
| Brand-specific numbers | Only needed when they differ from the table above – which is rare, and why this section is short |

**Your failure modes:** TODO – the ones you have actually seen. That is the part no
manual can give you.

---

## 1. Victron Orion-Tr Smart 12/12-30 (360W, non-isolated)

**Manual:** victronenergy.com/media/pg/Orion-Tr_Smart_DC-DC_Charger_-_Non-Isolated/en/

| Spec | Value |
|---|---|
| Input range | 8–17V |
| Under-voltage shutdown / restart | 7V / 7.5V |
| Output | 12.2V nominal, adjustable 10–15V |
| Continuous output | 30A at 40°C; 40A for 10s |
| Power | 360W at 40°C, 430W at 25°C |
| Efficiency | 87% |
| Max cable | 16mm² |
| Derating | 3% per °C above 40°C; 55°C max ambient |
| Idle | <80mA; standby <1mA |

**LED logic**

| Green | Meaning |
|---|---|
| Off | No input, remote shutdown, user shutdown, connector over-temperature, under-voltage lock-out, or engine-off detected |
| On | Float (battery charged), or power supply mode |
| Blinking 0.8s | Bulk or absorption – charging normally |

| Blue | Meaning |
|---|---|
| Off | No input voltage |
| Blinking 3s | **Error – open VictronConnect** |
| Blinking 0.8s | Bluetooth connected |
| Blinking once per 5s | Off for a non-error reason |

**Engine shutdown detection (the false fault)**

Defaults for 12V input: start 14.0V, delayed start 13.3V, delayed-start delay 120s,
shutdown 13.1V. Charging stops when input sits below the shutdown level for one minute.

A smart alternator drops to 12.5V under acceleration, so the charger correctly concludes
the engine stopped. An undersized alternator sags the same way under load and produces
identical behaviour – cycling on and off, with "engine shutdown detected" while the
engine is running.

Input lock-out: 12.5V / restart 12.8V in charger mode; 10.5V / 12V in power supply mode.

**Error codes**

| Code | Meaning | Action |
|---|---|---|
| 2 | Battery voltage too high | Auto-resets; check other chargers |
| 26 | Terminal overheated | Check cable type, strands, torque |
| 27 | Charger short circuit (battery side) | Auto-reset; disconnect all for 3 min |
| 116 | Calibration data lost | Faulty if active; ignore if history only |
| 119 | Settings data lost | Factory reset, 3 min off, reconfigure |

**Quirks worth knowing:** the app does **not** display input or output current. A blank
amps field is not a fault. No VE.Direct port on this model. Pull-test every connection –
the manual says so, and it's the fastest find on a van.

---

## 2. Victron SmartSolar MPPT 75/15

**Manual:** victronenergy.com/media/pg/Manual_SmartSolar_MPPT_75-10_up_to_100-20/en/

| Spec | Value |
|---|---|
| Max battery current | 15A |
| Nominal PV power | 220W at 12V, 440W at 24V |
| Max PV open circuit | 75V |
| Max PV short circuit | 15A |
| Start condition | PV must be battery + 5V; continues at +1V |
| Absorption / float | 14.4V / 13.8V (12V system) |
| Load output | 15A; disconnect 11.1V, reconnect 13.1V |
| Efficiency | 98% |
| Temperature | Full output to 40°C, -30 to +60°C |

**Why it's off** (the app shows a reason – that's the question to ask)

- PV voltage too low (below battery + 5V)
- Settings being edited on an external display
- Disabled in settings
- Disabled by remote or BMS
- Low lithium battery temperature – below about 5°C

**Error codes**

| Code | Meaning |
|---|---|
| 1 | Battery temperature too high |
| 2 | Battery voltage too high – or battery voltage setting lower than the bank |
| 17 | Overheated despite reduced current |
| 18 | Over-current (large load switched, irradiance spike) |
| 20 | Maximum bulk time – obsolete, update firmware |
| 21 | Current sensor issue – check PV/battery negatives aren't bypassing the unit |
| 26 | Terminal overheated |
| 28 | Power stage issue – replace |
| 33 | PV over-voltage – array configuration |
| 38 / 39 | PV input shutdown – battery voltage parameter wrong, or another device equalising higher |
| 40 | PV input failed to shutdown – unit faulty |
| 80–88 | PV input shutdown – same cause as 38/39 |
| 116 / 117 / 119 | Calibration / firmware / settings lost |

**Quirks:** sand falling out of a 75/15 is deliberate internal heat dissipation, not
damage. 220W is the ceiling at 12V, so 200W of panel making 9A is correct. Burned PV
connectors are caused by loose screws, rigid-core cable, soldered ends, insulation pushed
too deep, over 30A per MC4 pair, bad crimps, or cheap MC4s – all install faults, not
device faults.

---

## 3. Victron SmartShunt 500A

**Manual:** victronenergy.com/media/pg/SmartShunt/en/

| Spec | Value |
|---|---|
| Shunt | 500A / 50mV, M10 bolts |
| Supply | 6.5–70V, <1mA draw |
| Capacity range | 1–9999Ah |
| Current accuracy | ±0.4%, offset <10mA |
| Aux input | Second battery voltage, temperature, or midpoint |
| Protection | Two 1A slow-blow fuses (Vbatt+ and Aux) |
| Display | None – app only |

**Fault map**

| Symptom | Cause |
|---|---|
| Dead, no blue LED | Fuse in Vbatt+ cable, cable/terminal, or Bluetooth permanently disabled |
| Aux not working | Aux fuse, or starter battery negative on the wrong side of the shunt |
| Charge and discharge inverted | Negative cables swapped |
| Incomplete current reading | A load or charger negative on the battery side – SoC reads high |
| Current shown with no load | Needs zero-current calibration |
| SoC wrong | Capacity, Peukert or charge-efficiency setting; or it never synced |
| SoC missing | Unsynchronised (new install or after power loss) – full charge fixes it |
| SoC always 100% | Negatives wired the wrong way around |
| Voltage wrong | Vbatt+ cable fault, or connected mid-bank instead of at the bank positive |

**Sync conditions** – all three, then it resets to 100%: charged voltage reached (14.0V+
on 12V), tail current below 4% of capacity (8A on 200Ah), sustained for 3 minutes.

---

## 4. Victron BMV-712 Smart

**Manual:** victronenergy.com/media/pg/BMV-712_Smart/en/

Shared measurement core with the SmartShunt: 500A/50mV shunt, ±0.4% current accuracy,
same sync logic, same aux/temperature options.

| Difference | Detail |
|---|---|
| Display | 63mm round head unit, flush mount, IP55 |
| Relay | Bistable, 60V / 1A normally open (invertible) |
| Midpoint monitoring | Watches the midpoint of a series bank |
| Cable | 10m 6-core UTP, RJ12 |
| Bluetooth | Yes, plus display – no phone required |

**Triage value:** the display means an owner can read volts, amps and SoC without the app,
which makes phone triage easier. Midpoint deviation over about 2% on a 24V bank means a
failing 12V block – that's a battery diagnosis, not a monitor fault. The relay is the one
feature that separates it from a SmartShunt in a real install.

---

## 5. Redarc R-12-3000RS inverter

**Manual:** REDARC INST115-4 (RS Series 1000–3000W). LED/threshold detail from
this manual; AU output specs (240V AC, 10.5–16.5V DC input, 90% efficiency for
the 3000W) confirmed against the Australian REDARC product listing for
R-12-3000RS. Newer RS3 units with ATS/RCBO are covered separately in section 23.

| Spec | Value |
|---|---|
| DC input | 10.5–16.5V |
| Under / over-voltage protection | 10.5V / 16.5V |
| Continuous output | 3000W (±3%) |
| 1-minute output | 3450W |
| Surge (<1s) | 6000W |
| Efficiency | 90% max |
| No-load draw | 3.8A – about 91Ah a day |
| Power-save | <0.4A |
| Over-temperature | 80°C heatsink, recovers at 60°C |
| Under-temperature | -20°C, recovers at 0°C |
| Fuse | 450A |
| Cable | 120mm² for runs under 2m; under 2% drop |
| Output (AU) | 240V AC, 50Hz |

**The LED is a voltmeter**

| LED | Input voltage | Reading |
|---|---|---|
| Red | below 11.0V | Flat battery or severe cable sag – recovers at 12.5V |
| Orange | 11.0–11.5V | Marginal supply |
| Green | 11.5–15.0V | Supply fine – fault is load or temperature |
| Orange | 15.0–15.5V | Over-voltage |
| Red | above 15.5V | Charging system fault – recovers at 14.5V |

Load band: green to 3000W, orange 3000–3450W, red above 3450W.

**Fault conditions:** over-current/overload (red) – reduce load, then power cycle;
over-voltage (red) – check input; under-voltage (red) – charge and check connections;
abnormal start-up (orange); under-temp (orange); over-temp (orange) – clear ventilation.

**Why this matters commercially:** 3000W at 12V is about 250A. A van with 35mm² cable and
a 200A fuse will show orange, then red, then shut down on a kettle – and the owner
concludes the inverter is faulty. The fix is cable and fuse, not a new inverter.

---

## 6. Victron Orion XS 12/12-50A DC-DC charger

**Manual:** victronenergy.com/media/pg/Orion_XS_12-12-50A_DC-DC_battery_charger/en/

| Spec | Value |
|---|---|
| Input range | 9–17V |
| Output adjust range | 10–17V, tolerance ±0.25% |
| Current setting range | 1–50A |
| Continuous power | 700W to 40°C (at 14V; 600W at 12V nominal), derating 1.5%/°C above 40°C |
| Efficiency | 98.5% max |
| No-load / standby | <100mA / <1.5mA |
| Ports | Bluetooth (VictronConnect), VE.Direct incl. DVCC, VE.Smart networking |
| Protection rating | IP65, max cable 21.2mm² (4 AWG) |

**Signals:** three stage LEDs (Bulk / Absorption / Float) replace the Tr model's
green/blue pair. Errors and warnings show in VictronConnect or on a GX device –
the app is the question to ask, as with other Victron gear. Unlike the Tr 12/12-30,
input and output current are visible, so a voltage-drop-under-load check at both
ends of this charger is directly readable from the app.

**Error codes (app/GX)**

| Code | Meaning | Action |
|---|---|---|
| 1 | Battery temperature too high (auto-resets; no external sense = charger temp assumed battery temp at startup/float) | Cool, check mounting |
| 2 | Battery voltage too high | Check other chargers on the bank |
| 17 | Overheated despite derating | Cooling/airflow |
| 21 | Current sensor issue (no auto-reset) | Disconnect all wires, reconnect; persists = hardware |
| 26 | Terminal overheated | Wiring type/strands, fasten bolts |
| 27 | Short circuit, battery side (auto-resets) | Persists: disconnect all 3 min, repower |
| 28 | Power stage issue (no auto-reset) | Reconnect all; persists = faulty |
| 33 | Input voltage too high | Auto-resets on drop |
| 67 | BMS connection lost – output falls to 12V base after 15s, error shown after 3 min | BMS comms/wiring |
| 116 | Calibration data lost | Active + not working = faulty; history only = ignore |
| 117 | Firmware update incomplete | Retry update |
| 119 | Settings data lost | Factory reset, 3 min off, reconfigure |
| 120 | Internal supply voltage error (no auto-reset) | Restart via switch; persists = faulty |
| 122 | History data corrupted | Clear history in app |

Warnings: 150 battery temp high (output capped at 12V), 151 battery temp low
(charge stopped – lithium protection, may be correct), 160 current derate
(heat), 161 short circuit detected, 162 power stage fault (half-rated current).

**Quirk:** engine detection is far more forgiving than the Tr (9V input floor),
but a smart alternator's low-voltage cruise phases can still look like
engine-off to any DC-DC – confirm input volts at the charger terminals before
condemning it.

---

## 7. Victron SmartSolar MPPT 100/30

**Manual:** victronenergy.com/media/pg/Manual_SmartSolar_MPPT_100-30__100-50/en/

| Spec | Value |
|---|---|
| Rated charge current | 30A |
| Nominal PV power | 440W at 12V, 880W at 24V (input power is limited, not faulted, above this) |
| Max PV open circuit | 100V |
| Max PV short circuit | 35A |
| Start condition | PV must exceed battery + 5V to start; continues at +1V |
| Absorption / float | 14.4V / 13.8V (12V system, adjustable) |
| Efficiency | 98% |

**Signals and errors:** same code family as the 75/15 in section 2 – error
numbers and the app's "why is it off" reason (PV too low, disabled by remote/BMS,
edited in settings, cold lithium) are the first question. Codes 38/39 and 80–88
(PV input shutdown) most often mean the battery-voltage parameter is set wrong
or another charger on the bank equalises higher. Error 33 is array Voc over
100V. The 100-series ceiling that matters for triage: 440W at 12V, so a big
array clipping at 30A on a bright SEQ midday is correct behaviour, not a fault.

---

## 8. Victron Blue Smart IP22 charger 12/30 (230V)

**Manual:** victronenergy.com/media/pg/Blue_Smart_IP22_Charger_230V_manual/en/

| Spec | Value |
|---|---|
| Mains input | 220–240V nominal (180–265V), 50–60Hz – this is the AU 230V manual |
| Charge current | 30A max (Low 15A, Min 7.5A modes) |
| Absorption / float / storage (Normal) | 14.4V / 13.8V / 13.2V |
| High mode | 14.7V / 13.8V / 13.2V; Li-ion 14.2V / – / 13.5V |
| Min battery capacity | 100Ah lead-acid / 60Ah Li-ion in Max mode (size the mode to the bank) |
| Outputs | 1 output, or 3 isolated outputs (per-output fuse 40A on 12/30) |
| Protection | Reverse polarity fuse, output short circuit, over-temperature; fan assisted |

**LEDs:** BULK, ABS, FLOAT, STORAGE – one lit per stage (RECONDITION blinks ABS).
All four blinking together = error; VictronConnect gives the specific code.
NIGHT LED blinking = low-current mode, lit = night mode (dimmed LEDs).

**Triage value:** the 3-output variant causes a classic false diagnosis – one
dead output looks like a dead charger. Ask which output the battery is on and
check for voltage at that output before anything else. Wrong profile (lead
mode on lithium, or vice versa) presents as "charger never finishes" or
"battery never fills" – settings photo first.

---

## 9. Enerdrive DC2DC+ EN3DC40+ (DC2DC 40+)

**Manual:** enerdrive.com.au – DC2DC40+ User Manual V2.05 (Jan 2026)

| Spec | Value |
|---|---|
| Output | 12V nominal, 40A factory setting (selectable 5–50A), 775W |
| Charger voltage range | 13.8–15.5V by battery type; float 13.0–13.8V; equalise 15.5V (flooded) |
| Solar input (CH2) | 14.5–45V Voc, MPPT, 500W recommended (600W allowable, more at high Voc) |
| Vehicle input (CH3) | 10.5–16V (12V system) / 21–32V (24V) |
| Efficiency | 95% |
| Idle draw (CH1) | <50mA |

**Display:** cycles CH1 voltage, current and stage (bul/Abs/Ful). CH3 icon solid
= charging from alternator, flashing = input present but not charging from it.
CH2 icon solid = solar charging, flashing = solar voltage present above threshold
but not charging. MENU shows the other channel's voltage.

**Error codes**

| Code | Meaning | First move |
|---|---|---|
| E01 | CH3 high input voltage shutdown (>16.0V on 12V; clears <15.5V) | Check other chargers/alternator regulation |
| E02 | CH3 low input voltage shutdown (<10.5V; clears >13.2V) | Start battery volts, **Priority override left on**, undersized start-battery cable, loose terminal/blown fuse |
| E03 | CH2 high input voltage shutdown (solar >45V; clears <44V) | Panel Voc spec; panels wired in series pushing Voc over 45V |
| E04/E05 | CH2 solar low / CH1 high-voltage shutdowns (see manual table for your revision) | Solar volts at terminals; other chargers on bank |
| E06 | Over-temperature shutdown | Ventilation/fan, mounting |
| E07 | Battery temperature sensor (BTS) over-temperature | Battery heat – stop and investigate, don't just reset |
| E08 | CH1 output short circuit / reverse polarity | Output wiring, polarity |
| A01 | Over-temperature warning – current halves above 50°C internal temp | Ventilation (recover <45°C) |
| A02 | BTS high-temperature warning (>58°C) | Battery compartment ventilation/heat source |

**Triage value:** the E02 action list is a ready-made diagnostic script, and
"CH3 flashing but CH2 solid" versus the reverse tells you which input is
actually feeding the battery before you touch anything. Priority/override mode
left engaged is the settings-class false fault on this unit.

---

## 10. Enerdrive MPPT solar controllers EN43520 / EN43530 / EN43540

**Manual:** enerdrive.com.au – MPPT Solar Controller Manual Rev 1.3 (2022)

| Spec | 20A | 30A | 40A |
|---|---|---|---|
| Nominal PV (recommended) | 300W @12V | 450W @12V | 600W @12V |
| Max PV open circuit | 100V (92V at 25°C – series strings must stay under 92V Voc) |||
| MPPT range | Battery + 2V to 72V |||
| Efficiency | 98.3% | 98.6% | 98.6% |
| Self-consumption | ≤30mA @12V |||

System 12/24V auto-select, battery range 8–32V, common negative, IP33.
EN43510 (10A) is discontinued – older units still common in vans.

**Signals:** LCD fault icons with blinking battery frame:
battery over-voltage (level full), battery over-discharged (level empty –
load reconnects at LVR), battery overheating, load overload/short failure.
No charging in daytime with correct wiring = PV disconnected first check.
Controller needs battery ≥8V to activate at all.

**Thermal behaviour:** heatsink derating starts at 80°C (5% per °C), output
cuts at 85°C and resumes below 75°C – a controller cooking in a sealed
battery box self-limits on hot Queensland afternoons and looks like a fault.

---

## 11. REDARC BCDC Classic / Core faults

**Sources:** REDARC Australia support articles (BCDC1225D/1240D/1250D Classic,
BCDCN1225/1240 Core, Trailer 12A) – flash-count faults below are the AU tables.

| Spec / behaviour | Value |
|---|---|
| Input range | 9–32V (vehicle or solar) |
| Solar compatibility | Panel Voc must not exceed 32V – house/commercial panels above 32V Voc are incompatible |
| Aux battery detect | Needs at least 4V present at aux battery or it won't take over from a flat battery |
| Thermal | Derates 55–80°C, stops charging above 80°C, heatsink-cooled (no fan) – needs clearance and a metal mount |
| Stage LEDs | Boost solid; Absorption flashes twice per 2s; Float flashes once per 2s |
| Profile LED | Solid when charging, slow flash in standby |

**Fault flashes – all LEDs together, repeat every 3.5s**

| Flashes | Meaning | First move |
|---|---|---|
| 1 | Poor/cycling power supply, poor earth, or internal hardware fault | Fuse holders (blade/circuit-breaker holders are common culprits – MIDI/MR fuses specified), earths, grounds |
| 2 | Under-temperature | Ambient/unit temp; rare indoors in SEQ |
| 3 | Over-temperature (>80°C) | Clearance 100–150mm, metal mount, ventilation |
| 4 | Output over-voltage | Solar reverse polarity, or another charger over-volting the aux bank |
| 5 | Input under-voltage (<9V at startup) | Cable size, connections, fuse, shade/damaged panel; if one source only, that source's LED flashes 5 alone |
| 6 | Input over-voltage (>32V vehicle or solar) | Solar Voc string check first, then alternator regulation |
| Continuous | Poor/no earth on black wire | Earth connection |

**The four-point voltage test** (REDARC's own diagnostic order, and the fastest
remote triage script for this unit): start battery, aux battery resting,
BCDC input, BCDC output. Charging volts at the input but not the output
points at the unit or its output wiring; low volts at the input points at
cable/fuse/earth – which is most of them.

---

## 12. Renogy DC-DC 50A with MPPT (RBC50D1S / DCC50S family)

**Manual:** Renogy DC-DC with MPPT user manuals G3–G7 (current RBC50D1S-G6/G7)

| Spec | Value |
|---|---|
| Output | 50A max @12V (30A model RBC30D1S shares the manual/handling) |
| Solar input | Max 50V, 660W (50A model) |
| Alternator input | Traditional 13.2–16V; smart (Euro 6) 12–16V |
| Battery range / types | 9–16V system; SLA, AGM, Gel, Flooded, Li, User |
| Efficiency | 94–97% by generation |
| Self-consumption | <30mA (DCC50S listing) |

**Protections (the owner-visible behaviour):** overvoltage shutdowns – solar
≥50.5V trigger / ≤49.5V restore, starter ≥16.5V / ≤15.5V restore – with
automatic resume at the restore value. Over-temperature derating then stop
(thresholds vary by generation – IP67 G3 manual: derate >90°C, stop >100°C).
**Low-current cut-off:** when solar output falls below ~7A the charger drops
to alternator-only (app-adjustable 7–10A, 0 disables) – "solar stops mid-afternoon"
is a feature setting, not a fault, and countersunk panels in shade trigger it daily.

**Triage value:** generation matters – the IP67 (RBC2125DS) and DCC50S units
differ in terminals, app and thresholds. Photo of the model label first,
manual generation second. No numbered fault codes in the entry manuals;
diagnosis runs through the app readouts and the protection behaviours above.

---

## 13. Renogy Rover Li MPPT 20/30/40A

**Manual:** Renogy Rover Li Series user manual (RVR203040)

| Spec | 20A | 30A | 40A |
|---|---|---|---|
| Rated PV (12V) | 260W | 400W | 520W |
| Max PV power | 520W | 800W | 1040W |
| Max Voc | 100V (all models) |||
| Solar input range | 15–100V Voc |||

12/24V auto-detect (non-lithium; lithium system voltage is set manually on the
Li series), MPPT efficiency >99% tracking, conversion ≤98%, temperature
compensation –3mV/°C/2V non-lithium, none in Li mode, common negative, IP32.
Self-consumption ≤100mA @12V – material on a small bank left parked.

**Faults (icon/troubleshooting table, no numeric codes in the manual):**
solar overcurrent (shorted array or panel power over rating), solar
overvoltage (>100V – reduce series panels), and the big one – *low charging
current with no fault shown*: battery already in float, array shaded/low sun,
controller heat-shutdown (no code displayed when hot – let it cool), or
voltage drop in long/thin PV extension cable. Reverse-polarity protection
does **not** apply if solar is connected before the battery – battery first,
always, and a reversed battery connection is a download-expected finding.

---

## 14. iTechWorld iTECHDCDC25 / iTECHDCDC40

**Manual:** iTechworld DCDC25/40 User Guide v1.1 (2024)

| Spec | DCDC25 | DCDC40 |
|---|---|---|
| Vehicle input | 9–32V ||
| Solar input | 10–32V (starts charging >16V and 25W) ||
| Output | up to 25A | up to 40A |
| Fuses | 40A input/output/solar | 60A input/output/solar (ignition 3A) |
| Profiles (absorption / float) | STD 14.4/13.4 · GEL 14.1/13.5 · AGM 14.7/13.4 · CAL 15.3/13.6 · LiFePO4 14.5 / (float blank in manual table) ||
| Rating | IP67, standby <10mA, battery capacity 50–500Ah / 80–800Ah ||

**Operation:** all LEDs light for up to 2 minutes at connect (initialising –
normal). Alternator turn-on >13.2V standard / >12V smart (ignition wire),
turn-off <12.8V / <11.8V. Alternator priority is default; Solar Priority is an
optional button-held mode. Alternator/solar LED short flash = bulk/absorption,
long flash = float, solid battery-type LED = outputting.

**Fault LED combinations (Alternator / Solar / Battery-type / Fault)**

| Pattern | Meaning | First move |
|---|---|---|
| Alt quick flash | Low voltage at alternator input | Input volts at charger |
| Solar quick flash | Low voltage at solar input | Panel volts/shade |
| Alt + Solar quick flash | Low voltage at either/both inputs | Both input volts |
| Solar + Fault quick flash | High voltage at solar input | Solar volts – string Voc |
| Battery-type + Fault quick flash | High voltage at output | Aux battery voltage – another charger over-volting |
| Fault quick flash only | Over-temperature | Ventilation/relocation – case can exceed 60°C in normal use |

**Triage value:** the fault table is LED-combination based, so the triage
question is "which lights are flashing", exactly like BCDC. Wrong charge
profile selected is the settings-class fault – absorption voltages above
differ enough by chemistry to matter on lithium (14.5) vs calcium (15.3).

---

## 15. Dometic RMD 8xxx absorption fridge (8501 / 8505 / 8551 / 8555)

**Manual:** Dometic operating manual, RMD8501/8505/8551/8555 (EMEA EN)

| Spec (8555) | Value |
|---|---|
| Gross volume | 190L (35L freezer); 8501/8505 = 160L (30L freezer) |
| 230V rating | 250W (1.1A) |
| 12V rating | 170W (14.2A) – engine/D+ running only; manual cautions 12V operation flattens the onboard battery within hours if parked on DC |
| Gas consumption | ~420–460 g/24h by variant/test standard – rating plate on the unit governs |
| Frame heating | 12V/3.5W around the freezer door (2h / 5h / permanent) |
| Ignition | Piezo or automatic by model suffix; AES auto-select on 5-series |

**Failure indicators (display bars/digits + 20s beeper, model-dependent)**:
temperature sensor fault (all bars flash; fridge continues on a fixed setting),
230V not available/too low, 230V heating element defective, 12V heating
element defective, 12V not available or too low (check D+ on AES), gas flame
not ignited in gas/auto mode, burner/cooling-unit fault. Press the mode button
after clearing the fault.

**No-cool quick causes by mode:** 12V – onboard fuse, flat battery, engine not
running/D+ absent, element. Gas – empty bottle, shut-off closed, air in pipe
(retry ignition 3–4 times), burner needs annual inspection/clean (licensed
gas work). 230V – fuse, shore power actually present at the fridge inlet.

**Triage value:** the per-mode symptom split is the whole diagnosis – works on
230V but not 12V points at fuse/D+/element/feed before anyone touches the
cooling unit; fails on every source with freezer cold but fridge warm points
at level/ventilation/cooling unit. Photo of the rating plate (inside the door
area) settles the exact variant.

**Discontinued (checked Dec 2026):** the RMD8551/8555 cooling unit (2890384197)
is listed at $1,599 and no longer available, and the models are superseded by
the RMD10.5XS/XP. A failed cooling unit on an 8-series Dometic is a new fridge,
not a repair – say so before the customer spends on anything else.

**Part numbers for the report** (prices and sources in `parts-prices.md`):
12V element 170W 2890170521; 240V element 250W 289081511; main PCB ~$399.

---

## 16. Thetford N4000 absorption fridge (AU manual)

**Manual:** Thetford UM_N4000_EN-AUS (2024) + N4000 service troubleshooting docs

| Spec | Value |
|---|---|
| Models in AU table | N4141, N4175, N4208 (other N4xxx variants share electrics) |
| AC connection | 240V, 220–240V/50Hz window, 2A slow fuse |
| DC requirement | 12–14.4V **at the fridge** under load |
| DC fuses | 25A high-current (heating element, D+ switched) + 1.1A low-current (electronics) |
| D+ signal | Orange wire, + with engine running; no D+ = no cooling on 12V (bridge D+ to LC+ is the manual's workaround – a repairer job) |

**Error codes (LCD; LED models show the same codes as bar patterns)**

| Code | Meaning | Triage move |
|---|---|---|
| 3 | Gas operation fault / flame fails to ignite in 30s | Bottle/valves/gas at fridge, spark, electrode gap ~4mm, burner flame dense blue, gas pressure 30–35mbar (licensed gas work beyond checks) |
| 4 | 12V heating element defective, or DC heater off when it should be on | 25A fuse, connections, heater current: ±12A small fridges, ±17A large; heater resistance N4080/90/97/100/04/08/12: 0.98–1.08Ω, N4141+ large: 0.67–0.74Ω |
| 6 | 12V supply out of tolerance (service docs: <10V or >15V at fridge) | Measure at the fridge under load; solar regulator over-volting DC is a listed cause – disconnect solar and retest |
| 7 | D+ signal missing | Engine running? D+ wire/fuse at tow vehicle |
| 8 | 230V heating element defective | Element (licensed 240V work to replace) |
| 10 | 230V supply out of tolerance (190–260V) | Shore power voltage at inlet |
| 11 | No usable energy in Auto | Sources not connected – choose a source manually to isolate |
| 13 | Temperature sensor defective | Fridge keeps running in emergency mode – sensor swap, not a cooling-unit job |
| 18 | All symbols light | Normal for a few seconds at startup – not a fault |
| 1, 2, 5, 9, 12 | Board/comms/heater-state faults per service docs (2 = burner module feedback, 5 = DC heater on when it should be off → reset/power board) | Power-cycle once; persists = service centre |

**Level is a diagnosis input, not trivia:** the manual's first no-cool causes
are not level and blocked ventilation. Photo of the vents (top and bottom,
clear of obstructions) belongs in every fridge triage, alongside "is the van
level" – absorption units fail hot on a slope with every element healthy.

---

## 17. Thetford N3000

**Manual:** Thetford N3000 user manual + N3000 service troubleshooting docs

Same error-code family as the N4000 (codes 2–13 above; service docs split by
production date/serial).

**Part numbers (N4000 AU list, same electrics):** 12V heater 205W 691125
(~$99 AU retail); 240V heater 300W 691193 (~$99); thermistor 692341; power
board 692248; burner 690861; spark electrode 690840; gas valve 691195. Differences worth knowing at triage: DC heater draw
±11A (small) / ±15A (large) per the N3000 service flowcharts, and the
20A fuse check appears in its code-4 path (25A on N4000) – confirm fuse value
from the rating plate, don't assume. Level, ventilation, D+ and per-source
symptom split carry over unchanged from section 16.

---

## 18. Engel MT45F compressor fridge

**Manual:** Engel MT series owner's manual (MT35F/MT45F/MT60F/MT80F)

| Spec (MT45F) | Value |
|---|---|
| Gross / storage volume | 45L / 40L (generation-dependent; rating plate governs) |
| Rated current | 12V ≈2.6–3.0A, 24V ≈1.6A, 240V ≈0.39A (max draw; thermostat cycles well below this on average) |
| Cooling range | +8°C to −18°C, climate class T (16–43°C ambient) |
| Refrigerant | HFC-134a |

**Error display:** small red dot in the display corner – press MODE to show
E-01 and the current input voltage.

| Code | Meaning |
|---|---|
| E-01 (red dot) | Abnormal input voltage – too low (check battery, fuse, polarity) |
| E-04 | Ambient temperature too low |
| E-05 | Temperature sensor cord shorted |
| E-06 | Temperature sensor cord open |
| E-07 | Abnormal input voltage – too high |

(Older ELITE-generation tables additionally list a hot-ambient code – if the
display wording differs, trust the manual matching the unit's suffix.)

**Classic findings:** the special thermal fuse inside the DC cord plug (Engel
supplied fuse only, arrow pointing to the head terminal) – a blown one is
"fridge dead, van electrics fine". Frost on the evaporator, clogged condenser
and blocked ventilation present as "runs but won't get cold", not errors.
Compressor not working is power/fuse/polarity first, electronics second.

---

## 19. Dometic CFX3 compressor cooler (45 / 55)

**Manual:** Dometic CFX3 operating manual (APAC English)

| Spec | CFX3 45 | CFX3 55 |
|---|---|---|
| Rated current (max) | 12V 8.2A · 24V 3.5A · 240V 0.40A | 12V 8.7A · 24V 3.7A · 240V 0.41A |
| Cooling capacity | −22°C to +10°C ||
| Energy consumption | 79 kWh/annum | 83 kWh/annum |
| Total volume | 46L | 55L |

Minimum temperature is not attainable above 32°C ambient on these models –
expectation-setting in the report beats a warranty argument. Battery
protection is settable Low/Medium/High (display or app): a High setting on a
tired battery or thin DC wiring trips as a false "fault" – check the setting
before condemning the fridge.

**Warnings displayed:** 01 NTC open / 02 NTC short (single-zone & DZ large),
11/12 same for DZ small, 09 DZ valve or ice-maker valve, 32 fan over-current,
33 compressor start fail, 34 compressor speed low, 35 controller
over-temperature (33–35 share remedies: cool down 30 min, clear vents,
authorised centre if persistent), 03/43 communication error. Alerts:
lid open >3 min, low voltage (battery protection trip).

---

## 20. Victron MultiPlus-II 12/3000/120-32 (230V AU)

**Manual:** victronenergy.com/media/pg/MultiPlus-II_230V/en/

| Spec (12/3000/120-32) | Value |
|---|---|
| DC input range | 9.5–17V |
| AC output (inverter) | 230V ±2%, 50Hz ±0.1% |
| Continuous output | 3000VA / 2400W @25°C (2200W @40°C, 1700W @65°C) |
| Peak power | 5500W |
| Efficiency / no-load | 93% / 13W (AES 9W, Search 3W) |
| Charger | Absorption 14.4V, Float 13.8V, Storage 13.2V; max charge 120A |
| AC transfer | 32A feed-through, PowerControl/PowerAssist |

**LED indications (the remote-triage vocabulary)**

| LEDs | Meaning |
|---|---|
| Inverter on | Inverting, supplying load |
| Overload blinking / on | Pre-alarm over nominal load / alarm shutdown + short circuit |
| Low battery blinking / on | Pre-alarm / shutdown on low voltage |
| Temperature blinking / on | Pre-alarm / shutdown over-temperature |
| Low batt + overload blinking alternately | Low voltage **and** excess load – charge, shed load, shorter/thicker DC cables, bigger bank |
| Low batt + overload blinking simultaneously | Ripple >1.5Vrms on DC connection – cable/connection/bank capacity |
| Low batt + overload both on | Ripple shutdown – thicker/shorter cables, bigger bank, reset off/on |
| Bulk / Absorption / Float / BatterySafe | Charger stage in pass-through |

VE.Bus error codes show in VictronConnect/GX (inverter-on LED flashing pattern
with bulk/absorption/float stage LEDs). AC-out-2 dead in inverter mode is
normal – it goes live 2 minutes after AC input connects. Any 240V-side or
internal work is licensed-electrician territory; triage diagnoses, it doesn't
direct repairs inside the unit.

---

## 21. Enerdrive Inverter-Charger 3000W/100A EN230100-12

**Manual:** Enerdrive Inverter-Charger manual Rev 1.0 (230V series)

| Spec | Value |
|---|---|
| AC output | 230VAC true sine (<3% THD), 3000W / 13.0A (2000W sibling: 8.7A) |
| Surge | 6000W (3000W model) |
| DC input | 12.5V nominal, operating range 10.5–16.5V |
| Under-voltage | Alarm 11.0–12.5V selectable; shutdown 10.5–12.0V |
| Over-voltage shutdown | 16.5V |
| Transfer switch | 16A, <30ms |
| Charger | Max 100A (adjustable 25–100A), multi-stage profiles incl. lithium |
| DC protection | 300A fuse/breaker required on the positive line |

**Display error codes (inverter mode unless noted)**

| Code | Meaning |
|---|---|
| E01 | Low battery voltage shutdown (bypass/charger mode: battery <9.5V – charger limited to ~25A for 15 min, then E11) |
| E02 | Battery voltage too high |
| E03 | AC output overload or short circuit |
| E04 | Internal over-temperature shutdown (wait 15 min, check airflow) |
| E05 | Low input battery voltage warning – shutdown imminent |
| E06 | AC load near shutdown limit (≈2800W on the 3000W unit) |
| E07 | Internal temperature near shutdown limit |
| E10 | Bypass mode: charging voltage too high |
| E11 | Bad battery classification (E01 unresolved / battery stays below thresholds after timed charge) |
| E12 | Transfer-switch over-temperature (bypass) |
| E13 | GFCI tripped |
| E14 | Display panel communication error (RJ12 lead) |
| E15 | AC backfeed to AC output |
| E16 | Internal fault |
| E17/E18 | AC input current near / beyond breaker or transfer-switch rating |
| E19/E20/E21 | Battery temp sensor: >60°C stop / >55°C warning / <0°C charge stop (resumes >5°C) |

**Triage value:** factory-default battery profile on these combis has caught
owners out before – the settings photo (profile selected) is a first-class
evidence item, same as charge voltages. IEC inlet plugs worked loose are the
manual's own recurring warning – check seating before diagnosing AC input faults.

---

## 22. Renogy 3000W Pure Sine Wave Inverter RNG-INVT-3000-12V-P2

**Manual:** Renogy Pure Sine Wave Inverter user manual P2 (700–3000W family);
AU 230V UPS variant is a separate SKU – specs noted where they differ.

| Spec | Value |
|---|---|
| Continuous / surge | 3000W / 6000W (1s) |
| DC input | 12V nominal; alarm ≈11.0V, low shutdown 10.0–10.5V, high alarm ≈16V, over-voltage shutdown 16.3–16.5V |
| No-load draw | <2.5A (AU UPS variant 1.5A static) |
| Efficiency | >90% |
| Battery cables/fuse | 4/0 AWG recommended, 400A fuse (manual) – cables not included |
| Protections | GFCI, overload, over-temperature, over/under-voltage, short circuit |

**Signals:** fault LED/beeper patterns – yellow LED lit with shutdown means
overload/short circuit or GFCI trip (disconnect load, switch off to reset);
beeping with no load connected and RCD/GFCI off points at the unit (manual
troubleshooting: isolate 60s, verify input 10.5–15.5V, then service centre).
No numbered code reader on this class – the triage question is "what is it
doing" (beeps, LED colour, shutdown under what load) plus battery volts under
that load, which separates cable/bank sag from inverter faults better than
any code.

---

## 23. REDARC RS3 inverter R-12-3000RS3 (and Touring R-12-3000RS)

**Manual:** REDARC RS3 instruction manual INST183 (AU); Touring RS manual for
the older hard-wired units (section 5 retains the Touring LED detail).

| Spec (R-12-3000RS3) | Value |
|---|---|
| DC input range | 10.5–16.5V (12V models) |
| Over/under voltage protection | 16.5V / 10.5V (±0.3V); restart 15.5V / 12.0V |
| Max battery input current | 336A – 450A fuse specified |
| Output | 240V default / 230V ±3% (DIP/RS232 selectable), 50Hz, pure sine THD ≤3% |
| Surge | 6000W for 2 seconds (11.6/2000 and 3000-class frames vary – rating plate governs) |
| Transfer | ATS <20ms to mains when available |
| Protection | Built-in RCBO (>30mA residual), output short-circuit <3s shutdown, overload/over-current, heatsink over-temp 70°C ±5°C |

**Triage value:** the RS3's RCBO/ATS behaviour creates symptoms that look
like inverter faults – a tripped RCBO under a faulted appliance, or transfer
chatter on a marginal shore supply. "Does it work on battery alone with
everything unplugged" separates unit, protection device and load cleanly.
Touring (non-RS3) units have no transfer switch – AC-out behaviour differs,
so the exact suffix (RS vs RS2 vs RS3) matters before quoting remedies.

---

## 24. iTechWorld 3000W Pure Sine Wave Inverter (STD range)

**Manual:** iTechworld Inverter STD Range user guide; AU product specifications

| Spec | Value |
|---|---|
| Continuous / peak | 3000W / 6000W |
| Input range | 10.5–15.5V DC |
| Over / under voltage protection | 15.5±0.2V / 10.5±0.2V DC |
| No-load draw | <1.3–1.6A by listing/generation – measure, don't assume |
| Efficiency / THD | 89–92% / <3% |
| Outlet | 15A Australian 3-pin (3000W) |

**Fault LED flash count**

| Flashes | Fault | First move |
|---|---|---|
| 1 | Over/under voltage protection | Isolate 60s; verify input 10.5–15.5V |
| 2 | AC output short circuit | Isolate, inspect appliance, reconnect |
| 3 | Over/under temperature (−10°C to 50°C operating) | Cool/ventilate, check absolute temp range |
| 4 | AC output overload | Total appliance draw vs 3000W rating |
| 5 | Internal fault | Service centre |

Power LED on with fault LED flashing = fault present; both flashing =
standby. Cable sizing from the manual (3000W: 90mm² to 2m, 120mm² to 3m;
450A fuse) – undersized DC cable is the recurring install fault behind
under-voltage flash-1 trips under load.

---

## 25. Worked example: iTechWorld iTECH120X PRO 120Ah lithium

Battery brand sections are mostly wasted space – section 0 carries the settings. This
one stays because the numbers are useful when an owner sends an app screenshot.

**Source:** iTechworld AU product specifications (the manual itself was not retrieved;
these are the manufacturer's published figures, and the app is the authority)

| Spec | Value |
|---|---|
| Nominal | 12.8V, 120Ah usable (C20), prismatic cells |
| Recommended charge voltage | 14.4V; recommended charge current 1–60A |
| Max charge current | 100A |
| BMS charge cutoff | 15V |
| BMS low voltage cutoff | 10.5V on the current listing (older kit listings say 8.5–9V – read the app) |
| Discharge | 150A continuous (175A for 5 min), 430A for 5s peak |
| Monitoring | Bluetooth app: pack voltage, current, SoC, individual cell voltages, alarms, cycles |

**Triage value:** the app screenshot *is* the evidence. Cell-voltage spread under load
separates a struggling cell or BMS event from a charging problem faster than any
multimeter photo. "Battery dead, charger healthy" on this class of battery is usually a
BMS low-voltage cutoff after a load event – the question is what ran it down and whether
it will take charge again.

---

## Adding a model

Six fields, and only these:

1. Brand, model, category.
2. Specs that change a diagnosis – voltage thresholds, current limits, cable size.
3. Owner-readable signal – LED, display, app message.
4. Error codes with meaning.
5. Settings defaults that get changed wrongly.
6. Manual URL.

Batteries are the exception. Do not add a brand section – add the chemistry row in
section 0 if it is genuinely new, and note only the BMS cutoffs or app behaviour that
differ. Most will not.

Then, separately, your own field: **what you've actually seen fail on it.** That column is
the only part of this file no competitor can copy.
