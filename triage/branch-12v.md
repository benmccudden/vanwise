# Branch – 12V and charging

The only fully built branch at launch. Everything else falls back to the generic four
questions until a category has earned its own tree.

**The rule this branch is built on:** a 12V fault is a *power delivery* problem until
proven otherwise. Loose terminal, bad crimp, pin backed out, corroded lug, cable too
thin. The device is the last suspect, not the first. Build every question to test
delivery before it tests the box.

**Target:** eight screens, under three minutes, most of them taps.

---

## Base rate – 70 / 15 / 15

Out of every ten 12V jobs the author attends, roughly:

- **7 are physically wrong** – wiring, a connector, a terminal, a crimp. On the plumbing
  side, a split hose is the same class of fault.
- **1–2 are a setting** – a device needs changing or resetting. No part, no replacement.
- **1–2 are the device** – faulty, or due for upgrade or replacement.

Three consequences, and they shape everything below:

1. **Spend the early screens proving delivery, not reading error codes.** Seven in ten
   times the fault is upstream of the device. The error code is a shortcut once you're
   there, not the place to start.
2. **The setting cases are the best value you'll ever sell.** Ten minutes, no parts, and
   the owner's problem is gone. They're also the story that gets told in the caravan park,
   which is worth more than the fee.
3. **The upgrade cases carry the money.** A $150 re-terminate is trust; a lithium and
   solar install is revenue. Do the 70% honestly and the 15% sells itself.

---

## Q1 – Safety (inherited, never skipped)

Smell of gas · burning smell, smoke, scorch marks · sparks, or a terminal hot to touch ·
battery swollen, hot, leaking or hissing · none of these.

Anything but "none" ends the form and shows the free emergency screen. No payment taken.
Safety answers are always free and never behind the $39.

---

## Q2 – Does everything work normally on 240V?

- Everything works on 240V, 12V is dead
- Some things work on 240V, some don't
- Nothing works on 240V either
- Haven't tried / no 240V available

**This is the split.** "Everything works on 240V" means the battery and the distribution
are fine and the fault is in charging or in the 12V feed. "Nothing works on 240V either"
means the battery itself, or the main earth.

---

## Q3 – What's affected?

- Everything on 12V
- One circuit (lights, pump, fridge, one power point)
- Charging only – everything runs, nothing puts power back
- One appliance, everything else fine
- It's intermittent
- Not sure

---

## Q4 – Battery

Type: lead-acid / AGM / gel / lithium / not sure
(Chemistry sets the profile, not the brand – see `component-db.md` section 0.)
Age: under 1 year / 1–3 / 3–5 / over 5 / don't know

Lead-acid and lithium have almost no overlap in failure modes. The age brackets most of
the "is it just tired" cases out before any diagnosis happens.

---

## Q5 – What does the monitor say?

Three numbers and a photo, or "no monitor":

- State of charge: ____ %
- Voltage: ____ V
- Current: ____ A – and is it **+** or **–**?

Photo: the screen, or the app's status page.

**Three things to read from this, in order:**

1. **Amps positive with the engine running** = something is charging. Amps negative with
   everything off = something is draining.
2. **SoC 100% but volts under 12.4V** = the monitor is bypassed or unsynced. Wiring, not
   the shunt.
3. **Volts under 12.0V with a load on, at rest** = battery or delivery. That's the test
   that matters – resting volts alone prove nothing.

No monitor? Ask for a multimeter reading at the battery with everything off, and again
with the biggest load running. The difference is the diagnosis.

---

## Q6 – What are the lights and the app saying?

One answer per fitted device. Auto-filled from the model list in `component-db.md`.

| Device | Options |
|---|---|
| DC-DC | Green off / green on / green blinking / blue blinking fast / error number / don't know |
| Solar controller | Charging / off / error number / app says why / don't know |
| Battery monitor | Normal / SoC wrong / no reading / midpoint alarm |
| Inverter | Green / orange / red / no lights / alarm |

Free text box alongside: *"copy the exact words or number – 'Error 38', 'engine shutdown
detected', 'blue light flashing twice'."*

**This is the highest-value screen in the form.** An error number turns a 20-minute
diagnosis into a two-minute one, and the customer can read it off a screen.

---

## Q7 – When does it fail?

- All the time
- Only under load – fine until something big switches on
- Only when hot, or after a long drive
- Only while driving, fine parked
- Only on solar, fine on everything else
- Only after a rough road
- Can't tell

**This is the physical-fault discriminator.** "Only under load", "only when hot" and
"only after a rough road" are almost always terminations. "Only while driving" is the
tow plug or the DC-DC. "Only on solar" is the PV side. "All the time" points at the
battery or a fuse.

---

## Q8 – Has anything changed recently?

New battery · new charger or DC-DC · new solar · new appliance or inverter · rewired or
added a circuit · water ingress or damage · nothing.

New lithium on an old lead-acid profile is the single most common self-inflicted fault in
this category. Ask before you diagnose. The right voltages for whatever they changed to
are in `component-db.md` section 0 – check the settings photo against that table, not
against a brand manual.

---

# Routing rules

Route by **cause and risk**, never by price. Each row is: what the answers point to, the
check that confirms it, the price band, and where it goes.

