#!/usr/bin/env node
/* Proof that the assembled report reads like the finished examples.
 *
 *   node tools/test-report-assemble.js
 *
 * Prints both worked jobs and fails on the things that would embarrass us:
 * an em dash, a missing section, a warning on a good report, or a clean bill
 * of health on a bad one.
 */
"use strict";

const R = require("./report-assemble.js");

const FRIDGE = {
  ref: "T-014",
  date: "12 Jan",
  branch: "fridge",
  van: "Jayco Silverline, 2018 \u2013 Dometic RMD 8555",
  toldYou:
    "Three-way fridge. Works on 240V at the park, won't cool on 12V while you're " +
    "driving. Freezer section seems okay. You're at Bargara and move on Friday.",
  cause: "The 12V element, or the 12V feed to the fridge is not reaching it.",
  confidence: "Likely",
  why:
    "It cools properly on 240V and the freezer is fine, so the gas circuit and the " +
    "cooling unit are both healthy. That leaves the 12V side. In your photo 3 the " +
    "fridge terminal block looks dry and undamaged, so I'd look at the element " +
    "itself or at the supply \u2013 the fuse at the van end and the aux pin in your " +
    "Anderson plug.",
  safety: "limits",
  safetyExtra:
    "Run the fridge on gas while you're travelling or on 240V when you're plugged " +
    "in, and treat 12V as unavailable. Don't run the fridge on gas while the van is " +
    "moving through a tunnel or on a ferry \u2013 shut the bottle.",
  checks: ["fuse", "terminal"],
  part: "dometic12",
  labour: "1\u20131.5 hours",
  band: "$200\u2013$400",
  bandExact: "$250\u2013$450", bandManual: true,
  higherIf:
    "the feed has to be re-run from the tow plug, which is a couple of hours of labour",
  diy: "licensed",
  diyWhy:
    "It's a fridge-out job and doesn't need a workshop or a licensed trade \u2013 no gas " +
    "or 240V work involved.",
  change:
    "If it also fails on gas, the cooling unit is suspect, and that's a $900+ job or " +
    "a new fridge. Test it on gas before you spend anything.",
  fault: "cools on 240V, does not cool on 12V while driving. Freezer OK",
  confirmed: "gas circuit and cooling unit working on 240V",
  suspected: "12V element or 12V supply/fuse",
  located: "Bargara",
  moving: "travelling Friday"
};

const TOW = {
  ref: "T-015",
  date: "8 Mar",
  branch: "12v",
  van: "Jayco Journey, 2019 \u2013 2 \u00d7 100Ah AGM, Victron Orion 12/12-30",
  toldYou:
    "Fridge won't cool on 12V while you're driving. Works on gas and on 240V at the " +
    "park. The Orion shows green when the engine starts. You're at Cotton Tree and " +
    "move on Sunday.",
  cause: "Voltage is being lost in the feed from the car, not in the fridge.",
  confidence: "Likely",
  why:
    "Your photo 4 shows the auxiliary pin sitting proud of the housing in the 12-pin " +
    "plug, so it isn't fully seated. In the video at 0:14 the fridge light dims when " +
    "the compressor starts. That's a high-resistance joint, not a failed element: an " +
    "element that's gone doesn't come back when the load drops.",
  safety: "limits",
  safetyExtra:
    "Run the fridge on gas while travelling and on 240V when you're plugged in. " +
    "Don't keep pushing it on 12V \u2013 a joint that's dropping voltage is a joint " +
    "that's heating up.",
  checks: ["volts", "wiggle", "heat"],
  part: "plug12",
  labour: "0.5\u20131 hour",
  labourNote: "including a voltage-drop test after",
  band: "under $200",
  bandExact: "$120\u2013$180", bandManual: true,
  higherIf:
    "the cable has also rubbed through behind the plug, which is another hour and a " +
    "new run",
  diy: "licensed",
  diyWhy:
    "No licensed trade involved, but re-pinning a tow plug correctly is a ten-minute " +
    "job for someone with the pins and the crimp tool, and a week of chasing faults " +
    "for someone without.",
  change:
    "If a re-pinned plug delivers 13.5V at the fridge and it still doesn't cool, the " +
    "element is the next suspect and the job roughly doubles.",
  fault: "fridge does not cool on 12V while driving; works on gas and 240V",
  confirmed: "14.1V at the battery, 10.2V at the fridge terminal with engine running",
  suspected: "high resistance at the 12-pin auxiliary pin (pin not fully seated)",
  located: "Cotree Tree",
  moving: "travelling Sunday"
};

