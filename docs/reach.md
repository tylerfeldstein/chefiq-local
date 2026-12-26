# Reach

A thermometer has a very small transmitter, and an oven is a metal box. So reception is what goes wrong first. This guide shows
how to see how well each thermometer is heard, and what helps.

## See who hears what

On the page **Cook**, open **Reach** at the very bottom. For each receiver it lists how strong it hears your thermometers at
this moment:

<img src="images/reach/list.webp" width="320" alt="Reach. Above the list it says that all Bluetooth devices listen at the same time and the strongest is the source. The Bluetooth proxy Kitchen hears both probes with a good signal, -72 and -77 dBm. The Bluetooth adapter Home Assistant hears Probe 1 with a very weak signal, -91 dBm, and Probe 2 not at all. A base station is nearby.">

Put the thermometer where it will be later, close the oven door, and look at the numbers for a minute. They're negative, and
closer to zero is better:

| Signal | dBm | What to expect |
|---|---|---|
| Strong | -65 or better | Every reading arrives |
| Good | -65 to -78 | The same |
| Weak | -78 to -88 | Readings are missed now and then, which doesn't matter |
| Very weak | Below -88 | Gaps of minutes. Do something about it. |

One reading every 15 seconds is enough for the page, and the thermometer sends one every second. So a weak signal is fine as
long as it doesn't get worse.

## Carry it from room to room

You don't choose a receiver. Every Bluetooth adapter, every proxy and every paired base station listens at the same time, and
the page marks the strongest one as the **Source in use** of a thermometer. The others aren't switched off meanwhile: a reading counts
whoever delivers it. If you carry a thermometer from the kitchen to the office, the receiver there goes on where
the others stop, and the curve has no hole as long as one of them hears it. A receiver that you add to Home Assistant later joins
in by itself.

The source is the one with the strongest signal in the last 30 seconds. So after a walk the mark can lag behind a little, but
the readings don't.

## Keep the end free

The antenna is in the end of the thermometer that you hold. Food may be wrapped in foil, but that end has to stay outside, and
it shouldn't touch the wall of the oven or lie behind a pot. [The maker says the
same](https://chefiq.com/pages/new-iq-sense-faq).

## Put a receiver near the oven

If the computer that runs Home Assistant is far from the kitchen, this helps the most. A Bluetooth proxy is a small device that
stands in the kitchen, hears the thermometers, and passes everything on over your network.

- With [ESPHome](https://esphome.io/projects/?type=bluetooth) you turn a small ESP32 board into one from your browser. Home
  Assistant finds it afterwards.
- Many Shelly devices with Bluetooth can do it too. In Home Assistant, open the options of the device and set its Bluetooth
  scanner to **Active** or **Passive**.

Listening is all that thermometers need, so either is fine for them. For a base station the proxy has to allow connections,
which ESPHome does and Shelly doesn't.

I've seen an ESPHome proxy hear real thermometers, but I haven't tried a Shelly yet.

## Use a Bluetooth adapter

A Bluetooth adapter in the computer with Home Assistant is enough if the kitchen is next door. Put it on a short USB extension
cable, away from USB 3 ports and hard disks, because those disturb it. The [documentation of Home
Assistant](https://www.home-assistant.io/integrations/bluetooth/) lists adapters that work well.

## Use your base station

If you have an iQ Sense, it already stands beside the oven and extends the range of your thermometers. After it's
[paired](base-station.md) it appears in the list like any receiver. Keep it switched on and connected while you cook, because it
only passes on what it hears as long as the connection is there:

<img src="images/reach/station.webp" width="320" alt="Three receivers. The base station Oven hears both probes with a strong signal, -48 and -54 dBm, and is marked as their source, while the proxy in the kitchen gets -72 and -77.">

Its connection to Home Assistant needs a signal too. In the details of the base station, **Heard by Home Assistant** says how
good it is.

## When it's still not enough

Turn the food around, so that the end of the thermometer points somewhere else, and watch the numbers again. If gaps remain,
they aren't a disaster: the curve has a hole there, the forecast bridges it, and the alarm rings with the second reading above
your target.