| # | Pattern | Likely cause | Confirm with | Price band | Route | Verdict |
|---|---|---|---|---|---|---|
| A | Dead on 12V, fine on 240V, monitor normal, no charging | Main fuse, isolator, master switch, main earth | Voltage at the fuse block vs at the battery | $40–$250 | Mobile | Safe with limits |
| B | One circuit dead, rest fine | Circuit fuse, wiring, the device | Fuse continuity, voltage at the device | $40–$150 | Often DIY | Safe |
| C | Fine until load, dims or cuts out, warm terminal, intermittent | Termination, crimp, corrosion, undersized cable | Voltage drop under load over 0.5V; wiggle test | $100–$200 | Mobile | Safe with limits |
| D | Low resting volts, charges fast and dies, 4+ years old | Battery at end of life | 10A load test; volts below 12.0V in a minute | $300–$1,500 | Mobile | Safe with limits |
| E | Charging only – car side | DC-DC settings, ignition signal, cable, fuse, alternator | Input volts at the charger with engine running; app status | $150–$900 | Mobile / auto elec | Safe |
| F | Charging only – solar | PV below battery+5V, shade, MC4, controller setting, BMS | PV volts vs battery volts at the controller | $80–$800 | Mobile | Safe |
| G | Charging only – 240V | Charger, fuse, lead, wrong charge profile | Charger output volts and amps at the battery | $150–$800 | Mobile | Safe |
| H | Monitor disagrees with reality | Load bypassing the shunt, or never synced | Clamp meter vs shunt reading | $0–$200 | Mobile | Safe |
| I | Device shows an error | Decode from `component-db.md` | Code + the setting it points at | Varies | Mobile | Safe with limits |
| J | Inverter cuts out at high load | Cable, fuse, voltage sag, over-temp | Input volts at the inverter terminals under load | $150–$500 | Mobile | Safe with limits |
| K | Battery hot, swollen, leaking, hissing | BMS failure, overcharge, internal fault | Visual only – do not test | Replacement | **Emergency** | **Stop** |
| L | Water ingress, damaged cable, DIY wiring | Physical damage | Photos of the run | Varies | Inspect, may decline | Safe with limits |
| M | Lithium BMS has shut down | Low temperature, over-current, cell imbalance | BMS app event log | $0–$1,500 | Advise first | Safe with limits |

**Two hard rules for using the table**

1. Don't name a device as the cause until the correct voltage is confirmed **at its
   terminals, under load**. If delivery is unproven, the diagnosis is unproven.
2. When two rows fit, price the cheaper one first and say so. "It might be the $900
   charger or the $15 lug – test the lug first" is the answer that earns the referral.

---

## The physical check behind every route

Four tests, in this order. They find the author's top four failures in ten minutes.

**Voltage drop.** Load on. Battery positive to device positive, then battery negative to
device negative. Under 0.3V healthy, over 0.5V is the fault.

**Wiggle.** Load on. Move each cable at its terminal, then each plug. Reading jumps =
found it.

**Heat.** Ten minutes under load, back of the hand on each terminal and plug for five
seconds. Can't hold it there? It's hot – a fault. Too hot to touch, or hot plastic smell?
Stop and isolate.

**Pull.** Every terminal and every crimp. The Orion manual says pull-test the
connections; it's in there because it's the fastest find on the van.

---

## The photo set (what to ask for, not "photos of the fault")

Owners photograph the box. Ask for these five, and the diagnosis is usually visible:

1. Battery posts, top down, both terminals, close enough to see corrosion and lug type.
2. The fuse block or shunt – every connection visible.
3. The terminal block on the device showing the error.
4. The plug face – 12-pin, Anderson or MC4, both halves.
5. The run as a whole, from a step back, so cable routing and rubbing is visible.

Plus a 20-second video: switch the big load on, hold the camera still on the monitor or
the lights, and say what happens. Talk while filming.

---

## When to decline

- **240V wiring, or the AC side of an inverter** – licensed electrician. Triage the DC
  side, hand over the 240V.
- **Gas** – licensed gas fitter. No phone diagnosis, no exceptions.
- **Refrigerant** – ARC licensed.
- **Structural, chassis, underbody (NSW)** – not this branch.
- **Anything the photos can't show and the owner can't safely access** – decline, and say
  why. A refused job with a reason builds more trust than a guess.

---

## Report lines per outcome

Use these as the seed for section 2 and section 6 of the report. Cause first, confidence
second, money third.

- **Termination:** "The 12V isn't arriving at the device – the joint is losing voltage
  under load. Likely $100–$200 to re-terminate and test. Confidence: likely."
- **Battery:** "The battery is at the end of its life, not the charging system. Likely
  $300–$550 fitted. Confidence: likely."
- **DC-DC settings:** "The charger is working correctly and switching itself off because
  it thinks the engine stopped. Probably a settings change, not a part. $0–$150.
  Confidence: possible – one photo of the app settings confirms it."
- **Shunt bypass:** "Your monitor is honest; something is wired around it. $0–$200.
  Confidence: likely."
- **Device:** "This one is the device. [Part], $X–$Y fitted. Confidence: possible until
  the terminals are proven."
- **Unknown:** "I can't separate these two from the photos, and they're $700 apart. Here's
  the one test that settles it – do that before you spend anything." Charge for this. It's
  the most valuable answer on the page.

---

## Settled

- **No thermal camera.** The heat test is the back of the hand for five seconds. If you
  can't hold it there, it's hot. No gadget needed, and the evidence the paid product relies
  on stays visual – discolouration, melted insulation, corrosion, strand count.
- **Re-terminate and test: $100–$200.** Low end at the battery or in the open; high end
  behind a fridge, inside a loom, or up under the van. Add travel beyond about 25km.

## Who attends the job

"Mobile" in the routing table means a vetted mobile repairer from the bench – not the
author. At launch the author diagnoses and routes; he doesn't attend. Price bands are what
a repairer charges, so they need checking against real quotes – three per category – before
the pages publish.

Batch by park: three jobs in one park is one drive and three callouts. Schedule by
location, not by job. That's the concierge's operational advantage, and it's the reason a
booking is worth paying for.
