# Automations

The page and the phones do what most people need. This guide is for everything else: a lamp that turns red, a speaker that calls
you, or a button that starts your usual roast.

Every thermometer is a device in Home Assistant, named the way it's named on the page. The examples here use one that's called
"Probe 1", so its entities begin with `probe_1`.

<img src="images/house/device.webp" width="720" alt="The device Probe 1 in Home Assistant, with the target, the sensors for the middle, the air, the food, the stage and the time it is ready, and the event Cook.">

## Use the blueprint

A blueprint is an automation with blanks. This one runs whatever you choose when food is almost ready, reaches its target, comes
out, is done resting, or when a thermometer is no longer heard.

1. Open **Settings > Automations & scenes > Blueprints** and select **Import blueprint**.
2. Enter this address:

   ```
   https://github.com/tylerfeldstein/chefiq-local/blob/main/examples/blueprints/when-food-is-ready.yaml
   ```

3. Select **Preview** and **Import blueprint**. It's in the list then, as **Chef iQ (local): do something while food cooks**.
4. Select it, choose the entity **Cook** of each thermometer, the moments, and what should happen.

In the actions you can write `{{ food }}`, `{{ temperature }}`, `{{ probe }}` and `{{ happened }}`. A message could be `{{ food
}} is at {{ temperature }}°`.

## Write one yourself

The entity **Cook** (`event.probe_1_cook`) is made for this. Its state is the moment when something happened last, and its
attributes say what:

| `event_type` | When |
|---|---|
| `soon` | Ten minutes before the end, or a few degrees before the target |
| `reached` | The target is reached, by two readings in a row |
| `out` | The food came out, because somebody said so or because the air went cold |
| `rested` | The middle has begun to cool, so the rest has done its work |
| `lost` | Not heard for ten minutes while food was cooking |

The other attributes are `food` (such as `beef-roast`), `probe` (its number) and `temperature`. Each of them happens once per
cook, except `lost`, which can come again after the thermometer was back.

This turns a lamp red when the food is ready, and white when it's out:

```yaml
alias: Light in the kitchen when the food is ready
triggers:
  - trigger: state
    entity_id: event.probe_1_cook
    not_from: unavailable
conditions:
  - condition: state
    entity_id: event.probe_1_cook
    attribute: event_type
    state: [reached, out]
actions:
  - action: light.turn_on
    target:
      entity_id: light.kitchen
    data:
      rgb_color: "{{ [229, 9, 20] if trigger.to_state.attributes.event_type == 'reached' else [255, 255, 255] }}"
```

The line `not_from: unavailable` matters. Without it the automation would also run when Home Assistant starts and remembers the
last event.

[`examples/automations.yaml`](../examples/automations.yaml) has more to copy: a speaker that says how long it takes, a warning
when the oven has gone cold, and a button that starts a roast.

## Start and steer a cook

There are five actions. They call a thermometer by its number, and temperatures are in the unit of your Home Assistant.

```yaml
action: chefiq_local.start
data:
  probe: 1
  food: beef-roast
  target: 125
```

| Action | What it does |
|---|---|
| `chefiq_local.start` | Says what is on a thermometer. The phones that were chosen on the page show it, unless you add `phones: false`. |
| `chefiq_local.set_target` | Changes the target. Without `target` it's taken away. |
| `chefiq_local.note` | Puts a mark on the curve, with `kind` and `text` |
| `chefiq_local.out` | Says that the food came out |
| `chefiq_local.finish` | Ends the cook and keeps it |

Three of them answer, if you give them a `response_variable`. `finish` for example says how long it took and how hot it got. All
fields are in the [reference](reference.md#actions).

The target is a number entity as well (`number.probe_1_target`), so a slider on a dashboard works too. It can only be changed
while something is cooking.

## Good to know

- The sensors for temperatures report every 15 seconds at most, which keeps the history of your Home Assistant small.
- When a thermometer isn't heard for three minutes, its temperatures become `unavailable`. **Food**, **Stage**, **Ready at**,
  **Highest while resting**, **Target** and **Cook** stay.
- **Ready at** is a time. For the minutes that are left, use `{{ (as_datetime(states('sensor.probe_1_ready_at')) -
  now()).total_seconds() // 60 }}`. It has no value while there's no estimate.
