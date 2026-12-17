# Cause match priors – research and proposed values

Researched 15 Dec 2026. **Updated same day: Ben replaced percentages
with a five-point likelihood scale in the builder** (Highly likely →
Likely → Possible → Unlikely → Highly unlikely), stepped up or down per
job. The percentages below are the research tiers behind those labels,
not statistics: web sources have no denominator (nobody posts "my fuse
was fine"), so frequency claims are ordinal (Common ≈ 30–45%,
Occasional ≈ 6–20%, Rare ≈ 1–5%), scaled per branch to sum to about 100.
Ben's per-job steppers override any of this, and his own confirmed-cause
history (a later phase) is the only source that can turn tiers into real
base rates.

Scale mapping used in the builder: research tier ≥20% → Highly likely,
8–19% → Likely, 4–7% → Possible, 2–3% → Unlikely, 1% → Highly unlikely
(DIY verdicts ranked instead: licensed Highly likely, guided Likely,
owner Possible). Resulting defaults: 12v feed Highly likely, element
fridge branch feed+element Highly likely, water pressure switch Highly
likely, other fuse/earth/terminal Highly likely.

## Sources used

Manufacturer / high trust:

- REDARC AU support: BCDC fault codes and "not charging from vehicle/solar
  input" articles (undersized cable, poor connections, faulty fuse
  protection are the listed causes in that order; poor/no earth has its own
  fault codes).
  <https://au.support.redarcelectronics.com/hc/en-au/articles/13752638813583-Why-is-my-BCDC-Classic-or-Core-not-charging-from-the-vehicle-input>
- Dometic NRX operating manual troubleshooting table (DC fuse, vehicle
  fuse, discharged battery, ignition, low-voltage cut-off, blocked vents,
  loose/corroded cables, undersized cable cross-section).
  <https://trailerpartsdirect.com.au/wp-content/uploads/2024/01/dometic-nrx-fridge-operating-manual-2.pdf>
- Caravan Compare guides collating Thetford/Dometic/Jayco guidance
  (D+ signal required for 12V fridge mode; no-12V checks are engine/fuse;
  poor cooling = vents, level, door seal, ice).
  <https://caravancompare.com.au/guides/caravan-fridges>
  <https://caravancompare.com.au/guides/caravan-hot-water-systems>
- BCF 12V RV water pump manual troubleshooting table (bad connection,
  short, fuse, faulty pressure switch, priming failures).
  <https://www.bcf.com.au/on/demandware.static/-/Library-Sites-bcf-shared-library/default/product-manuals/WaterPumps_Manual.pdf>

Repairer / retailer guides (medium trust):

- Outcamp AU, "Caravan Battery Not Charging While Towing" (voltage drop
  and light-duty plug circuits dominate; ignition trigger/fuse/low-voltage
  shutdown stop DC-DC chargers).
  <https://outcamp.com.au/blogs/caravan-accessories/caravan-battery-not-charging-while-towing>
- Western Caravans (AU repairer): pump cycling = leak; pump runs but no
  water = empty tank, airlock, blocked strainer, split intake hose,
  diaphragm failure; won't start = switch, fuse, pressure switch.
  <https://westerncaravans.com.au/caravan-water-pumps-melbourne>
- Water Pumps Now (AU specialist): pressure switch failure is a main
  reason 12V pumps stop; common burnout reasons are pressure imbalance,
  air, head pressure, running dry.
  <https://waterpumpsnow.com.au/faq/12v-water-pumps-most-asked-questions-and-answers>
- Campsmart AU, Barrons AU/UK, KamperHub, Big Lap Bible, Eurosparx:
  loose/corroded terminals and bad earths are the recurring first checks;
  blown fuses per circuit; parasitic drain for overnight-flat batteries.
- Travellers Autobarn: pump running but no water is most commonly an
  air-lock; silent pump is most commonly a blown fuse.

Forums (low trust, discovery only): Caravaners Forum D+ threads (AES
fridges not switching to 12V with supply present at the plug – D+/ignition
signal and element both feature, element often tests good).

---

## 12V / charging branch

Current builder priors sum to 100. Evidence says cable/connection/earth
causes are under-weighted and two causes are missing entirely.

| Cause (short label) | Current | Proposed | Tier | Evidence |
|---|---:|---:|---|---|
| Feed voltage lost before it arrives | 40 | 28 | Common | Redarc lists undersized cable + poor connections first for BCDC no-charge; Outcamp: voltage drop is the usual towing-charge failure |
| Termination/cable dropping under load | 14 | 16 | Common | Redarc AU: poor/loose connections and heat at fuse holders; KamperHub flicker = voltage drop |
| Device itself failed, supply sound | 18 | 12 | Occasional | Diagnosis of exclusion in manuals once supply is proven |
| Bad earth return (chassis/battery negative) – NEW | – | 10 | Common | Redarc has dedicated poor/no-earth fault codes; Campsmart/KamperHub earth section is a first check |
| Battery at end of life | 8 | 8 | Occasional | Resting-voltage guidance (Campsmart, Luxury RV WA) |
| Charger not charging | 8 | 8 | Occasional | Redarc: faulty fuse protection (blade fuses/breakers) fails over time and stops charging |
| Parasitic drain overnight – NEW | – | 6 | Occasional | KamperHub: overnight flat = drain (pump cycling, fridge left on 12V, memory circuits, USB chargers) |
| Solar not contributing | 5 | 5 | Occasional | Redarc solar input article: same cable/connection/fuse causes plus damaged panels and low light |
| Monitor/shunt reading wrong | 3 | 2 | Rare | Barrons: compare panel reading with a meter at the posts |
| Inverter cutting out on sag | 2 | 2 | Rare | Barrons symptom table (sag vs own limit) |
| Water in wiring / hand rewired | 1 | 2 | Rare | Eurosparx/Big Lap Bible: moisture at crimps, chafed runs |
| Lithium BMS shutdown | 1 | 1 | Rare | Existing component-db knowledge; little public frequency signal |

