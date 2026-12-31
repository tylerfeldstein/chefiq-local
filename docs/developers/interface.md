# The messages of the page

The page and the card talk to the integration over the websocket of Home Assistant. This describes every command and every
message, for people who change the page or want to build another one. Automations have [entities and actions](../reference.md)
instead.

It belongs to the version it comes with and can change with the next one.

Temperatures are °F with one decimal in every message, whatever the unit of the house is. Moments are Unix seconds. `null` means
that it isn't known.

## Files

| What | Where |
|---|---|
| The page | The element `chefiq-page` from `/chefiq_local/<fingerprint>/page.js`. Home Assistant sets `hass`, `narrow`, `route` and `panel`. |
| The card | The element `chefiq-card` from `card.js` in the same folder, which is loaded on every page of Home Assistant |

The fingerprint is worked out from the files when the integration is loaded, so a browser never keeps an old one.

## Subscriptions

`chefiq_local/subscribe` is for everybody and `chefiq_local/seek` for administrators. The result is `null`, and events follow.
Both stay valid when the integration is loaded again: `{type: "away"}` comes when it stops, and everything anew when it's back.

### subscribe

At once, and again whenever something was set, come `menu`, `past`, one `trail` for each thermometer, and `now`.

| Event | What is in it |
|---|---|
| `menu` | `foods: [{id, name, short, look, marks: [[name, °F]], span: [low, high], slow?}]`, `phones: [{key, name}]` (the chosen ones), `mine` (the chosen phone of this user), `units: "F"` or `"C"`, `manage` (may use the commands for administrators), `version`, `page` (its address without a slash), `title`, `sidebar`, `auto` (whether cooks start by themselves) |
| `past` | `past: [...]`, the newest first, see below |
| `trail` | `probe`, `rows: [[moment, air, tip 1, tip 2, tip 3, tip 4]]`: those of its cook, or of the last four hours. At most about 1200. |
| `reading` | `probe`, `row`: one new row, every 15 seconds |
| `now` | `time`, `probes: [...]`, `cooks: {<probe>: ...}`, `stations: [...]`. Every five seconds, and after everything that somebody presses. |

A thermometer in `now.probes`:

| Field | What |
|---|---|
| `key`, `number`, `name`, `color`, `model`, `protocol` | Who it is |
| `sensors`, `missing` | How many are in the food (4, 3 or 1), and which of them say "no reading" |
| `tips`, `air`, `core`, `middle`, `food`, `chip` | The four sensors, the air, the middle and which sensor it is, what the thermometer itself takes for the food, its electronics |
| `heard`, `quiet`, `docked`, `battery`, `signal`, `via` | When and how it was heard. `docked` is `null` if nobody knows. |
| `rate`, `began`, `seen` | Degrees in ten minutes, when it went into the food, and whether that was seen |
| `reach` | `[{name, signal, age, kind}]`, the best first. `kind` is `adapter`, `proxy` or `station`. |
| `address` | Only for administrators |

A cook in `now.cooks`:

| Field | What |
|---|---|
| `id`, `probe`, `food`, `by`, `began`, `entered` | What it is, who began it, and when |
| `stage` | `cooking`, `soon`, `reached` or `out` |
| `alert`, `phones` | The temperature at which it rings, and the phones that ring |
| `plate`, `rise` | The temperature wanted after resting, or `null` if `alert` was chosen itself. `rise` is how far the food is expected to go on rising once it is out. While it cooks, `alert` follows from the two. |
| `thick` | How thick it is in cm, if somebody said so, otherwise `null` |
| `method`, `heat` | How it is cooked now: `oven`, `air-fryer`, `smoker`, `grill`, `pan` or `else`, and how hot the air is there in °F. `null` if nobody said so. A cook in `past` has them too. |
| `auto`, `waits` | Whether it started by itself and nobody has said what it is, and whether it was named before it went into the heat |
| `out`, `pulled`, `peak`, `bare`, `by_itself` | When it came out, at what temperature, the highest since, since when the probe is out of the food, and whether nobody pressed it |
| `forecast` | `null`, or `{at, early, likely, late, rough, curve: [[moment, middle, low, high]], rest: {low, likely, high, after}}` |
| `rest` | The rise once it's out: `null`, `{}` if it couldn't be worked out, or `{low, likely, high, after}` |
| `said` | What the forecast said earlier: `[[moment, ready at]]` |
| `still`, `going` | Since when it stands still, or `null`. When the air falls and does not come back: `{since, was}`, the moment and the air before that, otherwise `null` |
| `spot`, `outside`, `stalled`, `seen`, `marks` | The sensor in the middle, sensors that stick out, whether it stands still, whether its beginning was seen, and the notes as `[{at, kind, text}]` |

