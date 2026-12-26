// English. Every other language is measured against this file: what is missing there is said as it stands here.
// {name} is filled in by the page. Where a number decides about the form there are several, named like in Intl.PluralRules (one, few, many, other).
// Only <b> and <em> are allowed as tags, and no straight double quotes, because some of this stands in attributes.
export default {
  // ---- small words ----
  from_to: "{from} to {to}", about: "about {what}", percent: "{n}%", now: "now", ago: "{span} ago", never: "never", undo: "Undo", try_again: "Try again", close: "Close", save: "Save", saved: "Saved", remove: "Remove", delete: "Delete", deleted: "Deleted", keep: "Keep it", done: "Done", back: "Back", yes: "Yes", no: "No", taken_back: "Taken back",
  "span.none": "under 1 min", "span.min": "{m} min", "span.h": "{h} h", "span.both": "{h} h {m} min", "span.range": "{from} to {to} min",
  "long.none": "less than a minute", "long.h": { one: "{n} hour", other: "{n} hours" }, "long.min": { one: "{n} minute", other: "{n} minutes" },
  drawer: "Open the side bar", settings: "Settings",

  // ---- the connection ----
  "lost.since": "No connection. As of {clock}", "off.since": "Cook is not running. As of {clock}", no_connection: "No connection. Nothing was changed", not_saved: "Not saved",
  "starting.title": "Home Assistant is still starting", "starting.text": "This page comes back by itself.", "unreadable.title": "The probes cannot be read right now", "unreadable.text": "This page comes back by itself.",
  "off.title": "Cook is not running", "off.text": "It may be loading again, and then this page comes back by itself. If it does not, look at Chef iQ (local) in Settings, under Devices & services.",
  renewed: "Cook was updated while this page was open.", load_again: "Load it again",

  // ---- stages and what is said about them ----
  "stage.heating": "Heating", "stage.soon": "Soon", "stage.reached": "Take it out", "stage.stalled": "Standing still", "stage.resting": "Resting", "stage.quiet": "Not heard", "stage.bare": "Probe is out", "stage.docked": "In its dock",
  "rest.rising": "Still rising", "rest.top": "At its top", "rest.past": "Past its top",
  heard: "heard {ago}", just_now: "just now", seconds_ago: "{n} s ago", last_heard: "Last heard {when}", heard_now: "Heard just now", never_heard: "Not heard yet", closer: "Move the food closer", out_of_reach: "out of reach", not_heard: "not heard",
  measuring: "Measuring", pace_soon: "The pace follows soon", in_10: "per 10 min", "in_10.faster": "per 10 min, faster", "in_10.slowing": "per 10 min, slowing", pace_in_10: "{more} per 10 min",
  since: "since {clock}", since_out: "since it came out at {degrees}", since_out_top: "since out. Expected top {range}", rise_since: "{more} since out", just_out: "Just out", resting_for: "Resting {span}", rested_for: "Rested {span}", out_for: "Out for {span}",
  it_reached: "It reached {goal}", reached_goal: "Reached {goal}", one_more: "One more reading to be sure", any_moment: "Any moment", almost: "Almost {goal}", stall_long: "It can last for hours", warming: "Warming up", time_soon: "The time follows soon", ready: "Ready {when}",
  "says.docked": "The thermometer is in its dock. Put it back into the food, or say that it is out.", "says.bare": "The probe is out of the food. The photo stays as it was last measured.", "says.by_itself": "The air cooled, so it was marked out at {clock}.", not_out: "It is not out", "says.cool": "The air is {air}, not hot enough for {goal}.",
  "says.missing": { one: "Sensor {list} says that it has no reading.", other: "Sensors {list} say that they have no reading." },
  after_rest: "Expected after resting: <b>{range}</b>", expected: "expected {what}", when_out: "when it came out", no_reading: "no reading",

  // ---- facts and curves ----
  highest: "highest", highest_heard: "highest heard", "highest.at": "Highest {top}", "highest.out": "Out {out}, highest {top}", "highest_heard.out": "Out {out}, highest heard {top}", highest_out: "highest, out at {degrees}", expected_top: "expected top", came_out: "came out", came_out_at: "came out at", the_end: "the end", rested: "rested",
  air: "Air", "air.small": "air", air_then: "air then", in_heat: "in the heat", measured: "measured", battery: "battery", "battery.at": "Battery {n}", at_outside: "at the outside",
  curves: "Curves", curve_soon: "The curve begins with the next readings.", lines: "Lines", views: "What the curve shows", last_time: "Last time", target: "Target", middle: "Middle", sensor: "Sensor {n}",
  "view.all": "All", "view.rest": "Rest", "view.60": "1 hour", "view.20": "20 min", "view.inside": "Inside",
  outside_middle: "hotter outside than inside", outside_cooler: "outside against inside", air_steady: "average air, last 15 min, steady", air_swings: "average air, last 15 min, swings {by}", unchanged: "Unchanged", "moved.later": "{span} later", "moved.earlier": "{span} earlier", ready_against: "ready, against {clock}", times: { one: "Once", other: "{n} times" }, air_dipped: "air dipped, last {clock}",

  // ---- keys ----
  which: "Which probe", show_curves: "Show its curves.", change_what: "{probe}, {food}. Change the product", say_what: "{probe}. Choose what you are cooking", what: "What are you cooking?", what_on: "What are you cooking on {probe}?", choose: "Choose a product", or_choose: "Or choose a product", quick: "Quick cook", "quick.why": "No product, no questions. Everything is recorded.", stop_cook: "Stop this cook",
  finish: "Finish", back_in: "Back in the oven", note: "Note", notes: "Notes", is_out: "It is out", so_far: "So far",
  "kind.turned": "Turned", "kind.basted": "Basted", "kind.wrapped": "Wrapped", "kind.off_heat": "Off the heat", "kind.on_heat": "Back on the heat", "kind.heat": "Heat changed", "kind.other": "Something else", noted: "Noted: {text}",
  started: "{food} started", changed_to: "Changed to {food}", "changed_to.still": "Changed to {food}, still to {goal}", "changed_to.unfit": "Changed to {food}. {goal} does not fit it", out_at: "Out at {clock}", stopped: "Stopped", finished: "Finished", too_short: "Finished. It was too short to keep",

  // ---- the target ----
  "target.at": "Target {goal}", "target.mute": "Target {goal}. No phone will ring", "target.now": "Target {goal}, {stage}. Change it", "target.for": "Target: {food}", "target.temperature": "Target temperature", to_goal: "to {goal}", is_target: "is its target", no_target: "No target", set_target: "Set target",
  take_out_at: "Take it out at", now_at: "now <b>{degrees}</b>", one_less: "One degree less", one_more_degree: "One degree more", is_at: "It is at {degrees} already.", rise_soon: "How far it rises while it rests follows soon.",
  as_last: "After resting <b>about {degrees}</b>, as last time", "as_last.heard": "After resting <b>about {degrees} or more</b>, as last time", last_out: "Last time: <b>out at {out}</b>.", "last_out.rose": "Last time: <b>out at {out}</b>, rose to {top}.", "last_out.rose.heard": "Last time: <b>out at {out}</b>, rose to {top} or more.",
  "it_was.under": "It was under.", "it_was.right": "It was right.", "it_was.over": "It was over.",
  who_rings: "Phones that ring", rings_silent: "It rings at the target, even when the phone is silent.", rings_none: "No phone will ring.", no_phones: "No phone is chosen yet, so nothing will ring.", "no_phones.ask": "No phone is chosen yet, so nothing will ring. An administrator can choose phones on this page.", choose_phones: "Choose phones", ring_at: "Ring at {goal}", set_at: "Set {goal}",

  // ---- nothing in use, and what was cooked before ----
  "empty.title": "Put a probe in the food", "empty.text": "It shows up here by itself.", "none.title": "No thermometer yet", "none.text": "Add the first one, and it shows up here as soon as it is in the food.", "none.ask": "An administrator of this Home Assistant can add one on this page.",
  finished_reads: "{food} is finished. It still reads {degrees}", new_food: "New cook", before: "Cooked before", show_all: "Show all {n}",
  "forget.title": "Delete this cook?", "forget.text": "It cannot be brought back.", delete_cook: "Delete this cook", save_table: "Save as a table (CSV)", how_was_it: "How was it?", next_time: "A note for the next time", "verdict.under": "Under", "verdict.right": "Right", "verdict.over": "Over",
  "table.time": "Time", "table.seconds": "Seconds",
  "far.open": "Large numbers", "far.close": "Close the large numbers", "far.none": "No probe is measuring", "far.dozes": "This device may turn its screen off.",

  // ---- the chart ----
  "chart.in": "In", "chart.out": "Out", "chart.dip": "Air dipped", "chart.top": "Highest", "chart.top_heard": "Highest heard", "chart.bare": "Probe out", "chart.dip.more": "{by} for {span}", "chart.moment": "Moment in the cook", "chart.part": "Part of the cook that is shown", "chart.now": "Now", "chart.end": "End", "chart.to_top": "Top",
  "chart.begins": "The curve begins with the next readings", "chart.off": "All sensors are switched off", "chart.min": "{m} min", "chart.h": "{h} h", "chart.out_at": "Out at {degrees}", "chart.rise_in": "{more} in {span}", "chart.rise_at": "{more} at {span}", "chart.expected": "Expected {what}",
  "chart.notes": { one: "{n} note", other: "{n} notes" }, "chart.events": { one: "{n} event", other: "{n} events" }, "chart.one_sensor": "This cook has only one sensor", "chart.in_air": "in the air", "chart.surface": "Near the surface", "chart.tip": "Tip",
  "chart.when_out": "when it came out", "chart.before": "{span} before", "chart.at_end": "at the end", "chart.last_heard": "last heard", "chart.later": "in {span}", "chart.span_out": "{span} out", "chart.span_in": "{span} in", "chart.since_out": "since out", "chart.mark_in": "{mark}, {clock}, {span} in",
  "chart.not_here": "The probe was not heard here.", "chart.goal_when": "{goal} expected {when}", "chart.within": "Expected between {low} and {high}", "chart.then": "Then expected at {clock}", "chart.last_here": "Last time {degrees} here.", "chart.quiet": "Not heard since {clock}.", "chart.docked": "In its dock. Last temperature at {clock}.",
  "chart.hotter": "Sensor {n} is {by} hotter than the middle.", "chart.cooler": "Sensor {n} is {by} cooler than the middle.", "chart.came": "Out at {degrees}, {clock}.", "chart.rising_still": "Still rising.", "chart.highest": "Highest {degrees}, {clock}.", "chart.highest_heard": "Highest heard {degrees}, {clock}.", "chart.moved": "Likely {now}, {span} ago it was {was}.",
  "chart.cold": "The heat has not reached the middle yet.", "chart.still": "Standing still.", "chart.rises": "Rising {by} in 10 min.", "chart.falls": "Falling {by} in 10 min.", "chart.rises.faster": "Rising {by} in 10 min, faster.", "chart.rises.slowing": "Rising {by} in 10 min, slowing.", "chart.falls.faster": "Falling {by} in 10 min, faster.", "chart.falls.slowing": "Falling {by} in 10 min, slowing.",
  "chart.table": "Temperatures every 10 minutes", "chart.expects.short": "Expected", "chart.expects": "middle expected {degrees}",

  // ---- one sentence for each probe, for whoever listens ----
  "say.degrees": { one: "{n} degree", other: "{n} degrees" }, "say.never": "not heard yet", "say.docked": "in its dock", "say.nothing": "no temperature", "say.reached": "the target of {goal} is reached, take it out", "say.quiet": "not heard for {long}", "say.last": "last {degrees}", "say.middle": "{degrees} in the middle", "say.bare": "the probe is out of the food, highest {degrees}",
  "say.resting": "resting for {long}", "say.more": "{n} more than when it came out", "say.less": "{n} less than when it came out", "say.target": "target {goal}", "say.expected": "expected {when}", "say.air": "air {degrees}", "say.heard": "Heard {long} ago.", "say.sensor": "sensor {n} {degrees}",

  // ---- foods, and the names on their scales ----
  "food.beef-roast": "Beef roast", "food.steak": "Steak", "food.brisket": "Brisket", "food.ground": "Ground meat", "food.turkey": "Turkey", "food.chicken": "Chicken", "food.pork-loin": "Pork loin", "food.pulled-pork": "Pork shoulder", "food.ham": "Ham", "food.lamb": "Lamb", "food.salmon": "Salmon", "food.fish": "White fish", "food.bread": "Bread", "food.other": "Quick cook",
  "short.beef-roast": "Beef", "short.steak": "Steak", "short.brisket": "Brisket", "short.ground": "Ground", "short.turkey": "Turkey", "short.chicken": "Chicken", "short.pork-loin": "Pork", "short.pulled-pork": "Shoulder", "short.ham": "Ham", "short.lamb": "Lamb", "short.salmon": "Salmon", "short.fish": "Fish", "short.bread": "Bread", "short.other": "Probe",
  "mark.Rare": "Rare", "mark.Medium rare": "Medium rare", "mark.Medium": "Medium", "mark.Medium well": "Medium well", "mark.Well done": "Well done", "mark.Wrap": "Wrap", "mark.Slices": "Slices", "mark.Falls apart": "Falls apart", "mark.Done": "Done", "mark.Breast": "Breast", "mark.Thigh": "Thigh", "mark.Pink": "Pink",
  "mark.Hot": "Hot", "mark.Fresh ham": "Fresh ham", "mark.Soft": "Soft", "mark.Firm": "Firm", "mark.Tender": "Tender", "mark.Soft loaf": "Soft loaf", "mark.Crusty loaf": "Crusty loaf",

  // ---- the signal ----
  "signal.none": "No signal", "signal.strong": "Strong signal", "signal.good": "Good signal", "signal.weak": "Weak signal", "signal.edge": "Very weak signal",

  // ---- thermometers ----
  admins: "Thermometers, phones and settings can be changed by an administrator of this Home Assistant.",
  "thermometers.title": "Thermometers", "thermometers.sub": { one: "{n} added", other: "{n} added" }, "thermometers.none": "No thermometer was added yet.", thermometer: "Thermometer", heard_by: "Heard by {via}",
  only_these: "Cook uses the thermometers in this list and no others: add one to use it, remove it to stop.", state: "State",
  broadcast: "A thermometer sends out its temperatures and Home Assistant picks them up. Nothing connects to it, so the Chef iQ app and this page can be used side by side.",
  name: "Name", number: "Number", "number.why": "Give it the number that is printed on it. Then the page, the phones and your kitchen agree.", "number.taken": "{n}, taken by {name}", color: "Color", "color.own": "Another color",
  "color.1": "Black", "color.2": "Yellow", "color.3": "Blue", "color.4": "Orange", "color.5": "Green", "color.6": "Purple", "color.7": "White", "color.8": "Turquoise", "color.9": "Brown",
  details: "Details", "last_heard.name": "Last heard", receivers: "Heard by", "battery.name": "Battery", sensors: "Sensors in the food", "sensors.count": { one: "{n}", other: "{n}" }, own_middle: "Middle, as the thermometer itself sees it", chip: "Its electronics", model: "Model", protocol: "Protocol", address: "Bluetooth address",
  "remove.this": "Remove this thermometer", "remove.title": "Remove {name}?", "remove.text": "Its past cooks stay. You can add it again at any time.", "remove.cooking": "What is cooking on it ends now and is kept with the past cooks. You can add it again at any time.", removed: "{name} was removed",

  // ---- adding one ----
  "add.title": "Add a thermometer", add: "Add", "add.this": "Add {name}", added: "{name} was added", added_already: "Added already", dock: "Take it out of its dock", "dock.text": "It shows up here as soon as a Bluetooth receiver of Home Assistant hears it.",
  asking: "One moment", seeking: "Listening", the_tip: "its tip", in_hand: "{more}, warmer", trick: "Which one is it? Hold the tip of one in your hand and see which line rises here.",
  "number.soon": "Its number follows in a moment", "number.also": "Its number is taken already", "number.which": "Which number?", "number.printed": "It has not said its number yet. Look at what is printed on it.", "number.says": "It says that it is number {n}, but {name} has that number. Choose another one.", "probe.called": "Probe {n}",
  nothing: "Nothing is heard yet", "check.dock": "Is it out of the dock? It has to lie free.", "check.charge": "Is it charged? Put it into the dock for a few minutes and take it out again.", "check.near": "Is it near enough? Hold it close to a Bluetooth receiver and watch this page.", "check.foil": "Is its end free? Metal around it, like foil, a pot or a closed oven, holds the signal back.", listens: "Listening now: {list}",
  "problem.none": "Home Assistant has no Bluetooth receiver", "problem.none.text": "Thermometers can only be heard with one. Plug a Bluetooth adapter into the computer that runs Home Assistant, or set up a Bluetooth proxy, and add it under Devices & services.",
  "problem.off": "No Bluetooth receiver is listening", "problem.off.text": "There is one, but it does not scan at the moment. Look at it in the Bluetooth settings of Home Assistant.", open_ha: "Open Home Assistant settings",

  // ---- base stations ----
  "station.off": "Is it off? It switches itself off after about 20 minutes when all thermometers are in their docks. Its power button switches it on again.",
  stations: "Base stations", station: "Base station", cancel: "Cancel", "station.none": "No base station is paired. Thermometers work without one, but it extends their range.", "station.extends": "A base station extends the range: it stands near the oven, hears the thermometers and passes them on over Bluetooth. Keep it switched on and connected while you cook.", "station.wanted": "The base station {name} is not connected. Press the power button on it once. It then extends the range of your thermometers while you cook.", "station.title": "Pair a base station", "station.connected": "Connected", "station.lost": "Not connected", "station.lost.since": "Not connected, last heard {when}", "station.unused": "Not in use",
  "station.use": "Use it", "station.use.why": "While this is off, Home Assistant does not connect to it", "station.hears": "What it hears", "station.hears.none": "None of the added thermometers at the moment.", signal_to_ha: "Heard by Home Assistant", "station.unpair": "Unpair this base station", "station.unpair.short": "Unpair", "station.unpair.title": "Unpair {name}?", "station.unpair.text": "Home Assistant disconnects from it and no longer hears thermometers through it. Thermometers and past cooks stay. To use it again it has to be paired again.", "station.unpaired": "{name} was unpaired",
  "station.why.use": "A base station extends the range of your thermometers. It stands near the oven and passes on what the Bluetooth receivers of Home Assistant cannot hear.", "station.why.on": "Keep it switched on and connected to Home Assistant over Bluetooth while you cook.", "station.why.without": "Thermometers work without it too.", "station.why.app": "While Home Assistant is connected to it, the Chef iQ app cannot reach it over Bluetooth.",
  "station.found": "Base stations nearby", "station.open": "Ready to pair", "station.known": "Paired already", "station.pair": "Pair", "station.pair.this": "Pair {name}", "station.again": "Pair again", "station.again.why": "This helps after the base station was reset.", "station.nothing": "No base station is heard yet", "station.check.on": "Is it switched on?", "station.check.app": "Is a phone connected to it? Then nobody else hears it. Close the Chef iQ app on every phone.", "station.check.near": "Is it near enough? Carry it closer to a Bluetooth receiver of Home Assistant.",
  "pair.press": "Press the power button of the base station twice", "pair.press.text": "Two short presses, one right after the other. {name} then lets Home Assistant in.", "pair.left": "Time left to press", "pair.connecting": "Pairing", "pair.connecting.text": "This takes a few seconds. Leave the base station where it is.", "pair.done": "{name} is paired", "pair.done.text": "It extends the range of your thermometers now. Put it back beside the oven, and keep it switched on and connected while you cook.",
  "pair.no_window": "The two presses did not arrive", "pair.no_window.text": "Nobody pressed in time, or the presses were too far apart. Start again and press the button twice, one right after the other.", "pair.refused": "The base station refused", "pair.refused.text": "Close the Chef iQ app on every phone, start again and press the button twice.", "pair.too_weak": "The connection broke off", "pair.too_weak.text": "The signal is too weak. Carry the base station closer to a Bluetooth receiver of Home Assistant and start again. Once it is paired it can go back.",
  "pair.no_slot": "No Bluetooth connection is free", "pair.no_slot.text": "The receivers of Home Assistant are connected to as many devices as they can be. Disconnect another device, or add an adapter or a Bluetooth proxy, and start again.", "pair.cannot_pair": "This receiver cannot pair", "pair.cannot_pair.text": "The receiver that hears the base station can only listen, or its Bluetooth proxy is too old for pairing. It takes a Bluetooth adapter, or a proxy with a current version of ESPHome, near the base station.", "pair.known": "This base station is paired already", "pair.known.text": "It is in the list with the thermometers.", "pair.failed": "That did not work", "pair.failed.text": "Start again. If it fails again, the log of Home Assistant says more.",

  // ---- phones ----
  "phones.title": "Phones", "phones.sub": { one: "{n} phone is told", other: "{n} phones are told" }, "phones.sub.none": "None chosen yet, so nothing rings", "phones.text": "Choose who can be told when food is ready. For each cook you can then still say which of them ring.",
  "phones.empty": "No phone was found", "phones.empty.text": "Install the Home Assistant app on a phone, sign in with it and allow notifications. Then it is listed here.", look_again: "Look again",
  "platform.ios": "iPhone or iPad", "platform.android": "Android", "platform.other": "Home Assistant app", "phone.gone": "No longer there", "phone.gone.text": "Its app is not signed in any more, or it takes no notifications. Open the app on that phone, or switch it off here.",
  "test.alarm": "Test the alarm", "test.card": "Test the live display", "test.sent": "Sent. Look at the phone", "did.alarm": "Did it ring?", "did.card": "Do you see it on the lock screen?", "did.good": "Good. That is how it will be", allow: "Then look at this on the phone:",
  "help.alarm.ios.1": "Open the Settings of the iPhone, then Home Assistant (on newer versions it is under Apps), then Notifications.", "help.alarm.ios.2": "Switch on Allow Notifications.", "help.alarm.ios.3": "Switch on Critical Alerts. Only then does it ring when the phone is silent or in a Focus.", "help.alarm.ios.4": "Then test the alarm again.",
  "help.alarm.android.1": "Open the settings of the phone, then Apps, Home Assistant, Notifications, and allow them.", "help.alarm.android.2": "Turn up the volume for alarms: the alarm uses that one and not the volume for ringing.", "help.alarm.android.3": "In Do Not Disturb, allow alarms.", "help.alarm.android.4": "Switch off battery optimization for the Home Assistant app, then test the alarm again.",
  "help.card.ios.1": "The live display needs iOS 17.2 or newer.", "help.card.ios.2": "Open the Settings of the iPhone, then Home Assistant (on newer versions it is under Apps), and switch on Live Activities.", "help.card.ios.3": "When it comes for the first time, the app asks once whether it may show it. Accept that, then test it again.",
  "help.card.android.1": "The live display on the lock screen needs Android 16 or newer. On older phones it is an ordinary notification.", "help.card.android.2": "Open the settings of the phone, then Apps, Home Assistant, Notifications, and allow them, also on the lock screen.", "help.card.android.3": "Then test the live display again.",

  // ---- reach ----
  "reach.title": "Reach", "reach.sub": "How well each thermometer is heard", "kind_of.adapter": "Bluetooth adapter", "kind_of.proxy": "Bluetooth proxy", "receiver.off": "It is not listening", hears_not: "Does not hear it", source: "Source in use",
  "reach.how": "All your Bluetooth devices listen at the same time: every receiver and every base station. For each thermometer the strongest one is chosen as its source. If that one drops out, the others carry on.",
  "stations.sub": { one: "{n} base station", other: "{n} base stations" }, "stations.near": "Base stations nearby", "kind_of.station": "Base station",
  better: "If it is not heard well", foil: "Keep the end free", "foil.text": "Food can be wrapped in foil, but the end of the probe has to stay outside. So says the maker, because foil holds the signal back.", "foil.link": "Questions and answers of Chef iQ",
  "proxy.title": "Put a receiver near the oven", proxy: "A Bluetooth proxy is a small device with ESPHome that stands in the kitchen, hears the thermometers and passes everything on to Home Assistant over the network.", "proxy.link": "Bluetooth proxies at esphome.io",

  // ---- settings ----
  "settings.title": "Settings", "settings.sub": "Title, side bar and guides", title: "Title of the page", "title.why": "This is its name in the side bar.", sidebar: "Show it in the side bar", "sidebar.why": "Without this it still opens from notifications and from its dashboard card",
  guides: "Guides", "guide.install": "Installing", "guide.thermometers": "Thermometers", "guide.cooking": "Cooking", "guide.phones": "Phones and alarms", "guide.card": "The card for dashboards", "guide.automations": "Automations", "guide.reach": "Reach", "guide.troubleshooting": "If something does not work",
  in_ha: "In Home Assistant", "in_ha.sub": "Devices, entities and diagnostics", version: "Version {version}", unofficial: "This is not made by Chef iQ.",

  // ---- the first run ----
  "tour.step": "Step {n} of {of}", later: "Not now", "tour.next": "Next", "tour.begin": "Start cooking", "tour.no_phone": "Go on without a phone", "tour.no_station": "Go on without one", "tour.station": "Do you have a base station?", "tour.station.text": "You can pair it now, later, or not at all.",
  "tour.receiver": "Home Assistant has to hear your thermometer", "tour.receiver.text": "Your thermometer sends its temperatures over Bluetooth, and a receiver of Home Assistant has to be near enough to listen.", "tour.receiver.more": "The nearer one of them is to the oven, the better. More can be added at any time.",
  "tour.thermometer": "Add your thermometer", "tour.thermometer.text": "If you have several, add them one by one.", "tour.alarms": "Who shall be told?", "tour.alarms.text": "A phone with the Home Assistant app can ring when the food is ready, and show how it is doing.",
  "tour.done": "That is all", "tour.done.text": "Put the thermometer in the food. It shows up here by itself, and you start with a tap: choose what you are cooking, or take Quick cook.",

  // ---- the card for dashboards ----
  "card.nothing": "Nothing is cooking", "card.idle": "Not in use", "card.gone": "This thermometer is no longer there", "card.open": "{what} Open the page.", "card.unnamed": "Tap to start a cook", "card.probes": "Thermometers", "card.probes.help": "Without a choice the card shows every one that is in use.", "card.title": "Title",

  // ---- refusals of the server, by their code ----
  "error.unauthorized": "Only an administrator can do that", "error.not_loaded": "Cook is not running. Nothing was changed", "error.no_probe": "This thermometer is no longer there", "error.busy": "Something is on this thermometer already", "error.no_target": "The target has to be between 60 and 212 °F, or 16 and 100 °C", "error.no_food": "There is no such food", "error.over": "This cook is already over", "error.changed": "Somebody changed it since",
  "error.too_late": "It is too late to take that back", "error.number_missing": "The thermometer did not say its number yet. Wait a moment, or choose one", "error.number_taken": "Another thermometer has this number already", "error.known": "This thermometer was added already", "error.no_address": "This is not the address of a thermometer", "error.no_station": "This base station is no longer there", "error.no_phone": "This phone is no longer there",
  "error.not_sent": "The message did not go out. The phone is gone, or its app is not connected", "error.invalid_format": "Home Assistant did not understand that. Load this page again",
};