Proposed sum: 100.

## Fridge branch

Evidence shift: supply-side (fuse, D+ signal, tow pin, thin cable) is at
least as common as element failure for "works on gas/240V, dead on 12V" –
Dometic's own table leads with fuses/battery/ignition, and forum threads
repeatedly resolve to D+ or supply with the element testing good.

| Cause (short label) | Current | Proposed | Tier | Evidence |
|---|---:|---:|---|---|
| 12V feed not reaching fridge (fuse, D+, tow pin) | 35 | 40 | Common | Dometic manual fault table; Caravaners Forum AES threads (D+ missing with 12V present at plug); Thetford: 12V needs D+ signal |
| 12V element failed | 35 | 28 | Common | Real and common, but frequently over-diagnosed before supply is proven (element resistance often tests in spec) |
| Gas burner, jet or ignition | 10 | 10 | Occasional | Thetford/Dometic checks: empty bottle, valve shut, air in line, burner/jet |
| Cooling unit failed | 8 | 8 | Occasional | Manuals: fails on every source |
| Out of level or vents blocked | 5 | 6 | Occasional | Thetford: blocked vents, off-level, door seal, ice on fins cause poor cooling |
| Control board or thermistor wrong | 4 | 5 | Rare | Manuals: warning triangle/beeps and error codes point here |
| 240V element or inlet fault | 3 | 3 | Rare | Manual 240V checks |

Proposed sum: 100. No label changes; the feed hint gains "D+ signal" emphasis.

## Water, pumps and plumbing (new branch)

The intake already accepts this category; the report builder has no water
branch. Proposed new branch, all causes new:

| Cause (short label) | Proposed | Tier | Evidence |
|---|---:|---|---|
| Pressure switch failed or out of adjustment | 22 | Common | Water Pumps Now AU: switch failure is a main reason pumps stop presenting as a dead pump; BCF manual table |
| Pump motor or diaphragm failed | 18 | Common | BCF manual (locked drive); Western Caravans: diaphragm failure after intake checks |
| Air in lines / lost prime (tank ran dry or refilled) | 15 | Common | Travellers Autobarn: pump running with no water is most commonly air-lock; Practical Caravan same |
| No power at pump: fuse, switch, corroded connection | 15 | Common | Camping World/Barrons: fuse and switch first; Western: corroded connections, low volts from thin wiring |
| Leak bleeding pressure (fitting, hose, tap, relief valve) | 12 | Occasional | Western Caravans: cycling with taps closed = leak at tap, fitting or relief valve |
| Blocked strainer/filter or kinked/split intake hose | 10 | Occasional | Western: blocked strainers and split intake hose are usual no-water causes; FRVA: inlet air leaks at clamps |
| Hot-water side: bypass left in bypass, element/thermostat/cut-out | 8 | Occasional | Caravan Compare HWS guide: tank-full and bypass checks first; thermal cut-out trips are licensed work |

Proposed sum: 100. Implementation adds water parts (pump unit, pressure
switch, hose/fitting kit, hot-water element/thermostat marked 240V hazard)
with "quoted at the time" bands until Ben supplies invoice prices.

## Something else / general (fills the empty other branch)

| Cause (short label) | Proposed | Tier | Evidence |
|---|---:|---|---|
| Fuse/breaker blown or isolator/main switch off | 25 | Common | Campsmart/Barrons: per-circuit fuse is the first check when one appliance dies |
| Bad earth connection | 20 | Common | Campsmart earth section; KamperHub: corroded earth strap causes more 12V problems than anything else |
| Loose/corroded terminal or crimp | 20 | Common | Big Lap Bible: loose/corroded connections cause more caravan electrical problems than any single issue |
| Appliance/device itself failed | 13 | Occasional | Manuals/retailer guides: device diagnosis after supply proven |
| Chafed, damaged or water-affected wiring | 12 | Occasional | Eurosparx: vibration-loosened and rodent/chafe-damaged wiring; moisture at crimps |
| Aftermarket wiring fault | 10 | Occasional | Existing builder wording; recurring forum theme, weak frequency signal |

Proposed sum: 100.

---

## Implementation notes (after approval)

- Update priors/hints in `CAUSE_OPTIONS` as likelihood levels; add 12v earth + drain causes.
- Add `water` branch to `report-assemble.js` (causes, checks, changes,
  part defaults/matches, water parts) and map the intake category to it
  in `site/app.py`.
- Fill `other` causes. DIY verdict priors and other part priors unchanged
  this round.
- Extend `tools/test-report-assemble.js`: branch priors sum to ~100,
  water/other options sane, labels unchanged elsewhere. Re-run
  `tools/test-site.py`.
