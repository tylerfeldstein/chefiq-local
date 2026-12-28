# Accessibility

The page of Chef iQ (local) should be usable by everybody in the kitchen, whether they read it across the room, press it with wet
fingers, move through it with a keyboard, or have it read to them. This page says what is there for that, where it falls short, and
how to tell me about something that is in your way.

The measure is [WCAG 2.2](https://www.w3.org/TR/WCAG22/), level AA.

## What is there

- **Reading.** The temperature that matters is the largest thing on the page, and **Large numbers** fills the whole screen with it.
  `dev/audit.mjs` measures the contrast of text on plain backgrounds: 4.5 to 1, or 3 to 1 for large text.
- **Color.** What the page asks of you, such as **Take it out**, is written there and not only shown in red. The sensors in the curves
  have numbers as well as colors.
- **Screen readers.** Buttons and panels have names, news is announced, and the curves have a table with their values.
- **Keyboard.** Buttons, the target and the curves can be reached and changed with keys, and a frame shows where you are.
- **Movement.** With reduced motion turned on in your system, the page stands still.
- **Hearing and noticing.** An alarm rings and also appears as a notification on the phones you choose, and
  [an automation](docs/automations.md) can turn on a light as well.
- **Language and units.** The page is in English and German, in Fahrenheit and Celsius.

It works in the browsers and phone apps that Home Assistant supports.

## Where it falls short

- The cut through the food shows by its color how far the heat has gone. The temperatures of the sensors are there as numbers, but the
  picture itself isn't described in words.
- The thermometers have no display and no sound of their own, so everything depends on the page, the card or a phone.
- The dialogs for adding a device are Home Assistant's own, so a barrier in them is best reported
  [there](https://github.com/home-assistant/frontend/issues).

## Tell me about a barrier

[Open an issue](https://github.com/tylerfeldstein/chefiq-local/issues/new/choose) and say what you wanted to do, where you got stuck,
and what you use, such as VoiceOver on an iPhone or a keyboard in Firefox. If you'd rather not write in public, use the Contact page of
[tylerfeldstein.us](https://tylerfeldstein.us). A barrier counts as a fault, like a wrong temperature does.