A base station in `now.stations` has `key`, `name`, `use`, `connected`, `heard`, `signal`, `via`, `probes`, and `address` for
administrators.

A cook in `past` has `id`, `probe`, `number`, `name`, `color`, `food`, `by`, `began`, `out`, `ended`, `alert`, `pulled`, `peak`,
`spot`, `marks`, `rest`, `gaps: [[from, to]]`, `cut` (it ends because the thermometer fell silent), `seen`, `verdict`, `note`, `plate`, `aim` (what somebody wants the next time)
and `curve: [[second, air, tip 1, tip 2, tip 3, tip 4]]`.

### seek

| Event | What is in it |
|---|---|
| `radio` | `receivers: [{name, kind, active}]`, `problem`: `null`, `none` or `off`, `stations: [{address, key, name, pairing, signal, via, age}]`. At once and when it changes. |
| `heard` | `list: [{address, model, protocol, suggests: {number, name}, tips, air, signal, via, age, docked, key}]`. At most once a second. `suggests` is `null` until the thermometer has said its name, and `key` says that it was added already. |

## Commands

They are all called `chefiq_local/` and the name. A refusal is `{code, message}`, and the page translates the code.

For everybody. The answer is `{press: number}`, which `undo` takes for 60 seconds. It's `null` if there is nothing to take back.

| Command | Fields | Refusals |
|---|---|---|
| `start` | `probe`, `food`, `alert` or `plate`, `phones`, `thick` (cm, or `null`), `method`, `heat` (140 to 700 °F, or `null`). A cook that started by itself gets the food. | `no_probe`, `busy`, `no_food` |
| `change` | `probe`, and what changes of `food`, `alert` or `plate`, `phones`, `thick`, `method`, `heat` | `over`, `no_food` |
| `out`, `back`, `end` | `probe` | `over` |
| `undo` | `probe`, `press` | `changed`, `too_late` |
| `mark` | `probe`, `kind`, `text` | `over` |
| `unmark` | `probe`, `at` | `over` |
| `review` | `cook`, `verdict` (`null`, `under`, `right` or `over`), `note`, and if wanted `aim` and `food` | |
| `forget` | `cook` | |

For administrators:

| Command | Fields | Refusals |
|---|---|---|
| `probe/add` | `address`, `number`, `name`, `color` | `number_missing`, `number_taken`, `known`, `no_address` |
| `probe/change` | `probe`, `number`, `name`, `color` | `number_taken`, `no_probe` |
| `probe/remove` | `probe` | `no_probe` |
| `station/pair` | `address`. A subscription, see below. | |
| `station/change` | `station`, `name`, `use` | `no_station` |
| `station/remove` | `station` | `no_station` |
| `phones` | None. The answer is `phones: [{key, name, user, platform, chosen, gone}]`. | |
| `phones/choose` | `keys`: all that are chosen from now on | `no_phone` |
| `phones/test` | `key`, `kind` (`alarm` or `card`) | `not_sent` |
| `settings` | `title`, `sidebar`, `auto` | |

`not_loaded` can come from all of them, and `invalid_format` and `unauthorized` from Home Assistant itself.

`station/pair` sends events with `type: "pairing"` and a `step`: `waiting` with `left` in seconds, `connecting`, then `done`, or
`failed` with a `code`. The codes are `no_window`, `refused`, `too_weak`, `no_slot`, `cannot_pair` and `known`. Ending the
subscription stops it.