function render(state) {
  const out = R.assemble(state);
  const lines = [];
  lines.push("=".repeat(72));
  lines.push(out.header.kicker);
  lines.push(out.header.vanLine);
  lines.push(out.header.metaLine);
  lines.push("chips: " + out.badges.map((b) => b.label).join(" | "));
  for (const s of out.sections) {
    lines.push("");
    lines.push(s.n + ". " + s.title);
    for (const b of s.blocks) {
      if (b.kind === "p" || b.kind === "cause") lines.push(b.text);
      else if (b.kind === "kv") lines.push(b.label + " " + b.value);
      else if (b.kind === "band") lines.push("PRICE BAND: " + b.text + b.note);
      else if (b.kind === "small") lines.push(b.text);
      else if (b.kind === "mono") b.lines.forEach((l) => lines.push("  | " + l));
      else if (b.kind === "ol") b.items.forEach((l, i) => lines.push("  " + (i + 1) + ". " + l));
      else lines.push("?? " + b.kind);
    }
  }
  lines.push("");
  lines.push(out.disclaimer);
  lines.push(out.signature);
  return { text: lines.join("\n"), warnings: out.warnings, out: out };
}

let failed = 0;

function check(name, ok, detail) {
  console.log((ok ? "PASS  " : "FAIL  ") + name + (detail ? "  " + detail : ""));
  if (!ok) failed++;
}

const fridge = render(FRIDGE);
const tow = render(TOW);

console.log(fridge.text);
console.log("\n" + tow.text + "\n");

check("fridge: no warnings", fridge.warnings.length === 0, fridge.warnings.join("; "));
check("tow: no warnings", tow.warnings.length === 0, tow.warnings.join("; "));
check("ten sections", fridge.out.sections.length === 10 && tow.out.sections.length === 10);
check("kickers name the two documents",
  fridge.out.header.kicker === "PULSE CHECK" &&
  fridge.out.pages[1].kicker === "REPAIR BRIEF");
check("no em dash", !/\u2014/.test(fridge.text + tow.text));
check("no placeholder left", !/\[[A-Za-z ]+\]/.test(fridge.text));
check("price band prints without callout", /PRICE BAND: \$250\u2013\$450 fitted/.test(fridge.text) && !/callout/i.test(fridge.text));
check("water pump auto band prices", (() => {
  var b = R.autoBand({ branch: "water", part: "water-pump",
    rankedParts: ["water-pump"], labour: "0.5\u20131 hour", fixerType: "mobile" });
  return !!b && b.low === 190 && b.high === 370;
})());
check("part number prints", /2890170521/.test(fridge.text));
check("brief has fault line", /Fault: cools on 240V/.test(fridge.text));
check("warnings catch an empty report", R.validate({}).length >= 8);
check(
  "warnings catch owner DIY beside 240V",
  R.validate({ diy: "owner", part: "thetford240", safety: "limits" })
    .some((w) => /240V part/.test(w))
);
check(
  "unclear confidence asks for the settling test",
  R.validate({ confidence: "Unclear from the photos" })
    .some((w) => /what would settle it/i.test(w))
);

check(
  "cause priors sane",
  ["12v", "fridge", "water", "other"].every((b) =>
    R.CAUSE_OPTIONS[b].length > 0 &&
    R.CAUSE_OPTIONS[b].every((o) =>
      R.LEVELS.some((l) => l.id === o.level) && o.hint && o.id) &&
    R.CAUSES[b].length === R.CAUSE_OPTIONS[b].length &&
    R.CAUSES[b].every((l, i) => l === R.CAUSE_OPTIONS[b][i].label))
);
check(
  "part match values are levels",
  [...Object.values(R.PART_DEFAULT), ...Object.values(R.PART_MATCH).flatMap(Object.values)]
    .every((tbl) => Object.values(tbl).every((v) => R.LEVELS.some((l) => l.id === v)))
);
check(
  "part match tables reference real parts",
  Object.values(R.PART_MATCH).every((byCause) =>
    Object.values(byCause).every((parts) =>
      Object.keys(parts).every((id) => R.PARTS.some((p) => p.id === id))))
);
{
  const withRunner = render(Object.assign({}, TOW, {
    scores: { cause: {
      [TOW.cause]: "likely",
      "The device itself has failed. The supply to it is sound.": "likely"
    } }
  }));
  check("runner-up prints with its likelihood",
    /Also possible:.*\(likely\)/.test(withRunner.text));
  const hotRunner = render(Object.assign({}, TOW, {
    scores: { cause: {
      [TOW.cause]: "possible",
      "The device itself has failed. The supply to it is sound.": "highly"
    } }
  }));
  check("highly likely runner-up prints stronger",
    /Also highly likely:/.test(hotRunner.text));
  const noRunner = render(Object.assign({}, TOW, {
    scores: { cause: { [TOW.cause]: "highly", "The battery is at the end of its life.": "possible" } }
  }));
  check("weak runner-up stays out of the report", !/Also (possible|highly)/.test(noRunner.text));
  check(
    "low top-cause likelihood warns",
    R.validate(Object.assign({}, TOW, { scores: { cause: { [TOW.cause]: "possible" } } }))
      .some((w) => /only rated possible/.test(w))
  );
  check(
    "low part likelihood warns",
    R.validate(Object.assign({}, TOW, { scores: { part: { plug12: "unlikely" } } }))
      .some((w) => /only rated unlikely/.test(w))
  );
  const customDiy = render(Object.assign({}, TOW, {
    diy: "", diyOther: "Guided, but only with the isolator off"
  }));
  check("custom DIY verdict prints",
    /Guided, but only with the isolator off/.test(customDiy.text) &&
    !customDiy.warnings.some((w) => /Section 7/.test(w)));
}

