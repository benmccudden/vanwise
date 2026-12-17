# Triage report – one page

Delivered as a PDF, plus annotated photos, plus a 2-minute video.
One page when printed. If it runs to two, cut something.

**Rules of the document**

- Write like you talk. No "furthermore," no "it is recommended that."
- Every claim points at evidence – "photo 2," "your video at 0:18."
- Always give a verdict. "It could be several things" is what they paid you to avoid.
- Never use the words *inspection*, *certificate*, *roadworthy* or *compliance*.
- On 12V, never name a device until the correct voltage is confirmed at its terminals,
  under load. A loose lug looks exactly like a dead charger, and it's fifty times cheaper.
- Name what would change your mind. It's the single most credibility-building line
  in the document.
- Section 7 always ends in one verdict: **Owner DIY** (steps in the video),
  **Guided DIY** (owner does it, you check photos), or **Licensed/mobile
  repairer**. DIY scope is owner-safe 12V checks only – never gas or 240V
  instructions beyond "isolate it and call."

---

## The template

> **VANPULSE ASSESSMENT**
> [Van make and model]
> Report [ref] · [date] · Prepared by Ben
>
> ---
>
> ### 1. What you told me
> [Two lines. Repeat it back accurately – this is how they know you read it.]
>
> ### 2. What I think it is
> **[Plain-language cause.]**
> Confidence: **Likely** / **Possible** / **Unclear from the photos**
>
> ### 3. Why I think that
> [Two or three sentences, referencing the specific photos and video.]
>
> ### 4. Safety and travel
> **Verdict: [Safe to use] / [Safe with limits] / [Stop and get it looked at before you move]**
> [One or two sentences of plain instruction. No hedging.]
>
> ### 5. Try this first (free)
> 1. [Check] – if [result], it's [meaning].
> 2. [Check] – if [result], it's [meaning].
> → Stop after 10 minutes. Don't dismantle anything.
>
> ### 6. What it'll take to fix
> Likely part: [name] · [OEM number] · typically [$X–$Y], supply only
> Labour: [hours]
> **Price band: [$X–$Y]** fitted
> Could go higher if: [the specific thing that changes the number]
> Part prices: use `triage/parts-prices.md` – never quote a part when the cause is still
> open, and never quote one you cannot put a number and a date against.
>
> ### 7. DIY or licensed?
> **Verdict: [Owner DIY – steps in the video] / [Guided DIY – do it with me checking your photos] / [Licensed/mobile repairer]**
> [One or two lines: why this verdict, and what scope it touches (12V only / 240V / gas).]
>
> ### 8. Your brief – send this to any repairer
> ```
> [Van]. [System]. Fault: [symptom].
> Confirmed: [what's been ruled out – e.g. works on 240V, fails on 12V].
> Suspected: [cause]. Likely part: [part].
> Photos and video available. Located [suburb], [travelling / stationary].
> Please quote supply and fit as one fitted price.
> ```
> If a training module exists for this fault (friend's portal, later): add one line
> under the brief – "Watch first: [module name] ([link])". Leave it out until it exists.
>
> ### 9. What would change my mind
> [The one finding that would point somewhere else – e.g. "If the fridge also
> fails on gas, it's the cooling unit, not the element, and the numbers change
> completely."]
>
> ### 10. If it turns out to be something else
> Message me. If I got it wrong, re-diagnosis is free and the $39 is refunded. If I can't give you a clear next step, you don't pay.
>
> ---
> *This is a remote opinion based on your description, photos and video. It is not
> an inspection or a certificate. Gas and electrical work must be carried out by a
> licensed tradesperson. Part prices are indicative retail at the time of writing,
> supply only, freight extra. Valid for 30 days.*
>
> Ben · 0490 828 476

---

## Filled example

> **VANPULSE ASSESSMENT**
> Jayco Silverline, 2018 – Dometic RMD 8555
> Report T-014 · 12 Jan · Prepared by Ben
>
> **1. What you told me**
> Three-way fridge. Works on 240V at the park, won't cool on 12V while you're
> driving. Freezer section seems okay. You're at Bargara and move on Friday.
>
> **2. What I think it is**
> **The 12V element, or the 12V feed to the fridge is not reaching it.**
> Confidence: **Likely**
>
> **3. Why I think that**
> It cools properly on 240V and the freezer is fine, so the gas circuit and the
> cooling unit are both healthy. That leaves the 12V side. In your photo 3 the
> fridge terminal block looks dry and undamaged, so I'd look at the element
> itself or at the supply – the fuse at the van end and the aux pin in your
> Anderson plug.
>
> **4. Safety and travel**
> **Verdict: Safe with limits.** Nothing here is a hazard. Run the fridge on gas
> while you're travelling or on 240V when you're plugged in, and treat 12V as
> unavailable. Don't run the fridge on gas while the van is moving through a
> tunnel or on a ferry – shut the bottle.
>
> **5. Try this first (free)**
> 1. Check the 12V fuse for the fridge in the van's fuse panel – if it's blown,
>    that's your fault and a $5 fix.
> 2. With the van connected to the car and the engine running, test for 12V at
>    the fridge terminal block with a multimeter – no power there means the feed,
>    not the element.
> → Stop after 10 minutes. Don't pull the fridge out.
>
> **6. What it'll take to fix**
> Likely part: Dometic 12V element, 170W (Dometic 2890170521) – about $150–$200 supply
> only. If the feed is the fault instead, it is a fuse and a terminal: under $20.
> Labour: 1–1.5 hours
> **Price band: $250–$450** fitted
> Could go higher if: the feed has to be re-run from the tow plug, which is a
> couple of hours of labour.
>
> **7. DIY or licensed?**
> **Verdict: Mobile repairer** (not a DIY job beyond the checks in section 5).
> It's a fridge-out job and doesn't need a workshop or a licensed trade – no gas
> or 240V work involved.
>
> **8. Your brief – send this to any repairer**
> ```
> 2018 Jayco Silverline, Dometic RMD 8555 3-way fridge.
> Fault: cools on 240V, does not cool on 12V while driving. Freezer OK.
> Confirmed: gas circuit and cooling unit working on 240V.
> Suspected: 12V element or 12V supply/fuse.
> Photos and video available. Located Bargara, travelling Friday.
> Please quote supply and fit as one fitted price.
> ```
>
> **9. What would change my mind**
> If it also fails on gas, the cooling unit is suspect, and that's a $900+ job or
> a new fridge. Test it on gas before you spend anything.
>
> **10. If it turns out to be something else**
> Message me. If I got it wrong, re-diagnosis is free and the $39 is refunded. If I can't give you a clear next step, you don't pay.

---

## Filled example – 12V (the launch branch)

> **VANPULSE ASSESSMENT**
> Jayco Journey, 2019 – 2 × 100Ah AGM, Victron Orion 12/12-30
> Report T-014 · 8 Mar · Prepared by Ben
>
> **1. What you told me**
> Fridge won't cool on 12V while you're driving. Works on gas and on 240V at the park.
> The Orion shows green when the engine starts. You're at Cotton Tree and move on Sunday.
>
> **2. What I think it is**
> **Voltage is being lost in the feed from the car, not in the fridge.**
> Confidence: **Likely**
>
> **3. Why I think that**
> Your photo 4 shows the auxiliary pin sitting proud of the housing in the 12-pin plug –
> it's not fully seated. In the video at 0:14 the fridge light dims when the compressor
> starts. That's a high-resistance joint, not a failed element: an element that's gone
> doesn't come back when the load drops.
>
> **4. Safety and travel**
> **Verdict: Safe with limits.** Nothing here is a hazard today. Run the fridge on gas
> while travelling and on 240V when you're plugged in. Don't keep pushing it on 12V –
> a joint that's dropping voltage is a joint that's heating up.
>
> **5. Try this first (free)**
> 1. With the engine running and the fridge on 12V, measure at the fridge terminal block.
>    Under 12.0V means the feed, not the fridge. → 13.5V or more means the element.
> 2. With the meter still connected, wiggle the plug at the car. A jumping reading
>    confirms the joint.
> → Stop after 10 minutes. Don't pull the fridge out.
>
> **6. What it'll take to fix**
> Likely part: 12-pin plug pin and housing kit – about $25–$45 retail, supply only.
> Labour: 0.5–1 hour, including a voltage-drop test after
> **Price band: $120–$180** fitted
> Could go higher if: the cable has also rubbed through behind the plug, which is another
> hour and a new run.
>
> **7. DIY or licensed?**
> **Verdict: Owner DIY is not the play here – mobile repairer.**
> No licensed trade involved, but re-pinning a tow plug correctly is a
> ten-minute job for someone with the pins and the crimp tool, and a week of
> chasing faults for someone without.
>
> **8. Your brief – send this to any repairer**
> ```
> 2019 Jayco Journey, 2x100Ah AGM, Victron Orion 12/12-30.
> Fault: fridge does not cool on 12V while driving; works on gas and 240V.
> Confirmed: 14.1V at the battery, 10.2V at the fridge terminal with engine running.
> Suspected: high resistance at the 12-pin auxiliary pin (pin not fully seated).
> Photos and video available. Located Cotton Tree, travelling Sunday.
> Please quote supply and fit as one fitted price.
> ```
>
> **9. What would change my mind**
> If a re-pinned plug delivers 13.5V at the fridge and it still doesn't cool, the element
> is the next suspect and the job roughly doubles.
>
> **10. If it turns out to be something else**
> Message me. If I got it wrong, re-diagnosis is free and the $39 is refunded. If I can't give you a clear next step, you don't pay.

---

## Delivery checklist

- [ ] Submission PDF downloaded from Tally and filed with the photos/video in the
      job folder – this is the readable copy (dashboard/Sheet show UUIDs for
      choice answers; use `tools/read-submissions.py` for a readable CSV)
- [ ] DIY/licensed verdict written in section 7 and said out loud in the video
- [ ] PDF exported, named `Triage-[ref]-[surname].pdf`
- [ ] Photos annotated – circle the fault, arrow to the terminal, label the part
- [ ] Video recorded and checked for sound before sending
- [ ] Email written in three lines, not a paragraph
- [ ] Job ref logged in the spreadsheet with the price band and the verdict
- [ ] Diary note: follow up in 10 days – did it turn out to be what you said?
      (This is the dataset. Do not skip it.)
