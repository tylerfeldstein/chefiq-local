# Troubleshooting

Find what you see:

- [Home Assistant doesn't find the thermometer](#home-assistant-doesnt-find-the-thermometer)
- [It says that there's no Bluetooth receiver](#it-says-that-theres-no-bluetooth-receiver)
- [The thermometer goes gray, or its curve has holes](#the-thermometer-goes-gray-or-its-curve-has-holes)
- [The wrong thermometer has the food](#the-wrong-thermometer-has-the-food)
- [Another number or color than on the thermometer](#another-number-or-color-than-on-the-thermometer)
- [Pairing a base station fails](#pairing-a-base-station-fails)
- [A paired base station doesn't connect](#a-paired-base-station-doesnt-connect)
- [The phone doesn't ring](#the-phone-doesnt-ring)
- [There's no card on the lock screen](#theres-no-card-on-the-lock-screen)
- [The time is wrong, or there's none](#the-time-is-wrong-or-theres-none)
- [The temperature isn't what another thermometer says](#the-temperature-isnt-what-another-thermometer-says)
- [Cook isn't in the sidebar, or the page doesn't load](#cook-isnt-in-the-sidebar-or-the-page-doesnt-load)
- [The card says that it isn't known](#the-card-says-that-it-isnt-known)
- [A message under Repairs](#a-message-under-repairs)
- [Ask for help](#ask-for-help)

## Home Assistant doesn't find the thermometer

Open **Thermometers** on the page and select **Add a thermometer**. After a few seconds of silence it shows what to check, and
which receivers are listening right now.

1. Take it out of its dock. It's silent in there.
2. Charge it for a few minutes and take it out again.
3. Hold it within a few steps of the receiver. If it's found there, it's a matter of [reach](reach.md).
4. Take it off anything metal, and out of foil.

If none of that helps, look whether the Chef iQ app on your phone sees it. If the app does and Home Assistant doesn't while both
are next to it, the receiver of Home Assistant is the problem: **Settings > Devices & services > Bluetooth** should list other
devices as well.

If it's another model, or one with a newer firmware, please [open an
issue](https://github.com/tylerfeldstein/chefiq-local/issues/new/choose).

A thermometer that you had chosen to ignore isn't offered again under **Discovered**. You can still add it on the page.

## It says that there's no Bluetooth receiver

Either there's none, or the one you have doesn't scan. **Settings > Devices & services > Bluetooth** lists them.
[Reach](reach.md#put-a-receiver-near-the-oven) says which ones work. If Home Assistant runs in Docker, the container needs
access to the Bluetooth of the computer, which the [documentation of Home
Assistant](https://www.home-assistant.io/integrations/bluetooth/#requirements-for-linux-systems) explains.

A Shelly device only counts when its Bluetooth scanner is switched on in its options.

## The thermometer goes gray, or its curve has holes

It isn't heard. The page never shows an old temperature as if it were new, so it turns gray after three minutes.
[Reach](reach.md) shows which receiver hears it how well.

If it happens as soon as you close the oven door, a receiver in the kitchen helps, or a [base station](base-station.md). If it
happens after hours, look at the battery.

The cook goes on in the meantime. When the thermometer is back, the forecast works with what it has.

## The wrong thermometer has the food

Tap the name of the food at the top, and select **Nothing. Stop this cook**. Then say on the other one what it is. Its curve is
there from the beginning, because every thermometer on the list is recorded, also when nobody has said what it is on.

To see which one is which, [warm the tip in your hand](thermometers.md#find-out-which-one-is-which).

## Another number or color than on the thermometer

Tap it under **Thermometers** and change both. When you [add several](thermometers.md#change-the-name-the-number-or-the-color),
it's best to give each one the number that's printed on it.

## Pairing a base station fails

| What you see | What happened | Try this |
|---|---|---|
| **No base station is heard yet** | It's off, or a phone is connected to it, and then it's silent for everybody else | Switch it on, and close the Chef iQ app on every phone |
| **The two presses did not arrive** | Nobody pressed within two minutes, or the presses were too far apart | Select **Try again**, and press twice, one right after the other |
| **The base station refused** | It let Home Assistant connect, but not pair | Close the Chef iQ app on every phone and start again |
| **The connection broke off** | The signal is too weak | Carry the base station near a receiver, pair it there, and put it back |
| **No Bluetooth connection is free** | An adapter or a proxy can only hold a few connections at once | Disconnect another device, or add an adapter or a proxy |
| **This receiver cannot pair** | The receiver that hears it best can only listen, as Shelly devices do, or the version of ESPHome is too old | Use a Bluetooth adapter, or update the proxy |
| **This base station is paired already** | It's in the list and connected | Nothing is wrong. Look under **Thermometers**. |
| **That did not work** | Something else | Try it again, then look at the log under **Settings > System > Logs** |

The dialog in **Settings > Devices & services** says the same in slightly other words.

## A paired base station doesn't connect

1. Look whether it's switched on. It goes off by itself [after about 20
   minutes](base-station.md#look-whether-its-on-before-you-cook) when all thermometers are in their docks, and only its own
   power button switches it on again.
2. Look whether **Use it** is on in its details.
3. Close the Chef iQ app on every phone. While one is connected, the base station isn't announced to anybody else.
4. Carry it closer to a receiver for a minute.
5. If it was reset, or if the adapter it was paired with is gone, select [**Pair again**](base-station.md#pair-it-again).

Your thermometers go on working through your other receivers.

## The phone doesn't ring

Open **Phones** on the page, select **Test the alarm**, and answer **No**. It then lists what to check on this phone, and
[Phones and alarms](phones.md#test-the-alarm) has the same with pictures.

If the test rings and the roast didn't:

- Was the phone marked in the sheet of the target? The button on the page says **Target 125°**, and in the sheet you see who
  rings.
- Did the food reach the target by two readings in a row? If the thermometer was silent at that moment, nothing could ring. You
  would have got "no word from Probe 1" after ten minutes.
- Did you start it with the action `chefiq_local.start` and `phones: false`?

## There's no card on the lock screen

An iPhone needs iOS 17.2 and **Live Activities** for Home Assistant, and it asks once whether you want them. Android needs
version 16. Select **Test the card** and answer **No** to see the list for your phone.

On an iPhone a card is taken away by the system after several hours. The alarm comes anyway.

## The time is wrong, or there's none

- **Time follows soon.** It needs a few minutes of readings.
- **There's only a range.** The heat hasn't reached the middle yet, so one single time would be a guess.
- **The air is not hot enough.** With this oven the food won't get to its target. Turn it up, or choose a lower target.
- **It jumps.** You opened the door, turned the oven up, or the food stands still, as brisket does. The forecast assumes that
  the air stays as it was for the last 15 minutes.
- **It's off all the time.** Is the tip in the middle? If all four sensors aren't in the food, it has less to go on. [How it
  works](how-it-works.md#how-far-off-it-is) says how far off is normal.

If a forecast was badly off, I'd like to see it: [save the cook as a table](cooking.md#save-a-cook-as-a-table) and attach it to
an issue.

## The temperature isn't what another thermometer says

The page shows the coldest sensor in the food, and the Chef iQ app shows what the thermometer itself takes for the middle. They
are mostly the same. In the details of the thermometer you see both, the second one under **Middle, as the thermometer itself
sees it**.

A thermometer that you stick in somewhere else measures somewhere else: from the middle of a roast to its edge there can be 40
°F.

## Cook isn't in the sidebar, or the page doesn't load

- Load the page of your browser again. In the app, close it and open it once more.
- Was it hidden? **Settings > Devices & services > Chef iQ (local)**, the gear next to **Cook**, **Show it in the sidebar**.
- If the page says **Cook is not running**, look at the entry under **Settings > Devices & services**. It says what's wrong, and
  **Reload** is in its menu.
- After an update the page says that it was updated. Select **Load it again**.

## The card says that it isn't known

"Custom element doesn't exist: chefiq-card" means that your browser still has the page from before the installation. Load it
again. In the app on a phone, open its settings, **Companion app > Debugging**, and reset the frontend cache.

If the card says **This thermometer is no longer there**, the numbers in its option `probes` belong to a thermometer that was
removed or got another number.

## A message under Repairs

Home Assistant shows these under **Settings > Repairs**. Most go away by themselves when the cause is gone.

<img src="images/house/repair.webp" width="720" alt="Settings, Repairs, with the message Cook cannot hear your thermometers.">

| Message | What to do |
|---|---|
| **Cook cannot hear your thermometers** | No receiver is working. See [above](#it-says-that-theres-no-bluetooth-receiver). |
| **(name) is heard, but does not connect** | A base station was heard, but for 15 minutes it couldn't be connected. Press its power button if it has gone off meanwhile, and see [above](#a-paired-base-station-doesnt-connect). |
| **(name) says something that Cook does not understand** | For five minutes, a thermometer sent only packets that nobody knows, perhaps after an update of its firmware. Please [open an issue](https://github.com/tylerfeldstein/chefiq-local/issues/new/choose) with the diagnostics. That's how it gets fixed. |
| **The stored cooks could not be read** | The file was damaged or comes from a newer version. Cook started without it and put it aside. The message says where. |
| **(phone) no longer gets alerts from Cook** | Its app is signed out or takes no notifications. Open the app on it, or submit the message to take the phone off the list. |

## Ask for help

[Open an issue](https://github.com/tylerfeldstein/chefiq-local/issues/new/choose) and say what you did and what you saw. Two
things help a lot:

1. **The diagnostics.** **Settings > Devices & services > Chef iQ (local)**, the menu with three dots next to **Cook**,
   **Download diagnostics**. Do this while the problem is there. [Nothing private is in it](maintenance.md#privacy).
2. **The log**, if something failed: **Settings > System > Logs**, and search for `chefiq_local`. For more detail, choose
   **Enable debug logging** in the same menu as the diagnostics, wait until it happens again, and disable it. Look through that
   file before you send it, because a log can have names and addresses in it.