{
  const pages = fridge.out.pages;
  const pageText = (pg) => pg.sections.flatMap((s) => s.blocks.flatMap((b) =>
    b.kind === "mono" ? b.lines : b.kind === "ol" ? b.items
    : b.kind === "checks" ? b.items.flatMap((i) => [i.label || "", i.text || ""])
    : [b.text || "", b.note || "", b.value || ""])).join(" ");
  const owner = pageText(pages[0]);
  const repairer = pageText(pages[1]);
  check("two pages: owner then repairer",
    pages.length === 2 && pages[0].audience === "owner" && pages[1].audience === "repairer");
  check("owner page is short and plain",
    pages[0].sections.length === 5 &&
    pages[0].sections.map((s) => s.title).join("|") ===
      "|What I've found|Is it safe to use?|What I recommend doing next|The VanPulse promise");
  check("owner page has no part numbers, repairer page does",
    !owner.includes("2890170521") && repairer.includes("2890170521"));
  check("owner page carries price and guarantee",
    /\$250\u2013\$450/.test(owner) && /look again for free/.test(owner) && !/refunded/.test(owner));
  check("owner page promises a repairer estimate",
    /send this to repairers I recommend in your area/.test(owner) &&
    /get back to you with an estimate/.test(owner));
  check("repairer page opens with a handover intro",
    /thanks for picking this up/.test(pages[1].sections[0].blocks[0].text) &&
    pages[1].sections[0].blocks[0].text.includes("repair brief") &&
    pages[1].sections[0].blocks[0].text.includes("the Pulse Check"));
  check("repairer page carries brief and diagnosis",
    pages[1].sections[0].blocks.some((b) => b.label === "Fault:" && /cools on 240V/.test(b.value)) &&
    /12V element/.test(repairer));
  check("repair brief band has no call-out fee caveat",
    !/call[- ]?out/i.test(repairer) && /fitted/.test(repairer));
  check("repairer keeps check-first list, owner page drops it",
    pages[1].sections[2].title === "Check first" &&
    pages[1].sections[2].blocks[0].text.includes("not confirmed done") &&
    pages[1].sections[2].blocks[1].items.every((x) => x.length < 60) &&
    !pages[0].sections.some((s) => /try first/.test(s.title)) &&
    !pages[0].sections.some((s) => s.blocks.some((b) => b.kind === "checks")));
  check("no em dash on either page", !/\u2014/.test(owner + repairer));
  check("no name or number in report footer",
    !/0490 828 476/.test(owner + repairer) && !fridge.out.signature);
  check("report header carries no trade experience",
    !/years trade experience|3 years/.test(fridge.out.header.metaLine + owner + repairer));
  check("owner letter does not repeat the triage story",
    !owner.includes("Three-way fridge. Works on 240V") &&
    pages[0].sections[0].blocks.length === 2);
  const named = R.assemble(Object.assign({}, FRIDGE, { owner: "Margaret Smith" }));
  check("owner letter greets by first name",
    /Dear Margaret,/.test(named.pages[0].sections[0].blocks[0].text));
  const bare = R.assemble(Object.assign({}, FRIDGE, { bandExact: "250-450" }));
  check("bare numbers gain dollar signs",
    bare.pages[0].sections[3].blocks.some((b) => b.kind === "p" && b.text.includes("$250\u2013$450")));
  check("owner letter thanks and reassures first",
    /Thank you for choosing VanPulse/.test(owner) &&
    /knowing what's likely wrong/.test(owner) &&
    pages[0].sections[4].title === "The VanPulse promise" &&
    pages[0].sections[0].blocks[0].cls === "letter-greet");
  check("owner page goes straight from next steps to the promise",
    pages[0].sections[3].title === "What I recommend doing next" &&
    /Estimated cost to fix it:/.test(owner) &&
    pages[0].sections[4].title === "The VanPulse promise");
}

