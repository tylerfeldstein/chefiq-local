# Chef iQ (local) for Home Assistant

<a href="https://tylerfeldstein.us/?tip=1" target="_blank" rel="noopener"><img src="https://img.shields.io/badge/Donate-Bitcoin%20%C2%B7%20Lightning%20%C2%B7%20Ethereum%20%C2%B7%20Zcash%20%C2%B7%20Monero-f7931a?logo=bitcoin&amp;logoColor=white" alt="Donate with Bitcoin, Lightning, Ethereum, Zcash or Monero"></a>
<a href="https://buymeacoffee.com/tylerfeldstein" target="_blank" rel="noopener"><img src="https://img.shields.io/badge/Buy%20me%20a-coffee-ffdd00?logo=buymeacoffee&amp;logoColor=black" alt="Buy me a coffee"></a>
[![Hire me](https://img.shields.io/badge/hire-me-0a7ea4)](https://tylerfeldstein.us)

Follow what you cook with wireless Chef iQ thermometers in Home Assistant, without an account and without the maker's cloud. The
thermometers say their temperatures aloud over Bluetooth, your Home Assistant listens, and a page made for the kitchen shows how
far the food is, when it will be ready, and how much warmer it still gets on the board.

<p align="center">
  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="docs/images/cook-still.webp">
    <img src="docs/images/cook-moving.webp" width="820" alt="The page Cook on a tablet, sped up. A beef roast warms from 41 to 125 degrees while its picture turns from red to pink and four curves rise beside it. The top of the page turns red and says Take it out. Then the roast rests, and its middle rises by another 20 degrees.">
  </picture>
</p>

The food in the picture is simulated. The page is the real one.

## What you get

### A page you can read from across the kitchen

One number is large: the middle of the food, which is the coldest of the four sensors in the needle and not always the one at
the tip. Below it stand the time that is left, the temperature you want, and a cut through your food with each sensor where it
sits. The picture takes its color from the temperatures, so you see how far the pink has gone. **Large numbers** fills the whole
screen for a tablet on the wall. [Cooking](docs/cooking.md) goes through a whole roast.

You don't have to start anything. When a probe goes into the heat, the page notes the moment and records the cook, and you say
what it is whenever you like. If you only want the data, **Quick cook** takes one tap and asks for no food, no target and no notes.

<p align="center">
  <img src="docs/images/cook/heating.webp" width="260" alt="The page on a phone. The roast is at 105 degrees, 25 minutes before its target of 125. Below that stands when to take it out, when it is ready to eat, and that it is expected to rise to between 141 and 151 degrees after resting.">
  <img src="docs/images/cook/reached.webp" width="260" alt="The same roast at 126 degrees. The top of the page is red and says Take it out, with a large white button, It is out.">
  <img src="docs/images/cook/resting.webp" width="260" alt="The roast after 30 minutes of rest. It is at 143 degrees, 18 more than when it came out, and still rising.">
</p>

### A time that is worked out, with how sure it is

Heat takes its time to reach the middle, so a line drawn through the last few readings is badly wrong for most of a cook. This
works out how heat travels through your piece of food, from all four sensors and the air around it, and says a range that gets
narrower as the end comes closer. It does the same for the rest, because a roast that comes out at 125 °F may well end up at
140. So you choose how hot it should be after resting, and it rings that much earlier. [How it works](docs/how-it-works.md) has the
formulas and how far off it was.

### Phones that ring, even when they are silent

You choose which phones are told. At the target, an iPhone rings through silence and Focus, and an Android phone uses the volume
of its alarm clock. While food cooks, the lock screen shows its temperature and the time that is left. The page can test all of
this before you need it, which [Phones and alarms](docs/phones.md) explains.

### A card for your dashboard

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/card/dark.webp">
    <img src="docs/images/card/light.webp" width="430" alt="The card with two thermometers. The beef roast is at 105 degrees with 25 minutes left, and the row of the chicken is red, because it has reached 179 degrees and has to come out.">
  </picture>
</p>

It takes the colors of your theme and opens the page when you tap it. [The card](docs/card.md) shows how to add one.

### Everything for your automations

Every thermometer is a device with its temperatures, its battery, the food on it, the time it will be ready, and an event for
each moment that matters. You could turn the kitchen light red when the steak is done, and there is a blueprint for that.
[Automations](docs/automations.md) has examples to copy.

### Your base station, if you have one

A closed oven holds back most of what a thermometer says. The iQ Sense stands beside the oven and extends the range: Home
Assistant [pairs with it](docs/base-station.md) over Bluetooth and hears your thermometers through it. Keep it switched on and
connected while you cook. It also knows when a thermometer lies in its dock. Everything works without one too.

All your Bluetooth devices listen at the same time, and the strongest one is the source of a thermometer. If it drops out, the
others carry on, so you can [carry a thermometer from room to room](docs/reach.md#carry-it-from-room-to-room).

<p align="center">
  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="docs/images/pair-still.webp">
    <img src="docs/images/pair-moving.webp" width="320" alt="Pairing a base station. The page asks for two presses of its power button and counts down from two minutes, then says Pairing, and then that iQ Sense 100 is paired.">
  </picture>
</p>

## Set it up

You need Home Assistant 2026.12 or later, and something in it that hears Bluetooth: an adapter in the computer it runs on, or a
[Bluetooth proxy](docs/reach.md) in the kitchen.

1. Open this repository in the Marketplace of Home Assistant, and select **Install**. The setup opens by itself.

   [![Open Chef iQ (local) in the Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=tylerfeldstein&repository=chefiq-local&category=integration)

2. Take a thermometer out of its dock and let the setup look for it. More of them show up under **Settings > Devices & services**.
3. Open **Cook** in the sidebar and put the probe in the food.

**[Install Chef iQ (local)](docs/install.md)** shows every step, also without the Marketplace.

## Does it work with my thermometer?

| Device | What it says | Tested |
|---|---|---|
| Chef iQ CQ60, protocol 5 | Middle, air, four sensors, battery | Two real ones, found, added and read by this integration |
| Older ones, protocol 4 | Three sensors, air, battery | Only with packets built after the description in [chefiq-ble](https://github.com/Invader444/chefiq-ble) |
| Older ones, protocols 2 and 3 | One sensor, air, battery | The same |
| Base station iQ Sense, firmware 4.2.3 | What its thermometers say, their battery, and whether they are docked | One real one, paired through **Settings** with the adapter of a computer |

If yours isn't in the list, or isn't understood, [tell me about
it](https://github.com/tylerfeldstein/chefiq-local/issues/new/choose): a diagnostics file is enough to add it.

## Guides

| Guide | What it's for |
|---|---|
| [Install Chef iQ (local)](docs/install.md) | With the Marketplace or by hand, the first run, updates |
| [Thermometers](docs/thermometers.md) | Adding them, telling them apart, names, numbers and colors |
| [The base station](docs/base-station.md) | Pairing an iQ Sense, and what the maker's app can still do |
| [Cooking](docs/cooking.md) | From the raw roast to the rest, and what you cooked before |
| [Phones and alarms](docs/phones.md) | An alarm that rings through silence, and the card on the lock screen |
| [The card](docs/card.md) | Putting it on a dashboard |
| [Automations](docs/automations.md) | Entities, events, actions, a blueprint |
| [Reach](docs/reach.md) | When a thermometer isn't heard well |
| [Troubleshooting](docs/troubleshooting.md) | When something doesn't work |

[All guides](docs/README.md) has the rest, including the list of every entity and limit.

## How it works

A Chef iQ thermometer sends its temperatures about once a second to anybody who listens, and it accepts no connection. So Home
Assistant doesn't pair with it and takes nothing away from the maker's app, which can be used side by side. The integration
keeps a reading every 15 seconds, works out the forecast on your own computer, and stores your cooks in Home Assistant. It has
no server and no account, and the only messages that leave your house are the ones to your phones, which take the usual way of
the Home Assistant app.

[How it works](docs/how-it-works.md) explains it from the first packet to the end of the rest.

## Repository

| Path | What |
|---|---|
| `custom_components/chefiq_local/` | The integration |
| `custom_components/chefiq_local/kitchen.py` | What a cook is: when it begins, is almost ready, reaches its target, rests and ends |
| `custom_components/chefiq_local/forecast.py` | When the food will be done, and how far it rises afterwards |
| `custom_components/chefiq_local/frontend/` | The page, the card, the photographs and the languages |
| `docs/` | The guides above; `docs/developers/` has the protocol, the messages of the page, and how to work on the code |
| `examples/` | Automations, a dashboard, and the blueprint |
| `render/` | The studio in Blender that the photographs of the food come from |
| `tests/` | `unit/` (`tests/unit/run.sh`), `inside/` (in Home Assistant's own container), `end-to-end/` (a whole Home Assistant and a browser), and the `simulator/` they share |
| `dev/` | `preview.py` shows the page with simulated food, `house/` starts a Home Assistant to try things in, `pictures.mjs`, `screenshots.mjs` and `moving.mjs` take the pictures of the guides |

## Contributing

Problems, files from other thermometers, translations and code are all welcome. [Contributing](CONTRIBUTING.md) shows how, and
everybody who takes part follows the [Code of Conduct](CODE_OF_CONDUCT.md). [Accessibility](ACCESSIBILITY.md) says what there is for
screen readers, keyboards and tired eyes. If you've found a security problem, please [report it privately](SECURITY.md) and not in an issue.

## Donate

It's free, and it stays that way. My bank account is open source too: anyone can look, and there's not much to see. If this saved your roast, toss a few sats my way. It keeps me fed, and it keeps me tinkering until someone hires me.

Better yet, hire me. My thermometer has been in better places than I have: it gets the inside view of every roast, and I get the end piece. I taught it to talk to Home Assistant for fun, so imagine what I'd do for a salary: [tylerfeldstein.us](https://tylerfeldstein.us).

<table>
  <tbody>
  <tr>
    <td align="center" width="33%">
      <a href="https://tylerfeldstein.us/?tip=bitcoin"><picture>
        <source media="(prefers-reduced-motion: reduce)" srcset="https://raw.githubusercontent.com/tylerfeldstein/tylerfeldstein/main/images/donate/bitcoin.png">
        <img src="https://raw.githubusercontent.com/tylerfeldstein/tylerfeldstein/main/images/donate/bitcoin.webp" width="130" alt="A gold Bitcoin that turns">
      </picture></a><br>
      <a href="https://tylerfeldstein.us/?tip=bitcoin"><img src="https://raw.githubusercontent.com/tylerfeldstein/tylerfeldstein/main/images/donate/bitcoin-button.png" width="130" alt="Donate Bitcoin"></a><br>
      <sub>On-chain</sub>
    </td>
    <td align="center" width="33%">
      <a href="https://tylerfeldstein.us/?tip=lightning"><picture>
        <source media="(prefers-reduced-motion: reduce)" srcset="https://raw.githubusercontent.com/tylerfeldstein/tylerfeldstein/main/images/donate/lightning.png">
        <img src="https://raw.githubusercontent.com/tylerfeldstein/tylerfeldstein/main/images/donate/lightning.webp" width="130" alt="A violet and gold Lightning coin that turns">
      </picture></a><br>
      <a href="https://tylerfeldstein.us/?tip=lightning"><img src="https://raw.githubusercontent.com/tylerfeldstein/tylerfeldstein/main/images/donate/lightning-button.png" width="130" alt="Donate Lightning"></a><br>
      <sub>Instant</sub>
    </td>
    <td align="center" width="33%">
      <a href="https://tylerfeldstein.us/?tip=ethereum"><picture>
        <source media="(prefers-reduced-motion: reduce)" srcset="https://raw.githubusercontent.com/tylerfeldstein/tylerfeldstein/main/images/donate/ethereum.png">
        <img src="https://raw.githubusercontent.com/tylerfeldstein/tylerfeldstein/main/images/donate/ethereum.webp" width="130" alt="A blue and silver Ethereum coin that turns">
      </picture></a><br>
      <a href="https://tylerfeldstein.us/?tip=ethereum"><img src="https://raw.githubusercontent.com/tylerfeldstein/tylerfeldstein/main/images/donate/ethereum-button.png" width="130" alt="Donate Ethereum"></a><br>
      <sub>On-chain</sub>
    </td>
  </tr>
  </tbody>
  <tbody>
  <tr>
    <td align="center" width="33%">
      <a href="https://tylerfeldstein.us/?tip=zcash"><picture>
        <source media="(prefers-reduced-motion: reduce)" srcset="https://raw.githubusercontent.com/tylerfeldstein/tylerfeldstein/main/images/donate/zcash.png">
        <img src="https://raw.githubusercontent.com/tylerfeldstein/tylerfeldstein/main/images/donate/zcash.webp" width="130" alt="A black and gold Zcash coin that turns">
      </picture></a><br>
      <a href="https://tylerfeldstein.us/?tip=zcash"><img src="https://raw.githubusercontent.com/tylerfeldstein/tylerfeldstein/main/images/donate/zcash-button.png" width="130" alt="Donate Zcash"></a><br>
      <sub>Shielded</sub>
    </td>
    <td align="center" width="33%">
      <a href="https://tylerfeldstein.us/?tip=monero"><picture>
        <source media="(prefers-reduced-motion: reduce)" srcset="https://raw.githubusercontent.com/tylerfeldstein/tylerfeldstein/main/images/donate/monero.png">
        <img src="https://raw.githubusercontent.com/tylerfeldstein/tylerfeldstein/main/images/donate/monero.webp" width="130" alt="A copper and silver Monero coin that turns">
      </picture></a><br>
      <a href="https://tylerfeldstein.us/?tip=monero"><img src="https://raw.githubusercontent.com/tylerfeldstein/tylerfeldstein/main/images/donate/monero-button.png" width="130" alt="Donate Monero"></a><br>
      <sub>Private</sub>
    </td>
    <td align="center" width="33%">
      <a href="https://buymeacoffee.com/tylerfeldstein"><picture>
        <source media="(prefers-reduced-motion: reduce)" srcset="https://raw.githubusercontent.com/tylerfeldstein/tylerfeldstein/main/images/donate/latte.png">
        <img src="https://raw.githubusercontent.com/tylerfeldstein/tylerfeldstein/main/images/donate/latte.webp" width="130" alt="A latte in a double-walled glass that turns">
      </picture></a><br>
      <a href="https://buymeacoffee.com/tylerfeldstein"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" width="130" alt="Buy me a coffee"></a><br>
      <sub>Card</sub>
    </td>
  </tr>
  <tr>
    <td align="center" colspan="3">Pick a coin to get its payment details and QR code.</td>
  </tr>
  </tbody>
</table>

## Credits and license

The packets of the thermometers are read by [chefiq-ble](https://github.com/Invader444/chefiq-ble) (MIT), which builds on
[ble_monitor](https://github.com/custom-components/ble_monitor). The typeface of the page is
[Commissioner](https://github.com/kosbarts/Commissioner), under the SIL Open Font License. [Home
Assistant](https://www.home-assistant.io) does the listening. The photographs of the food are rendered in
[Blender](https://www.blender.org) with the scripts in `render/`. Released under the MIT License ([LICENSE](LICENSE)).

This project isn't affiliated with or endorsed by Chef iQ. Chef iQ and iQ Sense are trademarks of their owner. Use it with your
own devices, at your own risk, and check the temperature of poultry and ground meat the way you always have.
