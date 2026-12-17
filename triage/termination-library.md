# The termination library

The asset. Not the error-code table – that's published, free, and identical for every
competitor. This is the thing built one job at a time that nobody can copy.

**What it is:** a photo record of every physical failure you find, with what the owner
reported, what it actually was, what it cost, and what fixed it. Fifty of these is worth
more than any amount of written content, because it lets you look at a stranger's photo
and say "that's the third one of those this month" – which is the entire product.

**Why it works:** the failure mode is physical, so it photographs perfectly. A burnt lug
is unambiguous in a way that "the fridge isn't cooling" never is.

**Why it's the priority asset:** seven in ten jobs are physical – wiring, connector,
terminal, crimp, split hose. So this library covers 70% of the work, which is the part
you can see, prove and price. The 15% that's a setting and the 15% that's a device don't
need a photo library. They need a decision tree, and you already have one.

---

## The schema

One row per fault found, in a spreadsheet. Ten columns, no more.

| Field | Notes |
|---|---|
| ID | `T-001` – matches the job ref |
| Date | |
| Van | Make, model, year |
| Location of fault | Battery post / tow plug / MC4 / device terminal / behind fridge |
| Reported symptom | The owner's words, not yours |
| Actual fault | One line. "Crimp pulled out of lug under load" |
| Cable / connector type | 6mm² lug, 12-pin aux pin, MC4 pair, 50A Anderson |
| Cause classification | Loose / bad crimp / corrosion / pin backed out / rubbed through / undersized / heat damage / water |
| Fix and parts | "Re-crimped, new lug, $18" |
| Time and price | 0.5h, $120 |
| Photo ref | Filename or folder |
| Follow-up result | Did the fault stay fixed? (10-day check) |

That last column is the one most people skip and the one that makes the data trustworthy.

---

## The seven failure classes

Every job gets classified into one of these. If it fits none, that's a new class and
worth noting.

1. **Loose** – screw or clamp terminal not tight, worked loose with vibration.
2. **Bad crimp** – never properly compressed, or compressed with the wrong tool.
3. **Corrosion** – green or white bloom, usually at a battery post or an exposed plug.
4. **Pin backed out** – the terminal has retreated inside the housing; looks connected,
   isn't.
5. **Rubbed through** – cable chafed on a chassis edge, grommet, or through a bulkhead.
6. **Undersized / heat** – cable or connector too small for the current; insulation
   discoloured, plastic deformed, terminal blue or black.
7. **Split hose or perished fitting** – the plumbing version of the same story: the part
   is fine, the thing joining it isn't.

---

## The photo protocol

Four shots per fault, taken before the repair. This is the discipline – after the fix,
the evidence is gone.

1. **Context** – step back, show where in the van it is. The viewer needs to know what
   they're looking at.
2. **The fault** – close, in focus, with something for scale (a finger, a screwdriver
   tip). Phone torch on, but don't blow out the detail.
3. **The whole component** – the plug face, the terminal block, the battery top.
4. **The evidence** – heat discolouration, corrosion, the strand count in the crimp, the
   rubbed spot. This is the shot that makes the point.

**Rules:** daylight or a torch, never flash straight on metal. Get the camera level with
the surface, not above it. Take the wide shot first, then move in – a photo you can't
place is useless. Same four shots every time, so the library sorts.

---

## What to write

One paragraph per fault, in the owner's language, because this is the raw material for
every page you'll ever write:

> **T-014 – 2018 Jayco Silverline.** Owner reported the fridge not cooling on 12V while
> driving, worked fine on gas. Found the auxiliary pin in the 12-pin plug had backed out
> of the housing and was only touching intermittently. 10.2V at the fridge with the
> engine running, 14.1V at the battery. Re-pinned the plug and tested: 13.4V at the
> fridge. $120, 40 minutes. Ten days later: still cooling on 12V.

That's a page section, a Facebook post, a video script and a price justification in one
paragraph.

---

## Where it gets used

| Output | How the library feeds it |
|---|---|
| The free pages | "The three failures I see most" – ranked by real frequency, not by guess |
| The branch | The "when does it fail" options are drawn from real patterns |
| The price bands | Actual parts and labour, not estimates |
| The photo ask | The five-shot list exists because these four shots proved readable |
| The $39 pitch | "Send me a photo of your terminals" only works if you can read them |
| The report | Comparable case: "I saw this exact fault on a 2019 van last month" |
| The software, later | This is the training set for routing and price estimation |

---

## Volume and cadence

- **Log every job from day one.** Including the boring ones – especially the boring ones,
  because boring is frequent.
- **Photograph before you fix**, every time. Missing photos is the only way this fails.
- **Fifty rows** is the point where the library starts being more useful than the
  manuals. At three jobs a week, that's four months.
- **Review monthly**: which class is most common, which location, which van age. That
  review is what tells you which page to write next and which branch to build next.

The 10-day follow-up in the report template exists to fill the last column. It's the
cheapest market research in the business and the only way to know if your diagnosis was
right.