{
  const rankedState = Object.assign({}, TOW, {
    rankedCauses: [
      "The device itself has failed. The supply to it is sound.",
      TOW.cause,
      "The battery is at the end of its life."
    ],
    scores: { cause: {
      [TOW.cause]: "likely",
      "The device itself has failed. The supply to it is sound.": "possible",
      "The battery is at the end of its life.": "unlikely"
    } }
  });
  const ranked = render(rankedState);
  const s2texts = ranked.out.sections[1].blocks.map((b) => b.text || b.value || "");
  check("ranked causes print in pick order",
    s2texts[0].includes("device itself has failed") &&
    /Also possible:.*\(likely\)/.test(s2texts.join(" ")) &&
    /Third possibility:.*\(unlikely\)/.test(s2texts.join(" ")));
  check("owner page stays brief: no alternatives, repairer keeps them",
    !/Another possibility is/.test(
      ranked.out.pages[0].sections[1].blocks.map((b) => b.text || "").join(" ")) &&
    /Also possible:/.test(ranked.out.pages[1].sections[1].blocks.map((b) => b.text || "").join(" ")));
  check("rank order mismatch warns",
    R.validate(rankedState).some((w) => /while #2 is rated likely/.test(w)));
  const rankedParts = render(Object.assign({}, TOW, {
    part: "cable", partOther: "", rankedParts: ["cable", "plug12", "fuse"]
  }));
  const s6text = rankedParts.out.sections[5].blocks.map((b) => b.text || "").join(" ");
  check("ranked parts print primary then alternatives",
    /Likely part: Cable or Anderson plug/.test(s6text) &&
    /Also check: 12-pin flat trailer plug/.test(s6text));
  const settled = render(Object.assign({}, TOW, {
    confidence: "Possible", settle: "Voltage at the device under load",
    rankedCauses: [TOW.cause, "The battery is at the end of its life."]
  }));
  check("settle line prints for ranked picks",
    /What would settle it: Voltage at the device/.test(settled.text) &&
    settled.out.pages[0].sections[1].blocks.some(
      (b) => (b.text || "").includes("This would settle it: Voltage")));
  check("auto band from part and labour (mobile)",
    R.autoBand({ part: "plug12", labour: "0.5\u20131 hour" }).text === "$75\u2013$195");
  check("auto band workshop rate",
    R.autoBand({ part: "plug12", labour: "0.5\u20131 hour", rateType: "workshop" }).text === "$95\u2013$225");
  check("auto band licensed rate",
    R.autoBand({ part: "plug12", labour: "0.5\u20131 hour", fixerType: "licensed" }).text === "$100\u2013$245");
  check("auto band custom hourly rates",
    R.autoBand({ part: "plug12", labour: "0.5\u20131 hour", rateLow: 120, rateHigh: 160 }).text === "$85\u2013$205");
  check("auto band labour-only for no part",
    R.autoBand({ part: "none", labour: "1\u20131.5 hours" }).text === "$100\u2013$225");
  check("assemble falls back to auto band",
    /PRICE BAND: \$75/.test(render(Object.assign({}, TOW, { bandExact: "", band: "" })).text));
  const gas = { part: "none", labour: "1–1.5 hours", fixerType: "licensed",
                bandExact: "$300–$450" };
  check("saved price not marked typed follows labour x licensed rate",
    R.fittedBand(gas) === "$150–$300");
  const own = R.assemble(Object.assign({}, gas, { repairerBand: { text: "$120–$180", note: " at your $120/hr rate, labour only" } }));
  const bandOf = (out) => out.pages.filter((p) => p.audience === "repairer")[0].sections
    .reduce((all, x) => all.concat(x.blocks), []).filter((b) => b.kind === "band")[0].text;
  check("repairer brief uses the repairer's own rate", bandOf(own) === "$120–$180" && bandOf(R.assemble(gas)) === "$150–$300");
  check("owner letter keeps the general price", JSON.stringify(own.pages.filter((p) => p.audience === "owner")) ===
    JSON.stringify(R.assemble(gas).pages.filter((p) => p.audience === "owner")));
  check("price typed by hand still wins",
    R.fittedBand(Object.assign({}, gas, { bandManual: true })) === "$300–$450");
  check("typed price far from labour x rate warns",
    /doesn't match labour/.test(R.bandMismatch(Object.assign({}, gas,
      { bandManual: true, bandExact: "$500–$700" }))));
  const partWords = (extra) => {
    const out = R.assemble(Object.assign({}, TOW, { rankedParts: undefined, partOther: "" }, extra));
    return { owner: JSON.stringify(out.pages[0]) + out.disclaimer, repairer: JSON.stringify(out.pages[1]),
             brief: JSON.stringify(out.sections) };
  };
  const noPart = partWords({ part: "none" });
  check("repair-only job never promises a part",
    /for labour\. This is a repair/.test(noPart.owner) && !/fitting|including the part|supply only|parts required/i.test(noPart.owner));
  check("repair-only brief asks for labour, not supply and fit",
    / labour only/.test(noPart.repairer) && !/fitted|supply only|part to bring/i.test(noPart.repairer)
    && /price your labour/.test(noPart.brief) && !/supply and fit/.test(noPart.brief));
  const onePart = partWords({ part: "plug12" });
  check("job with a part still includes it",
    /including the part and fitting it/.test(onePart.owner) && /supply only/.test(onePart.owner)
    && / fitted/.test(onePart.repairer) && /supply and fit/.test(onePart.brief));
  const legacy = render(Object.assign({}, TOW, { scores: undefined, rankedCauses: undefined }));
  check("legacy single cause still prints as primary",
    legacy.out.sections[1].blocks[0].text.includes(TOW.cause.replace(/\.$/, "")));
}

