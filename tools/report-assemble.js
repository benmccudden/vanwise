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
      "Message me. If I got it wrong, I'll look again for free.",
    disclaimer:
      "This is a remote opinion of the likely cause, based on what you sent. It is not " +
      "an inspection or a certificate. Gas and electrical work must be carried out by a " +
      "licensed tradesperson. Part prices are indicative retail at the time of writing, " +
      "supply only, freight extra. Valid for 30 days.",
    disclaimerNoPart:
      "This is a remote opinion of the likely cause, based on what you sent. It is not " +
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
      label: "Owner DIY",
      short: "Owner DIY",
      line: "This one is safe to do yourself: no gas, no 240V, nothing that holds pressure."
    },
    {
      id: "licensed", level: "highly", hint: "Hands-on work, tools or trade care needed",
      label: "Licensed or mobile repairer",
      short: "Mobile repairer",
      line:
        "This needs hands on it. Nothing here is a licensed trade job, but it isn't a " +
        "first-timer's job either."
    },
    {
      id: "trade", level: "possible", hint: "Gas, 240V or refrigerant: licence required",
      label: "Licensed trade only",
      short: "Licensed trade",
      line:
        "This is gas, 240V or refrigerant work, so it has to be done by someone " +
        "licensed for it. Please don't open it up yourself."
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
    { id: "plug12", label: "12-pin flat trailer plug", oem: "", band: "$25\u2013$45" },
    { id: "cable", label: "Cable or Anderson plug", oem: "", band: "" },
    { id: "dcdc", label: "DC-DC / solar / charger (unit)", oem: "",
      band: "" },
    { id: "inverter", label: "Inverter (unit)", oem: "", band: "" },
    { id: "battery", label: "Battery", oem: "", band: "" },
    { id: "dometic12", label: "Dometic 12V element, 170W", oem: "2890170521",
      band: "$150\u2013$200" },
    { id: "dometic-board", label: "Dometic main board or cooling unit", oem: "",
      band: "about $399 board; cooling unit $1,599 and no longer available" },
    { id: "thetford12", label: "Thetford 12V element, 205W", oem: "691125",
      band: "about $99" },
    { id: "thetford240", label: "Thetford 240V element, 300W", oem: "691193",
      band: "about $99", hazard: "240v" },
    { id: "thetford-board", label: "Thetford thermistor or power board",
      oem: "692341 / 692248", band: "" },
    { id: "engel", label: "Engel thermal fuse or DC cord", oem: "12VFUSE / JCORD",
      band: "$12.50 / $74.99" },
    { id: "water-pump", label: "12V water pump unit", oem: "", band: "$140\u2013$220" },
    { id: "pressure-switch", label: "Pump pressure switch", oem: "", band: "$40\u2013$70" },
    { id: "water-fittings", label: "Water pipe repair parts (joiners, clamps, hose, pump strainer)", oem: "",
      band: "$25\u2013$50" },
    { id: "hws-element", label: "Hot water element or thermostat (licensed work)", oem: "",
      band: "$70\u2013$130", hazard: "240v" }
  ];

  // What each part costs, supply only, checked 19 Dec 2026. avg is the average of
  // the listings in triage/parts-prices.md; low and high are the usual spread. "brands"
  // is the range for a brand, used when the owner named it (keys are matched as
  // patterns). "say" replaces the average where one number would mislead.
  // Strict JSON, one part a line: site/app.py reads it too. Change the two together.
  // "work" is a job and not a part, so it is never called one. Its price leaves labour
  // out like the rest: each repairer's own labour goes on top.
  // Brakes and bearings are priced for both wheels on one axle: twice the listing price.
  var PART_PRICES = {
    "fuse": {"avg": 12, "low": 5, "high": 20},
    "plug12": {"avg": 31, "low": 25, "high": 40, "brands": {"narva": [25, 40], "hardkorr": [30, 30]}},
    "plug7": {"avg": 23, "low": 15, "high": 40, "brands": {"narva": [15, 22], "oex": [18, 30], "hardkorr": [40, 40]}},
    "plug7-large": {"avg": 23, "low": 17, "high": 35, "brands": {"oex": [18, 18], "hardkorr": [35, 35]}},
    "plug7-small": {"avg": 22, "low": 15, "high": 32, "brands": {"oex": [23, 23], "hardkorr": [32, 32]}},
    "plug13": {"avg": 39, "low": 25, "high": 54},
    "plug-combo": {"avg": 65, "low": 40, "high": 79, "brands": {"hulk": [69, 79]}},
    "cable": {"avg": 25, "low": 5, "high": 65},
    "dcdc": {"avg": 405, "low": 229, "high": 570, "brands": {"victron": [229, 516], "redarc": [399, 679], "renogy": [279, 347], "enerdrive": [466, 570], "bmpro": [440, 525], "projecta": [239, 299]}},
    "inverter": {"avg": 800, "low": 387, "high": 1250, "brands": {"victron": [950, 1300], "projecta": [411, 699], "enerdrive": [1049, 1649], "renogy": [387, 979], "bmpro": [1250, 1450]}},
    "battery": {"avg": 555, "low": 199, "high": 1199, "brands": {"century": [415, 629], "victron": [395, 1100], "renogy": [548, 899], "enerdrive": [1349, 1349], "bmpro": [1199, 1199], "solar ?king": [779, 849]}},
    "dometic12": {"avg": 159, "low": 159, "high": 159},
    "dometic-board": {"avg": 320, "low": 198, "high": 469},
    "thetford12": {"avg": 99, "low": 98, "high": 99},
    "thetford240": {"avg": 99, "low": 99, "high": 99},
    "thetford-board": {"avg": 135, "low": 51, "high": 174},
    "engel": {"avg": 47, "low": 13, "high": 87, "say": "about $13 for the fuse, $75\u2013$87 for the cord"},
    "water-pump": {"avg": 150, "low": 119, "high": 199, "brands": {"shurflo": [129, 189], "seaflo": [139, 147], "flojet": [179, 199]}},
    "pressure-switch": {"avg": 55, "low": 40, "high": 70, "brands": {"shurflo": [40, 70]}},
    "water-fittings": {"avg": 31, "low": 17, "high": 50},
    "hws-element": {"avg": 95, "low": 55, "high": 133, "brands": {"suburban": [55, 133], "swift": [59, 129], "atwood": [68, 105], "truma": [370, 399]}},
    "main-fuse": {"avg": 23, "low": 7, "high": 52, "brands": {"victron": [7, 20], "blue sea": [30, 30]}},
    "isolator": {"avg": 60, "low": 45, "high": 70, "brands": {"narva": [45, 45], "blue sea": [60, 60], "victron": [70, 70]}},
    "anderson": {"avg": 15, "low": 5, "high": 25},
    "battery-agm": {"avg": 330, "low": 199, "high": 471, "brands": {"century": [415, 629], "victron": [395, 395]}},
    "battery-lithium": {"avg": 745, "low": 249, "high": 1199, "brands": {"renogy": [548, 899], "victron": [1100, 1100], "enerdrive": [1349, 1349], "bmpro": [1199, 1199], "solar ?king": [779, 849]}},
    "dcdc25": {"avg": 530, "low": 399, "high": 679, "brands": {"redarc": [399, 679], "victron": [229, 380], "projecta": [239, 299], "renogy": [279, 329], "enerdrive": [466, 570], "bmpro": [440, 525]}},
    "mppt": {"avg": 155, "low": 80, "high": 309, "brands": {"victron": [80, 207], "renogy": [279, 297], "enerdrive": [309, 309], "solar ?king": [90, 120], "topray": [90, 104]}},
    "solar-panel": {"avg": 240, "low": 99, "high": 360, "brands": {"victron": [249, 254], "exotronic": [279, 360], "enerdrive": [135, 270], "renogy": [341, 341], "camec": [99, 99], "topray": [130, 130], "solar ?king": [199, 225]}},
    "charger240": {"avg": 315, "low": 118, "high": 689, "brands": {"projecta": [239, 299], "enerdrive": [359, 689], "oricom": [179, 179]}},
    "control-panel": {"avg": 320, "low": 70, "high": 865, "brands": {"bmpro": [563, 886], "narva": [250, 250]}},
    "led-light": {"avg": 49, "low": 29, "high": 85, "brands": {"narva": [45, 85], "supex": [31, 40]}},
    "rcd": {"avg": 39, "low": 35, "high": 43},
    "inlet": {"avg": 50, "low": 50, "high": 50},
    "inlet-rcbo": {"avg": 175, "low": 129, "high": 220, "brands": {"cms": [129, 135]}},
    "gpo": {"avg": 25, "low": 16, "high": 39, "brands": {"cms": [24, 50], "clipsal": [43, 120], "hpm": [19, 19]}},
    "lead": {"avg": 60, "low": 44, "high": 76},
    "changeover": {"avg": 525, "low": 525, "high": 525, "brands": {"victron": [525, 525]}},
    "fridge-thermocouple": {"avg": 110, "low": 99, "high": 134, "brands": {"dometic": [99, 134], "electrolux": [99, 134], "thetford": [40, 40]}},
    "fridge-igniter": {"avg": 46, "low": 23, "high": 65, "brands": {"dometic": [23, 51], "electrolux": [23, 51], "thetford": [40, 65]}},
    "fridge-jet": {"avg": 50, "low": 45, "high": 59, "brands": {"dometic": [45, 59], "electrolux": [45, 59]}},
    "fridge-fan": {"avg": 60, "low": 40, "high": 87, "brands": {"dometic": [40, 62], "valterra": [43, 79]}},
    "fridge-seal": {"avg": 65, "low": 35, "high": 125, "brands": {"dometic": [40, 125], "electrolux": [40, 59], "waeco": [84, 86], "freucamp": [35, 47]}},
    "fridge-latch": {"avg": 41, "low": 16, "high": 73, "brands": {"dometic": [23, 73], "electrolux": [23, 40], "thetford": [16, 99]}},
    "fridge-thermistor": {"avg": 49, "low": 27, "high": 69, "brands": {"dometic": [36, 56], "waeco": [43, 43], "thetford": [51, 51], "engel": [27, 27], "evakool": [59, 69]}},
    "compressor-board": {"avg": 320, "low": 97, "high": 429, "brands": {"dometic": [97, 429], "waeco": [105, 429], "nova kool": [338, 338]}},
    "fridge-unit": {"avg": 1740, "low": 799, "high": 2899, "brands": {"dometic": [2899, 3399], "thetford": [2639, 2740], "vitrifrigo": [900, 1782], "bushman": [1400, 1495], "freucamp": [799, 1950], "evakool": [2399, 2399]}},
    "tank-sender": {"avg": 75, "low": 45, "high": 145, "brands": {"bmpro": [62, 87], "topargee": [98, 145], "redarc": [149, 149], "rv electronics": [45, 115]}},
    "water-tank": {"avg": 150, "low": 84, "high": 330, "brands": {"camec": [85, 145], "jayco": [150, 150]}},
    "mixer": {"avg": 100, "low": 45, "high": 169, "brands": {"camec": [45, 190]}},
    "mains-inlet": {"avg": 75, "low": 47, "high": 99, "brands": {"jayco": [90, 105], "seaflo": [60, 60]}},
    "pressure-limiter": {"avg": 65, "low": 53, "high": 80, "brands": {"shurflo": [53, 80], "seaflo": [60, 60], "jayco": [62, 62]}},
    "water-filter": {"avg": 48, "low": 18, "high": 139, "brands": {"best": [139, 155]}},
    "drain-kit": {"avg": 37, "low": 19, "high": 50},
    "truma-element": {"avg": 385, "low": 370, "high": 399},
    "suburban-thermostat": {"avg": 125, "low": 119, "high": 133},
    "hws-igniter": {"avg": 85, "low": 16, "high": 177, "brands": {"suburban": [69, 72], "swift": [16, 89], "atwood": [99, 99], "truma": [177, 177]}},
    "hws-board": {"avg": 395, "low": 290, "high": 499, "brands": {"suburban": [359, 499], "atwood": [290, 290], "truma": [336, 487]}},
    "hws-switch": {"avg": 60, "low": 60, "high": 63},
    "hws-relief": {"avg": 95, "low": 20, "high": 150, "brands": {"suburban": [148, 150], "swift": [85, 85], "truma": [89, 89], "girard": [20, 20], "duoetto": [64, 64]}},
    "hws-anode": {"avg": 25, "low": 18, "high": 30},
    "hws-unit": {"avg": 925, "low": 849, "high": 999, "brands": {"truma": [849, 934], "suburban": [999, 999]}},
    "gas-regulator": {"avg": 155, "low": 113, "high": 201},
    "gas-pigtail": {"avg": 29, "low": 23, "high": 39},
    "gas-hose": {"avg": 37, "low": 22, "high": 55},
    "gas-tap": {"avg": 150, "low": 99, "high": 223, "brands": {"swift": [99, 99], "thetford": [134, 134], "dometic": [223, 223], "smev": [223, 223]}},
    "gas-bayonet": {"avg": 45, "low": 30, "high": 80},
    "thermocouple": {"avg": 65, "low": 39, "high": 90, "brands": {"swift": [39, 42], "thetford": [58, 83], "dometic": [62, 90], "smev": [89, 90]}},
    "stove-igniter": {"avg": 75, "low": 32, "high": 131, "brands": {"swift": [32, 88], "thetford": [50, 131], "dometic": [64, 139], "smev": [64, 125]}},
    "burner": {"avg": 85, "low": 59, "high": 119, "brands": {"dometic": [59, 90], "smev": [59, 90], "thetford": [80, 122]}},
    "cooktop": {"avg": 790, "low": 390, "high": 1599, "brands": {"thetford": [390, 1450], "dometic": [465, 1599], "smev": [599, 599], "swift": [1179, 1797], "nce": [399, 399]}},
    "gas-detector": {"avg": 65, "low": 35, "high": 99},
    "co-alarm": {"avg": 55, "low": 40, "high": 95, "brands": {"quell": [40, 95]}},
    "dh-service": {"avg": 70, "low": 57, "high": 109, "brands": {"eberspacher": [57, 109], "webasto": [57, 57]}},
    "dh-glow": {"avg": 80, "low": 37, "high": 169, "brands": {"webasto": [37, 37], "autoterm": [169, 169]}},
    "dh-pump": {"avg": 185, "low": 58, "high": 451, "brands": {"autoterm": [149, 149], "eberspacher": [58, 451]}},
    "heater-parts": {"avg": 265, "low": 177, "high": 351, "brands": {"truma": [177, 351]}},
    "aircon-filter": {"avg": 38, "low": 19, "high": 94, "brands": {"dometic": [19, 53], "coleman": [28, 39], "truma": [94, 129]}},
    "aircon-capacitor": {"avg": 50, "low": 29, "high": 105, "brands": {"dometic": [29, 50], "aircommand": [29, 35], "furrion": [18, 55], "coleman": [105, 105]}},
    "aircon-board": {"avg": 370, "low": 295, "high": 526, "brands": {"dometic": [299, 353], "furrion": [295, 295], "truma": [526, 1099]}},
    "aircon-remote": {"avg": 115, "low": 58, "high": 199, "brands": {"dometic": [58, 135], "truma": [159, 279]}},
    "aircon-sensor": {"avg": 95, "low": 62, "high": 129, "brands": {"dometic": [62, 62], "truma": [129, 129]}},
    "aircon-fan": {"avg": 360, "low": 158, "high": 661, "brands": {"dometic": [158, 370], "aircommand": [299, 315], "ibis": [299, 315], "furrion": [661, 661]}},
    "aircon-seal": {"avg": 105, "low": 85, "high": 128, "brands": {"dometic": [85, 85], "truma": [128, 128]}},
    "soft-start": {"avg": 405, "low": 135, "high": 680, "brands": {"dometic": [135, 135], "coleman": [635, 635]}},
    "regas": {"avg": 400, "low": 200, "high": 600, "say": "regas $200\u2013$600, plus labour", "work": true},
    "reversing-valve": {"avg": 550, "low": 300, "high": 800, "say": "valve and regas $300\u2013$800, plus labour", "work": true},
    "aircon-unit": {"avg": 2155, "low": 1615, "high": 2800, "brands": {"dometic": [1999, 2800], "truma": [2249, 2249], "houghton": [1615, 1615], "mycoolman": [1900, 1940]}},
    "brake-magnet": {"avg": 60, "low": 38, "high": 88, "per": "for both"},
    "brake-shoes": {"avg": 58, "low": 58, "high": 58, "per": "for both"},
    "brake-plate": {"avg": 360, "low": 278, "high": 450, "per": "for both"},
    "brake-drum": {"avg": 340, "low": 298, "high": 386, "per": "for both"},
    "brake-controller": {"avg": 370, "low": 330, "high": 415, "brands": {"redarc": [330, 415], "elecbrakes": [699, 699]}},
    "bearing-lm": {"avg": 86, "low": 50, "high": 158, "per": "for both"},
    "bearing-heavy": {"avg": 300, "low": 220, "high": 370, "per": "for both"},
    "handbrake-cable": {"avg": 60, "low": 34, "high": 87, "brands": {"cruisemaster": [43, 87], "al-?ko": [54, 54]}},
    "breakaway-kit": {"avg": 105, "low": 72, "high": 138},
    "breakaway-switch": {"avg": 20, "low": 20, "high": 20},
    "tail-light": {"avg": 48, "low": 27, "high": 85, "brands": {"narva": [27, 85]}},
    "tyre": {"avg": 230, "low": 105, "high": 350, "per": "each", "brands": {"kumho": [211, 211], "nankang": [213, 213], "hankook": [268, 268], "bridgestone": [350, 350], "bf ?goodrich": [330, 330]}},
    "spring": {"avg": 90, "low": 70, "high": 116, "per": "each"},
    "bushes": {"avg": 41, "low": 38, "high": 44, "per": "a kit"},
    "shock": {"avg": 160, "low": 135, "high": 190, "per": "each", "brands": {"cruisemaster": [135, 190], "al-?ko": [140, 330]}},
    "coupling": {"avg": 305, "low": 100, "high": 499, "brands": {"al-?ko": [100, 389], "ark": [249, 295], "cruisemaster": [439, 615]}},
    "jockey": {"avg": 115, "low": 27, "high": 239, "brands": {"al-?ko": [27, 239], "ark": [65, 399]}},
    "stabiliser": {"avg": 130, "low": 79, "high": 195, "per": "each", "brands": {"al-?ko": [79, 155], "ark": [169, 195]}},
    "sealant": {"avg": 25, "low": 19, "high": 38, "per": "a tube"},
    "hatch-seal": {"avg": 25, "low": 13, "high": 38, "per": "for 2 metres"},
    "hatch": {"avg": 350, "low": 299, "high": 399},
    "hatch-large": {"avg": 510, "low": 480, "high": 541},
    "hatch-fan": {"avg": 50, "low": 28, "high": 129, "brands": {"jensen": [30, 30], "ventline": [28, 32], "fantastic": [129, 129]}},
    "window-seal": {"avg": 70, "low": 34, "high": 100, "per": "for 4 metres"},
    "window": {"avg": 275, "low": 165, "high": 512, "brands": {"camec": [165, 265], "coast": [200, 319], "dometic": [399, 679], "seitz": [399, 399], "eurovision": [350, 440]}},
    "window-stay": {"avg": 55, "low": 17, "high": 109, "brands": {"camec": [17, 30], "dometic": [95, 114], "seitz": [95, 114], "wow": [29, 32], "coast": [66, 66], "ranger": [42, 42]}},
    "moulding": {"avg": 18, "low": 18, "high": 18, "per": "a length"},
    "panel": {"avg": 155, "low": 149, "high": 165, "per": "a sheet"},
    "door-seal": {"avg": 35, "low": 25, "high": 43, "brands": {"camec": [25, 38]}},
    "dust-vent": {"avg": 415, "low": 46, "high": 759, "say": "about $50 for a vent, $600\u2013$760 for a pressure hatch", "brands": {"dometic": [599, 759], "milenco": [689, 689], "ozvent": [49, 49]}},
    "door-lock": {"avg": 140, "low": 99, "high": 225, "brands": {"camec": [99, 225], "milenco": [154, 160], "aussie traveller": [127, 127]}},
    "latch": {"avg": 28, "low": 12, "high": 45, "brands": {"jayco": [12, 25]}},
    "hinge": {"avg": 13, "low": 4, "high": 20, "brands": {"camec": [4, 20], "coast": [11, 11]}},
    "screen": {"avg": 55, "low": 16, "high": 108, "say": "about $16 for mesh, $48\u2013$108 for a screen door lock"},
    "blind": {"avg": 145, "low": 79, "high": 212, "brands": {"coast": [79, 133], "dometic": [109, 465], "seitz": [109, 465]}},
    "awning-fabric": {"avg": 415, "low": 255, "high": 531, "brands": {"dometic": [255, 359]}},
    "awning-track": {"avg": 44, "low": 25, "high": 60},
    "awning-arm": {"avg": 75, "low": 46, "high": 188, "brands": {"dometic": [68, 619], "fiamma": [89, 188], "aussie traveller": [52, 52]}},
    "awning-spring": {"avg": 265, "low": 191, "high": 389, "brands": {"dometic": [200, 244], "carefree": [191, 389]}},
    "awning-catch": {"avg": 45, "low": 45, "high": 45},
    "awning-bracket": {"avg": 90, "low": 90, "high": 90},
    "awning-winder": {"avg": 165, "low": 125, "high": 209, "say": "about $125 for the handle, $209 for the gearbox"},
    "awning-roller": {"avg": 1045, "low": 739, "high": 1210},
    "awning-rafter": {"avg": 150, "low": 55, "high": 275, "say": "$55\u2013$80 for a rafter, $199\u2013$275 for an anti-flap kit"},
    "awning-pole": {"avg": 28, "low": 18, "high": 35},
    "canvas-repair": {"avg": 165, "low": 120, "high": 220},
    "annex-walls": {"avg": 1635, "low": 1570, "high": 1729, "per": "a set"},
    "annex-skirt": {"avg": 220, "low": 124, "high": 329},
    "awning-motor": {"avg": 255, "low": 90, "high": 419, "brands": {"carefree": [90, 419]}},
    "step": {"avg": 270, "low": 76, "high": 480, "brands": {"thule": [603, 784], "aussie traveller": [371, 650]}},
    "poptop-strut": {"avg": 44, "low": 27, "high": 80, "per": "each", "brands": {"jayco": [80, 80], "stabilus": [30, 50]}},
    "fixings": {"avg": 21, "low": 7, "high": 49},
    "wc-seal": {"avg": 30, "low": 27, "high": 35, "brands": {"thetford": [27, 35], "dometic": [33, 33]}},
    "wc-blade": {"avg": 35, "low": 22, "high": 84, "brands": {"thetford": [22, 84], "dometic": [74, 195]}},
    "wc-pump": {"avg": 80, "low": 80, "high": 81},
    "wc-switch": {"avg": 85, "low": 54, "high": 120},
    "wc-panel": {"avg": 80, "low": 50, "high": 105, "brands": {"thetford": [50, 105]}},
    "wc-valve": {"avg": 100, "low": 69, "high": 195, "brands": {"thetford": [69, 70], "dometic": [195, 195]}},
    "wc-cassette": {"avg": 230, "low": 205, "high": 240},
    "wc-macerator": {"avg": 140, "low": 64, "high": 279, "brands": {"shurflo": [279, 279], "valterra": [64, 129]}},
    "wc-unit": {"avg": 705, "low": 599, "high": 799, "brands": {"thetford": [599, 799]}},
    "antenna": {"avg": 210, "low": 42, "high": 349, "brands": {"winegard": [279, 489], "cowfish": [349, 349], "aussievan": [23, 200], "glomex": [275, 275]}},
    "fan12": {"avg": 90, "low": 39, "high": 149, "brands": {"caframo": [90, 115], "sirocco": [90, 115], "fantastic": [32, 48], "explore": [45, 59], "nce": [149, 149]}},
    "socket12": {"avg": 34, "low": 9, "high": 55, "brands": {"narva": [30, 45], "enerdrive": [4, 26]}},
    "stereo": {"avg": 105, "low": 30, "high": 300, "brands": {"aussie traveller": [119, 300], "rv media": [35, 45]}},
    "camera": {"avg": 230, "low": 134, "high": 399, "brands": {"safety ?dave": [134, 195], "oricom": [225, 270]}},
    "smoke-alarm": {"avg": 29, "low": 20, "high": 39, "brands": {"quell": [39, 39]}},
    "washer-parts": {"avg": 110, "low": 80, "high": 147, "brands": {"dometic": [97, 147], "simpson": [80, 80]}},
    "microwave": {"avg": 245, "low": 180, "high": 350, "brands": {"camec": [180, 345], "sphere": [219, 219], "nce": [240, 350], "aussie traveller": [240, 240], "dometic": [849, 849]}},
    "rangehood": {"avg": 44, "low": 14, "high": 84, "brands": {"camec": [14, 14], "sphere": [34, 49], "swift": [84, 84]}},
    "monitor": {"avg": 155, "low": 45, "high": 239, "brands": {"victron": [122, 229], "renogy": [179, 179], "oricom": [239, 389], "bmpro": [63, 280]}}
  };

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

  // Labour when no part sets it: "repair only" jobs, parts typed by hand and parts
  // not picked yet. Same codes as MORE_PARTS, and "-" where there's nothing to repair.
  // These are our estimates, for Ben to correct; a picked part's own time comes first.
  var CAUSE_LABOUR = {
    "12v": "device:2 earth:2 drain:2 battery:1 monitor:1 bms:1 profile:- overload:-",
    fridge: "cooling:3 gas:2 level:1 board:2 flue:2 regas:3 settings:-",
    water: "airlock:1 leak:1 tank-empty:- drain:1 pump-noise:1 taste:1",
    other: "fuse:1 earth:2 terminal:1 device:2 wiring:3 aftermarket:3 washer:2 load-knock:1",
    "240v": "appliance:2 overload:- cable:3",
    hotwater: "no-gas:1 bypass:- empty:1 blocked:2",
    gas: "empty:- safety-valve:- burner:1 co:2",
    aircon: "filter:0 low-supply:1 gas-leak:3 drain:1 reverse:3 mounting:1",
    brakes: "adjust:2 sway:1 alignment:3 chassis:4",
    leaks: "condensation:-",
    awning: "align:1 worn:2",
    toilet: "no-water:-"
  };

  // What gets used up on a job and isn't in the parts list. low and high are what one
  // job uses, not the price of a whole can or roll. Where they came from:
  // triage/parts-prices.md. Read by site/app.py too, so this block stays plain JSON.
  var CONSUMABLES = {
    "roof-sealant": {"label": "Roof and seam sealant", "low": 19, "high": 38},
    "silicone": {"label": "Silicone", "low": 7, "high": 18},
    "butyl": {"label": "Butyl tape", "low": 9, "high": 19},
    "sealant-remover": {"label": "Sealant remover", "low": 8, "high": 15},
    "backing-rod": {"label": "Backing rod", "low": 3, "high": 8},
    "screws": {"label": "Screws, screw caps and rivets", "low": 5, "high": 12},
    "grease": {"label": "Bearing and coupling grease", "low": 5, "high": 10},
    "grease-seals": {"label": "Grease seals", "low": 10, "high": 30},
    "split-pins": {"label": "Split pins and dust caps", "low": 5, "high": 20},
    "brake-cleaner": {"label": "Brake cleaner", "low": 10, "high": 18},
    "spray-lube": {"label": "Spray lubricant", "low": 4, "high": 8},
    "threadlocker": {"label": "Thread locker", "low": 2, "high": 5},
    "fuses": {"label": "Spare fuses", "low": 2, "high": 6},
    "terminals": {"label": "Crimp terminals and heat shrink", "low": 5, "high": 12},
    "wire": {"label": "Cable and conduit", "low": 5, "high": 20},
    "contact-cleaner": {"label": "Contact cleaner", "low": 4, "high": 9},
    "battery-protector": {"label": "Battery terminal protector", "low": 3, "high": 6},
    "thread-tape": {"label": "Thread tape", "low": 1, "high": 3},
    "hose-clamps": {"label": "Hose clamps", "low": 3, "high": 8},
    "joiners": {"label": "Water pipe joiners", "low": 9, "high": 18},
    "hose": {"label": "Short length of hose", "low": 4, "high": 10},
    "o-rings": {"label": "O-rings and washers", "low": 2, "high": 6},
    "tank-sanitiser": {"label": "Water tank sanitiser", "low": 19, "high": 27},
    "descaler": {"label": "Hot water descaler", "low": 8, "high": 49},
    "gas-sealant": {"label": "Gas thread sealant", "low": 2, "high": 5},
    "leak-fluid": {"label": "Gas leak detection fluid", "low": 3, "high": 6},
    "gas-olives": {"label": "Copper olives and fittings", "low": 5, "high": 15},
    "foil-tape": {"label": "Foil tape", "low": 3, "high": 8},
    "coil-cleaner": {"label": "Coil cleaner", "low": 12, "high": 30},
    "thermal-paste": {"label": "Thermal paste", "low": 3, "high": 8},
    "awning-bead": {"label": "Awning rope or beading", "low": 5, "high": 15},
    "canvas-care": {"label": "Canvas cleaner and waterproofer", "low": 15, "high": 35},
    "silicone-spray": {"label": "Silicone spray", "low": 4, "high": 8},
    "seal-glue": {"label": "Seal adhesive", "low": 8, "high": 18},
    "toilet-lube": {"label": "Toilet seal lubricant", "low": 5, "high": 10},
    "smoke-battery": {"label": "Smoke alarm battery", "low": 5, "high": 10},
    "waste": {"label": "Waste disposal", "low": 5, "high": 20},
    "sundries": {"label": "Workshop sundries (rags, gloves, tape, cable ties, sandpaper)", "low": 5, "high": 10}
  };

  // The usual ones for each fault: "*" is the rest of that fault type. Sundries are
  // added to every repair, so they're not listed here.
  var ELECTRICAL = "terminals contact-cleaner";
  var RESEAL = "roof-sealant butyl sealant-remover screws";
  var CAUSE_CONSUMABLES = {
    "12v": { "*": ELECTRICAL, battery: "terminals battery-protector", cell: "terminals battery-protector",
      bms: "battery-protector", drain: "fuses terminals", earth: "terminals contact-cleaner wire",
      wiring: "terminals wire", "smart-alternator": "terminals wire fuses", solar: "terminals wire",
      panel: "roof-sealant terminals wire screws", "main-fuse": "terminals fuses", charger: "terminals fuses" },
    fridge: { "*": "terminals", gas: "gas-sealant leak-fluid", thermocouple: "gas-sealant leak-fluid",
      igniter: "gas-sealant leak-fluid", flue: "gas-sealant leak-fluid", cooling: "foil-tape thermal-paste",
      ammonia: "foil-tape thermal-paste gas-sealant leak-fluid", freezing: "thermal-paste", fan: "terminals",
      level: "foil-tape", seal: "seal-glue", latch: "screws", regas: "", element: "terminals thermal-paste",
      "240": "terminals thermal-paste" },
    water: { "*": "thread-tape hose-clamps o-rings", power: "terminals fuses", gauge: "terminals silicone",
      airlock: "thread-tape o-rings", drain: "silicone hose-clamps", "pump-noise": "screws hose-clamps",
      "tank-leak": "thread-tape hose-clamps silicone", leak: "joiners thread-tape hose-clamps o-rings",
      frozen: "joiners hose thread-tape hose-clamps", intake: "hose hose-clamps", filter: "o-rings",
      taste: "tank-sanitiser o-rings", tap: "thread-tape silicone o-rings" },
    other: { "*": ELECTRICAL, earth: "terminals contact-cleaner wire", wiring: "terminals wire",
      aftermarket: "terminals wire fuses", tv: "terminals roof-sealant", camera: "terminals silicone",
      "smoke-alarm": "", washer: "hose-clamps o-rings", "load-knock": "threadlocker",
      fuse: "fuses terminals", monitor: "terminals" },
    "240v": { "*": "terminals", "hws-trip": "thread-tape terminals", moisture: "silicone terminals contact-cleaner",
      "inlet-burnt": "silicone terminals screws", lead: "", polarity: "", cable: "wire terminals", appliance: "" },
    hotwater: { "*": "gas-sealant leak-fluid", element: "thread-tape terminals o-rings", thermostat: "terminals",
      board: "terminals", relief: "thread-tape", "switch": "terminals", empty: "thread-tape",
      tank: "thread-tape gas-sealant leak-fluid silicone", anode: "thread-tape", mix: "thread-tape o-rings" },
    gas: { "*": "gas-sealant leak-fluid", leak: "gas-sealant leak-fluid gas-olives",
      pigtail: "gas-sealant leak-fluid", igniter: "terminals", detector: "terminals screws",
      "diesel-glow": "terminals", "diesel-volts": "terminals", "diesel-fuel": "hose hose-clamps",
      tap: "gas-sealant leak-fluid gas-olives" },
    aircon: { "*": "terminals", filter: "coil-cleaner", drain: "coil-cleaner", remote: "",
      "low-supply": "", "gas-leak": "", reverse: "", compressor: "foil-tape terminals waste",
      seal: "foil-tape sealant-remover", mounting: "threadlocker", capacitor: "terminals" },
    brakes: { "*": "brake-cleaner spray-lube", plug: ELECTRICAL, earth: "terminals contact-cleaner wire",
      wiring: "terminals wire", controller: "terminals wire fuses", lights: "terminals silicone",
      breakaway: "terminals wire", magnets: "terminals brake-cleaner grease grease-seals split-pins",
      shoes: "brake-cleaner grease grease-seals split-pins", drum: "brake-cleaner grease grease-seals split-pins",
      binding: "brake-cleaner grease grease-seals split-pins", adjust: "brake-cleaner spray-lube",
      bearings: "grease grease-seals split-pins brake-cleaner", tyre: "waste", sway: "", alignment: "spray-lube",
      spring: "grease threadlocker spray-lube", shock: "threadlocker", coupling: "grease threadlocker",
      jockey: "grease", legs: "grease spray-lube", chassis: "brake-cleaner waste" },
    leaks: { "*": RESEAL, plumbing: "joiners thread-tape hose-clamps", aircon: "foil-tape sealant-remover",
      boot: "seal-glue", door: "seal-glue screws", rot: RESEAL + " waste", delam: RESEAL + " waste",
      hail: RESEAL + " waste", impact: RESEAL, dust: "silicone backing-rod", cabinet: "seal-glue" },
    awning: { "*": "screws silicone-spray", fabric: "awning-bead silicone-spray screws", track: "awning-bead silicone-spray screws", align: "silicone-spray",
      motor: "terminals silicone-spray", bracket: "silicone screws", worn: "canvas-care", pole: "",
      "annex-wall": "silicone-spray", "annex-zip": "silicone-spray", "annex-fit": "awning-bead silicone-spray" },
    fittings: { "*": "screws silicone-spray",
      hatch: "butyl roof-sealant sealant-remover screws", "window-glass": "butyl roof-sealant sealant-remover screws",
      "hatch-fan": "terminals", step: "threadlocker grease", poptop: "threadlocker silicone-spray" },
    toilet: { "*": "toilet-lube", fuse: "terminals", "switch": "terminals", panel: "terminals",
      pump: "terminals hose-clamps", valve: "hose-clamps o-rings", bowl: "silicone screws hose-clamps",
      macerator: "hose-clamps silicone o-rings waste" }
  };
  // Already in the price of the main part, so they're not charged twice.
  var PART_INCLUDES = {
    sealant: "roof-sealant", "bearing-lm": "grease-seals split-pins", "bearing-heavy": "grease-seals split-pins",
    fuse: "fuses terminals", cable: "wire terminals", "water-fittings": "joiners hose hose-clamps", fixings: "screws"
  };

  // What could make each fault cost more than the range, for "Could go higher if".
  // Faults with nothing to repair have no price, so they have no line here.
  var HIGHER_IF = {
    "12v": {
      "feed": "the cable run is hidden behind walls or cupboards, or it needs heavier cable the whole way",
      "device": "the item is an expensive one, or it is hard to get to",
      "termination": "the heat has damaged the cable behind the joint as well",
      "earth": "there is more than one bad earth, or the chassis point is badly rusted",
      "battery": "there is more than one battery in the bank, or the charger has to change to suit the new one",
      "charger": "the cable from the car is too thin and has to be replaced as well",
      "drain": "the drain is intermittent and takes longer to trace",
      "solar": "a roof panel or its cable has failed as well as the controller",
      "monitor": "the shunt or the display has to be replaced",
      "inverter": "both the battery and its cables need replacing, or the inverter was damaged by the low voltage",
      "wiring": "the damage runs further than it looks, or walls have to come off to reach it",
      "bms": "the battery won't come back on and has to be replaced",
      "isolator": "the cables at the switch are burnt or corroded too",
      "main-fuse": "a short circuit blew it and has to be found first",
      "anderson": "the cable behind the plug is burnt, or the plug on the car side needs replacing too",
      "smart-alternator": "a long new cable has to be run from the car's battery to the van",
      "ignition": "there is no signal wire and a new one has to be run from the car",
      "ac-charger": "the batteries were damaged while the charger was down",
      "cell": "the other batteries in the bank are the same age and need replacing too",
      "panel": "more than one panel is damaged, or the roof has to be resealed underneath",
      "regulator": "the panels need a larger controller than the one fitted",
      "switch-panel": "the panel is no longer made and the new one needs rewiring",
      "led": "several lights or the wiring to them need replacing"
    },
    "fridge": {
      "element": "the fridge has to come right out to reach the element",
      "feed": "the cable from the tow plug to the fridge needs replacing",
      "cooling": "the new fridge is a different size and the cabinet, vents or gas line have to change",
      "gas": "the jet, burner or igniter needs replacing and not just cleaning",
      "level": "the fridge has to come out to fix the vents or baffles",
      "board": "the temperature sensor has failed as well as the board",
      "240": "the wiring or power point behind the fridge is burnt too",
      "thermocouple": "the gas valve is worn as well, or the fridge has to come out",
      "igniter": "the lead or control board behind it has failed too",
      "flue": "the burner is rusted through and has to be replaced",
      "fan": "new wiring or a thermostat switch is needed for the fan",
      "seal": "the door is bent, or the seal only comes with a new door",
      "latch": "the door itself is cracked around the latch or hinge",
      "compressor": "the compressor has failed as well as its board, which usually means a new fridge",
      "low-volts": "a new heavier cable has to be run from the battery, or the battery is worn out",
      "regas": "the leak is inside the insulation, which usually means a new fridge",
      "ammonia": "the new fridge is a different size and the cabinet, vents or gas line have to change",
      "freezing": "the control board has failed as well as the sensor"
    },
    "water": {
      "switch": "the switch is built into the pump, so the whole pump has to be replaced",
      "pump": "the pump is hard to reach, or its wiring or pipes need changing to fit the new one",
      "airlock": "the pump has worn out from running dry",
      "power": "the wiring to the pump is corroded or a short circuit keeps blowing the fuse",
      "leak": "the leak is behind a wall or under the floor, or there is more than one",
      "intake": "the intake hose runs under the floor or has split out of reach",
      "hws": "both the element and thermostat have failed, or the tank is leaking",
      "gauge": "the sender is in a tank that has to come down to reach it",
      "tank-leak": "the tank has to be replaced and not just its fitting, or other tanks are in the way",
      "tap": "the benchtop or splashback has to come off, or the pipes underneath are perished",
      "mains-valve": "the wall around the inlet is water-damaged",
      "pressure": "the high pressure has already split a pipe or fitting",
      "filter": "the filter housing is cracked and has to be replaced",
      "drain": "the blockage is under the floor, or a drain pipe is cracked",
      "pump-noise": "the pump itself is worn, or the pipes need rerouting",
      "frozen": "more than one pipe has split, or the split is behind a wall",
      "taste": "the tank or hoses won't come clean and have to be replaced"
    },
    "other": {
      "fuse": "a short circuit is blowing the fuse and has to be traced",
      "earth": "there is more than one bad earth, or the chassis point is badly rusted",
      "terminal": "the heat has damaged the cable behind the joint as well",
      "device": "the item is an expensive one, or it is hard to get to",
      "wiring": "the damage runs further than it looks, or walls have to come off to reach it",
      "aftermarket": "more of the added wiring turns out to be unsafe and has to be redone",
      "tv": "both the TV and the antenna need replacing, or the cable runs through a wall",
      "fan": "the wiring to the fan needs replacing too",
      "usb": "the wiring behind the outlet is burnt",
      "stereo": "the speakers or the wiring need replacing as well",
      "camera": "a new cable has to be run the length of the van",
      "smoke-alarm": "there is more than one alarm to replace",
      "washer": "the pump has failed as well, or the machine has to come out",
      "microwave": "the new one is a different size and the cabinet has to be altered",
      "range-hood": "the whole rangehood has to be replaced",
      "monitor": "the sensors need replacing as well as the display",
      "load-knock": "the knock has also damaged wiring, pipes or a cupboard frame"
    },
    "240v": {
      "appliance": "the appliance has to be replaced, or the fault is in its wiring and not the appliance",
      "hws-trip": "the tank is corroded around the element, so it won't seal again",
      "moisture": "the water has reached more than one fitting, or the leak letting it in needs fixing too",
      "lead": "the van's inlet is burnt as well",
      "inlet-burnt": "the cable behind the inlet is burnt too",
      "rcd": "the new safety switch still trips and a wiring fault has to be traced",
      "gpo": "the cable behind the power point is burnt or too short to reuse",
      "cable": "walls or furniture have to come off to replace the damaged run",
      "polarity": "the fault turns out to be in the van's own wiring",
      "changeover": "the wiring to the inverter has to be redone to meet the rules"
    },
    "hotwater": {
      "element": "the thermostat has burnt out too, or the tank is corroded around the element",
      "ignite": "the control board has failed as well as the igniter",
      "no-gas": "the regulator or gas line has to be replaced",
      "thermostat": "the element or control board has failed as well",
      "empty": "the element burnt out and has to be replaced",
      "board": "the igniter or gas valve has failed as well",
      "blocked": "the burner is rusted through and has to be replaced",
      "relief": "the thread in the tank is corroded, or high water pressure is causing the drip",
      "switch": "the control board in the heater has failed too",
      "tank": "the new heater is a different size, so the wall opening or gas line has to change",
      "anode": "the old anode is seized, or the tank has already started to leak",
      "mix": "the pipes under the tap are perished or hard to reach"
    },
    "gas": {
      "thermocouple": "the gas tap is worn as well, or the part is no longer made",
      "regulator": "the hoses or the gas line are out of date too",
      "igniter": "the cooktop has to come out, or every burner's igniter needs replacing",
      "burner": "the burner or jet is too rusted to clean and has to be replaced",
      "leak": "the leak is in the fixed gas line under the van, or in an appliance",
      "pigtail": "the regulator is out of date as well",
      "tap": "the part is no longer made, so the whole cooktop has to be replaced",
      "co": "the appliance can't be made safe and has to be replaced",
      "detector": "the wiring to the alarm needs replacing",
      "oven": "the oven has to come out, or its thermostat has failed as well",
      "diesel-glow": "the burn chamber is damaged, or the glow plug has seized",
      "diesel-volts": "the battery is worn out as well",
      "diesel-fuel": "the fuel line is blocked or cracked, or the tank has to come down",
      "bayonet": "the gas line behind the outlet has to be replaced",
      "gas-heater": "the heater has to come out, or the control board has failed as well"
    },
    "aircon": {
      "filter": "the coil needs a full strip and clean, with the unit off the roof",
      "capacitor": "the compressor has been damaged and won't start with a new capacitor",
      "low-supply": "a soft starter or a separate power circuit is needed",
      "gas-leak": "the leak is in the coil or hard to reach, which can cost close to a new unit",
      "drain": "the unit has to come off the roof to clear the drain",
      "seal": "the roof around the opening is soft or rotten",
      "board": "the fan or a sensor has failed as well as the board",
      "remote": "the receiver in the unit has failed as well as the remote",
      "fan-motor": "the unit has to come off the roof, or the fan blades are damaged",
      "sensor": "the control board has failed as well as the sensor",
      "compressor": "the new unit needs a different roof opening, wiring or support",
      "reverse": "the valve can't be reached without taking the unit off the roof, or it has damaged the compressor",
      "mounting": "the roof around the mounting is cracked or soft"
    },
    "brakes": {
      "plug": "the cable behind the plug is corroded, or the socket on the car needs replacing too",
      "earth": "the wiring under the van needs replacing as well",
      "magnets": "there are two axles to do, or the drums are scored",
      "shoes": "there are two axles to do, or a leaking grease seal and scored drums need replacing",
      "adjust": "the shoes or magnets are worn out and have to be replaced",
      "bearings": "there are two axles to do, or the axle stub or hub is damaged",
      "controller": "the car needs new wiring to the tow plug",
      "wiring": "the damage runs along the chassis and the whole run has to be replaced",
      "binding": "there are two axles to do, or the drum and bearings were damaged by the heat",
      "handbrake": "the brakes themselves are seized or worn",
      "breakaway": "the wiring to the brakes needs replacing too",
      "lights": "the wiring to the light is corroded, or the matching light is no longer made",
      "tyre": "more than one tyre needs replacing, or the suspension is causing the wear",
      "spring": "both sides or both axles need replacing, or the hangers are cracked",
      "coupling": "the drawbar is damaged where the coupling bolts on",
      "sway": "a weight-distribution hitch or stability control is needed",
      "drum": "there are two axles to do, or the shoes and bearings need replacing too",
      "alignment": "bushes or suspension arms are worn and have to be replaced",
      "shock": "the mount has to be welded, or the others are worn too",
      "jockey": "the clamp has to be welded to the drawbar",
      "legs": "the mounting on the chassis is bent or cracked",
      "chassis": "the crack runs further than it looks, or the repair needs an engineer to sign it off"
    },
    "leaks": {
      "roof-seal": "the timber or lining under the joint has rotted",
      "hatch-seal": "the hatch is cracked, or the roof around it is soft",
      "window-seal": "the wall frame around the window has rotted",
      "moulding": "the frame behind the moulding has rotted",
      "plumbing": "the leak is behind a wall, or the floor has been damaged",
      "aircon": "the roof around the air-conditioner is soft or rotten",
      "boot": "the boot door is bent, or its frame has rotted",
      "door": "the door frame has moved, or the door itself has to be replaced",
      "rot": "the rot runs further than it looks once the wall is open",
      "delam": "the frame behind the panel has rotted too",
      "hail": "the damage covers more than one panel, or the roof has been pierced",
      "impact": "the frame, windows or chassis behind the damage are bent too",
      "dust": "there are several gaps to find, or floor panels have to come off",
      "cabinet": "the wall or frame it fixes to has rotted or split"
    },
    "awning": {
      "align": "the track, an arm or the roller is bent, so it won't stay lined up",
      "fabric": "the roller, its springs or the arms are damaged as well",
      "arm": "both arms are bent, or the wall bracket has pulled away",
      "spring": "the roller tube or fabric is damaged as well",
      "track": "the fabric has torn along the rope, or the rail on the van is bent",
      "lock": "the arm is bent where the catch holds",
      "roller": "the arms are bent as well, or the whole awning has to be replaced",
      "winder": "the roller or arms are damaged as well",
      "motor": "the awning arms or roller are damaged as well",
      "bracket": "the wall frame behind the bracket has rotted or split",
      "rafter": "the arms are bent or the fabric has stretched as well",
      "worn": "the fabric is too far gone to clean and needs replacing",
      "annex-wall": "the wall can't be patched and needs replacing",
      "annex-zip": "the canvas around the zip has torn or rotted as well",
      "annex-fit": "the rail on the van is bent and needs replacing",
      "pole": "more than one pole is damaged",
      "skirt": "the track that holds the skirt has to be replaced too"
    },
    "fittings": {
      "door-lock": "the door or frame is damaged around the lock",
      "window-stay": "the window frame is cracked where the stay fixes on",
      "hatch": "the roof around the hatch is soft, or the new hatch is a different size",
      "hinge": "the door frame has rotted where the screws hold",
      "screen-door": "the whole screen door has to be replaced",
      "window-glass": "the window has to be specially made, or the wall frame around it has rotted",
      "blind": "the whole blind and its cassette have to be replaced",
      "hatch-fan": "the whole hatch has to be replaced",
      "step": "the step's mounting on the chassis is bent or rusted",
      "poptop": "more than one lifter has failed, or the canvas is torn",
      "bed": "the bed frame or its mounting is bent"
    },
    "toilet": {
      "lip-seal": "the blade or cassette is damaged as well",
      "blade": "the whole cassette has to be replaced",
      "pump": "the wiring or control panel has failed as well",
      "fuse": "a short circuit is blowing the fuse and has to be traced",
      "switch": "the control panel has failed as well as the sensor",
      "panel": "the pump or wiring has failed as well as the panel",
      "valve": "the toilet has to come out to reach the valve",
      "cassette": "the toilet's own mechanism is damaged as well",
      "bowl": "the floor under the toilet is soft, or the new toilet is a different size",
      "macerator": "the tank has to come down, or the pipes are blocked too"
    }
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

  // Labour is set in half hours, up to 24. "not applicable" is no labour at all.
  function labourWords(h) { return !h ? "not applicable" : h === 1 ? "1 hour" : h + " hours"; }
  var LABOUR = ["not applicable"];
  for (var lh = 0.5; lh <= 24; lh += 0.5) LABOUR.push(labourWords(lh));
  // The time ranges we used before, as one time each.
  var OLD_LABOUR = {
    "under 30 minutes": "0.5 hours", "0.5\u20131 hour": "1 hour", "1\u20131.5 hours": "1.5 hours",
    "2\u20133 hours": "2.5 hours", "half a day or more": "4 hours"
  };
  var LABOUR_STEPS = ["0.5 hours", "1 hour", "1.5 hours", "2.5 hours", "4 hours"];
  function labourHours(words) {
    var s = String(words || "").trim();
    if (s === "not applicable") return 0;
    var m = /^(\d+(?:\.5)?) hours?$/.exec(OLD_LABOUR[s] || s);
    return m ? +m[1] : null;
  }
  function newLabour(words) {
    var h = labourHours(words);
    return h === null ? String(words || "") : labourWords(h);
  }

  var RATES = {
    mobile:   { id: "mobile", label: "Mobile repairer ($100\u2013150/hr)",
                range: [100, 150] },
    workshop: { id: "workshop", label: "Workshop repairer ($140\u2013180/hr)",
                range: [140, 180] },
    licensed: { id: "licensed", label: "Licensed gas/240V ($150\u2013200/hr)",
                range: [150, 200] }
  };

  // Ranges in reports saved before labour was a single time.
  var LABOUR_HOURS = {
    "under 30 minutes": [0.25, 0.5],
    "0.5\u20131 hour": [0.5, 1],
    "1\u20131.5 hours": [1, 1.5],
    "2\u20133 hours": [2, 3],
    "half a day or more": [4, 8],
    "not applicable": [0, 0]
  };

  // What a part costs. When the owner named a brand we have a price for, that
  // brand's price; otherwise the average across brands, with the usual spread.
  function partPrice(part, state) {
    var e = part && PART_PRICES[part.id];
    if (!e) return null;
    var said = text((state || {}).device).toLowerCase(), b = e.brands || {};
    var key = Object.keys(b).filter(function (k) {
      return new RegExp("(^|[^a-z0-9])" + k + "([^a-z0-9]|$)").test(said);
    })[0];
    var r = key ? b[key] : [e.low, e.high];
    return { low: r[0], high: r[1], avg: key ? 0 : e.avg, per: e.per || "", brand: key || "" };
  }

  function dollars(n) {
    return "$" + (n % 1 ? n.toFixed(2) : String(n)).replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  }

  // The price as words: "average $330, usually $200 to $470".
  function partPriceWords(part, state) {
    var p = partPrice(part, state);
    if (!p) return part && part.band ? "typically " + part.band : "";
    // A Pulse Check that went out with its own price keeps it (see partPriceRange).
    if (state && state.device === undefined && /\$/.test(part.band)) return "typically " + part.band;
    if (!p.brand && PART_PRICES[part.id].say) return PART_PRICES[part.id].say;
    var per = p.per ? " " + p.per : "";
    if (p.low === p.high) return "about " + dollars(p.low) + per;
    var span = dollars(p.low) + "\u2013" + dollars(p.high);
    return p.avg ? "average " + dollars(p.avg) + per + ", usually " + span : "typically " + span + per;
  }

  function partPriceRange(part, state) {
    if (!part || part.id === "__custom__") return null;
    if (part.id === "none") return [0, 0];
    // Pulse Checks saved before every part had a price keep the estimate they went
    // out with. Saving one in the builder (which adds "device") moves it over.
    var p = (!state || state.device !== undefined) && partPrice(part, state);
    if (p) return [p.low, p.high];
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

  // Labour for a fault: the part's usual time, else the fault's own, else the time for
  // the part that fault usually needs. Anything else picked gets a middling guess.
  // [low, high] hours: a range from an older report, or one time twice.
  function hoursRange(words) {
    if (LABOUR_HOURS[text(words)]) return LABOUR_HOURS[text(words)];
    var h = labourHours(words);
    return h === null ? null : [h, h];
  }

  function labourFor(branch, causeId, partId) {
    if (partId && PART_LABOUR[partId]) return PART_LABOUR[partId];
    var m = (PART_MATCH[branch] || {})[causeId] || {};
    var code = new RegExp("(?:^| )" + causeId + ":(\\S)").exec(CAUSE_LABOUR[branch] || "");
    if (causeId && code) return code[1] === "-" ? "not applicable" : LABOUR_STEPS[+code[1]];
    var usual = Object.keys(m).filter(function (id) { return m[id] === "highly" && PART_LABOUR[id]; })[0];
    if (usual) return PART_LABOUR[usual];
    return causeId || partId ? LABOUR_STEPS[2] : "";
  }

  // The usual consumables for a fault, less anything the main part already covers.
  function consumablesFor(branch, causeId, partId) {
    if (!causeId && !partId) return [];
    if (labourFor(branch, causeId, partId) === "not applicable") return [];
    var by = CAUSE_CONSUMABLES[branch] || {};
    var ids = idList(causeId ? (by[causeId] !== undefined ? by[causeId] : by["*"]) : "");
    var has = idList(PART_INCLUDES[partId]);
    return ids.concat("sundries").filter(function (id) { return has.indexOf(id) < 0; });
  }

  // What's allowed for consumables: [low, high]. Nothing for Pulse Checks saved
  // before they were added, so those keep the price they went out with.
  function consumablesRange(state) {
    var low = 0, high = 0;
    ((state || {}).consumables || []).forEach(function (id) {
      var c = CONSUMABLES[id];
      if (c) { low += c.low; high += c.high; }
    });
    var other = text((state || {}).consumablesOther) ? parseFloat(state.consumablesOtherCost) : 0;
    if (other > 0) { low += other; high += other; }
    return [low, high];
  }

  // The list in words: "Butyl tape, thread tape and workshop sundries".
  function consumablesWords(state) {
    var names = ((state || {}).consumables || []).map(function (id) {
      return CONSUMABLES[id] && CONSUMABLES[id].label;
    }).concat(text((state || {}).consumablesOther)).filter(Boolean).map(function (n, i) {
      return i && /^[A-Z][a-z-]/.test(n) ? n.charAt(0).toLowerCase() + n.slice(1) : n;
    });
    return names.length < 2 ? names[0] || "" : names.slice(0, -1).join(", ") + " and " + names[names.length - 1];
  }

  // Automatic fitted band: primary part price range and consumables plus labour
  // hours at the selected repairer rate range, rounded outward to the nearest $5.
  function autoBand(state) {
    state = state || {};
    if (state.partUnset) return null;  // no part picked yet, so there's no price yet
    var part = rankedPartObjects(state)[0];
    var pr = partPriceRange(part, state);
    if (!pr) return null;
    var used = consumablesRange(state);
    var hrs = hoursRange(state.labour);
    if (!hrs) return null;
    if (pr[1] === 0 && hrs[1] === 0 && used[1] === 0) return null;
    var rl = parseFloat(state.rateLow), rh = parseFloat(state.rateHigh);
    var rates = (isFinite(rl) && isFinite(rh) && rl > 0 && rh >= rl)
      ? [rl, rh]
      : (RATES[text(state.fixerType)] || RATES[text(state.rateType)] || RATES.mobile).range;
    var low = Math.floor((pr[0] + used[0] + hrs[0] * rates[0]) / 5) * 5;
    var high = Math.ceil((pr[1] + used[1] + hrs[1] * rates[1]) / 5) * 5;
    if (high < low) high = low;
    return {
      text: low === high ? "$" + low : "$" + low + "\u2013$" + high,
      low: low, high: high,
      partLow: pr[0], partHigh: pr[1],
      usedLow: used[0], usedHigh: used[1],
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
    "$1,000\u2013$1,500", "over $1,500", "estimate only"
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
      device:      { dcdc: "likely", inverter: "likely", battery: "likely", cable: "possible", fuse: "possible" },
      termination: { fuse: "highly", plug12: "highly", cable: "highly", none: "likely" },
      battery:     { battery: "highly", none: "highly", cable: "likely" },
      charger:     { dcdc: "highly", cable: "highly", fuse: "likely", none: "possible" },
      solar:       { dcdc: "highly", cable: "highly", none: "highly", fuse: "likely" },
      monitor:     { none: "highly", fuse: "highly", cable: "highly", plug12: "likely" },
      inverter:    { battery: "highly", cable: "highly", inverter: "likely", none: "possible" },
      wiring:      { cable: "highly", plug12: "highly", fuse: "likely", none: "likely" },
      bms:         { none: "highly", battery: "likely", cable: "likely" }
    },
    fridge: {
      element: { dometic12: "highly", thetford12: "highly", none: "highly" },
      feed:    { fuse: "highly", plug12: "highly", cable: "highly", none: "likely" },
      cooling: { "fridge-unit": "highly" },
      gas:     { none: "highly", fuse: "likely", "thetford-board": "likely", plug12: "likely" },
      level:   { none: "highly", fuse: "likely" },
      board:   { "dometic-board": "highly", "thetford-board": "highly", none: "highly" },
      "240":   { thetford240: "highly", "dometic-board": "likely", none: "likely" }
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
    other: {
      fuse:     { fuse: "highly", isolator: "likely", "main-fuse": "likely", none: "possible" },
      terminal: { fuse: "highly", cable: "likely", none: "likely" }
    }
  };

  // Faults where what to replace depends on which item it is. No part is picked for
  // these, so a person has to name it: "repair only" would be wrong.
  var PICK_ITEM = { "12v": ["device"], other: ["device"], "240v": ["appliance"] };

  // ---------------------------------------------------------------- library
  // The wider fault library. One line per cause:
  //   [id, cause, level, what points to it, checks, parts, flags, story words]
  // checks: ids from CHECKS for that branch. parts: best matches | other fits.
  // flags: S = stop until it's looked at, T = licensed trade only (gas, 240V or
  // refrigerant), W = workshop job, O = the owner can safely do it.
  // story words: what an owner writes that should push this cause up the list.
  // Prices and where they came from: triage/parts-prices.md. Saved Pulse Checks
  // keep the cause wording, so add new lines rather than rewording old ones.
  var LIBRARY = {
    "12v": {
      causes: [
        ["isolator", "The battery isolator or main switch is off, or has failed inside.", "possible", "Everything 12V is dead at once, battery posts read fine", "isolator volts", "isolator|none fuse", "", "everything dead,no 12v at all,nothing works,isolator"],
        ["main-fuse", "The main battery fuse or breaker has blown, so nothing downstream gets power.", "possible", "Good volts on the battery side of the fuse, none on the other", "fuse volts", "main-fuse|cable", "", "everything dead,no power,nothing works"],
        ["anderson", "The Anderson plug between the car and van is burnt, loose or corroded.", "possible", "Plug housing browned, or one contact pushed back", "wiggle heat charger", "anderson|plug-combo cable fuse", "", "anderson,plug melted,not charging when driving"],
        ["smart-alternator", "The car has a smart alternator, so its voltage drops too low to charge the van without a DC-DC charger.", "possible", "Newer tow vehicle, charges for a few minutes then stops", "charger volts", "dcdc25|dcdc cable", "", "new car,new ute,stops charging"],
        ["ignition", "The DC-DC charger is not getting its ignition signal, so it never switches on.", "possible", "Charger has input volts but no lights with the engine running", "charger", "fuse cable|dcdc", "", "no lights on the charger"],
        ["ac-charger", "The 240V battery charger has failed, so the battery does not charge on mains power.", "possible", "On mains, battery volts stay under 13V", "ac-charger volts", "charger240|battery", "T", "plugged in,on mains,on 240"],
        ["cell", "One battery in the bank has a failed cell and is pulling the others down.", "unlikely", "One battery warmer or lower than its neighbours after resting", "volts battery-rest", "battery-agm battery-lithium|battery", "", "two batteries,one battery"],
        ["profile", "The charger is set to the wrong battery type, so the battery never fills properly.", "unlikely", "Recent battery change, charger setting never touched", "profile volts", "none|dcdc", "O", "new battery,changed to lithium,upgraded"],
        ["panel", "A solar panel is damaged, shaded or disconnected on the roof.", "unlikely", "Low or no panel volts at the controller in full sun", "solar", "solar-panel cable|none", "", "solar,panel,hail,shade"],
        ["regulator", "The solar controller has failed: panel volts go in but no charge comes out.", "unlikely", "Good panel volts, battery volts never rise in full sun", "solar", "mppt|fuse", "", "solar,regulator,controller"],
        ["switch-panel", "The 12V control panel or its circuit board has failed.", "unlikely", "Several circuits dead or erratic, fuses and battery fine", "fuse volts", "control-panel|fuse", "", "control panel,touch panel,bmpro,display blank"],
        ["overload", "The inverter is overloaded or too small for the appliance being run.", "unlikely", "Trips the moment a kettle, toaster or microwave starts", "inverter", "none|inverter", "O", "microwave,kettle,toaster,coffee"],
        ["led", "The light fitting or LED driver has failed on that circuit.", "unlikely", "One light out or flickering, others on the circuit fine", "fuse", "led-light|fuse", "", "light out,lights out,led"]
      ],
      checks: [
        ["isolator", "Battery isolator on", "Find the battery isolator and make sure it's switched on. Cargo in the front boot often knocks it."],
        ["battery-rest", "Battery volts after resting", "With everything off and no charging for two hours, read the battery volts. Under 12.2V on AGM or 12.8V on lithium means it's low."],
        ["profile", "Charger battery type", "Check which battery type the charger is set to, and compare it with the label on your battery."]
      ],
      changes: ["If the battery holds its volts overnight with the isolator off, something in the van is draining it and the battery is fine."]
    },
    "240v": {
      label: "240V power",
      causes: [
        ["appliance", "An appliance has a fault to earth and is tripping the safety switch.", "highly", "Safety switch holds with everything unplugged, trips with one item", "breaker unplug", "none|rcd", "S", "trips,tripping,safety switch,breaker"],
        ["hws-trip", "The hot water element is leaking to earth and tripping the safety switch.", "likely", "Trips a few minutes after the hot water is switched on", "hws-off unplug", "hws-element truma-element|rcd", "ST", "hot water,trips after"],
        ["moisture", "Water has got into the power inlet, a power point or the wiring.", "likely", "Trips after rain, washing or a wet drive", "breaker dry", "inlet|gpo rcd", "ST", "rain,wet,washed,damp"],
        ["lead", "The power lead or the park's outlet is the problem, not the van.", "likely", "Another lead or another outlet brings the van back", "other-outlet lead-look", "lead|inlet", "", "at the park,new site,extension lead,no power"],
        ["inlet-burnt", "The van's power inlet is burnt or its pins are loose.", "likely", "Browned plastic or a warm plug at the inlet", "lead-look", "inlet inlet-rcbo|lead", "ST", "burnt,melted,hot plug,inlet"],
        ["rcd", "The safety switch itself has failed and will not reset.", "possible", "Will not reset with every circuit off and everything unplugged", "breaker unplug", "rcd|inlet-rcbo", "ST", "won't reset,wont reset"],
        ["overload", "Too much is running at once, so the breaker is tripping on load.", "possible", "Trips with the air-conditioner plus a kettle or toaster", "one-at-a-time", "none", "O", "kettle,toaster,aircon and,microwave"],
        ["gpo", "A power point has failed or has a loose wire behind it.", "possible", "One outlet dead or crackling while the others work", "other-outlet unplug", "gpo|none", "ST", "one power point,crackle,power point"],
        ["cable", "The fixed 240V wiring is damaged or a joint has come loose.", "unlikely", "Trips when the van is moved or a wall is pressed", "breaker", "none|gpo rcd", "ST", "screw,renovat,after driving"],
        ["polarity", "The supply has active and neutral reversed, or the earth is missing.", "unlikely", "Polarity light on, or tingles from the van's metal", "power-off other-outlet", "lead|inlet none", "ST", "polarity,tingle,shock,generator"],
        ["changeover", "The changeover switch between the inverter and mains power has failed.", "unlikely", "Outlets work on one source but not the other", "other-outlet", "changeover|inverter", "ST", "inverter,changeover,generator"]
      ],
      checks: [
        ["power-off", "Unplug the van now", "If anything tingles or shocks you, switch off at the post, unplug the van and stay off it until it's been tested."],
        ["breaker", "One reset, then leave it", "Reset the safety switch once. If it trips again, leave it off and don't keep trying."],
        ["unplug", "Everything unplugged, one back at a time", "Unplug everything in the van, reset the switch, then plug one thing back in at a time. The one that trips it is the fault."],
        ["hws-off", "Hot water switched off", "Switch the hot water's 240V off and reset. If it now holds, tell me, because that points to the element."],
        ["dry", "Leave it off until it's dry", "If it's been raining or you've washed the van, leave the power disconnected until everything is dry."],
        ["other-outlet", "Another outlet", "Try a different outlet at the park or at home. If the van works there, the first outlet is the problem."],
        ["lead-look", "Look at the lead and plug", "With the power off at the post, look for browning or melting on both ends of the lead. If you see any, don't use it again."],
        ["one-at-a-time", "One big appliance at a time", "Run only one heating or cooling appliance at a time and see if it still trips."]
      ],
      changes: [
        "If it still trips with everything unplugged and every circuit off, the fault is in the van's inlet, switch or wiring.",
        "If the van works on another outlet with another lead, nothing in the van needs fixing.",
        "If it only trips in the wet, the job is finding where the water gets in, not replacing the switch."
      ]
    },
    fridge: {
      causes: [
        ["thermocouple", "The thermocouple or flame sensor is not holding the gas valve open, so the flame goes out.", "possible", "Lights, then goes out when the knob is released or after a few seconds", "gas other-gas", "fridge-thermocouple|fridge-igniter none", "T", "won't stay lit,goes out,flame goes out"],
        ["igniter", "The igniter or electrode is not sparking, so the gas never lights.", "possible", "No clicking, or clicking with no flame", "other-gas code", "fridge-igniter|none", "T", "no click,won't light,wont light,not lighting,no spark"],
        ["flue", "The burner or flue is blocked with soot, rust or an insect nest.", "possible", "Weak yellow flame after the van has sat for months", "vents other-gas", "none|fridge-jet", "T", "yellow flame,been stored,sat for,wasp,soot"],
        ["fan", "The fridge vent fan has failed, so heat builds up behind it on hot days.", "possible", "Cools at night, struggles on hot afternoons", "vents hot-day", "fridge-fan|none", "", "hot day,hot weather,not cold enough,fan"],
        ["seal", "The door seal is leaking warm air in.", "possible", "Ice build-up, sweating around the door, a sheet of paper slides out", "paper", "fridge-seal|fridge-latch", "", "icing,frost,sweating,seal"],
        ["latch", "The door latch or hinge is broken, so the door does not close properly.", "unlikely", "Door pops open on the road or sits crooked", "paper", "fridge-latch|fridge-seal", "", "latch,door won't,hinge,handle,opens while"],
        ["compressor", "The compressor fridge's control board has failed, so the compressor does not start.", "possible", "Compressor model, light works, no hum, volts are good", "code terminal", "compressor-board|fridge-unit", "", "compressor,no hum,evakool,bushman,12v fridge"],
        ["low-volts", "The compressor fridge is cutting out because its voltage drops too low.", "possible", "Runs by day, clicks off at night or under load", "terminal code", "cable fuse|battery", "", "cuts out,turns off at night,compressor"],
        ["regas", "The compressor fridge has lost its refrigerant.", "unlikely", "Compressor runs non-stop, barely cools", "code", "regas|fridge-unit", "T", "runs all the time,never stops,compressor runs"],
        ["ammonia", "The cooling unit is leaking ammonia.", "unlikely", "Sharp ammonia smell or yellow powder behind the fridge", "off-air", "fridge-unit|none", "ST", "ammonia,yellow powder,yellow stain"],
        ["freezing", "The thermostat or temperature sensor is faulty, so the fridge freezes food or never cycles off.", "unlikely", "Lettuce freezes on the lowest setting", "code", "fridge-thermistor|thetford-board dometic-board", "", "freezing,too cold,freezes"],
        ["settings", "The fridge is overloaded or set wrong for the weather.", "unlikely", "Packed full of warm food, or set on low in summer", "hot-day paper", "none", "O", "just loaded,packed,first trip"]
      ],
      checks: [
        ["other-gas", "Does the stove light?", "Try the cooktop. If it won't light either, the problem is the bottle or the gas supply, not the fridge."],
        ["paper", "Paper test on the door seal", "Close the door on a sheet of paper and pull. If it slides out easily, the seal isn't doing its job there."],
        ["hot-day", "Night against day", "Write down the inside temperature at night and mid-afternoon. A big gap points to airflow behind the fridge."],
        ["off-air", "Switch it off and open the van up", "If you smell ammonia, switch the fridge off, open every door and window, and stay out until it clears."]
      ],
      changes: ["If the cooktop won't light either, the problem is the gas supply and not the fridge."]
    },
    water: {
      causes: [
        ["tank-empty", "The tank is empty or the wrong tank is selected, and the gauge is misleading.", "possible", "Gauge shows water, tank sounds hollow when tapped", "tank-tap", "none|tank-sender", "O", "gauge,ran out"],
        ["gauge", "The tank level sender or gauge has failed.", "possible", "Reading stuck on full or empty whatever is in the tank", "tank-tap", "tank-sender|fuse", "", "gauge,reading,level,always full,always empty"],
        ["tank-leak", "A water tank is cracked or its outlet fitting is leaking.", "possible", "Drips under the van near the tank, level falls while parked", "under-look", "water-tank water-fittings|none", "", "under the van,tank leak,losing water,dripping under"],
        ["tap", "The tap or mixer cartridge is worn or cracked.", "possible", "Drips from the spout or weeps at the base of one tap", "one-tap leak", "mixer|water-fittings", "", "tap drips,tap leaks,mixer,shower tap"],
        ["mains-valve", "The mains water inlet valve is leaking back, or its non-return valve has failed.", "possible", "Tank overfills on mains, or water runs out of the inlet on the pump", "mains-off", "mains-inlet|water-fittings", "", "mains,town water,overflow,inlet"],
        ["pressure", "The mains pressure is too high and there is no pressure limiter fitted.", "possible", "Leaks only when connected to the park tap", "mains-off", "pressure-limiter|water-fittings", "", "connected to the tap,at the park,burst,high pressure"],
        ["filter", "The water filter is blocked or overdue.", "possible", "Flow comes back with the filter bypassed or removed", "strainer one-tap", "water-filter|none", "O", "filter,slow,trickle,weak"],
        ["drain", "The sink or shower drain is blocked, or the grey water outlet is shut.", "possible", "Water pools in the sink or shower base", "drain", "none|drain-kit", "O", "won't drain,pooling,smell from sink,grey water"],
        ["pump-noise", "The pump is loose on its mounts or knocking against a pipe.", "unlikely", "Pumps fine, rattles loudly", "switch", "none|water-fittings", "", "noisy,loud,rattle,vibrat"],
        ["frozen", "A pipe has split, often after freezing or a hard knock on the road.", "unlikely", "Sudden flood in one spot after a cold night or rough road", "leak under-look", "water-fittings|none", "", "flood,burst,frozen,freez,rough road,corrugat"],
        ["taste", "The tank or hoses are contaminated, so the water smells or tastes bad.", "unlikely", "Smell from cold taps too, van has been stored full", "strainer", "water-filter none", "O", "smell,taste,brown,slime"]
      ],
      checks: [
        ["tank-tap", "Tap the side of the tank", "Tap up the side of the tank and listen for where it changes from solid to hollow. That's your real water level."],
        ["under-look", "Look under the van", "With a full tank, look underneath with a torch and photograph anything dripping."],
        ["one-tap", "One tap or all of them?", "Check every tap, hot and cold. One bad tap is that tap. All of them is the pump or the supply."],
        ["mains-off", "Mains against pump", "Disconnect the park tap and run on the pump. If the problem stops, it's on the mains side."],
        ["drain", "Grey water outlet open", "Check the grey water outlet is open and not blocked, and that the hose runs downhill."]
      ],
      changes: ["If it only leaks on the park tap, fit a pressure limiter before replacing anything else."]
    },
    hotwater: {
      label: "Hot water",
      causes: [
        ["element", "The 240V element has burnt out.", "highly", "Heats on gas, stays cold on 240V", "hw-other hw-fill", "hws-element truma-element|suburban-thermostat", "ST", "works on gas,not on 240,on electric,element"],
        ["ignite", "The igniter or flame sensor is faulty, so the gas burner will not stay lit.", "highly", "Clicks, lights for a moment, then shuts down", "hw-stove hw-reset", "hws-igniter|hws-board none", "T", "click,won't light,wont light,fault light,red light,on gas"],
        ["no-gas", "Gas is not reaching the heater: the bottle is empty or shut, or air is in the line.", "likely", "Cooktop will not light either", "hw-stove hw-reset", "none|gas-regulator", "", "new bottle,changed bottle,changed the bottle,stove won't"],
        ["thermostat", "The thermostat or high-temperature cut-out has failed or tripped.", "likely", "Dead on one source, or water far too hot", "hw-other", "suburban-thermostat|hws-element hws-board", "ST", "too hot,boiling,cuts out,thermostat"],
        ["bypass", "The winter bypass valves are set wrong, so hot water never reaches the taps.", "likely", "Hot taps run cold or weak, heater itself is hot", "hw-bypass hw-fill", "none|water-fittings", "O", "lukewarm,runs cold,just bought,after storage"],
        ["empty", "The heater was switched on before it was filled, and its safety cut-out has shut it down.", "possible", "Switched on before water came from the hot tap", "hw-fill", "none|hws-element", "", "first use,after storage,drained"],
        ["board", "The heater's control board has failed.", "possible", "No clicking at all, with 12V and gas both present", "hw-reset hw-fuse", "hws-board|hws-switch", "T", "no click,dead,nothing happens,red light"],
        ["blocked", "The burner tube or flue is blocked by a nest, rust or soot.", "possible", "Roaring, popping or soot on the outside cover", "hw-cover", "none|hws-igniter", "ST", "soot,roar,popping,bang,wasp,nest,black marks"],
        ["relief", "The pressure relief valve is dripping or stuck.", "possible", "Steady drip from the outside valve long after heating stops", "hw-relief", "hws-relief|none", "", "dripping outside,relief valve,leaking outside,drip"],
        ["switch", "The heater's wall switch or its 12V supply has failed.", "possible", "Switch light never comes on", "hw-fuse", "hws-switch fuse|hws-board", "", "switch,no light on"],
        ["tank", "The heater's tank has rusted through or cracked.", "unlikely", "Water runs from the heater case itself, not a fitting", "hw-relief", "hws-unit|none", "ST", "leaking inside,water under the heater,rust"],
        ["anode", "The anode is used up, so the water smells and the tank is starting to rust.", "unlikely", "Rotten egg smell from hot taps only", "hw-smell", "hws-anode|none", "", "rotten egg,smell,sulphur,brown water"],
        ["mix", "A mixer tap is letting cold water cross into the hot side.", "unlikely", "Hot starts well then goes lukewarm at every tap", "hw-bypass", "mixer|none", "", "goes cold,lukewarm,warm then cold,outdoor shower"]
      ],
      checks: [
        ["hw-fill", "Water from the hot tap first", "Run a hot tap until water flows steadily. Never switch the heater on before that, because it can burn out the element."],
        ["hw-other", "Gas against 240V", "Try it on gas, then on 240V, for 30 minutes each. Which one works tells me which side has failed."],
        ["hw-bypass", "Bypass valves", "Check the bypass valves near the heater are set to normal, and that the outside shower taps are both shut."],
        ["hw-stove", "Does the stove light?", "Light the cooktop for a minute. If it won't light, the problem is the gas supply."],
        ["hw-reset", "Off for five minutes, then on", "Switch it off for five minutes, then try again up to three times. After a bottle change it can take a few goes."],
        ["hw-fuse", "12V fuse for the heater", "Check the heater's 12V fuse. Even on gas it needs 12V to light."],
        ["hw-cover", "Look at the outside cover", "With it switched off and cold, look for soot, rust or a nest behind the outside grille and send a photo. Don't light it if you see soot."],
        ["hw-relief", "Where the water comes from", "A small drip from the valve while it heats is normal. Tell me if it keeps dripping once it's cooled down."],
        ["hw-smell", "Hot only, or cold too?", "Smell the cold water too. If only the hot smells, it's the heater."]
      ],
      changes: [
        "If it heats on gas but not 240V, or the other way round, only that side needs work and the heater is worth keeping.",
        "If the tank itself is leaking, it's a new heater and not a repair.",
        "If hot water comes back once the bypass is set right, nothing is broken."
      ]
    },
    gas: {
      label: "Gas, cooking and heating",
      causes: [
        ["empty", "The bottle is empty, shut, or the changeover is pointing at the empty one.", "highly", "Every gas appliance is dead at once", "gas-bottle gas-slow", "none|gas-regulator", "O", "ran out,nothing lights,no gas,all gas"],
        ["thermocouple", "The cooktop or oven thermocouple has failed, so the flame goes out when the knob is released.", "highly", "One burner lights, then dies when you let go", "gas-hold gas-other", "thermocouple|gas-tap", "T", "goes out,won't stay lit,wont stay lit,let go,release"],
        ["safety-valve", "The bottle's safety valve has locked because it was opened too quickly.", "likely", "Weak flame everywhere straight after a bottle change", "gas-slow", "none|gas-regulator", "O", "new bottle,changed bottle,changed the bottle,swapped,low flame,weak flame"],
        ["regulator", "The gas regulator has failed.", "likely", "Low or surging flames on every appliance with a full bottle", "gas-bottle gas-slow", "gas-regulator|gas-pigtail", "T", "low flame,weak flame,surging,regulator"],
        ["igniter", "The cooktop's spark igniter has failed.", "likely", "No click, but lights with a match or lighter", "gas-match", "stove-igniter|none", "", "no spark,no click,igniter,match"],
        ["burner", "A burner or jet is blocked with food, grease or rust.", "likely", "One burner uneven or yellow, the others clean blue", "gas-clean gas-other", "none|burner", "", "one burner,uneven,spill"],
        ["leak", "Gas is leaking at a fitting, hose or appliance.", "possible", "Gas smell, or a bottle that empties while nothing is running", "gas-off", "gas-pigtail gas-regulator|gas-hose", "ST", "smell gas,gas smell,smell of gas,hissing,runs out fast,empties"],
        ["pigtail", "The hose between the bottle and regulator is cracked, perished or out of date.", "possible", "Cracks when flexed, or an old date stamp", "gas-off gas-hose-look", "gas-pigtail|gas-regulator", "ST", "hose,cracked,perished"],
        ["tap", "A cooktop gas tap is stiff, seized or leaking.", "possible", "Knob hard to turn or will not push in", "gas-off", "gas-tap|cooktop", "ST", "knob,stiff,seized,hard to turn"],
        ["co", "An appliance is burning badly and may be making carbon monoxide.", "possible", "Yellow flames, soot, headaches, or the alarm sounding", "gas-air gas-off", "none|co-alarm", "ST", "headache,soot,carbon monoxide,yellow flame"],
        ["detector", "The gas alarm is at the end of its life or low on power.", "possible", "Chirps with no smell, or is more than five years old", "gas-off gas-alarm", "gas-detector|fuse", "", "beeping,chirp,detector"],
        ["oven", "The oven or grill's thermostat or flame safety device has failed.", "possible", "Cooktop fine, oven will not heat or hold", "gas-hold gas-other", "thermocouple|cooktop", "T", "oven,grill"],
        ["diesel-glow", "The diesel heater's glow plug or burn chamber is sooted up.", "possible", "White smoke, several start attempts, then a fault code", "dh-code dh-volts", "dh-service|dh-glow", "", "diesel,white smoke,webasto,eberspacher,autoterm"],
        ["diesel-volts", "The diesel heater is shutting down on low voltage at start-up.", "possible", "Starts on mains power or with the engine running, fails on battery", "dh-volts dh-code", "cable|battery fuse", "", "diesel,low voltage,starts then stops"],
        ["diesel-fuel", "Fuel is not reaching the diesel heater: low tank, air in the line or a tired pump.", "possible", "Pump ticks but there is no smoke and no heat", "dh-fuel dh-code", "dh-pump|none", "", "diesel,ticking,fuel"],
        ["bayonet", "The outdoor gas outlet is faulty or its valve is shut.", "unlikely", "Everything inside works, the outside BBQ does not", "gas-other", "gas-bayonet|none", "T", "bbq,barbecue,outside,bayonet"],
        ["gas-heater", "The gas space heater's igniter, fan or sensor has failed.", "unlikely", "Fan runs without heat, or it locks out after a few tries", "gas-bottle gas-other", "heater-parts|none", "T", "gas heater,no heat,blows cold"]
      ],
      checks: [
        ["gas-off", "Gas off at the bottle", "Turn the gas off at the bottle now and leave it off. Open the doors and windows, and don't use switches or flames until the smell has gone."],
        ["gas-bottle", "Bottle open and not empty", "Check the bottle is open, has gas in it, and the changeover points to the full one. Lifting it is the easiest way to tell."],
        ["gas-slow", "Close it, wait, open slowly", "Turn every appliance off, close the bottle for a minute, then open it slowly. Opening it quickly can lock the safety valve."],
        ["gas-hold", "Hold the knob for 15 seconds", "Light it and hold the knob in for a full 15 seconds. If it still dies when you let go, it's the flame safety device."],
        ["gas-match", "Try a lighter", "Try lighting it with a long match or gas lighter. If it burns normally, only the spark is faulty."],
        ["gas-other", "One appliance or all of them?", "Try each gas appliance in turn. One dead is that appliance. All dead is the bottle or regulator."],
        ["gas-clean", "Clean the burner cap", "With the gas off and the stove cold, lift off the burner cap and clean it. Don't poke the jet with anything."],
        ["gas-hose-look", "Photo of the hose and its date", "With the bottle off, take a photo of the hose and any date stamped on it."],
        ["gas-air", "Everyone out, fresh air", "Turn every gas appliance off and don't use them. If anyone has a headache, feels sick or drowsy, get everyone outside and call 000."],
        ["gas-alarm", "Date on the alarm", "Look for a date on the back or side of the alarm and send me a photo."],
        ["dh-code", "Fault code on the controller", "Write down the heater's fault code, or count the flashes, and send it to me."],
        ["dh-volts", "Try it on mains power", "Start it with the van plugged into mains. If it lights then, the battery supply is too weak at start-up."],
        ["dh-fuel", "Fuel level", "Check the fuel level. Many heaters stop drawing at about a quarter of a tank."]
      ],
      changes: [
        "If every gas appliance has the same problem, it's the bottle, hose or regulator and not the appliance.",
        "If it lights with a match and stays lit, only the spark igniter needs fixing.",
        "If you can smell gas at any point, stop, turn it off at the bottle and treat it as a leak until it's been tested."
      ]
    },
    aircon: {
      label: "Air-conditioning",
      causes: [
        ["filter", "The filters or outdoor coil are blocked, so it cannot move enough air.", "highly", "Weak airflow, grey furry filters", "ac-filter", "none|aircon-filter", "O", "weak air,not cold enough,dusty,smell"],
        ["capacitor", "The start capacitor has failed, so the compressor cannot start.", "highly", "Fan blows, unit hums or clicks, air stays warm", "ac-mode ac-listen", "aircon-capacitor|none", "T", "blowing warm,warm air,click,hum,not cold"],
        ["low-supply", "The power supply is too weak to start the compressor: a long lead, a busy park or a small generator.", "likely", "Cuts out or dims the lights as the compressor starts", "ac-supply ac-listen", "none|soft-start lead", "", "generator,long lead,extension,dims"],
        ["gas-leak", "The air-conditioner has lost refrigerant through a leak.", "likely", "Compressor runs but air is barely cool, or ice forms on the coil", "ac-filter ac-listen", "regas|aircon-unit", "T", "icing,getting worse,regas,barely cool"],
        ["drain", "The drain is blocked, so water runs back into the van.", "likely", "Drips inside after an hour or two on humid days", "ac-level ac-drain", "none|aircon-seal", "", "drips inside,leaking water,dripping,humid,water inside"],
        ["seal", "The seal between the air-conditioner and the roof has gone, so rain gets in.", "possible", "Leaks in rain even with the unit switched off", "ac-rain", "aircon-seal|sealant", "", "rain,leaks when it rains"],
        ["board", "The air-conditioner's control board or display has failed.", "possible", "Dead, or switches modes by itself, with good power", "ac-reset ac-remote", "aircon-board|aircon-remote", "T", "dead,won't turn on,wont turn on,error,code,turns itself"],
        ["remote", "The remote or its receiver has failed.", "possible", "Works from the button on the unit but not the remote", "ac-remote", "aircon-remote|aircon-board", "O", "remote,doesn't respond"],
        ["fan-motor", "The fan motor or its bearings are failing.", "possible", "Squeal or grinding that changes with fan speed", "ac-listen", "aircon-fan|aircon-unit", "T", "squeal,grinding,noisy,no air"],
        ["sensor", "A temperature sensor is faulty, so it cycles off too early.", "unlikely", "Stops within minutes whatever temperature is set", "ac-mode ac-reset", "aircon-sensor|aircon-board", "T", "turns off,short cycle,cuts out after"],
        ["compressor", "The compressor has failed.", "unlikely", "Trips the breaker at start, or hums and never starts with a good capacitor", "ac-listen ac-supply", "aircon-unit|aircon-capacitor", "ST", "trips,old unit,loud bang"],
        ["reverse", "The reversing valve is stuck, so it will only heat or only cool.", "unlikely", "Heats well but will not cool, or the other way round", "ac-mode", "reversing-valve|aircon-unit", "T", "only heats,won't heat,wont heat"],
        ["mounting", "The unit's mounting bolts or covers are loose.", "unlikely", "Rattles while driving or on every fan speed", "ac-listen", "none|aircon-seal", "", "rattle,vibrat,loose"]
      ],
      checks: [
        ["ac-filter", "Clean the filters", "Slide the filters out, wash them in warm water and let them dry. Then run it for 20 minutes."],
        ["ac-mode", "Cooling mode, lowest temperature", "Set it to cool, the lowest temperature and high fan, then wait ten minutes. The compressor has a built-in delay."],
        ["ac-listen", "Listen for the compressor", "Listen for a deeper hum a few minutes after it starts. Fan only, with no change in sound, means the compressor isn't starting."],
        ["ac-supply", "Short lead, nothing else running", "Try it on a short 15A lead with everything else switched off. If it starts then, the supply is the problem."],
        ["ac-reset", "Power off for ten minutes", "Turn it off at the breaker for ten minutes, then on again, and note any code it shows."],
        ["ac-remote", "New remote batteries", "Put new batteries in the remote, and try the button on the unit itself."],
        ["ac-drain", "Where the water appears", "Photograph where the water drips from, and note whether it's while cooling or while raining."],
        ["ac-level", "Level the van", "Level the van and run it for an hour. A lean can send the water inside."],
        ["ac-rain", "Does it leak with the unit off?", "Note whether it leaks in rain with the air-conditioner off. If it does, it's the roof seal and not the unit."]
      ],
      changes: [
        "If it runs properly on a short lead with nothing else on, the supply is too weak and the unit is fine.",
        "If a new capacitor doesn't start it, the compressor is next, and on an older unit that usually means replacing it.",
        "If it only leaks when it's raining, it's the roof seal and not the air-conditioner."
      ]
    },
    brakes: {
      label: "Brakes, wheels and towing",
      causes: [
        ["plug", "A pin in the trailer plug or socket is corroded, bent or loose.", "highly", "Fault comes and goes when the plug is moved", "br-plug br-controller", "plug7 plug12|fuse cable", "S", "plug,comes and goes,intermittent,connection"],
        ["earth", "The brake or light circuit has a poor earth between the car and van.", "likely", "Lights glow dimly or flash together", "br-lights br-plug", "cable plug7 plug12|none", "S", "dim,flash together,all the lights"],
        ["magnets", "The brake magnets are worn out.", "likely", "Brakes weak or grabbing on one side, wiring tests fine", "br-controller br-pull", "brake-magnet brake-plate|brake-shoes", "S", "weak,grab,pulls,one side,not braking"],
        ["shoes", "The brake shoes are worn or contaminated with grease.", "likely", "Weak brakes after a bearing job, or a burning smell", "br-pull br-heat", "brake-shoes brake-plate|brake-drum", "S", "burning smell,grease,after service"],
        ["adjust", "The brakes are out of adjustment.", "likely", "Controller needs turning up further than it used to", "br-controller br-pull", "none|brake-shoes", "S", "turned up,not enough,soft"],
        ["bearings", "A wheel bearing is worn or short of grease.", "likely", "Hot hub, rumbling, or movement in the wheel", "br-heat br-sound", "bearing-lm bearing-heavy|brake-drum", "S", "rumble,hot hub,hot wheel,grinding,bearing,wobble"],
        ["controller", "The brake controller in the car has failed or is set wrong.", "possible", "No response when the manual override is pressed", "br-controller br-other-van", "brake-controller|fuse", "S", "controller,redarc,tow pro,no light,error"],
        ["wiring", "A brake wire under the van is chafed or broken.", "possible", "One wheel does not brake, often after a dirt road", "br-controller br-under", "cable|brake-magnet", "S", "dirt road,gravel,corrugat,wire hanging,off road"],
        ["binding", "A brake is binding and not letting go.", "possible", "One wheel much hotter than the rest", "br-heat", "brake-plate brake-shoes|brake-magnet", "S", "smoke,hot wheel,dragging,stuck,seized,burning"],
        ["handbrake", "The handbrake cable or lever is stretched, seized or out of adjustment.", "possible", "Van rolls with it on, or drags with it off", "br-park br-heat", "handbrake-cable|none", "S", "handbrake,park brake,rolls"],
        ["breakaway", "The breakaway battery or switch has failed.", "possible", "Test light stays off, or the brakes lock on after the pin is pulled", "br-break", "breakaway-kit breakaway-switch|fuse", "S", "breakaway,test button"],
        ["lights", "A tail, brake or indicator light has failed.", "possible", "One light out, the others normal", "br-lights", "tail-light|fuse plug12", "S", "indicator,tail light,brake light,blinker"],
        ["tyre", "A tyre is worn unevenly, aged or damaged.", "possible", "Worn on one edge, cracked walls, or more than six years old", "br-tyre", "tyre|none", "S", "tyre,tire,blowout,puncture,bald"],
        ["spring", "A spring is cracked, or its bushes or shackles are worn out.", "possible", "Van sits low on one corner, clunks over bumps", "br-sit br-under", "spring bushes|none", "SW", "clunk,leaning,sits low,spring,shackle,bush"],
        ["coupling", "The tow coupling is worn, loose or not locking.", "possible", "Knocking at the hitch on take-off and braking", "br-hitch", "coupling|none", "S", "knock,hitch,coupling,do35,tow ball"],
        ["sway", "The van is loaded badly or is light on the towball, so it sways.", "possible", "Sways at speed or behind trucks, nothing loose underneath", "br-load br-tyre", "none|coupling", "S", "sway,snak,wander,trucks"],
        ["drum", "The brake drums are out of round or scored.", "unlikely", "Pulsing through the car under brakes", "br-pull br-heat", "brake-drum|brake-shoes", "S", "pulsing,shudder,vibrat"],
        ["alignment", "The axle or suspension arms are out of alignment.", "unlikely", "Tyres keep wearing on one edge, van tracks sideways", "br-tyre br-under", "none|bushes", "SW", "wearing,crabbing,one edge,tracks"],
        ["shock", "A shock absorber is leaking or has broken its mount.", "unlikely", "Oil down the shock, or bouncing after a bump", "br-under", "shock|bushes", "S", "bounc,shock"],
        ["jockey", "The jockey wheel or its clamp is bent or stripped.", "unlikely", "Slips down or will not wind", "br-park br-hitch", "jockey|none", "", "jockey,wind up"],
        ["legs", "A stabiliser leg is bent or seized.", "unlikely", "Will not wind down, or folds under the van", "br-park", "stabiliser|none", "", "stabiliser,leg"],
        ["chassis", "The chassis or drawbar is cracked or rusted.", "unlikely", "Rust line or split paint at a weld", "br-under", "none", "SW", "crack,chassis,rust,drawbar,weld"]
      ],
      checks: [
        ["br-plug", "Look at the plug pins", "Unplug the trailer plug and photograph both halves. Look for green, bent or pushed-back pins."],
        ["br-controller", "Press the manual override", "At walking pace somewhere clear and flat, press the controller's manual button. You should feel the van alone slow you down."],
        ["br-other-van", "Try another car or trailer", "If you can, plug the van into another car with a controller. If it brakes there, the fault is in your car."],
        ["br-lights", "Walk around the lights", "Have someone work the indicators, brakes and headlights while you walk around, and write down exactly what fails."],
        ["br-pull", "Does it pull to one side?", "Tell me whether it pulls left or right under brakes, and whether it's worse hot or cold."],
        ["br-heat", "Which wheel gets hot?", "Think back to the last drive: was one wheel hotter or smellier than the others? Don't drive it again just to check, and don't touch a hot hub."],
        ["br-sound", "What you heard, and where", "Tell me what the noise sounds like, which side it's on and whether it changes with speed. Don't tow it again just to check."],
        ["br-tyre", "Photos of all the tyres", "Photograph the tread across each tyre, and the four-digit date code on the side. Check the pressures cold."],
        ["br-under", "Photos underneath, without going under", "Hold your phone under each wheel area and take photos. Don't get under the van while it's on a jack."],
        ["br-sit", "Photo from behind on level ground", "Park on level ground and take a photo from straight behind, so I can see if one side sits lower."],
        ["br-hitch", "Photo of the hitch", "Photograph the coupling hitched and unhitched, and tell me if there's any movement when you rock it."],
        ["br-break", "Press the breakaway test button", "Press the test button on the breakaway box and tell me which lights come on."],
        ["br-park", "Chock the wheels first", "Chock both sides of a wheel before you test the handbrake, the jockey wheel or the legs."],
        ["br-load", "Where the weight is", "Tell me where the heavy items and full water tanks are, and the ball weight if you know it."]
      ],
      changes: [
        "If the van brakes properly behind another car, the fault is in your car's controller or wiring.",
        "If one hub runs hot again after the brakes are adjusted, the bearing is the next suspect.",
        "If the wiring tests good at every wheel, the magnets or shoes are worn and need replacing."
      ]
    },
    leaks: {
      label: "Leaks, roof and body",
      causes: [
        ["roof-seal", "The sealant on a roof joint or fitting has cracked and is letting water in.", "highly", "Cracked or lifting sealant near the stain", "lk-photo lk-rain", "sealant|none", "", "rain,ceiling,roof,stain,drip"],
        ["hatch-seal", "The seal around a roof hatch has failed.", "highly", "Stain or drips at the hatch frame", "lk-rain lk-hatch", "hatch-seal sealant|hatch", "", "hatch,skylight,roof vent"],
        ["window-seal", "A window seal or frame is letting water in.", "likely", "Wet wall or bubbling below a window", "lk-hose lk-photo", "window-seal sealant|window", "", "window,wall wet"],
        ["moulding", "The edge mouldings or their screws have let water in along the corners.", "likely", "Rust on the moulding screws, soft corner inside", "lk-photo lk-press", "sealant moulding|panel", "W", "corner,moulding,edge"],
        ["plumbing", "The water is coming from the van's own plumbing and not the rain.", "likely", "Damp in dry weather, or worse when the pump runs", "lk-dry", "water-fittings|none", "", "dry weather,under the sink,shower,floor wet"],
        ["aircon", "Water is coming in around the air-conditioner.", "possible", "Stain at the air-conditioner's inside frame", "lk-rain", "aircon-seal|sealant", "", "air con,aircon,air-con"],
        ["boot", "The front boot or tunnel door seal is worn.", "possible", "Water or dust in the boot after driving", "lk-hose lk-dust", "door-seal|latch", "", "boot,tunnel"],
        ["door", "The entry door is out of line or its seal is worn.", "possible", "Daylight around the door, wet step", "lk-hose lk-dust", "door-seal|hinge", "", "door,step,gap"],
        ["condensation", "The damp is condensation and not a leak.", "possible", "Wet windows and mould on cold mornings, no single source", "lk-vent", "none", "O", "condensation,mould,cold morning,damp"],
        ["rot", "The wall or floor frame has rotted from a long-term leak.", "possible", "Soft or spongy when pressed, musty smell", "lk-press lk-photo", "panel|sealant", "SW", "soft,spongy,rot,musty"],
        ["delam", "The wall or floor panel has come apart in layers.", "possible", "Bubbles or waves in the outside wall, creaking floor", "lk-press lk-photo", "panel|sealant", "W", "bubbl,wave,delam,creak,bulge"],
        ["hail", "The roof or walls have been damaged by hail or a branch.", "unlikely", "Dents or splits after a storm", "lk-photo", "panel|sealant hatch", "W", "hail,storm,branch,tree"],
        ["impact", "The body has been knocked and the frame or panel is damaged.", "unlikely", "Crease, split or popped moulding after a bump", "lk-photo", "panel moulding|sealant", "W", "scrape,reversed,bump,accident"],
        ["dust", "The van is drawing in dust through an unsealed gap or vent.", "unlikely", "Dust lines at the gap after a gravel road", "lk-dust", "sealant door-seal|dust-vent", "", "dust,gravel,dirt road"],
        ["cabinet", "A cupboard, bed or fixing has pulled loose inside.", "unlikely", "Screws pulled out after a rough road", "lk-photo", "fixings|none", "", "cupboard,cabinet,drawer,shelf,screws"]
      ],
      checks: [
        ["lk-photo", "Photos inside and outside", "Photograph the mark inside, then the same spot from outside, so I can match them up."],
        ["lk-rain", "Only in rain?", "Note whether it's wet after rain while parked, or only after driving in rain. That tells me which side to look at."],
        ["lk-hose", "Gentle hose test", "With the mains power unplugged and someone inside, run a gentle hose low down first and work up slowly. Stop as soon as water shows."],
        ["lk-dry", "Dry weather test", "Dry it out, then run the taps for ten minutes. If it's wet again without rain, it's plumbing."],
        ["lk-press", "Press around the mark", "Press gently with your fingers around the mark and tell me how far the soft area goes."],
        ["lk-hatch", "Hatch closed and clipped", "Check the hatch closes evenly and every clip holds."],
        ["lk-vent", "Two nights with a window open", "Leave a hatch and a window slightly open for two nights. If it clears, it's condensation."],
        ["lk-dust", "Look for the dust trail", "After a dirt road, look for the heaviest line of dust. It points at the gap."]
      ],
      changes: [
        "If it's wet in dry weather, it's plumbing and not the roof.",
        "If the wall or floor is soft past the stain, the frame needs opening up and the price goes up.",
        "If it dries out with the van aired, it's condensation and nothing needs sealing."
      ]
    },
    awning: {
      label: "Awning and annex",
      causes: [
        ["align", "The awning vinyl is rolling up out of line and needs realigning.", "highly", "Rolls in crooked or not all the way, arms and roller look straight", "aw-photo aw-secure", "none|awning-track", "", "crooked,all the way,not straight,uneven,realign,out of line"],
        ["fabric", "The awning fabric is torn.", "highly", "Visible tear or split seam, often after wind", "aw-photo aw-secure", "awning-fabric|canvas-repair", "", "torn,tear,ripped,wind,storm"],
        ["arm", "An awning arm is bent or its gas strut has gone.", "highly", "One side sags, or will not lift or stay up", "aw-photo aw-secure", "awning-arm|awning-bracket", "", "awning arm,sag,bent,strut"],
        ["spring", "The awning's roller spring has lost tension or broken.", "likely", "Will not roll up, or rolls up violently", "aw-secure", "awning-spring|awning-fabric", "S", "won't roll,wont roll,roll up,spring,tension"],
        ["track", "The awning fabric has slipped out of its track, or the track is damaged.", "likely", "Fabric hanging from the rail but not torn", "aw-photo aw-secure", "awning-track|awning-fabric", "", "track,slipped,hanging,came out,rail"],
        ["lock", "The awning's travel lock or catch is worn, so it can open on the road.", "likely", "Lever does not click, or the awning has opened while driving", "aw-secure", "awning-catch|awning-bracket", "S", "opened while driving,unrolled,catch"],
        ["roller", "The awning's roller tube is bent.", "unlikely", "Tube bows in the middle, often after water pooled on it", "aw-photo aw-secure", "awning-roller|awning-spring", "S", "roller,bowed,pooled"],
        ["winder", "The winding handle or its gearbox has worn out.", "possible", "Handle turns or slips, and the awning does not move", "aw-photo", "awning-winder|none", "", "winder,winding,handle,crank,gearbox"],
        ["motor", "The electric awning's motor, switch or wiring has failed.", "possible", "Clicks or hums without moving, or is completely dead", "aw-fuse aw-secure", "awning-motor|fuse", "", "electric awning,motor,button,remote"],
        ["bracket", "An awning bracket has pulled away from the wall.", "possible", "Gap behind the bracket, or loose screws", "aw-photo aw-secure", "awning-bracket|sealant", "S", "pulled off,bracket,coming off"],
        ["rafter", "An awning rafter or anti-flap bar is bent, loose or missing.", "possible", "Awning sags in the middle or flaps in the wind, arms are fine", "aw-photo", "awning-rafter|fixings", "", "flap,rafter,anti-flap,pooling"],
        ["worn", "The awning fabric has lost its waterproofing or gone mouldy.", "possible", "Water comes through with no tear, or black spots", "aw-dry aw-photo", "none|awning-fabric", "", "mould,mold,drips through,soaks"],
        ["annex-wall", "An annex wall or its window is torn.", "possible", "Tear, or cracked clear window", "aw-photo", "canvas-repair|annex-walls", "", "annex wall,annexe wall,annex window"],
        ["annex-zip", "An annex zip has broken.", "possible", "Teeth missing, or the slider runs but the zip stays open", "aw-photo", "canvas-repair|annex-walls", "", "zip"],
        ["annex-fit", "The annex will not slide on because its rope or track is damaged.", "unlikely", "Wall jams part way along the rail", "aw-photo", "awning-track|canvas-repair", "", "annex won't,slide on,won't fit,attach"],
        ["pole", "An annex or awning pole is bent or broken.", "unlikely", "Pole bent, or will not lock at its length", "aw-photo", "awning-pole|fixings", "", "pole,peg,rope"],
        ["skirt", "The draught skirt is torn or missing.", "unlikely", "Wind or water comes in under the van", "aw-photo", "annex-skirt|fixings", "", "skirt,draught,under the van"]
      ],
      checks: [
        ["aw-photo", "Close photos and the maker's label", "Photograph the damage up close, and any label or number on the awning arm or annex, so the right part comes first time."],
        ["aw-secure", "Make it safe before you drive", "If you can do it safely, roll the awning in and strap it so it can't open on the road. Never undo the ends of the roller: its spring is wound tight. If it won't secure, don't drive with it."],
        ["aw-fuse", "Check its fuse", "Check the 12V fuse for the awning, and listen for any sound when you press the switch."],
        ["aw-dry", "Dry it, then look for holes", "Open it out on a dry day. Once it's dry, stand under it and look for pinpricks of light and worn seams. Don't look towards the sun."]
      ],
      changes: [
        "If the maker no longer sells that part, the whole awning needs replacing and the price goes up.",
        "If the wall behind the awning is soft, water has got in and that has to be fixed first.",
        "If the fabric is thin or brittle all over, a repair won't hold and it needs new fabric."
      ]
    },
    fittings: {
      label: "Doors, windows and fittings",
      causes: [
        ["door-lock", "The entry door lock is worn or broken.", "likely", "Key turns without catching, or the door opens on the road", "fit-photo", "door-lock|hinge", "", "door lock,key,door won't"],
        ["window-stay", "A window winder, stay or catch has broken.", "likely", "Window will not hold open or lock shut", "fit-photo", "window-stay|window", "", "window won't,winder,stay,latch"],
        ["hatch", "A roof hatch lid, handle or winder is broken.", "likely", "Lid cracked, or will not clamp shut", "fit-photo fit-secure", "hatch hatch-large|hatch-seal", "S", "hatch,skylight,lid"],
        ["hinge", "A door hinge is bent or its screws have pulled out.", "possible", "Door drops when opened", "fit-photo", "hinge|door-lock", "", "hinge,drops,sagging door"],
        ["screen-door", "The screen door or its slide is broken.", "possible", "Screen torn, or it will not stay shut", "fit-photo", "screen|door-lock", "", "screen,mesh"],
        ["window-glass", "A window is cracked or its glass has come away from the frame.", "possible", "Crack, or acrylic lifting from the frame", "fit-photo fit-secure", "window|window-seal", "S", "cracked window,glass,broken window"],
        ["blind", "A blind or flyscreen has lost its spring or cord.", "possible", "Will not hold down or rewind", "fit-photo", "blind|none", "", "blind,curtain,cord"],
        ["hatch-fan", "The hatch fan has failed.", "possible", "Lights work, fan dead or squealing", "fit-fuse", "hatch-fan|fuse", "", "hatch fan,vent fan,sirocco"],
        ["step", "The entry step is bent, seized or its motor has failed.", "possible", "Step will not fold, or moves under weight", "fit-secure fit-fuse", "step|fuse", "S", "step"],
        ["poptop", "A pop-top lifter, strut or clip has failed.", "unlikely", "Roof hard to lift, or will not stay up", "fit-secure", "poptop-strut|latch", "S", "pop top,pop-top,poptop,roof won't"],
        ["bed", "A bed lift strut or slide-out mechanism has failed.", "unlikely", "Bed falls shut, or the slide jams halfway", "fit-secure", "poptop-strut|fixings", "S", "bed lift,slide out,slide-out"]
      ],
      checks: [
        ["fit-photo", "Close photos and the maker's label", "Photograph the broken part up close, and any label or number on it, so the right part comes first time."],
        ["fit-secure", "Make it safe before you drive", "If you can do it safely, close it and strap it so it can't open on the road. If it won't secure, don't drive with it."],
        ["fit-fuse", "Check its fuse", "Check the 12V fuse for it, and listen for any sound when you press the switch."]
      ],
      changes: [
        "If the maker no longer sells that part, the whole unit needs replacing and the price goes up.",
        "If the wall behind the fitting is soft, water has got in and that has to be fixed first."
      ]
    },
    toilet: {
      label: "Toilet",
      causes: [
        ["lip-seal", "The cassette's lip seal is worn, dry or dirty.", "highly", "Smell or drips when the cassette is pulled out", "wc-seal", "wc-seal|wc-cassette", "O", "leak,smell,drips,seal"],
        ["blade", "The blade is stuck, or its handle mechanism has broken.", "likely", "Handle will not turn, or turns without opening", "wc-blade", "wc-blade|wc-cassette", "", "blade,won't open,stuck,handle,lever"],
        ["pump", "The flush pump has failed.", "likely", "Silent or humming when you press flush, tank has water", "wc-water wc-fuse", "wc-pump|fuse", "", "won't flush,wont flush,no flush,not flushing"],
        ["no-water", "The toilet's own water tank is empty, or its filter is blocked.", "likely", "Pump runs, no water reaches the bowl", "wc-water", "none|wc-pump", "O", "no water,trickle,pump runs"],
        ["fuse", "The toilet has no power: a blown fuse or flat internal batteries.", "possible", "No lights on the toilet panel", "wc-fuse", "fuse|wc-panel", "O", "dead,no lights,nothing happens"],
        ["switch", "The sensor is not seeing the cassette, or the full light is stuck on.", "possible", "Light stays on with an empty cassette", "wc-reseat", "wc-switch|wc-panel", "", "full light,red light,light stays"],
        ["panel", "The flush button or control panel has failed.", "possible", "Pump works now and then, or only when pressed hard", "wc-fuse", "wc-panel|wc-switch", "", "button,press hard,panel"],
        ["valve", "The water valve is stuck, so it keeps running or will not fill.", "possible", "Bowl keeps filling after the flush", "wc-water", "wc-valve|wc-panel", "", "keeps running,overflow,overfill,won't stop"],
        ["cassette", "The cassette tank is cracked or its vent has failed.", "possible", "Leaks with a good seal, or glugs and splashes when opened", "wc-seal wc-reseat", "wc-cassette|wc-seal", "", "cracked,splash,glug"],
        ["bowl", "The toilet bowl or its mount is cracked.", "unlikely", "Rocks, or water appears at the base", "wc-base", "wc-unit|none", "", "rocks,base,cracked bowl,wobble"],
        ["macerator", "The macerator or black tank valve is blocked or jammed.", "unlikely", "Ducted system, hums and does not empty", "wc-fuse", "wc-macerator|none", "", "macerator,black tank,ducted,won't empty,dump"]
      ],
      checks: [
        ["wc-seal", "Clean and grease the lip seal", "Take the cassette out, wipe the rubber seal clean and use toilet seal lubricant on it. Don't use cooking oil or petroleum jelly."],
        ["wc-blade", "Cassette out, try the blade", "With the cassette out and empty, turn its blade by hand. Never force the handle with the cassette in."],
        ["wc-water", "Fill the flush tank", "Check the toilet's own flush tank has water, or that the van's pump is on if it uses that."],
        ["wc-fuse", "Fuse and batteries", "Check the toilet's fuse, and look for small batteries in the panel on older models."],
        ["wc-reseat", "Cassette out, then firmly back in", "Slide the cassette out, wipe the contact points, then push it back until it clicks."],
        ["wc-base", "Dry it, then flush", "Dry around the base, flush twice and see exactly where water first appears."]
      ],
      changes: [
        "If it still leaks with a clean, greased seal, the seal or the cassette needs replacing.",
        "If the flush works with the van plugged into mains, the battery supply is the problem and not the toilet."
      ]
    },
    other: {
      causes: [
        ["tv", "The TV, antenna or its booster has failed or lost power.", "possible", "Picture missing on every channel, or only in some towns", "retune fuse", "antenna|fuse", "", "tv ,antenna,reception,channels"],
        ["fan", "A 12V fan has worn out.", "possible", "Slow, noisy or dead while others on the circuit work", "fuse volts", "fan12|fuse", "", "fan "],
        ["usb", "A USB or 12V outlet has failed.", "possible", "One outlet dead, the rest of the circuit fine", "fuse test", "socket12|fuse", "", "usb,charge phone,12v socket"],
        ["stereo", "The stereo or its speakers have failed or lost power.", "unlikely", "Loses its settings, or sound from one side only", "fuse test", "stereo|fuse", "", "stereo,radio,speaker,bluetooth"],
        ["camera", "The reversing camera, its plug or its cable has failed.", "unlikely", "Picture drops out when the hitch is moved", "visual fuse", "camera|cable", "", "camera,reversing"],
        ["smoke-alarm", "The smoke alarm is flat or past its replacement date.", "unlikely", "Chirps, or is more than ten years old", "test", "smoke-alarm|none", "O", "smoke alarm,chirp"],
        ["washer", "The washing machine's filter, hose or pump is blocked.", "unlikely", "Fills but will not drain, or shows a code", "test visual", "none|washer-parts", "", "washing machine,washer"],
        ["microwave", "The microwave has failed.", "unlikely", "Runs but does not heat, with good 240V power", "test", "microwave|none", "", "microwave"],
        ["range-hood", "The rangehood's fan, switch or light has failed.", "unlikely", "Light works but the fan does not, or the other way round", "fuse test", "rangehood|fuse", "", "rangehood,range hood,exhaust"],
        ["monitor", "A tank, battery or tyre monitor is reading wrongly.", "unlikely", "Display disagrees with what you can see or measure", "test volts", "monitor|fuse", "", "tyre monitor,tpms,display,monitor"],
        ["load-knock", "A knock on the road has shaken something loose.", "unlikely", "Started straight after a rough road", "visual fuse", "fixings none|fuse", "", "corrugat,rough road,after driving"]
      ],
      checks: [
        ["retune", "Retune with the booster on", "Switch the antenna booster on, raise and turn the antenna, then run a full channel search."]
      ],
      changes: [
        "If it works when plugged into a supply that's known to be good, the van's wiring is the fault.",
        "If more than one thing on the same circuit has stopped, look at the fuse and earth before the item itself."
      ]
    }
  };

  // [id, label, supply-only price, labour, hazard, part number]
  // labour: 0 under 30 min, 1 half to 1 hr, 2 1 to 1.5 hrs, 3 2 to 3 hrs,
  // 4 half a day or more. The price here is what older Pulse Checks went out with;
  // new ones use PART_PRICES, so a new part needs a line there, not a price here.
  var MORE_PARTS = [
    ["main-fuse", "Main battery fuse or breaker", "", 1],
    ["isolator", "Battery isolator switch", "", 1],
    ["anderson", "Anderson plug, 50A", "", 1],
    ["plug7", "7-pin flat trailer plug", "", 1],
    ["plug7-large", "7-pin large round trailer plug", "", 1],
    ["plug7-small", "7-pin small round trailer plug", "", 1],
    ["plug13", "13-pin Euro trailer plug", "", 1],
    ["plug-combo", "Trailer plug with built-in 50A Anderson", "", 1],
    ["battery-agm", "AGM battery, 100Ah", "$200\u2013$470", 1],
    ["battery-lithium", "Lithium battery, 100Ah", "$360\u2013$750", 2],
    ["dcdc25", "DC-DC charger, 25A (Redarc BCDC1225D or similar)", "$400\u2013$680", 3],
    ["mppt", "Solar controller", "", 1],
    ["solar-panel", "Solar panel", "", 3],
    ["charger240", "240V battery charger", "", 2, "240v"],
    ["control-panel", "12V control panel or board", "", 2],
    ["led-light", "LED light fitting", "", 0],
    ["rcd", "Safety switch or circuit breaker", "", 1, "240v"],
    ["inlet", "Power inlet, 15A", "about $50", 2, "240v"],
    ["inlet-rcbo", "Power inlet with built-in safety switch, 15A", "$180\u2013$220", 2, "240v"],
    ["gpo", "Power point", "", 1, "240v"],
    ["lead", "Power lead, 15A", "", 0],
    ["changeover", "Inverter and mains changeover switch", "", 2, "240v"],
    ["fridge-thermocouple", "Fridge thermocouple or flame sensor", "", 2, "gas"],
    ["fridge-igniter", "Fridge igniter or electrode", "", 2, "gas"],
    ["fridge-jet", "Fridge gas jet", "", 2, "gas"],
    ["fridge-fan", "Fridge vent fan kit", "", 2],
    ["fridge-seal", "Fridge door seal", "", 1],
    ["fridge-latch", "Fridge door latch or hinge", "", 0],
    ["fridge-thermistor", "Fridge temperature sensor", "", 1],
    ["compressor-board", "Compressor fridge control board", "", 2],
    ["fridge-unit", "Fridge (whole unit)", "", 3],
    ["tank-sender", "Tank level sender or gauge", "", 2],
    ["water-tank", "Fresh or grey water tank", "", 3],
    ["mixer", "Mixer tap", "$75\u2013$170", 1],
    ["mains-inlet", "Mains water inlet with non-return valve", "", 1],
    ["pressure-limiter", "Mains water pressure limiter", "", 0],
    ["water-filter", "Water filter cartridge", "", 0],
    ["drain-kit", "Drain trap and hose", "", 1],
    ["truma-element", "Truma UltraRapid element, 240V 1415W", "about $399", 2, "240v", "70020-00272"],
    ["suburban-thermostat", "Suburban hot water thermostat", "about $133", 2, "240v"],
    ["hws-igniter", "Hot water igniter or flame sensor", "", 2, "gas"],
    ["hws-board", "Hot water control board", "", 2, "gas"],
    ["hws-switch", "Suburban hot water wall switch", "$60\u2013$63", 1],
    ["hws-relief", "Hot water pressure relief valve", "", 1],
    ["hws-anode", "Suburban hot water anode", "$18\u2013$30", 1],
    ["hws-unit", "Hot water heater, gas and 240V (whole unit)", "$850\u2013$935", 3, "gas"],
    ["gas-regulator", "Gas regulator kit, twin bottle", "$115\u2013$200", 2, "gas"],
    ["gas-pigtail", "Gas bottle hose (pigtail)", "", 1, "gas"],
    ["gas-hose", "Gas hose or fitting", "", 2, "gas"],
    ["gas-tap", "Cooktop gas tap", "", 2, "gas"],
    ["gas-bayonet", "Outdoor gas outlet", "", 2, "gas"],
    ["thermocouple", "Cooktop, oven or grill thermocouple", "$58\u2013$95", 2, "gas"],
    ["stove-igniter", "Cooktop spark igniter", "", 1],
    ["burner", "Cooktop burner or cap", "", 0],
    ["cooktop", "Cooktop or oven (whole unit)", "", 3, "gas"],
    ["gas-detector", "Gas alarm, 12V", "$60\u2013$99", 1],
    ["co-alarm", "Carbon monoxide alarm", "", 0],
    ["dh-service", "Diesel heater service kit", "", 3],
    ["dh-glow", "Diesel heater glow plug", "", 2],
    ["dh-pump", "Diesel heater fuel pump", "", 2],
    ["heater-parts", "Gas heater igniter, fan or sensor", "", 2, "gas"],
    ["aircon-filter", "Air-conditioner filters", "", 0],
    ["aircon-capacitor", "Air-conditioner capacitor", "", 2, "240v"],
    ["aircon-board", "Air-conditioner control board", "", 2, "240v"],
    ["aircon-remote", "Air-conditioner remote", "", 0],
    ["aircon-sensor", "Air-conditioner temperature sensor", "", 2, "240v"],
    ["aircon-fan", "Air-conditioner fan motor", "", 3, "240v"],
    ["aircon-seal", "Air-conditioner roof seal", "", 3],
    ["soft-start", "Air-conditioner soft starter", "", 2, "240v"],
    ["regas", "Find and repair the refrigerant leak, then regas", "", 3],
    ["reversing-valve", "Replace the reversing valve, then regas", "", 3],
    ["aircon-unit", "Roof air-conditioner (whole unit)", "$1,745\u2013$2,800", 3, "240v"],
    ["brake-magnet", "Brake magnets, 10 inch (both wheels on one axle)", "$19\u2013$44 each", 3],
    ["brake-shoes", "Brake shoes, 10 inch (both wheels on one axle)", "about $29 a pair", 3],
    ["brake-plate", "Complete brake assemblies, 10 inch (both wheels on one axle)", "$139\u2013$225 a wheel", 3],
    ["brake-drum", "Brake drums, 10 inch (both wheels on one axle)", "$149\u2013$193 each", 3],
    ["brake-controller", "Brake controller (Redarc Tow-Pro Elite)", "$330\u2013$415", 3],
    ["bearing-lm", "Wheel bearing kits, LM or parallel (both wheels on one axle)", "$25\u2013$80 a kit", 3],
    ["bearing-heavy", "Wheel bearing kits, 2 to 3 tonne (both wheels on one axle)", "$110\u2013$185 a kit", 3],
    ["handbrake-cable", "Handbrake cable or lever", "", 2],
    ["breakaway-kit", "Breakaway kit with battery and switch", "$70\u2013$140", 2],
    ["breakaway-switch", "Breakaway switch", "about $20", 1],
    ["tail-light", "Tail, brake or indicator light", "", 1],
    ["tyre", "Tyre", "", 1],
    ["spring", "Leaf or coil spring", "", 4],
    ["bushes", "Suspension bushes and shackles", "", 3],
    ["shock", "Shock absorber", "", 2],
    ["coupling", "Tow coupling", "", 2],
    ["jockey", "Jockey wheel or clamp", "", 0],
    ["stabiliser", "Stabiliser leg", "", 1],
    ["sealant", "Caravan sealant, to reseal the joint", "", 3],
    ["hatch-seal", "Roof hatch seal", "", 2],
    ["hatch", "Roof hatch, 400 x 400 mm", "$299\u2013$399", 3],
    ["hatch-large", "Roof hatch, 600 mm or larger", "$480\u2013$541", 3],
    ["hatch-fan", "Roof hatch fan", "", 2],
    ["window-seal", "Window seal", "", 2],
    ["window", "Window (whole unit)", "", 3],
    ["window-stay", "Window winder, stay or catch", "", 1],
    ["moulding", "Edge moulding and screws", "", 4],
    ["panel", "Wall, roof or floor panel", "", 4],
    ["door-seal", "Door or boot seal", "", 1],
    ["dust-vent", "Dust-proof or pressure vent", "", 2],
    ["door-lock", "Entry door lock", "", 1],
    ["latch", "Boot or roof latch", "", 1],
    ["hinge", "Door hinge", "", 1],
    ["screen", "Screen door or mesh", "", 1],
    ["blind", "Blind or flyscreen", "", 1],
    ["awning-fabric", "Awning fabric", "", 3],
    ["awning-track", "Awning track or rope", "", 2],
    ["awning-arm", "Awning arm or strut", "", 2],
    ["awning-spring", "Awning roller spring", "", 3],
    ["awning-catch", "Awning slider catch (Dometic 8300 to 9000)", "about $45", 0],
    ["awning-bracket", "Awning top bracket (Dometic 8300 to 8700)", "about $90", 1],
    ["awning-motor", "Electric awning motor or switch", "", 3],
    ["awning-winder", "Awning winding handle or gearbox", "", 2],
    ["awning-roller", "Awning roller tube", "", 3],
    ["awning-rafter", "Awning rafter or anti-flap kit", "", 1],
    ["awning-pole", "Annex or awning pole", "", 0],
    ["canvas-repair", "Canvas repair or new zip, sewn by a canvas shop", "", 1],
    ["annex-walls", "Annex wall kit", "", 2],
    ["annex-skirt", "Draught skirt", "", 1],
    ["step", "Entry step", "", 2],
    ["poptop-strut", "Gas strut or lifter", "", 2],
    ["fixings", "Screws, brackets and fixings", "", 1],
    ["wc-seal", "Cassette lip seal", "", 0],
    ["wc-blade", "Cassette blade or handle", "", 1],
    ["wc-pump", "Toilet flush pump (Thetford)", "about $81", 1],
    ["wc-switch", "Toilet sensor switch (Thetford C250)", "about $120", 1],
    ["wc-panel", "Toilet control panel", "", 1],
    ["wc-valve", "Toilet water valve", "", 1],
    ["wc-cassette", "Cassette tank (Thetford)", "$205\u2013$240", 0],
    ["wc-macerator", "Macerator or black tank valve", "", 3],
    ["wc-unit", "Toilet (whole unit)", "", 3],
    ["antenna", "TV antenna or booster", "", 2],
    ["fan12", "12V fan", "", 1],
    ["socket12", "USB or 12V outlet", "", 0],
    ["stereo", "Stereo or speakers", "", 1],
    ["camera", "Reversing camera or cable", "", 2],
    ["smoke-alarm", "Smoke alarm", "", 0],
    ["washer-parts", "Washing machine pump or hose", "", 2],
    ["microwave", "Microwave", "", 1],
    ["rangehood", "Rangehood fan or switch", "", 1],
    ["monitor", "Tank, battery or tyre monitor", "", 1]
  ];

  // Flags for the causes that were here before the library.
  var CAUSE_FLAGS = { fridge: { gas: "T", "240": "ST" }, water: { hws: "ST" } };
  var CAUSE_WORDS = {};

  MORE_PARTS.forEach(function (p) {
    var part = { id: p[0], label: p[1], oem: p[5] || "", band: p[2] };
    if (p[4]) part.hazard = p[4];
    PARTS.push(part);
    PART_LABOUR[p[0]] = LABOUR_STEPS[p[3]];
  });
  Object.keys(PART_LABOUR).forEach(function (id) { if (PART_LABOUR[id]) PART_LABOUR[id] = newLabour(PART_LABOUR[id]); });

  function idList(s) { return s ? s.split(" ") : []; }

  Object.keys(LIBRARY).forEach(function (b) {
    var lib = LIBRARY[b];
    if (lib.label) BRANCHES.splice(BRANCHES.length - 1, 0, { id: b, label: lib.label });
    [CAUSE_OPTIONS, CHECKS, CHANGES].forEach(function (t) { t[b] = t[b] || []; });
    [CAUSE_CHECKS, PART_MATCH, CAUSE_FLAGS, CAUSE_WORDS].forEach(function (t) { t[b] = t[b] || {}; });
    PART_DEFAULT[b] = PART_DEFAULT[b] || { none: "likely" };
    lib.causes.forEach(function (c) {
      var match = {}, sides = c[5].split("|");
      idList(sides[1]).forEach(function (id) { match[id] = "likely"; });
      idList(sides[0]).forEach(function (id) { match[id] = "highly"; });
      CAUSE_OPTIONS[b].push({ id: c[0], label: c[1], level: c[2], hint: c[3] });
      CAUSE_CHECKS[b][c[0]] = idList(c[4]);
      PART_MATCH[b][c[0]] = match;
      CAUSE_FLAGS[b][c[0]] = c[6];
      CAUSE_WORDS[b][c[0]] = c[7].split(",");
    });
    lib.checks.forEach(function (c) { CHECKS[b].push({ id: c[0], label: c[1], line: c[2] }); });
    CHANGES[b] = CHANGES[b].concat(lib.changes);
    CAUSES[b] = CAUSE_OPTIONS[b].map(function (o) { return o.label; });
  });

  // The trailer plug comes in several kinds and only a photo tells them apart, so
  // wherever one kind can be the part, offer the others too.
  var PLUGS = ["plug12", "plug7", "plug7-large", "plug7-small", "plug13", "plug-combo"];
  function offerPlugs(match) {
    if (!match.plug12) return;
    PLUGS.forEach(function (id) { match[id] = match[id] || "likely"; });
  }
  Object.keys(PART_MATCH).forEach(function (b) {
    offerPlugs(PART_DEFAULT[b] || {});
    Object.keys(PART_MATCH[b]).forEach(function (c) { offerPlugs(PART_MATCH[b][c]); });
  });

  // Parts worth showing for a branch: anything one of its causes can need.
  function partsFor(branch) {
    var use = { none: 1 }, m = PART_MATCH[branch] || {};
    Object.keys(PART_DEFAULT[branch] || {}).forEach(function (id) { use[id] = 1; });
    Object.keys(m).forEach(function (cid) {
      Object.keys(m[cid]).forEach(function (id) { use[id] = 1; });
    });
    return PARTS.filter(function (p) { return use[p.id]; });
  }

  function causeFlag(branch, causeId, flag) {
    return ((CAUSE_FLAGS[branch] || {})[causeId] || "").indexOf(flag) >= 0;
  }

  // The licence a repair needs, from its likely cause, then its part. Only a
  // repairer with a current one on file can be sent the brief.
  var BRANCH_LICENCE = { gas: "Gas", fridge: "Gas", hotwater: "Gas" };
  var CAUSE_LICENCE = {
    fridge: { "240": "Electrical", regas: "Refrigeration" },
    hotwater: { element: "Electrical", thermostat: "Electrical" },
    aircon: { "gas-leak": "Refrigeration", compressor: "Refrigeration", reverse: "Refrigeration" }
  };
  function licencesFor(branch, causeId, part, tradeOnly) {
    var usual = BRANCH_LICENCE[branch] || "Electrical";
    if (causeFlag(branch, causeId, "T")) return [(CAUSE_LICENCE[branch] || {})[causeId] || usual];
    if (part && part.hazard) return [part.hazard === "gas" ? "Gas" : "Electrical"];
    return tradeOnly ? [usual] : [];
  }

  // ---------------------------------------------------------------- the draft
  // Works out a first answer from the owner's tap answers and their story. No
  // photos, no outside service: only the points in tools/triage-questions.json.
  // A person checks every one before it's published.

  // What an owner writes that points to the original causes. The library's own
  // words are in LIBRARY.
  var BASE_WORDS = {
    "12v": {
      feed: ["not on 12v", "works on 240", "works on gas", "only on 240", "only on gas", "while driving", "while towing"],
      device: ["works on gas", "works on 240"],
      termination: ["dim", "flicker", "under load", "when the pump"],
      earth: ["flicker", "intermittent"],
      battery: ["flat", "keeps going flat", "won't hold", "died overnight"],
      charger: ["not charging", "never charges", "won't charge"],
      solar: ["solar", "panel"],
      monitor: ["display", "gauge", "reading wrong"],
      inverter: ["inverter"],
      wiring: ["water", "corrod"],
      bms: ["bms", "lithium", "shutdown"]
    },
    fridge: {
      element: ["works on gas", "works on 240", "fine on gas"],
      feed: ["not on 12v", "while driving", "while towing", "only on 240", "only on gas"],
      cooling: ["not on gas", "on any", "all sources"],
      gas: ["gas", "burner", "ignition"],
      level: ["level", "vent"],
      board: ["error code", "beeps", "display"],
      "240": ["only on 12v", "not on 240", "240v"]
    },
    water: {
      switch: ["keeps running", "won't stop", "clicks"],
      pump: ["no water", "silent", "pump runs"],
      airlock: ["splutter", "air", "refill", "ran dry"],
      power: ["no power", "fuse"],
      leak: ["leak", "cycling", "dripping"],
      intake: ["weak flow", "trickle"],
      hws: ["hot water"]
    },
    other: {
      fuse: ["nothing works", "dead"],
      earth: ["flicker", "intermittent"],
      terminal: ["dim", "loose", "corrod"],
      wiring: ["water", "damage", "rodent"],
      device: ["stopped", "failed"],
      aftermarket: ["wired", "modified"]
    }
  };

  function parsePoints(text) {
    var out = {};
    idList(text).forEach(function (p) {
      var i = p.lastIndexOf(":");
      out[p.slice(0, i)] = +p.slice(i + 1);
    });
    return out;
  }

  // One question: [id, what it asks, ["id|tap|repeat back|points|flag", ...]]
  function parseQuestion(q) {
    return { id: q[0], ask: q[1], when: q[3] || "", options: q[2].map(function (o) {
      var f = o.split("|");
      var flag = (f[4] || "").split(";");
      return { id: f[0], label: f[1], echo: f[2] || "", points: parsePoints(f[3]),
               flag: flag[0], text: flag.slice(1).join(";") };
    }) };
  }

  // Whether a question is asked, given the answers so far: "what:flat,charge".
  function asked(q, answers) {
    return idList(q[3] || "").every(function (c) {
      var i = c.indexOf(":");
      return c.slice(i + 1).split(",").indexOf(answers[c.slice(0, i)] || "unsure") >= 0;
    });
  }

  // The best part for a cause. A part made by one brand is only offered when the
  // owner named that brand; otherwise it's left for a person to pick.
  function draftPart(branch, causeId, device) {
    if ((PICK_ITEM[branch] || []).indexOf(causeId) >= 0) return { id: "", needsBrand: false, needsItem: true };
    var m = (PART_MATCH[branch] || {})[causeId] || {};
    var said = (device || "").toLowerCase(), needsBrand = false;
    var best = Object.keys(m).filter(function (id) { return m[id] === "highly"; });
    var named = [], plain = [];
    best.forEach(function (id) {
      var p = find(PARTS, id);
      var brand = p && /dometic|thetford|suburban|truma/i.exec(p.label);
      if (!brand) plain.push(id);
      else if (said.indexOf(brand[0].toLowerCase()) >= 0) named.push(id);
      else needsBrand = true;
    });
    if (named.length) return { id: named[0], needsBrand: false };
    if (needsBrand) return { id: "", needsBrand: true };
    return { id: plain[0] || "none", needsBrand: false };
  }

  var LEVEL_POINTS = { highly: 3, likely: 2, possible: 1, unlikely: 0, "highly-unlikely": -1 };

  // questions: this branch's list from triage-questions.json. answers: {question
  // id: answer id}. Returns the causes in order, whether one stands out, and why.
  function draft(branch, questions, answers, story, device) {
    var causes = CAUSE_OPTIONS[branch] || [], told = [], stop = false, n = 0;
    var score = {}, tapped = {};
    causes.forEach(function (c) { score[c.id] = LEVEL_POINTS[c.level] || 0; tapped[c.id] = 0; });
    (questions || []).map(parseQuestion).forEach(function (q) {
      var o = find(q.options, (answers || {})[q.id]);
      if (!o) return;
      n++;
      if (o.flag) stop = true;
      told.push({ ask: q.ask, label: o.label, echo: o.echo, points: o.points });
      causes.forEach(function (c) {
        var p = o.points[c.id] !== undefined ? o.points[c.id] : (o.points["*"] || 0);
        score[c.id] += p;
        tapped[c.id] += p;
      });
    });
    var words = (story || "").toLowerCase();
    causes.forEach(function (c) {
      var list = ((BASE_WORDS[branch] || {})[c.id] || []).concat((CAUSE_WORDS[branch] || {})[c.id] || []);
      var hits = list.filter(function (w) { return w && words.indexOf(w) >= 0; }).length;
      score[c.id] += Math.min(hits, 2) * 1.5;
    });
    var order = causes.slice().sort(function (a, b) { return score[b.id] - score[a.id]; });
    var top = order[0], second = order[1];
    var lead = top ? score[top.id] - (second ? score[second.id] : 0) : 0;
    // Clear only when the taps themselves point there, not the story or the usual odds.
    var clear = !!top && n > 0 && tapped[top.id] >= 4 && score[top.id] >= 6;
    var ranked = !clear ? [] : order.slice(0, 3).filter(function (c, i) {
      return !i || (tapped[c.id] >= 3 && score[c.id] >= score[top.id] - 4);
    }).map(function (c, i) {
      return { id: c.id, label: c.label, score: score[c.id],
               level: i ? "possible" : lead >= 2 && score[c.id] >= 8 ? "likely" : "possible" };
    });
    // Any fault still in the running that needs a stop makes the draft say stop.
    (clear ? ranked : order.slice(0, 3)).forEach(function (c) {
      if (n && causeFlag(branch, c.id, "S")) stop = true;
    });
    var part = clear ? draftPart(branch, top.id, device) : { id: "", needsBrand: false };
    var because = clear ? told.filter(function (t) { return t.echo && (t.points[top.id] || 0) > 0; })
      .sort(function (a, b) { return b.points[top.id] - a.points[top.id]; }).slice(0, 3) : [];
    var said = because.map(function (t) { return t.echo; });
    return {
      answered: n, clear: clear, top: top ? top.label : "", ranked: ranked, stop: stop,
      part: part.id, needsBrand: part.needsBrand, needsItem: !!part.needsItem, because: because,
      why: !clear ? "" : "You told me " +
        (said.length > 1 ? said.slice(0, -1).join(", ") + " and " + said[said.length - 1] : said[0]) +
        ". From that, the most likely cause is that " +
        (/^[A-Z][a-z ]/.test(top.label) ? top.label.charAt(0).toLowerCase() + top.label.slice(1) : top.label)
    };
  }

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
      if (state.partUnset) return "Likely part: not picked yet.";
      if (part.id === "none") {
        return "Likely part: none \u2013 this is a repair job, not a replacement.";
      }
      if (isWork(part)) return "Likely fix: " + label + " \u00b7 " + partPriceWords(part, state) + ".";
      var out = "Likely part: " + label;
      if (part.oem) out += " \u00b7 " + part.oem;
      var price = partPriceWords(part, state);
      if (price) out += " \u00b7 " + price + ", supply only";
      return out + ".";
    }

    function partLine(state) {
      return partLineFor(rankedPartObjects(state)[0], state);
    }

    function altPartLine(part, state) {
      var label = part.id === "__custom__"
        ? (text(state.partOther) || part.label) : part.label;
      if (isWork(part)) return "Also possible: " + label + " \u00b7 " + partPriceWords(part, state) + ".";
      var out = "Also check: " + label;
      if (part.oem) out += " \u00b7 " + part.oem;
      var price = partPriceWords(part, state);
      if (price) out += " \u00b7 " + price + ", supply only";
      return out + ".";
    }

  // A fix that is a job with its own materials, such as a regas, and not a part.
  function isWork(part) { return !!(part && (PART_PRICES[part.id] || {}).work); }

  // True when the report expects any new part; "repair only" jobs expect none, and
  // neither does a job like a regas unless it turns out to need the part ranked under it.
  function needsPart(state) {
    var ranked = rankedPartObjects(state || {});
    return !isWork(ranked[0]) && ranked.some(function (p) { return p.id !== "none"; });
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
      lines.push((isWork(part) ? "Likely fix: " : "Likely part: ") + partLabel + (part.oem ? " (" + part.oem + ")" : "") + ".");
    }
    lines.push(
      (state.briefPhotos ? "Photos with the brief. " : "") + "Located " +
      (withState(state.located) || "to confirm") + ", " +
      (text(state.moving) || "stationary") + "."
    );
    if (consumablesWords(state)) lines.push("Consumables to allow for: " + consumablesWords(state) + ".");
    lines.push(isWork(part) ? "Please price the whole job, gas and materials included, as one price." : needsPart(state) ? "Please price supply and fit as one fitted price."
      : "Repair only, no new part expected. Please price your labour as one price.");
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
    var used = consumablesRange(state), usedWords = consumablesWords(state);
    if (usedWords) {
      s6.push({ kind: "p", text: "Consumables allowed for: " + usedWords +
        (used[1] ? ". About " + (used[0] === used[1] ? dollars(used[0])
          : dollars(used[0]) + "\u2013" + dollars(used[1])) + ", already in the price range below." : ".") });
    }
    var band = fittedBand(state);
    // A signed-in repairer sees the range at their own hourly rate, the same
    // one as their quote slider; everyone else sees the general range.
    var own = state.repairerBand;
    s6.push({
      kind: "band",
      text: own ? own.text : band ? band : "not set",
      note: own ? own.note : isWork(rankedPartObjects(state)[0]) ? " for the whole job" : needsPart(state) ? " fitted" : usedWords ? " labour and consumables" : " labour only"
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
      s7.push({ kind: "p", text: text(state.diyWhy) || "Verdict from what you sent." });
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
      tone: diy && diy.id !== "owner" ? "limits" : "ok"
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
      if (diy.id === "owner") return "The good news is that this is usually something you can sort yourself. I'll talk you through it when I call.";
      if (diy.id === "guided") return "I'd recommend doing this yourself with my help. Send me a photo before you reconnect anything.";
      if (diy.id === "trade") {
        return "This is gas, 240V or refrigerant work, so it needs someone licensed for it. " +
          "Please don't open it up yourself.";
      }
      if (text(state.fixerType) === "workshop") {
        return "I'd recommend having a caravan workshop inspect and repair the problem.";
      }
      return "I'd recommend having a mobile caravan repairer inspect and repair the problem. The good news is that this shouldn't require a workshop visit.";
    }

    function ownerSureLine() {
      var c = text(state.confidence);
      var sent = state.ownerVideo ? "the photos and video you've provided"
        : state.ownerPhotos ? "your answers and photos" : "your answers";
      if (c === "Likely") return "Based on " + sent + ", I'm reasonably confident this is the cause.";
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
    var work = isWork(partObj);
    if (work) ownerNext.push({ kind: "p", text: "What it needs: " + sentence(partSimple.charAt(0).toLowerCase() + partSimple.slice(1)) });
    var partLabels = rankedPartObjects(state)
      .filter(function (p) { return p.id !== "none" && !work; })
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
        text: "Estimated cost to fix it: " + band + (work ? ", including gas, materials and labour." : !partLabels.length
          ? " for labour" + (usedWords ? " and materials" : "") + ". This is a repair, so I don't expect you'll need a new part."
          : (partLabels.length === 1 ? ", including the part" : ", including parts") +
            (usedWords ? ", materials and fitting." : partLabels.length === 1 ? " and fitting it." : " and fitting.")) });
    }
    if (diy && diy.id !== "owner" && !text(state.diyOther)) {
      ownerNext.push({ kind: "p",
        text: "Next, I'll send this to repairers I recommend in your area, and they'll get back to you " +
              "with an estimate. If it doesn't match what you're seeing, message me on your job page." });
    }

    var repairerBrief = [
      { kind: "p", cls: "repairer-intro",
        text: "Hi, thanks for picking this up. This repair brief is the technical " +
              "copy for you: what the owner reported, the likely cause, " +
              (needsPart(state)
                ? "what's worth checking first, and the likely part to bring. "
                : "and what's worth checking first. " + (work ? "" : "It looks like a repair, with no new part needed. ")) +
              "The owner has the Pulse Check, the plain-English version. " +
              (state.briefPhotos ? "Their photos are on your job page. " : "") + "Thanks, Ben" },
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
              "likely wrong than not knowing anything. I've gone through " +
              (state.ownerVideo ? "your photos and video" : state.ownerPhotos ? "your answers and photos" : "everything you told me") +
              ". Here's the short version." }] },
        { n: 2, title: "What I've found", blocks: ownerCause },
        { n: 3, title: "Is it safe to use?", blocks: ownerSafety },
        { n: 4, title: "What I recommend doing next", blocks: ownerNext },
        { n: 5, title: "The VanPulse promise", blocks: [
          { kind: "p", text: "What if I've got it wrong? Tell me and I'll look again for free." +
              (text(state.price) ? " If my answer is wrong, your $" + text(state.price) + " is refunded. If I can't " +
              "give you a clear next step, you don't pay." : "") },
          { kind: "p", text: "Thanks for using VanPulse. I hope it's a " +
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
      w.push("Section 3 is thin: say what points to it, in a sentence.");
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
      w.push("Owner DIY next to a " + (part.hazard === "gas" ? "gas" : "240V") +
        " part: that work is licensed.");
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
    if (state.partUnset) w.push("No part picked, so there's no price. Pick one, or \"No part\" if it's a repair.");
    if (!text(state.change)) w.push("Section 9 is empty, and it is the best line in the document.");
    if (!text(state.located)) w.push("Brief has no location.");
    return w;
  }

  return {
    COPY: COPY,
    BRANCHES: BRANCHES,
    SAFETY: SAFETY,
    DIY: DIY,
    CAUSE_WORDS: CAUSE_WORDS,
    partsFor: partsFor,
    BASE_WORDS: BASE_WORDS,
    parseQuestion: parseQuestion,
    asked: asked,
    draft: draft,
    causeFlag: causeFlag,
    licencesFor: licencesFor,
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
    LABOUR_HOURS: LABOUR_HOURS, hoursRange: hoursRange, labourHours: labourHours, newLabour: newLabour, labourWords: labourWords,
    PART_LABOUR: PART_LABOUR,
    CAUSE_CHECKS: CAUSE_CHECKS,
    autoBand: autoBand,
    labourFor: labourFor,
    CONSUMABLES: CONSUMABLES,
    CAUSE_CONSUMABLES: CAUSE_CONSUMABLES,
    PART_INCLUDES: PART_INCLUDES,
    CAUSE_LABOUR: CAUSE_LABOUR,
    HIGHER_IF: HIGHER_IF,
    consumablesFor: consumablesFor,
    consumablesRange: consumablesRange,
    consumablesWords: consumablesWords,
    partPriceWords: partPriceWords,
    PART_PRICES: PART_PRICES,
    assemble: assemble,
    validate: validate
  };
});
