# Thermometers

The page uses the thermometers on its list and ignores all others. This guide shows how to put one on the list, how to tell
several apart, and how to change them later. Only an administrator can do this. Everybody else in the house sees the food and
can say what it is, but the list stays as it is.

You find the list on the page **Cook**, in **Thermometers** at the very bottom:

<img src="images/thermometers/list.webp" width="320" alt="Thermometers. Probe 1 was last heard some days ago and has 64 percent battery, Probe 2 was not heard yet. Below are the buttons Add a thermometer and Pair a base station.">

## Why there is no pairing

A Chef iQ thermometer calls out its temperatures about once a second to anybody who is near, and it doesn't accept a connection.
So there's nothing to pair: adding one means that Home Assistant pays attention to it from now on. That's also why the maker's
app keeps working beside it, and why a thermometer can be on the list of two homes.

Only the [base station](base-station.md) is really paired.

## Add a thermometer

1. Take it out of its dock. In the dock it's silent.
2. Select **Add a thermometer**. After a few seconds it shows up with its number and the temperature of its tip.
3. Select **Add** next to it.

If it hasn't said its number yet, the button is **Which number?** instead. Wait a moment, because it says its name every seven
seconds or so, or choose the number that is printed on it.

When nothing shows up, the page tells you after a few seconds what to check, from the dock to foil around its end. It also says
which of your receivers are listening:

<img src="images/thermometers/nothing.webp" width="320" alt="Add a thermometer. Nothing is heard yet, with four questions: is it out of the dock, is it charged, is it near enough, is its end free. Listening now: Kitchen.">

## Find out which one is which

With several on the table, hold the tip of one between your fingers. Its line rises on the page, and as soon as it is about 3 °F
warmer than before, it's framed:

<img src="images/thermometers/add.webp" width="320" alt="Three thermometers are heard. Probe 2 is framed, its line rises, and it says that it is some degrees warmer.">

This works without looking at the numbers, which is handy when the print has worn off.

## Change the name, the number or the color

Tap a thermometer on the list:

<img src="images/thermometers/change.webp" width="320" alt="Probe 1 with its name, the numbers 1 to 9 of which 2 is taken, nine colors and one of your own, and details such as the signal at each receiver and the battery.">

- **Name** can have up to 40 characters. If you leave it empty, it's called "Probe" and its number, and follows the number when
  you change it.
- **Number** goes from 1 to 9, and each one can be used once. Give it the number that is printed on the thermometer. Phones show
  it as the icon of their card, and automations call the thermometer by it.
- **Color** is how it's drawn on the page and on the phones. Each number brings one along (1 is black, 2 is yellow), but if
  yours looks different, take the color it really has. The plus opens the choice of any other color.

Below that, **Details** says which receivers hear it and how well, what it thinks the middle is, how warm its electronics are,
its model and protocol, and its Bluetooth address.

The same can be done without the page, under **Settings > Devices & services > Chef iQ (local)**. The gear next to a thermometer
changes it, and **Add thermometer** is at the top:

<img src="images/house/integration.webp" width="720" alt="The integration Chef iQ (local) in Home Assistant, with the buttons Add thermometer and Add base station. Below is the entry Cook with Probe 1 in it, each with a gear and a menu.">

## Remove a thermometer

Tap it and select **Remove this thermometer**. If food is on it, that cook ends and is kept with the others. Its past cooks stay
in any case, and you can add it again at any time. Its entities in Home Assistant go away, so an automation that uses them stops
working until it's back.

<img src="images/thermometers/remove.webp" width="320" alt="Remove Probe 1? Its past cooks stay. You can add it again at any time. Buttons Keep it and Remove.">

## The dock and the battery

The dock charges the thermometer. As soon as it's in there, it says nothing, so Home Assistant can't tell a docked thermometer
from one that's out of reach: it only knows when it last heard it. A [base station](base-station.md) does know, because the
thermometer lies in it. If you have paired one, the page says **In its dock**, and the battery goes on being shown while it
charges. That stays when the base station is off, until the thermometer is heard again. **Thermometers** says when it was last
seen there:

<img src="images/cook/put-away.webp" width="320" alt="Put a probe in the food. Both probes are listed below, in their docks, each with its battery.">

If you put it into its dock in the middle of a cook, the page asks what you want to do:

<img src="images/cook/docked.webp" width="320" alt="A beef roast whose thermometer was put into its dock. The page says In its dock, battery 100 percent, and asks to put it back into the food or say that it is out.">

The battery turns amber at 20 %. The entity **Battery** is there for a reminder of your own, see [Automations](automations.md).

## Foil

You can wrap food in foil. The end of the thermometer has to stay outside, because foil holds the signal back, and that's what
[the maker says](https://chefiq.com/pages/new-iq-sense-faq) too. It's the end with the handle: it holds the antenna and also
measures the air.