check("part labour suggestions valid",
  Object.entries(R.PART_LABOUR).every(([id, v]) =>
    R.PARTS.some((p) => p.id === id) && (v === "" || R.LABOUR.includes(v))));
check("cause check suggestions exist",
  Object.entries(R.CAUSE_CHECKS).every(([b, m]) =>
    Object.values(m).flat().every((id) => R.CHECKS[b].some((c) => c.id === id))));

{
  const uniq = (list) => new Set(list).size === list.length;
  const each = (fn) => R.BRANCHES.flatMap((b) => R.CAUSE_OPTIONS[b.id].filter((c) => !fn(b.id, c))
    .map((c) => b.id + "/" + c.id));
  const none = (name, bad) => { if (bad.length) console.log("  ", bad.join(", ")); check(name, !bad.length); };
  const part = (id) => R.PARTS.find((p) => p.id === id);
  const best = (b, id) => Object.entries(R.PART_MATCH[b][id] || {}).filter((x) => x[1] === "highly").map((x) => x[0]);
  check("ids and wording are unique", uniq(R.PARTS.map((p) => p.id)) && uniq(R.PARTS.map((p) => p.label)) &&
    R.BRANCHES.every((b) => uniq(R.CAUSES[b.id]) && uniq(R.CAUSE_OPTIONS[b.id].map((c) => c.id)) &&
      uniq(R.CHECKS[b.id].map((c) => c.id))));
  check("every branch has causes, checks and what would change my mind",
    R.BRANCHES.every((b) => R.CAUSES[b.id].length >= 8 && R.CHECKS[b.id].length && R.CHANGES[b.id].length));
  none("every library cause has checks and a best part", each((b, c) =>
    !R.CAUSE_WORDS[b][c.id] || (R.CAUSE_CHECKS[b][c.id].length && best(b, c.id).length)));
  none("every matched part exists", each((b, c) => Object.keys(R.PART_MATCH[b][c.id] || {}).every(part)));
  none("every suggested check exists", each((b, c) =>
    (R.CAUSE_CHECKS[b][c.id] || []).every((id) => R.CHECKS[b].some((k) => k.id === id))));
  none("do-it-yourself causes never need a gas or 240V part, or carry a stop", each((b, c) =>
    !R.causeFlag(b, c.id, "O") || (!R.causeFlag(b, c.id, "T") && !R.causeFlag(b, c.id, "S") &&
      !best(b, c.id).some((id) => part(id).hazard))));
  none("causes whose only best parts are gas or 240V are licensed trade", each((b, c) => {
    const p = best(b, c.id);
    return !R.CAUSE_WORDS[b][c.id] || !p.length || !p.every((id) => part(id).hazard) || R.causeFlag(b, c.id, "T");
  }));
  none("library wording has no dashes and reads after 'is that'", each((b, c) =>
    !R.CAUSE_WORDS[b][c.id] || (!/[–—]/.test(c.label + c.hint) && /^(The|An?|One|Too|Water|Fuel|Gas) /.test(c.label))));
  none("every cause builds a full Pulse Check", each((b, c) => {
    const p = best(b, c.id)[0] || "none";
    const out = JSON.stringify(R.assemble({ branch: b, cause: c.label, rankedCauses: [c.label], part: p,
      rankedParts: [p], checks: R.CAUSE_CHECKS[b][c.id] || [], labour: R.PART_LABOUR[p], diy: "trade",
      safety: "limits", confidence: "Likely", van: "Test", toldYou: "Test", why: "Test" }));
    return out.includes(JSON.stringify(c.label).slice(1, -1)) && !/undefined|NaN/.test(out);
  }));
  check("licensed trade verdict tells the owner to leave it alone",
    /someone licensed for it/.test(JSON.stringify(R.assemble({ branch: "gas", diy: "trade" }).pages[0])));
  console.log(R.BRANCHES.length + " branches, " + R.BRANCHES.reduce((n, b) => n + R.CAUSES[b.id].length, 0) +
    " causes, " + R.PARTS.length + " parts");
}


