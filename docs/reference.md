# Entities, events, actions, and limits

This is a list to look things up in. [Automations](automations.md) shows how to use them.

## Devices

| Device | What it is |
|---|---|
| **Cook** | The integration itself. Its link opens the page. |
| One for each thermometer | Named as on the page, model CQ60 |
| One for each base station | Model iQ Sense |

## Entities of a thermometer

The names in the second column are those of a thermometer that is called "Probe 1". Temperatures are in the unit of your Home
Assistant.

| Name | Entity | What it says |
|---|---|---|
| Middle | `sensor.probe_1_middle` | The coldest sensor in the food |
| Air | `sensor.probe_1_air` | The air at the end of the thermometer |
| Sensor 1 (tip) to Sensor 4 | `sensor.probe_1_sensor_1_tip`, `sensor.probe_1_sensor_2` and so on | Each sensor in the needle. Disabled at first. |
| Food | `sensor.probe_1_food` | `nothing`, or one of the [foods](#foods) |
| Stage | `sensor.probe_1_stage` | `idle`, `cooking`, `soon`, `reached` or `out` |
| Ready at | `sensor.probe_1_ready_at` | The most likely time, to the minute. Unknown while there is no target or no estimate. |
| Highest while resting | `sensor.probe_1_highest_while_resting` | The highest temperature since it came out |
| Target | `number.probe_1_target` | Can be read and changed while something cooks, from 60 to 212 °F in steps of 1, or 16 to 100 °C in steps of 0.5 |
| Cook | `event.probe_1_cook` | What happened last, see [below](#the-event) |
| Battery | `sensor.probe_1_battery` | In percent. Through a base station also in the dock. |
| Heard | `binary_sensor.probe_1_heard` | Off when it was silent for three minutes |
| Last heard | `sensor.probe_1_last_heard` | Updated every ten minutes, and right when it falls silent |
| Signal | `sensor.probe_1_signal` | In dBm, at the receiver that hears it best. Disabled at first. |
| Electronics | `sensor.probe_1_electronics` | The temperature inside the thermometer. Disabled at first. |

To use one that's disabled, open the device, select it under the ones that aren't shown, and enable it in its settings.

Temperatures change every 15 seconds at most and the signal every minute. When the thermometer isn't heard for three minutes,
its temperatures, signal and battery become `unavailable`.

## Entities of a base station

| Name | What it says |
|---|---|
| Connected | Whether Home Assistant is connected to it |
| Signal | How well Home Assistant heard it last, in dBm. Disabled at first, and it stands still while it's connected. |

## The event

`event.<name>_cook` has these types: `soon`, `reached`, `out`, `rested`, `lost`. Their meaning is in
[Automations](automations.md#write-one-yourself). Attributes:

| Attribute | What |
|---|---|
| `event_type` | One of the types |
| `food` | One of the [foods](#foods) |
| `probe` | The number of the thermometer |
| `temperature` | The middle at that moment. For `out` the one it came out with, for `rested` the highest. |

## Actions

All of them are called `chefiq_local.` and the name. `probe` is the number of the thermometer, from 1 to 9.

| Action | Fields | Answer |
|---|---|---|
| `start` | `probe`, `food` (a quick cook if you leave it out), `target` (if you want one), `phones` (true if you leave it out) | `cook`, `began` |
| `set_target` | `probe`, `target` (without it the target is taken away) | |
| `note` | `probe`, `kind`: `turned`, `basted`, `wrapped`, `off_heat`, `on_heat`, `heat` or `other`, `text` of up to 60 characters | |
| `out` | `probe` | `temperature` |
| `finish` | `probe` | `remembered`, `food`, `cook`, `minutes`, `highest`, `came_out_at` |

`remembered` is false for a cook that was too short to be kept. An action that can't be done fails with a sentence that says
why, for example that something is on this thermometer already.

## Foods

| In automations | On the page | The scale goes from, to |
|---|---|---|
| `beef-roast` | Beef roast | 105, 170 °F |
| `steak` | Steak | 105, 170 °F |
| `brisket` | Brisket | 150, 212 °F |
| `ground` | Ground meat | 120, 175 °F |
| `turkey` | Turkey | 140, 195 °F |
| `chicken` | Chicken | 140, 195 °F |
| `pork-loin` | Pork loin | 125, 170 °F |
| `pulled-pork` | Pork shoulder | 150, 212 °F |
| `ham` | Ham | 110, 170 °F |
| `lamb` | Lamb | 105, 170 °F |
| `salmon` | Salmon | 100, 155 °F |
| `fish` | White fish | 110, 160 °F |
| `bread` | Bread | 170, 212 °F |
| `other` | Quick cook, without a food | 80, 212 °F |

The names on each scale are in [Cooking](cooking.md#the-temperatures-it-suggests).

## The card

| Option | What | Without it |
|---|---|---|
| `type` | `custom:chefiq-card` | |
| `title` | The line above the rows | No headline |
| `probes` | A list of numbers | Every thermometer that's in use |

## Limits

| What | Limit |
|---|---|
| Thermometers | 9, one for each number |
| Name of a thermometer or a base station, title of the page | 40 characters |
| Target | 60 to 212 °F, or 16 to 100 °C |
| Note during a cook | 60 characters |
| Note about how it was | 300 characters |
| Past cooks | 60, the oldest goes first |
| The shortest cook that's kept | 5 minutes |
| Undo | 10 seconds on the page |
| Forecast | From about 4 minutes on, up to 18 hours ahead |

## When something happens by itself

| What | When |
|---|---|
| A reading is kept | Every 15 seconds |
| A cook starts | The air was above 120 °F for 90 seconds and is 25 °F hotter than the food. Or a sensor rose by at least 12 °F to 100 °F or more within at least 150 seconds, by 1.5 °F a minute or faster |
| **Off the heat** and **Back in the heat** are noted | The air was much cooler for more than 5 minutes and is hot again |
| The cook goes on after it came out | The air was cool and is above 170 °F for 90 seconds, or 200 °F if somebody said that it's out. Or it's in a pan again |
| It rests, without a target | The food is at 110 °F or more, and the air was much cooler for 9 minutes and is below 120 °F. Not for brisket and pork shoulder |
| A thermometer counts as silent | After 3 minutes |
| Phones are told that it's silent | After 10 minutes, and with the alarm after 30 minutes for brisket and pork shoulder with a target |
| **Soon** | 10 minutes before the likely time if the food is within 25 °F of its target, or 4 °F before the target |
| **Take it out** | Two readings in a row at or above the target |
| The alarm rings again | 2, 5 and 10 minutes later, if nobody did anything and the air is still hot |
| The food is marked as out | The air has been much cooler for 3 minutes and the middle is at most 8 °F below its target, or the probe was pulled out |
| **Losing heat** | The air was more than 35 °F below its usual height for 10 minutes, and it goes on falling or is no longer 10 °F hotter than the food and its target |
| "Losing heat" as an alert | The same for 15 minutes, with air below 200 °F, for brisket and pork shoulder. It rings again after 2, 5 and 10 minutes, until the air rises by 15 °F or somebody does something |
| "Getting too hot" | For brisket and pork shoulder: for 10 minutes the air has been 60 °F above its usual height |
| "Not hot enough" as an alert | For brisket and pork shoulder: for 30 minutes the air has been no warmer than the target |
| **Wrapped**, or back in the heat after the target | For brisket and pork shoulder the target goes on to 203 °F, or to the next mark |
| "The heat is gone" | The air was much cooler for 9 minutes and is below 120 °F |
| The temperature to take it out at no longer goes up, if the target is meant after resting | 10 minutes before the likely time. It can still go down |
| "It has stopped rising" | The middle is 1 °F below its highest for about a minute |
| The probe counts as pulled out | The middle falls by 8 °F or more within 3 minutes |
| A cook ends | 1 hour after the probe was pulled out, 12 hours after the food came out, or 8 hours without a word |
| A base station is tried again | After 5 seconds, then with growing pauses of up to a minute |
| The connection to a base station is made anew, so that it stays on | Every 15 minutes while a thermometer is out of its dock |
