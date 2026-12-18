/* Report assembly: state in, one-page report out.
 *
 * No DOM, no network, no AI. The page calls assemble(state); this file decides
 * what the report says. Kept separate so it can be tested with node:
 *
 *   node tools/test-report-assemble.js
 *
 * Every string here is report copy. If you change a sentence, it changes in the
 * builder and nowhere else. The fixed paragraphs are the same text as
 * triage/report-template.md; tools/check-report-copy.py compares the two.
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) {
    module.exports = factory();
  } else {
    root.ReportAssemble = factory();
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  var COPY = {
    kicker: "PULSE CHECK",
    metaSuffix: "Prepared by Ben, one of our concierges",
    repairerMetaSuffix: "Prepared by Ben, one of our concierges",
    stopLine: "Stop after 10 minutes. Don't dismantle anything.",
    guarantee:
      "Message me. If I got it wrong, re-diagnosis is free and the $39 is refunded. " +
      "If I can't give you a clear next step, you don't pay.",
    disclaimer:
      "This is a remote opinion based on your description, photos and video. It is not " +
      "an inspection or a certificate. Gas and electrical work must be carried out by a " +
      "licensed tradesperson. Part prices are indicative retail at the time of writing, " +
      "supply only, freight extra. Valid for 30 days.",
    disclaimerNoPart:
      "This is a remote opinion based on your description, photos and video. It is not " +
      "an inspection or a certificate. Gas and electrical work must be carried out by a " +
      "licensed tradesperson. Valid for 30 days.",
    signature: "",
    priceNote:
      "Part prices are indicative retail at the time of writing, supply only, freight extra.",
    titles: [
      "What you told me",
      "What I think it is",
      "Why I think that",
      "Safety and travel",
      "Try this first (free)",
      "What it'll take to fix",
      "DIY or licensed?",
      "Repair brief \u2013 send this to any repairer",
      "What would change my mind",
      "If it turns out to be something else"
    ]
  };

  var BRANCHES = [
    { id: "12v", label: "12V / charging" },
    { id: "fridge", label: "Fridge" },
    { id: "water", label: "Water, pumps and plumbing" },
    { id: "other", label: "Something else" }
  ];

  var SAFETY = [
    {
      id: "safe",
      label: "Safe to use",
      short: "Safe",
      line: "Nothing in what you've sent me suggests anything unsafe. Use it as normal."
    },
    {
      id: "limits",
      label: "Safe with limits",
      short: "Safe with limits",
      line: "Nothing here is a hazard today, but don't rely on it until it's fixed."
    },
    {
      id: "stop",
      label: "Stop \u2013 get it looked at before you move",
      short: "Stop",
      line: "Don't use it and don't travel with it until someone has looked at it in person."
    }
  ];

  var DIY = [
    {
      id: "owner", level: "possible", hint: "Safe 12V or settings work only",
      label: "Owner DIY \u2013 steps in the video",
      short: "Owner DIY",
      line: "This is owner-safe 12V work: no gas, no 240V, nothing that holds pressure."
    },
    {
      id: "licensed", level: "highly", hint: "Hands-on work, tools or trade care needed",
      label: "Licensed or mobile repairer",
      short: "Mobile repairer",
      line:
        "This needs hands on it. Nothing here is a licensed trade job, but it isn't a " +
        "first-timer's job either."
    }
  ];

  // Cause options carry a likelihood level (see LEVELS) and the evidence that
  // would raise it. Levels are Ben's judgement aid per job, seeded from
  // manufacturer and repairer research in triage/cause-priors.md; the builder
  // lets him step them up or down for what the photos actually show.
  var LEVELS = [
    { id: "highly", label: "Highly likely" },
    { id: "likely", label: "Likely" },
    { id: "possible", label: "Possible" },
    { id: "unlikely", label: "Unlikely" },
    { id: "highly-unlikely", label: "Highly unlikely" }
  ];

  function levelIndex(id) {
    for (var i = 0; i < LEVELS.length; i++) if (LEVELS[i].id === id) return i;
    return 2;
  }

  function levelLabel(id) {
    var i = levelIndex(id);
    return LEVELS[i] ? LEVELS[i].label : "Possible";
  }

  var CAUSE_OPTIONS = {
    "12v": [
      { id: "feed", label: "The fault is in the feed, not the device: voltage is being lost before it arrives.", level: "highly", hint: "Meter reads low at the device, fine at the battery" },
      { id: "device", label: "The device itself has failed. The supply to it is sound.", level: "likely", hint: "13.5V or more at the device terminals under load" },
      { id: "termination", label: "A termination or cable is dropping voltage under load.", level: "likely", hint: "Warm terminal, or the reading jumps when you wiggle it" },
      { id: "earth", label: "The earth return is bad: the chassis earth or battery negative is loose or corroded, so nothing gets full voltage.", level: "likely", hint: "Lights flicker when the pump kicks in; earth point green or loose" },
      { id: "battery", label: "The battery is at the end of its life.", level: "likely", hint: "Volts collapse under load, recover at rest" },
      { id: "charger", label: "The charger is not charging, so the battery never gets ahead of the loads.", level: "likely", hint: "Battery volts never climb with the engine running" },
      { id: "drain", label: "Something is draining the battery overnight: the pump cycling, the fridge left on 12V, or a parasitic load.", level: "possible", hint: "Fully charged at night, flat by morning with things switched off" },
      { id: "solar", label: "The solar side is not contributing, so the battery runs down over days.", level: "possible", hint: "Controller shows panel volts, battery stays low" },
      { id: "monitor", label: "The monitor is reading wrong because the shunt is bypassed or was never synced.", level: "unlikely", hint: "Display disagrees with a meter on the posts" },
      { id: "inverter", label: "The inverter is cutting out on voltage sag, not on its own limit.", level: "unlikely", hint: "Trips only under its heavy load" },
      { id: "wiring", label: "Water has got into the wiring, or it was rewired by hand and never worked properly.", level: "unlikely", hint: "Green corrosion or tape joints in the photos" },
      { id: "bms", label: "The lithium BMS has shut the battery down for its own protection.", level: "highly-unlikely", hint: "BMS app log shows a protection shutdown" }
    ],
    fridge: [
      { id: "element", label: "The 12V element has failed. The rest of the fridge is healthy.", level: "highly", hint: "Works on gas and 240V, dead on 12V" },
      { id: "feed", label: "The 12V feed is not reaching the fridge: fuse, D+ signal or the tow pin.", level: "highly", hint: "No 12V at the fridge terminal block" },
      { id: "cooling", label: "The cooling unit has failed. It will not cool on any source.", level: "likely", hint: "Fails on gas and 240V too" },
      { id: "gas", label: "The gas burner, jet or ignition needs attention.", level: "likely", hint: "Weak flame, soot, or no ignition tick" },
      { id: "level", label: "The fridge is out of level, or its ventilation is blocked.", level: "possible", hint: "Van nose-down, vents matted or covered" },
      { id: "board", label: "The control board or thermistor is reporting wrongly.", level: "possible", hint: "Error code; cools too cold or cycles oddly" },
      { id: "240", label: "The 240V element or inlet is the fault.", level: "unlikely", hint: "Dead on 240V, fine on gas" }
    ],
    water: [
      { id: "switch", label: "The pressure switch has failed or is out of adjustment, so the pump is never told to run – or never told to stop.", level: "highly", hint: "Pump silent with power on, or runs on after every tap is shut" },
      { id: "pump", label: "The pump motor or diaphragm has failed: it gets power but moves no water.", level: "likely", hint: "Buzzes or clicks, dry at the tap with tank full and lines primed" },
      { id: "airlock", label: "Air in the lines: the pump has lost prime after the tank ran dry or was refilled.", level: "likely", hint: "Pump runs, taps splutter, flow settles after a minute or two" },
      { id: "power", label: "No power at the pump: blown fuse, pump switch off, or a corroded connection.", level: "likely", hint: "Silent at every tap; fuse or switch tells the story first" },
      { id: "leak", label: "A leak is bleeding the pressure: loose fitting, split hose, dripping tap or relief valve.", level: "likely", hint: "Pump cycles with every tap shut" },
      { id: "intake", label: "Blocked inlet strainer or filter, or a kinked or split intake hose.", level: "likely", hint: "Weak flow everywhere; strainer full of grit, or hose sucking flat" },
      { id: "hws", label: "Hot water only: bypass valve left in bypass, or the element, thermostat or thermal cut-out has failed. That side is licensed work.", level: "likely", hint: "Cold works everywhere, hot does not; tripped cut-out means stop" }
    ],
    other: [
      { id: "fuse", label: "A fuse or circuit breaker has blown or tripped, or the isolator/main switch is off.", level: "highly", hint: "One circuit dead, battery volts fine" },
      { id: "earth", label: "Bad earth: the chassis earth or battery negative is loose or corroded.", level: "highly", hint: "Flickering lights; faults that change when you wiggle things" },
      { id: "terminal", label: "A terminal or crimp is loose or corroded and dropping voltage under load.", level: "highly", hint: "Warm terminal, green crust, reading jumps under load" },
      { id: "device", label: "The appliance or device itself has failed. The supply to it is sound.", level: "likely", hint: "Full correct voltage at the device, still dead" },
      { id: "wiring", label: "The wiring is chafed, damaged or water-affected where it passes through the van.", level: "likely", hint: "Rodent damage, sharp edges and damp connectors in the photos" },
      { id: "aftermarket", label: "It was wired or modified aftermarket and never worked properly.", level: "likely", hint: "Tape joints, wrong fuse sizes, runs that bypass the panel" }
    ]
  };

  var CAUSES = {};
  Object.keys(CAUSE_OPTIONS).forEach(function (b) {
    CAUSES[b] = CAUSE_OPTIONS[b].map(function (o) { return o.label; });
  });

  var CHECKS = {
    "12v": [
{ id: "fuse", label: "Fuse and isolator continuity",
        line: "Check the fuse for that circuit in the van's panel \u2013 if it's blown, " +
              "that's your fault and a cheap fix." },
      { id: "wiggle", label: "Wiggle test at each terminal and plug",
        line: "Wiggle each terminal and the tow plug with the meter connected \u2013 a " +
              "jumping reading confirms the joint." },
      { id: "bms", label: "BMS app event log",
        line: "Open the BMS app's event log \u2013 it records the shutdown reason and the time." },
      { id: "volts", label: "Voltage at the device, under load",
        line: "With the engine running or the load on, measure at the device terminal \u2013 " +
              "under 12.0V means the feed, 13.5V or more means the device." },
      { id: "heat", label: "Heat check after 10 minutes under load",
        line: "Feel each terminal after ten minutes under load \u2013 a warm one is a " +
              "high-resistance joint." },
      { id: "drop-pos", label: "Voltage drop, positive side",
        line: "Measure the drop on the positive side under load \u2013 more than 0.5V lost " +
              "between the battery and the device is the fault." },
      { id: "drop-earth", label: "Voltage drop, earth side",
        line: "Measure the drop on the earth side \u2013 more than 0.3V lost on an earth is " +
              "the fault, and it is the one everyone forgets." },
      { id: "charger", label: "Charger input volts with engine running",
        line: "Check the charger's input volts with the engine running \u2013 below 13.0V at " +
              "the input means the cable, the fuse or the ignition signal." },
      { id: "solar", label: "Solar PV volts vs battery at the controller",
        line: "Compare panel volts with battery volts at the controller in full sun \u2013 a " +
              "big gap means the controller or the panel." },
      { id: "ac-charger", label: "240V charger output at the battery",
        line: "Measure the 240V charger's output at the battery \u2013 if it isn't climbing, " +
              "it's the charger or its profile." },
      { id: "inverter", label: "Inverter under its trip load",
        line: "Put the inverter under the load that trips it and watch battery volts \u2013 a " +
              "big sag is cable or battery, not the inverter." }
    ],    fridge: [
{ id: "fuse", label: "12V fuse in the van panel",
        line: "Check the fridge's 12V fuse in the van panel \u2013 a blown fuse is the " +
              "cheapest possible fix." },
      { id: "code", label: "Error code from the display",
        line: "Read the error code off the display and tell me what it says \u2013 the code " +
              "names the circuit." },
      { id: "level", label: "Level the van and retest",
        line: "Level the van and retest on gas \u2013 an out-of-level fridge loses cooling " +
              "and looks broken." },
      { id: "vents", label: "Vents clear, top and bottom",
        line: "Check the top and bottom vents are clear \u2013 a blocked top vent kills " +
              "cooling slowly and quietly." },
      { id: "terminal", label: "Voltage at the fridge terminal block",
        line: "With the engine running, measure at the fridge terminal block \u2013 no power " +
              "there means the feed, not the element." },
      { id: "dp", label: "D+ signal with engine running",
        line: "Check for D+ at the fridge with the engine running \u2013 no D+ means it never " +
              "switches to 12V." },
      { id: "gas", label: "Test on gas",
        line: "Run it on gas for an hour \u2013 if it cools, the cooling unit is fine and the " +
              "12V side is the fault." },
      { id: "240", label: "Test on 240V",
        line: "Run it on 240V for an hour \u2013 if it cools there, the cooling unit and the " +
              "gas circuit are both healthy." }
    ],    water: [
{ id: "power", label: "Power at the pump (fuse, switch, volts)",
        line: "Check the pump fuse and switch, then measure volts at the pump with a tap " +
              "open \u2013 no volts means the supply, volts means the pump or its switch." },
      { id: "prime", label: "Prime and airlock test",
        line: "With the tank full, run each tap in turn until the flow settles \u2013 spluttering " +
              "that clears is air, flow that never comes is not." },
      { id: "strainer", label: "Inlet strainer/filter and intake hose",
        line: "Clean the pump inlet strainer and check the intake hose for kinks or a split " +
              "that sucks air." },
      { id: "leak", label: "Pressure-hold leak check",
        line: "With every tap shut, watch whether the pump cycles \u2013 cycling means pressure " +
              "is escaping at a fitting, a tap or the relief valve." },
      { id: "switch", label: "Pressure switch test",
        line: "Check whether the pump starts when a tap opens and stops when it shuts \u2013 " +
              "wrong either way points at the pressure switch." },
      { id: "hws", label: "Hot water: tank full and bypass, then stop",
        line: "Run a hot tap until water flows (tank full), check the heater bypass is set " +
              "to normal, and leave element, thermostat and cut-out work to a licensed tradesperson." }
    ],    other: [
{ id: "fuse", label: "Continuity or fuse check",
        line: "Check the fuse and any isolator in that circuit \u2013 continuity, not a look." },
      { id: "visual", label: "Visual check of accessible wiring",
        line: "Look at the wiring you can reach for heat, chafe or a loose crimp \u2013 " +
              "photograph anything you find." },
      { id: "volts", label: "Voltage at the device, under load",
        line: "Measure at the device under load \u2013 the number decides whether it's the " +
              "supply or the device." },
      { id: "test", label: "The device's own test",
        line: "Run the device through its own test if it has one, and note the result." }
    ]

  };

  var CHANGES = {
    "12v": [
      "If the voltage at the device is correct under load, the device is the suspect, " +
        "not the feed, and this becomes a different job.",
      "If it fails on a second power source too, it's the device, not the supply.",
      "If the fault comes back with the engine off, look at the battery or the BMS, not " +
        "the charger.",
      "If nothing reproduces under load, it's a setting or software, not a connection."
    ],
    fridge: [
      "If it also fails on gas, the cooling unit is suspect, and that is a different " +
        "conversation: a new fridge, not a part.",
      "If it cools on every source once the van is level, the fault is installation or " +
        "ventilation, and no part will fix it.",
      "If the element tests good, the board is the next suspect."
    ],
    water: [
      "If it also fails with a known-good pump wired direct, the fault is power or plumbing, not the pump.",
      "If one tap is dead while the others run, it is that tap's microswitch or aerator, not the pump.",
      "If the pump cycles with everything shut, find the leak before replacing any part \u2013 a new pump will cycle too."
    ],
    other: []
  };

  var PARTS = [
    { id: "none", label: "No part \u2013 repair only", oem: "", band: "" },
    { id: "fuse", label: "Fuse, terminal or plug kit", oem: "", band: "under $20" },
    { id: "plug12", label: "12-pin plug pin and housing kit", oem: "", band: "$25\u2013$45" },
    { id: "cable", label: "Cable or Anderson plug", oem: "", band: "trade price" },
    { id: "dcdc", label: "DC-DC / solar / charger (unit)", oem: "",
      band: "quoted at the time" },
    { id: "inverter", label: "Inverter (unit)", oem: "", band: "quoted at the time" },
    { id: "battery", label: "Battery", oem: "", band: "quoted at the time" },
    { id: "dometic12", label: "Dometic 12V element, 170W", oem: "2890170521",
      band: "$150\u2013$200" },
    { id: "dometic-board", label: "Dometic main board or cooling unit", oem: "",
      band: "about $399 board; cooling unit $1,599 and no longer available" },
    { id: "thetford12", label: "Thetford 12V element, 205W", oem: "691125",
      band: "about $99" },
    { id: "thetford240", label: "Thetford 240V element, 300W", oem: "691193",
      band: "about $99", hazard: "240v" },
    { id: "thetford-board", label: "Thetford thermistor or power board",
      oem: "692341 / 692248", band: "dealer order" },
    { id: "engel", label: "Engel thermal fuse or DC cord", oem: "12VFUSE / JCORD",
      band: "$12.50 / $74.99" },
    { id: "water-pump", label: "12V water pump unit", oem: "", band: "$140\u2013$220" },
    { id: "pressure-switch", label: "Pump pressure switch", oem: "", band: "$40\u2013$70" },
    { id: "water-fittings", label: "Hose and fitting kit (strainer, clamps, joins)", oem: "",
      band: "$25\u2013$50" },
    { id: "hws-element", label: "Hot water element or thermostat (licensed work)", oem: "",
      band: "$70\u2013$130", hazard: "240v" }
  ];

  // Typical labour for the primary part: the builder's suggested default.
  var PART_LABOUR = {
    none: "", fuse: "0.5\u20131 hour", plug12: "0.5\u20131 hour",
    cable: "1\u20131.5 hours", dcdc: "1\u20131.5 hours",
    inverter: "0.5\u20131 hour", battery: "0.5\u20131 hour",
    dometic12: "1\u20131.5 hours", "dometic-board": "1\u20131.5 hours",
    thetford12: "1\u20131.5 hours", thetford240: "1\u20131.5 hours",
    "thetford-board": "1\u20131.5 hours", engel: "under 30 minutes",
    "water-pump": "0.5\u20131 hour", "pressure-switch": "0.5\u20131 hour",
    "water-fittings": "0.5\u20131 hour", "hws-element": "1\u20131.5 hours"
  };

  // Free checks worth pre-ticking for each cause (builder suggestion only).
  var CAUSE_CHECKS = {
    "12v": {
      feed: ["volts", "wiggle", "drop-pos", "drop-earth"],
      device: ["volts", "heat"],
      termination: ["wiggle", "heat", "drop-pos", "drop-earth"],
      battery: ["volts"],
      charger: ["charger", "volts"],
      solar: ["solar", "volts"],
      monitor: ["volts"],
      inverter: ["inverter", "volts"],
      wiring: ["wiggle", "volts", "drop-earth"],
      bms: ["bms", "volts"]
    },
    fridge: {
      element: ["fuse", "terminal"],
      feed: ["fuse", "terminal", "dp"],
      cooling: ["gas", "240", "level"],
      gas: ["gas", "vents"],
      level: ["level", "vents"],
      board: ["code", "terminal"],
      "240": ["240"]
    },
    water: {
      switch: ["power", "switch"],
      pump: ["power", "prime"],
      airlock: ["prime", "strainer"],
      power: ["power"],
      leak: ["leak", "prime"],
      intake: ["strainer", "prime"],
      hws: ["hws"]
    },
    other: {
      fuse: ["fuse", "visual"],
      earth: ["volts", "visual"],
      terminal: ["visual", "volts"],
      wiring: ["visual", "fuse"],
      device: ["test", "volts"],
      aftermarket: ["visual", "test"]
    }
  };

  var LABOUR = [
    "under 30 minutes", "0.5\u20131 hour", "1\u20131.5 hours", "2\u20133 hours",
    "half a day or more", "not applicable"
  ];

  var RATES = {
    mobile:   { id: "mobile", label: "Mobile repairer ($100\u2013150/hr)",
                range: [100, 150] },
    workshop: { id: "workshop", label: "Workshop repairer ($140\u2013180/hr)",
                range: [140, 180] },
    licensed: { id: "licensed", label: "Licensed gas/240V ($150\u2013200/hr)",
                range: [150, 200] }
  };

  var LABOUR_HOURS = {
    "under 30 minutes": [0.25, 0.5],
    "0.5\u20131 hour": [0.5, 1],
    "1\u20131.5 hours": [1, 1.5],
    "2\u20133 hours": [2, 3],
    "half a day or more": [4, 8],
    "not applicable": [0, 0]
  };

  function partPriceRange(part) {
    if (!part || part.id === "__custom__") return null;
    if (part.id === "none") return [0, 0];
    var nums = [], m, re = /\$(\d[\d,]*(?:\.\d+)?)/g;
    while ((m = re.exec(part.band || ""))) {
      nums.push(parseFloat(m[1].replace(/,/g, "")));
    }
    if (!nums.length) return null;
    if (nums.length === 1 || (part.band || "").indexOf(";") >= 0) {
      return [nums[0], nums[0]];
    }
    return [Math.min.apply(null, nums), Math.max.apply(null, nums)];
  }

  // Automatic fitted band: primary part price range plus labour hours at
  // the selected repairer rate range, rounded outward to the nearest $5.
  function autoBand(state) {
    state = state || {};
    var part = rankedPartObjects(state)[0];
    var pr = partPriceRange(part);
    if (!pr) return null;
    var hrs = LABOUR_HOURS[text(state.labour)];
    if (!hrs) return null;
    if (pr[0] === 0 && pr[1] === 0 && hrs[0] === 0 && hrs[1] === 0) return null;
    var rl = parseFloat(state.rateLow), rh = parseFloat(state.rateHigh);
    var rates = (isFinite(rl) && isFinite(rh) && rl > 0 && rh >= rl)
      ? [rl, rh]
      : (RATES[text(state.fixerType)] || RATES[text(state.rateType)] || RATES.mobile).range;
    var low = Math.floor((pr[0] + hrs[0] * rates[0]) / 5) * 5;
    var high = Math.ceil((pr[1] + hrs[1] * rates[1]) / 5) * 5;
    if (high < low) high = low;
    return {
      text: low === high ? "$" + low : "$" + low + "\u2013$" + high,
      low: low, high: high,
      partLow: pr[0], partHigh: pr[1],
      rateLow: rates[0], rateHigh: rates[1]
    };
  }

  // Dollar figures in a band string, e.g. "$300\u2013$450" -> [300, 450].
  function bandNumbers(v) {
    var nums = [], m, re = /\$?(\d[\d,]*)/g;
    while ((m = re.exec(v || ""))) nums.push(parseFloat(m[1].replace(/,/g, "")));
    return nums.length ? [Math.min.apply(null, nums), Math.max.apply(null, nums)] : null;
  }

  // The fitted price shown on the report and brief. Labour hours x the
  // repairer rate (+ part) wins whenever it can be worked out; a typed
  // price is only used when Ben explicitly overrode it (bandManual), or
  // when there is nothing to calculate from.
  function fittedBand(state) {
    var auto = autoBand(state);
    var typed = moneyBand(text(state.bandExact) || text(state.band));
    if (auto && state.bandManual !== true) return auto.text;
    return typed || (auto ? auto.text : "");
  }

  // A typed price that doesn't overlap labour x rate is almost always a slip.
  function bandMismatch(state) {
    var auto = autoBand(state);
    if (!auto || state.bandManual !== true) return "";
    var typed = bandNumbers(text(state.bandExact) || text(state.band));
    if (!typed) return "";
    if (typed[1] < auto.low || typed[0] > auto.high) {
      return "Typed price " + moneyBand(text(state.bandExact) || text(state.band)) +
        " doesn't match labour \u00d7 rate (" + auto.text + ").";
    }
    return "";
  }

  var BANDS = [
    "under $200", "$200\u2013$400", "$400\u2013$700", "$700\u2013$1,000",
    "$1,000\u2013$1,500", "over $1,500", "quote only"
  ];

  // How well each part matches each cause, before Ben adjusts it for the job.
  // Anything not listed falls back to PART_DEFAULT for the branch.
  var PART_DEFAULT = {
    "12v":    { none: "likely", fuse: "highly", plug12: "highly", cable: "highly", dcdc: "likely", battery: "possible", inverter: "possible" },
    fridge:   { none: "likely", fuse: "highly", plug12: "highly", cable: "likely", dometic12: "likely", thetford12: "likely" },
    water:    { none: "likely", "water-pump": "likely", "pressure-switch": "likely", "water-fittings": "likely", fuse: "likely" },
    other:    { none: "highly", fuse: "likely", plug12: "likely", cable: "likely" }
  };

  var PART_MATCH = {
    "12v": {
      feed:        { cable: "highly", plug12: "highly", fuse: "likely", none: "possible" },
      device:      { none: "highly", dcdc: "highly", inverter: "likely", battery: "likely", cable: "likely", fuse: "possible" },
      termination: { fuse: "highly", plug12: "highly", cable: "highly", none: "likely" },
      battery:     { battery: "highly", none: "highly", cable: "likely" },
      charger:     { dcdc: "highly", cable: "highly", fuse: "likely", none: "possible" },
      solar:       { dcdc: "highly", cable: "highly", none: "highly", fuse: "likely" },
      monitor:     { none: "highly", fuse: "highly", cable: "highly", plug12: "likely" },
      inverter:    { inverter: "highly", battery: "highly", cable: "likely", none: "possible" },
      wiring:      { cable: "highly", plug12: "highly", fuse: "likely", none: "likely" },
      bms:         { battery: "highly", none: "highly", cable: "likely" }
    },
    fridge: {
      element: { dometic12: "highly", thetford12: "highly", none: "highly" },
      feed:    { fuse: "highly", plug12: "highly", cable: "highly", none: "likely" },
      cooling: { "dometic-board": "highly", none: "highly" },
      gas:     { none: "highly", fuse: "likely", "thetford-board": "likely", plug12: "likely" },
      level:   { none: "highly", fuse: "likely" },
      board:   { "dometic-board": "highly", "thetford-board": "highly", none: "highly" },
      "240":   { thetford240: "highly", "dometic-board": "highly", none: "highly" }
    },
    water: {
      switch:  { "pressure-switch": "highly", "water-pump": "likely", none: "possible" },
      pump:    { "water-pump": "highly", "pressure-switch": "likely", none: "possible" },
      airlock: { none: "highly", "water-fittings": "likely", "water-pump": "unlikely" },
      power:   { fuse: "highly", "pressure-switch": "likely", "water-pump": "likely", none: "possible" },
      intake:  { "water-fittings": "highly", "water-pump": "likely", none: "likely" },
      leak:    { "water-fittings": "highly", none: "highly" },
      hws:     { "hws-element": "highly", none: "highly", "water-fittings": "likely" }
    },
    other: {}
  };

  function find(list, id) {
    for (var i = 0; i < list.length; i++) {
      if (list[i].id === id) return list[i];
    }
    return null;
  }

  // A place always carries its state; VanPulse works in Queensland.
  function withState(v) {
    var t = text(v);
    if (!t) return "";
    return /\b(QLD|NSW|VIC|TAS|SA|WA|ACT|NT)\.?$/i.test(t) ? t.replace(/\.\s*$/, "") : t + " QLD";
  }

  function text(v) {
    return typeof v === "string" ? v.trim() : "";
  }

  // Money bands print with $ signs even if Ben typed bare numbers.
  function moneyBand(v) {
    var s = text(v);
    if (!s) return "";
    s = s.replace(/\bunder\s*\$?\s*(\d[\d,]*)/i, "under $$$1");
    s = s.replace(/\bover\s*\$?\s*(\d[\d,]*)/i, "over $$$1");
    s = s.replace(/\$?\s*(\d[\d,]*)\s*[-\u2013\u2014]\s*\$?\s*(\d[\d,]*)/g, "$$$1\u2013$$$2");
    s = s.replace(/^\$?(\d[\d,]*)$/, "$$$1");
    return s;
  }

  function sentence(v) {
    var s = text(v);
    if (!s) return "";
    if (!/[.!?]$/.test(s)) s += ".";
    return s;
  }

  function header(state) {
    var van = text(state.van) || "Your van";
    var ref = text(state.ref) || "draft";
    var date = text(state.date) || "today";
    return {
      kicker: COPY.kicker,
      vanLine: van,
      metaLine: date + " \u00b7 " + COPY.metaSuffix,
      ownerFirst: (text(state.owner).split(/\s+/)[0] || ""),
      dateText: date,
      refText: ref,
      repairerMeta: COPY.repairerMetaSuffix
    };
  }

  // Ranked selections: up to three causes/parts in the order Ben picked
    // them (most likely first). Legacy single values migrate to rank 1.
    function rankedTexts(state) {
      var out = [], seen = {};
      if (Array.isArray(state.rankedCauses)) {
        state.rankedCauses.forEach(function (x) {
          var t = text(x), k = t.replace(/\.$/, "");
          if (t && !seen[k]) { seen[k] = 1; out.push(t); }
        });
      }
      if (!out.length && text(state.cause)) out.push(text(state.cause));
      return out.slice(0, 3);
    }

    function rankedPartIds(state) {
      var out = [], seen = {};
      if (Array.isArray(state.rankedParts) && state.rankedParts.length) {
        state.rankedParts.forEach(function (x) {
          var t = text(x);
          if (t && !seen[t] && (t === "__custom__" || find(PARTS, t))) {
            seen[t] = 1; out.push(t);
          }
        });
      }
      if (!out.length) {
        out.push(text(state.partOther) ? "__custom__" : (text(state.part) || "none"));
      }
      return out.slice(0, 3);
    }

    function rankedPartObjects(state) {
      return rankedPartIds(state).map(function (id) {
        if (id === "__custom__") {
          return { id: "__custom__", label: text(state.partOther) || "Custom part",
                   oem: "", band: "" };
        }
        return find(PARTS, id) || find(PARTS, "none");
      });
    }

    function partLineFor(part, state) {
      var label = part.id === "__custom__"
        ? (text(state.partOther) || part.label) : part.label;
      if (part.id === "none") {
        return "Likely part: none \u2013 this is a repair job, not a replacement.";
      }
      var out = "Likely part: " + label;
      if (part.oem) out += " \u00b7 " + part.oem;
      if (part.band) out += " \u00b7 typically " + part.band + ", supply only";
      return out + ".";
    }

    function partLine(state) {
      return partLineFor(rankedPartObjects(state)[0], state);
    }

    function altPartLine(part, state) {
      var label = part.id === "__custom__"
        ? (text(state.partOther) || part.label) : part.label;
      var out = "Also check: " + label;
      if (part.oem) out += " \u00b7 " + part.oem;
      if (part.band) out += " \u00b7 typically " + part.band + ", supply only";
      return out + ".";
    }

  // True when the report expects any new part; "repair only" jobs expect none.
  function needsPart(state) {
    return rankedPartObjects(state || {}).some(function (p) { return p.id !== "none"; });
  }

  function briefLines(state) {
    var part = find(PARTS, state.part) || find(PARTS, "none");
    var partLabel = text(state.partOther) || part.label;
    var fault = sentence(text(state.fault) || text(state.toldYou));
    var lines = [];
    lines.push(sentence(text(state.van)) || "Van details to confirm.");
    if (fault) lines.push("Fault: " + fault);
    if (text(state.confirmed)) lines.push("Confirmed: " + sentence(state.confirmed));
    var suspected = sentence(text(state.suspected) ||
      rankedTexts(state)[0] || text(state.cause));
    if (suspected) lines.push("Suspected: " + suspected);
    if (partLabel && part.id !== "none") {
      lines.push("Likely part: " + partLabel + (part.oem ? " (" + part.oem + ")" : "") + ".");
    }
    lines.push(
      "Photos and video available. Located " +
      (withState(state.located) || "to confirm") + ", " +
      (text(state.moving) || "stationary") + "."
    );
    lines.push(needsPart(state) ? "Please quote supply and fit as one fitted price."
      : "Repair only, no new part expected. Please quote your labour as one price.");
    return lines;
  }

  function assemble(state) {
    state = state || {};
    var branch = state.branch || "12v";
    var safety = find(SAFETY, state.safety);
    var diy = find(DIY, state.diy);
    var checks = [];
    var lib = CHECKS[branch] || [];
    (state.checks || []).forEach(function (id) {
      var c = find(lib, id);
      if (c) checks.push(c.line);
    });
    if (text(state.checksOther)) checks.push(sentence(state.checksOther));
    var checksLabels = [];
    (state.checks || []).forEach(function (id) {
      var c = find(lib, id);
      if (c) checksLabels.push(c.label);
    });
    if (text(state.checksOther)) checksLabels.push(sentence(state.checksOther));

    var sections = [];

    sections.push({
      n: 1,
      title: COPY.titles[0],
      blocks: [
        { kind: "p", text: sentence(state.toldYou) || "Nothing written here yet." }
      ]
    });

    var rankedCauses = rankedTexts(state);
    var primaryCause = rankedCauses[0] || text(state.cause);

    var s2 = [];
    s2.push({ kind: "cause", text: sentence(primaryCause) || "No cause chosen yet." });
    s2.push({
      kind: "kv",
      label: "Confidence:",
      value: text(state.confidence) || "not set"
    });
    if (text(state.settle) &&
        (text(state.confidence) === "Unclear from the photos" || rankedCauses.length > 1)) {
      s2.push({ kind: "p", text: "What would settle it: " + sentence(state.settle) });
    }
    if (Array.isArray(state.rankedCauses) && rankedCauses.length > 1) {
      rankedCauses.slice(1).forEach(function (rc, ri) {
        var lvl = state.scores && state.scores.cause
          ? levelLabel(state.scores.cause[rc]).toLowerCase() : null;
        var rLabel = text(rc).replace(/\.$/, "");
        s2.push({ kind: "p",
          text: (ri === 0 ? "Also possible: " : "Third possibility: ") + rLabel +
            (lvl ? " (" + lvl + ")" : "") + "." });
      });
    } else if (state.scores && state.scores.cause) {
      var picked = primaryCause;
      var runner = null, runnerIdx = 99;
      Object.keys(state.scores.cause).forEach(function (k) {
        if (k === picked) return;
        var i = levelIndex(state.scores.cause[k]);
        if (i < runnerIdx) { runner = k; runnerIdx = i; }
      });
      if (runner && runnerIdx <= 1) {
        var rLabel2 = text(runner).replace(/\.$/, "");
        s2.push({ kind: "p",
          text: runnerIdx === 0
            ? "Also highly likely: " + rLabel2 + "."
            : "Also possible: " + rLabel2 + " (likely)." });
      }
    }
    sections.push({ n: 2, title: COPY.titles[1], blocks: s2 });

    sections.push({
      n: 3,
      title: COPY.titles[2],
      blocks: [{ kind: "p", text: text(state.why) || "Nothing written here yet." }]
    });

    var s4 = [];
    if (safety) {
      s4.push({ kind: "kv", label: "Verdict:", value: safety.label + "." });
      s4.push({ kind: "p", text: safety.line });
    } else {
      s4.push({ kind: "p", text: "No safety verdict chosen yet." });
    }
    if (text(state.safetyExtra)) s4.push({ kind: "p", text: text(state.safetyExtra) });
    sections.push({ n: 4, title: COPY.titles[3], blocks: s4 });

    var s5 = [];
    if (checks.length) {
      s5.push({ kind: "ol", items: checks });
    } else {
      s5.push({ kind: "p", text: "No checks chosen yet." });
    }
    s5.push({ kind: "p", text: COPY.stopLine });
    sections.push({ n: 5, title: COPY.titles[4], blocks: s5 });

    var s6 = [];
    s6.push({ kind: "p", text: partLine(state) });
    rankedPartObjects(state).slice(1).forEach(function (alt) {
      s6.push({ kind: "p", text: altPartLine(alt, state) });
    });
    s6.push({
      kind: "p",
      text: "Labour: " + (text(state.labour) || "not set") +
        (text(state.labourNote) ? ", " + sentence(state.labourNote) : "")
    });
    var band = fittedBand(state);
    // A signed-in repairer sees the range at their own hourly rate, the same
    // one as their quote slider; everyone else sees the general range.
    var own = state.repairerBand;
    s6.push({
      kind: "band",
      text: own ? own.text : band ? band : "not set",
      note: own ? own.note : needsPart(state) ? " fitted" : " labour only"
    });
    if (text(state.higherIf)) {
      s6.push({ kind: "p", text: "Could go higher if: " + sentence(state.higherIf) });
    }
    if (needsPart(state)) s6.push({ kind: "small", text: COPY.priceNote });
    sections.push({ n: 6, title: COPY.titles[5], blocks: s6 });

    var s7 = [];
    var diyOther = text(state.diyOther);
    if (diyOther) {
      s7.push({ kind: "kv", label: "Verdict:", value: sentence(diyOther) });
      s7.push({ kind: "p", text: text(state.diyWhy) || "Verdict from the photos and video." });
    } else if (diy) {
      s7.push({ kind: "kv", label: "Verdict:", value: diy.label + "." });
      s7.push({ kind: "p", text: text(state.diyWhy) || diy.line });
    } else {
      s7.push({ kind: "p", text: "No DIY verdict chosen yet." });
    }
    sections.push({ n: 7, title: COPY.titles[6], blocks: s7 });

    sections.push({
      n: 8,
      title: COPY.titles[7],
      blocks: [{ kind: "mono", lines: briefLines(state) }]
    });

    sections.push({
      n: 9,
      title: COPY.titles[8],
      blocks: [
        { kind: "p", text: sentence(state.change) || "Nothing written here yet." }
      ]
    });

    sections.push({
      n: 10,
      title: COPY.titles[9],
      blocks: [{ kind: "p", text: COPY.guarantee }]
    });

    var badges = [];
    badges.push({
      label: safety ? safety.short : "No verdict",
      tone: safety ? (safety.id === "stop" ? "stop" : safety.id === "limits" ? "limits" : "ok")
                   : "none"
    });
    badges.push({
      label: text(state.diyOther) ? "Custom verdict" : (diy ? diy.short : "No verdict"),
      tone: diy && diy.id === "licensed" ? "limits" : "ok"
    });
    badges.push({
      label: text(state.confidence) || "No confidence",
      tone: text(state.confidence) === "Likely" ? "ok" : "limits"
    });

    // Two printed pages from the same answers: page 1 in plain language for
    // the owner, page 2 technical for the repairer they hand it to.
    var partObj = rankedPartObjects(state)[0];
    var partSimple = partObj.id === "__custom__"
      ? (text(state.partOther) || partObj.label) : partObj.label;

    function ownerDiyLine() {
      if (text(state.diyOther)) return text(state.diyWhy) || sentence(state.diyOther);
      if (!diy) return "No next-step choice written yet.";
      if (diy.id === "owner") return "The good news is that this is usually something you can sort yourself by following the steps in the video.";
      if (diy.id === "guided") return "I'd recommend doing this yourself with my help. Send me a photo before you reconnect anything.";
      return "I'd recommend having a mobile caravan repairer inspect and repair the problem. The good news is that this shouldn't require a workshop visit.";
    }

    function ownerSureLine() {
      var c = text(state.confidence);
      var sent = state.ownerVideo ? "the photos and video you've provided" : "the photos you've provided";
      if (c === "Likely") return "Based on " + sent + ", I'm reasonably confident in this diagnosis.";
      if (c === "Possible") return "Based on " + sent + ", this is my best guess.";
      if (c === "Unclear from the photos") {
        return "Based on " + sent + ", this is the best fit so far." +
          (text(state.settle) ? " This would settle it: " + sentence(state.settle) : "");
      }
      return "";
    }

    var ownerCause = [
      { kind: "cause", text: sentence(primaryCause) || "No cause chosen yet." }
    ];
    if (ownerSureLine()) ownerCause.push({ kind: "p", text: ownerSureLine() });
    if (text(state.settle) && text(state.confidence) !== "Unclear from the photos") {
      ownerCause[ownerCause.length - 1].text +=
        " This would settle it: " + sentence(state.settle);
    }
    var ownerNext = [{ kind: "p", text: ownerDiyLine() }];
    var partLabels = rankedPartObjects(state)
      .filter(function (p) { return p.id !== "none"; })
      .map(function (p) {
        return p.id === "__custom__" ? (text(state.partOther) || p.label) : p.label;
      })
      .filter(Boolean);
    if (partLabels.length) {
      var joined = partLabels.length === 1 ? partLabels[0]
        : partLabels.length === 2 ? partLabels[0] + " and " + partLabels[1]
        : partLabels[0] + ", " + partLabels[1] + " and " + partLabels[2];
      ownerNext.push({ kind: "p", text: "Likely parts required: " + joined + "." });
    }
    if (band) {
      ownerNext.push({ kind: "p", cls: "letter-price",
        text: "Estimated cost to fix it: " + band + (!partLabels.length
          ? " for labour. This is a repair, so I don't expect you'll need a new part."
          : partLabels.length === 1 ? ", including the part and fitting it."
          : ", including parts and fitting.") });
    }
    if (diy && diy.id === "licensed" && !text(state.diyOther)) {
      ownerNext.push({ kind: "p",
        text: "I'll pass this report on to a repairer I recommend for the job, " +
              "and they'll get back to you with a quote." });
    }

    var repairerBrief = [
      { kind: "p", cls: "repairer-intro",
        text: "Hi, thanks for picking this up. This repair brief is the technical " +
              "copy for you: what the owner reported, what I found from their photos " +
              (needsPart(state)
                ? "and video, what's worth checking first, and the likely part to bring. "
                : "and video, and what's worth checking first. It looks like a repair, with no new part needed. ") +
              "The owner has the Pulse Check, the plain-English version. " +
              "Shout if you need the photos or video resent. Thanks, Ben" },
      { kind: "kv", label: "Van:", value: text(state.van) || "to confirm" },
      { kind: "kv", label: "Fault:",
        value: sentence(text(state.fault) || text(state.toldYou)) || "to confirm" }
    ];
    if (text(state.confirmed)) {
      repairerBrief.push({ kind: "kv", label: "Confirmed:", value: sentence(state.confirmed) });
    }
    repairerBrief.push({ kind: "kv", label: "Suspected:",
      value: sentence(text(state.suspected) || primaryCause) || "to confirm" });
    repairerBrief.push({ kind: "kv", label: "Where:",
      value: (withState(state.located) || "to confirm") +
        (text(state.moving) ? " \u00b7 " + text(state.moving) : "") });
    repairerBrief.push({ kind: "kv", cls: safety && safety.id === "stop" ? "alert" : "",
      label: "Safety:", value: safety ? safety.short : "not set" });
    if (safety && safety.id === "stop") {
      repairerBrief.push({ kind: "p", text: safety.line });
    }
    if (text(state.safetyExtra)) {
      repairerBrief.push({ kind: "p", text: text(state.safetyExtra) });
    }

    var ownerSafety = [];
    if (safety) {
      if (safety.id === "stop") {
        ownerSafety.push({ kind: "p",
          text: "Please do not use it until someone has looked at it in person." });
        ownerSafety.push({ kind: "p", text: safety.line });
      } else if (safety.id === "limits") {
        ownerSafety.push({ kind: "p",
          text: "Yes, you can still use it, with a few limits. Nothing looks immediately " +
                "dangerous, but please don't rely on it until it's fixed." });
      } else {
        ownerSafety.push({ kind: "p",
          text: "Yes. Nothing in what you sent suggests it is unsafe to use." });
      }
    } else {
      ownerSafety.push({ kind: "p", text: "No safety verdict chosen yet." });
    }
    if (text(state.safetyExtra)) {
      ownerSafety.push({ kind: "p", text: text(state.safetyExtra) });
    }

    var ownerCheckItems = [];
    (state.checks || []).forEach(function (id) {
      var c = find(lib, id);
      if (c) ownerCheckItems.push({ label: "", text: c.label });
    });
    if (text(state.checksOther)) {
      ownerCheckItems.push({ label: "", text: sentence(state.checksOther) });
    }
    var checkWords = ["zero", "one", "two", "three", "four", "five"];
    var checkCountWord = checkWords[ownerCheckItems.length] || String(ownerCheckItems.length);
    var ownerChecksTitle = ownerCheckItems.length === 1 ? "One thing you can try first"
      : ownerCheckItems.length === 2 ? "A couple of things you can try first"
      : "A few things you can try first";
    var ownerChecksBlocks = [];
    if (ownerCheckItems.length) {
      ownerChecksBlocks.push({ kind: "p", text: ownerCheckItems.length === 1
        ? "There is one simple check that may help confirm the problem. It should not cost you anything."
        : "There are " + checkCountWord + " simple checks that may help confirm the problem. They shouldn't cost you anything." });
      ownerChecksBlocks.push({ kind: "checks", items: ownerCheckItems });
      ownerChecksBlocks.push({ kind: "p",
        text: "These checks should take around 10 minutes. Don't dismantle anything or go any further if you're unsure." });
    } else {
      ownerChecksBlocks.push({ kind: "p",
        text: "There are no free checks to suggest for this one yet." });
    }

    var firstName = text(state.owner).split(/\s+/)[0];
    var greeting = firstName ? "Dear " + firstName + "," : "Hello,";

    var pages = [
      { audience: "owner", kicker: COPY.kicker, sections: [
        { n: 1, title: "", blocks: [
          { kind: "p", cls: "letter-greet", text: greeting },
          { kind: "p", text: "Thank you for choosing VanPulse. Getting this checked " +
              "first was the smart move: it's much better to go to a repairer knowing what's " +
              "likely wrong than not knowing anything. I've reviewed your " +
              (state.ownerVideo ? "photos and video" : "photos") + ". Here's the short version" +
              (text(state.benVideo) ? "; I'll talk you through it in the video." : ".") }] },
        { n: 2, title: "What I've found", blocks: ownerCause },
        { n: 3, title: "Is it safe to use?", blocks: ownerSafety },
        { n: 4, title: "What I recommend doing next", blocks: ownerNext },
        { n: 5, title: "The VanPulse promise", blocks: [
          { kind: "p", text: "What if I've got it wrong? Tell me and I'll look again " +
              "for free. If my diagnosis is wrong, your $39 is refunded. If I can't " +
              "give you a clear next step, you don't pay." },
          { kind: "p", text: "Thanks for your " + (state.ownerVideo ? "photos and video" : "photos") + ". I hope it's a " +
              "straightforward fix and you're back on the road soon." },
          { kind: "p", cls: "letter-signoff",
            text: "Warm regards, Ben" }] }
      ] },
      { audience: "repairer", kicker: "REPAIR BRIEF", sections: [
        { n: 1, title: "Brief", blocks: repairerBrief },
        { n: 2, title: "Diagnosis", blocks: s2.concat([
          { kind: "p", text: text(state.why) || "Nothing written here yet." }]) },
        { n: 3, title: "Check first", blocks: [
          { kind: "p", text: "Suggested to the owner to try first; not confirmed done. " +
              "Please confirm which were done before relying on them." }
        ].concat(checksLabels.length
          ? [{ kind: "ol", items: checksLabels }]
          : [{ kind: "p", text: "None recorded." }]) },
        { n: 4, title: "Fix", blocks: s6 },
        { n: 5, title: "Verdict and changes", blocks: s7.concat([
          { kind: "p", text: text(state.change)
            ? "Would change my mind: " + sentence(state.change)
            : "Nothing written here yet." }]) }
      ] }
    ];

    return {
      header: header(state),
      badges: badges,
      sections: sections,
      pages: pages,
      disclaimer: needsPart(state) ? COPY.disclaimer : COPY.disclaimerNoPart,
      signature: COPY.signature,
      warnings: validate(state)
    };
  }

  function validate(state) {
    state = state || {};
    var w = [];
    if (!text(state.van)) w.push("No van in the header.");
    if (!text(state.toldYou)) w.push("Section 1 is empty.");
    if (!text(state.cause) && !rankedTexts(state).length) {
      w.push("Section 2 has no cause.");
    }
    if (!text(state.confidence)) w.push("Section 2 has no confidence.");
    if (text(state.confidence) === "Unclear from the photos" && !text(state.settle)) {
      w.push("Confidence is Unclear, so say what would settle it.");
    }
    if (text(state.why).length < 25) {
      w.push("Section 3 is thin: say which photo or video moment, in a sentence.");
    }
    if (!find(SAFETY, state.safety)) w.push("Section 4 has no safety verdict.");
    if (!(state.checks || []).length && !text(state.checksOther)) {
      w.push("Section 5 has no checks.");
    }
    if (!text(state.band) && !text(state.bandExact) && !autoBand(state)) {
      w.push("Section 6 has no price band.");
    }
    if (bandMismatch(state)) w.push(bandMismatch(state));
    if (!find(DIY, state.diy) && !text(state.diyOther)) w.push("Section 7 has no verdict.");
    if (state.diy === "owner" && state.safety === "stop") {
      w.push("Owner DIY next to a stop verdict: one of those is wrong.");
    }
    var part = find(PARTS, state.part);
    if (state.diy === "owner" && part && part.hazard) {
      w.push("Owner DIY next to a 240V part: that work is licensed.");
    }
    var rankedC = rankedTexts(state);
    var topCauseLabel = rankedC[0] || text(state.cause);
    if (state.scores && state.scores.cause &&
        state.scores.cause[topCauseLabel] !== undefined) {
      var topLevel = state.scores.cause[topCauseLabel];
      if (levelIndex(topLevel) >= 2) {
        w.push("Top cause is only rated " + levelLabel(topLevel).toLowerCase() +
               ": consider Unclear with a settling test, or adjust the likelihoods.");
      }
      if (rankedC.length > 1 && state.scores.cause[rankedC[1]] !== undefined &&
          levelIndex(state.scores.cause[rankedC[1]]) < levelIndex(topLevel)) {
        w.push("Your #1 cause is rated " + levelLabel(topLevel).toLowerCase() +
               " while #2 is rated " + levelLabel(state.scores.cause[rankedC[1]]).toLowerCase() +
               ": check the order or adjust the likelihoods.");
      }
    }
    var primaryPartId = rankedPartIds(state)[0];
    if (state.scores && state.scores.part && primaryPartId &&
        primaryPartId !== "none" && primaryPartId !== "__custom__" &&
        state.scores.part[primaryPartId] !== undefined) {
      var partLevel = state.scores.part[primaryPartId];
      if (levelIndex(partLevel) >= 3) {
        w.push("Likely part is only rated " + levelLabel(partLevel).toLowerCase() +
               " for this cause.");
      }
    }
    if (!text(state.change)) w.push("Section 9 is empty, and it is the best line in the document.");
    if (!text(state.located)) w.push("Brief has no location.");
    return w;
  }

  return {
    COPY: COPY,
    BRANCHES: BRANCHES,
    SAFETY: SAFETY,
    DIY: DIY,
    LEVELS: LEVELS,
    levelIndex: levelIndex,
    levelLabel: levelLabel,
    CAUSES: CAUSES,
    CAUSE_OPTIONS: CAUSE_OPTIONS,
    PART_MATCH: PART_MATCH,
    PART_DEFAULT: PART_DEFAULT,
    CHECKS: CHECKS,
    CHANGES: CHANGES,
    PARTS: PARTS,
    LABOUR: LABOUR,
    fittedBand: fittedBand,
    bandMismatch: bandMismatch,
    BANDS: BANDS,
    RATES: RATES,
    LABOUR_HOURS: LABOUR_HOURS,
    PART_LABOUR: PART_LABOUR,
    CAUSE_CHECKS: CAUSE_CHECKS,
    autoBand: autoBand,
    assemble: assemble,
    validate: validate
  };
});