// ---------------------------------------------------------------- the tap questions
// Every answer combination an owner can give, for every fault type.
const TRIAGE = require("./triage-questions.json");
const draftFails = [];
const want = (ok, what) => { if (!ok) draftFails.push(what); };
want(!/\u2014|\u2013/.test(JSON.stringify(TRIAGE)), "a dash in the tap questions");
for (const b of R.BRANCHES) {
  const qs = TRIAGE[b.id] || [], ps = qs.map(R.parseQuestion), ids = R.CAUSE_OPTIONS[b.id].map((c) => c.id);
  want(new Set(ps.map((q) => q.id)).size === ps.length, b.id + ": question ids repeat");
  ps.forEach((q, i) => {
    const at = b.id + "." + q.id;
    want(q.ask.endsWith("?"), at + ": not a question");
    want(new Set(q.options.map((o) => o.id)).size === q.options.length, at + ": answer ids repeat");
    want(!q.options.some((o) => o.id === "unsure"), at + ": Not sure is added by the form");
    q.when.split(" ").filter(Boolean).forEach((w) => {
      const [k, v] = w.split(":"), from = ps.slice(0, i).find((p) => p.id === k);
      want(from && v.split(",").every((x) => x === "unsure" || from.options.some((o) => o.id === x)), at + ": bad condition " + w);
    });
    q.options.forEach((o) => Object.keys(o.points).forEach((k) =>
      want((k === "*" || ids.includes(k)) && !isNaN(o.points[k]), at + "." + o.id + ": bad points for " + k)));
  });
  let combos = [[{}, 0]];
  ps.forEach((q, i) => {
    const next = [];
    combos.forEach(([c, n]) => {
      if (!R.asked(qs[i], c)) { next.push([c, n]); return; }
      [null, ...q.options].forEach((o) => next.push([o ? Object.assign({}, c, { [q.id]: o.id }) : c, n + 1]));
    });
    combos = next;
  });
  want(Math.max(...combos.map((c) => c[1])) <= 5, b.id + ": can ask more than 5");
  combos.forEach(([c]) => {
    const d = R.draft(b.id, qs, c, "", ""), at = b.id + " " + JSON.stringify(c);
    want(!Object.keys(c).length ? !d.clear : true, b.id + ": a draft from no answers");
    if (d.clear) {
      want(d.because.length && !/undefined|\u2014/.test(d.why), at + ": no reason given");
      want(!d.ranked.some((r) => R.causeFlag(b.id, r.id, "S")) || d.stop, at + ": should say stop");
    }
  });
}
[["hotwater", { source: "gas", symptom: "cold" }, "element"],
 ["hotwater", { symptom: "smell" }, "anode"],
 ["gas", { what: "all", flame: "none", bottle: "low" }, "empty"],
 ["gas", { what: "stove", flame: "goesout" }, "thermocouple"],
 ["gas", { what: "diesel", diesel: "battery" }, "diesel-volts"],
 ["fridge", { type: "three", works: "no12", panel: "yes" }, "element"],
 ["fridge", { type: "three", works: "no12", panel: "no" }, "feed"],
 ["fridge", { type: "three", works: "nogas", gas: "goesout" }, "thermocouple"],
 ["12v", { what: "charge", charging: "drive", plug: "burnt" }, "anderson"],
 ["12v", { what: "charge", charging: "mains" }, "ac-charger"],
 ["240v", { what: "trips", unplugged: "stays" }, "appliance"],
 ["water", { what: "cycles", damp: "yes" }, "leak"],
 ["water", { what: "none", pump: "silent" }, "power"],
 ["aircon", { what: "leak", leak: "rain" }, "seal"],
 ["brakes", { what: "hot", side: "one" }, "binding"],
 ["leaks", { where: "window", when: "rain" }, "window-seal"],
 ["awning", { what: "awning", problem: "torn" }, "fabric"],
 ["awning", { what: "awning", problem: "slipped" }, "track"],
 ["awning", { what: "awning", problem: "leaks" }, "worn"],
 ["awning", { what: "awning", problem: "bent" }, "arm"],
 ["awning", { what: "awning", problem: "middle" }, "rafter"],
 ["awning", { what: "awning", problem: "crooked" }, "align"],
 ["awning", { what: "awning", problem: "lock" }, "lock"],
 ["awning", { what: "awning", problem: "pulled" }, "bracket"],
 ["awning", { what: "awning", problem: "stuck", how: "hand" }, "spring"],
 ["awning", { what: "awning", problem: "stuck", how: "handle" }, "winder"],
 ["awning", { what: "awning", problem: "stuck", how: "button" }, "motor"],
 ["awning", { what: "annex", annex: "wall" }, "annex-wall"],
 ["awning", { what: "annex", annex: "zip" }, "annex-zip"],
 ["awning", { what: "annex", annex: "fit" }, "annex-fit"],
 ["awning", { what: "annex", annex: "pole" }, "pole"],
 ["awning", { what: "annex", annex: "gap" }, "skirt"],
 ["fittings", { what: "door", problem: "shut" }, "door-lock"],
 ["fittings", { what: "window", problem: "torn" }, "window-glass"],
 ["toilet", { what: "leak", leak: "cassette" }, "lip-seal"],
 ["other", { what: "electrical", how: "intermittent", before: "fitted" }, "aftermarket"]
].forEach(([b, a, id]) => {
  const d = R.draft(b, TRIAGE[b], a, "", "");
  want(d.clear && d.ranked[0].id === id, b + " " + JSON.stringify(a) + ": wanted " + id + ", got " + (d.clear ? d.ranked[0].id : "not sure"));
});
want(!R.draft("fridge", TRIAGE.fridge, {}, "works on gas, not on 12v, element blown", "").clear, "a draft from the story alone");
want(R.draft("fridge", TRIAGE.fridge, { type: "three", works: "no12", panel: "yes" }, "", "Dometic RM2555").part === "dometic12", "Dometic part");
want(R.draft("fridge", TRIAGE.fridge, { type: "three", works: "no12", panel: "yes" }, "", "").needsBrand, "part needs a brand");
// A name the builder uses but nothing defines leaves a new job's page blank.
const tpl = require("fs").readFileSync(__dirname + "/report-page.template.html", "utf8");
new Set(tpl.match(/(?<![.\w"'#-])[A-Z][A-Z_]{3,}(?=[[.(])/g) || []).forEach((n) =>
  want(new RegExp("var " + n + "\\b").test(tpl) || n === "JSON", "the builder uses " + n + ", which isn't defined"));
// Every part has a price: the brand's when the owner named one, else the average.
R.PARTS.forEach((p) => {
  if (p.id === "none") return;
  const e = R.PART_PRICES[p.id];
  want(e, p.id + ": no price");
  if (!e) return;
  want(e.low > 0 && e.low <= e.avg && e.avg <= e.high, p.id + ": average outside its range");
  Object.keys(e.brands || {}).forEach((b) => want(e.brands[b][0] > 0 && e.brands[b][0] <= e.brands[b][1], p.id + ": bad range for " + b));
  want(/\$\d/.test(R.partPriceWords(p, { device: "" })), p.id + ": no price in words");
});
Object.keys(R.PART_PRICES).forEach((id) => want(R.PARTS.some((p) => p.id === id), id + ": a price for no part"));
const words = (id, device) => R.partPriceWords(R.PARTS.find((p) => p.id === id), { device: device });
want(words("water-pump", "") === "average $150, usually $119\u2013$199", "no brand gives the average: " + words("water-pump", ""));
want(words("water-pump", "Shurflo 4009") === "typically $129\u2013$189", "a brand gives its price: " + words("water-pump", "Shurflo 4009"));
want(words("brake-magnet", "") === "average $60 for both, usually $38\u2013$88", "both wheels: " + words("brake-magnet", ""));
want(words("jockey", "ALKO 8 inch") === words("jockey", "al-ko"), "AL-KO spelling");
const pump = { rankedParts: ["water-pump"], labour: "0.5\u20131 hour", rateType: "mobile" };
want(R.autoBand(pump).partLow === 140 && R.autoBand(Object.assign({ device: "" }, pump)).partLow === 119, "a saved Pulse Check keeps its price");
["plug12", "plug7", "plug7-large", "plug7-small", "plug13", "plug-combo"].forEach((id) =>
  [["12v", "feed"], ["fridge", "feed"], ["brakes", "plug"], ["brakes", "lights"]].forEach((c) =>
    want(R.PART_MATCH[c[0]][c[1]][id] && R.partsFor(c[0]).some((p) => p.id === id), id + ": not offered for " + c.join(" "))));
// Labour and consumables: every fault gets both without anyone typing them.
R.BRANCHES.forEach((b) => R.CAUSE_OPTIONS[b.id].forEach((c) => {
  ["", "none"].concat(Object.keys(R.PART_MATCH[b.id][c.id] || {})).forEach((p) => {
    want(R.LABOUR.includes(R.labourFor(b.id, c.id, p)), b.id + " " + c.id + " " + p + ": no labour");
    const used = R.consumablesFor(b.id, c.id, p);
    want(used.every((id) => R.CONSUMABLES[id]), b.id + " " + c.id + ": unknown consumable in " + used);
    want(new Set(used).size === used.length, b.id + " " + c.id + ": a consumable twice");
    want(!used.some((id) => (R.PART_INCLUDES[p] || "").split(" ").includes(id)), p + ": charged twice");
  });
}));
Object.keys(R.CAUSE_CONSUMABLES).forEach((b) => Object.keys(R.CAUSE_CONSUMABLES[b]).forEach((c) =>
  want(c === "*" || R.CAUSE_OPTIONS[b].some((o) => o.id === c), b + " " + c + ": consumables for no fault")));
Object.keys(R.CAUSE_LABOUR).forEach((b) => R.CAUSE_LABOUR[b].split(" ").forEach((x) =>
  want(R.CAUSE_OPTIONS[b].some((o) => o.id === x.split(":")[0]), b + " " + x + ": labour for no fault")));
const roof = { device: "", rankedParts: ["none"], labour: "1\u20131.5 hours", rateType: "mobile", consumables: ["butyl", "sundries"] };
want(R.autoBand(roof).text === "$110\u2013$255", "consumables are in the price: " + R.autoBand(roof).text);
want(R.autoBand(Object.assign({}, roof, { consumablesOther: "Paint", consumablesOtherCost: "20" })).text === "$130\u2013$275", "a typed consumable is in the price");
want(R.autoBand(Object.assign({}, roof, { partUnset: true })) === null, "no price until a part is picked");
const roofOut = R.assemble(Object.assign({ branch: "leaks", diy: "licensed" }, roof));
const pageOf = (who) => JSON.stringify(roofOut.pages.filter((p) => p.audience === who));
want(/for labour and materials/.test(pageOf("owner")) && !/[Bb]utyl/.test(pageOf("owner")), "owners see materials, not a shopping list");
want(/Consumables allowed for: Butyl tape and workshop sundries/.test(pageOf("repairer")), "repairers see the list");
// "Could go higher if" is drafted for every fault that has a price.
{
  const causes = R.BRANCHES.flatMap((b) => R.CAUSE_OPTIONS[b.id].map((c) => [b.id, c.id]));
  const line = (b, c) => (R.HIGHER_IF[b] || {})[c] || "";
  const gaps = causes.filter(([b, c]) => !line(b, c) && R.labourFor(b, c, Object.keys(R.PART_MATCH[b][c] || {}).find((k) => R.PART_MATCH[b][c][k] === "highly")) !== "not applicable");
  const stray = Object.keys(R.HIGHER_IF).flatMap((b) => Object.keys(R.HIGHER_IF[b]).filter((c) => !causes.some((x) => x[0] === b && x[1] === c)).map((c) => b + "/" + c));
  if (gaps.length || stray.length) console.log("  missing", gaps.join(" "), "stray", stray.join(" "));
  check("every priced fault says what could cost more", !gaps.length && !stray.length);
  check("those lines finish the sentence", Object.values(R.HIGHER_IF).every((m) => Object.values(m).every((t) => /^[a-z]/.test(t) && !/[.\u2014]$|\u2014/.test(t))));
}

// Suggested fixes: a job like a regas is named and priced, and never called a part.
{
  const job = (branch, cause, part) => ({ branch, cause: R.CAUSE_OPTIONS[branch].find((c) => c.id === cause).label,
    part, rankedParts: [part], labour: R.labourFor(branch, cause, part), device: "", fixerType: "licensed", diy: "trade",
    consumables: R.consumablesFor(branch, cause, part) });
  const leak = job("aircon", "gas-leak", "regas"), out = JSON.stringify(R.assemble(leak));
  want(R.autoBand(leak).text, "$505\u2013$1210", "refrigerant leak price");
  check("the leak fix is named", /What it needs: find and repair the refrigerant leak, then regas\./.test(out) && /Likely fix: Find and repair/.test(out));
  want(R.partPriceWords(R.PARTS.find((p) => p.id === "regas"), { device: "" }), "regas $200\u2013$600, plus labour", "the regas price leaves labour out");
  want(R.autoBand(job("aircon", "reverse", "reversing-valve")).text, "$605\u2013$1410", "reversing valve price");
  check("a regas is not called a part", !/including the part|Likely parts? required|no new part|supply only/i.test(out));
  const best = (b, c) => Object.keys(R.PART_MATCH[b][c]).filter((k) => R.PART_MATCH[b][c][k] === "highly")[0];
  [["aircon", "gas-leak", "regas"], ["aircon", "reverse", "reversing-valve"], ["fridge", "regas", "regas"],
   ["fridge", "cooling", "fridge-unit"], ["fridge", "freezing", "fridge-thermistor"], ["12v", "inverter", "battery"],
   ["12v", "bms", "none"], ["brakes", "earth", "cable"], ["other", "fuse", "fuse"], ["other", "terminal", "fuse"]]
    .forEach(([b, c, p]) => want(best(b, c), p, "best fix for " + b + "/" + c));
}

// Licensed work: every gas, 240V or refrigerant fault names the licence it needs.
R.BRANCHES.forEach((b) => R.CAUSE_OPTIONS[b.id].forEach((c) => {
  const got = R.licencesFor(b.id, c.id, null, false);
  want(got.length === (R.causeFlag(b.id, c.id, "T") ? 1 : 0), b.id + " " + c.id + ": licence " + got);
}));
[["gas", "leak", "Gas"], ["240v", "rcd", "Electrical"], ["fridge", "regas", "Refrigeration"], ["fridge", "igniter", "Gas"],
 ["hotwater", "element", "Electrical"], ["aircon", "gas-leak", "Refrigeration"], ["aircon", "capacitor", "Electrical"], ["12v", "ac-charger", "Electrical"]]
  .forEach((x) => want(R.licencesFor(x[0], x[1], null, false)[0] === x[2], x.join(" ") + ": wrong licence"));
draftFails.slice(0, 20).forEach((f) => console.log("DRAFT FAIL " + f));
if (draftFails.length) process.exit(1);

console.log(failed ? "\n" + failed + " check(s) failed" : "\nall checks passed");
process.exit(failed ? 1 : 0);
