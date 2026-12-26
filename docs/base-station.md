# The base station

The iQ Sense is the dock with Wi-Fi that some Chef iQ thermometers come with. Home Assistant can pair with it over Bluetooth and
listen through it. You don't need one: everything in these guides works without it.

## What it's good for

- **It extends the range.** It stands beside the oven, and a thermometer in a closed oven is weak at the other end of the house. In my kitchen the base
  station heard the probes at -40 to -50 dBm, while a computer in another room got -78. So it passes on what your own receivers
  can't hear, as long as they hear the base station.
- **It knows what is in its dock.** Without it, a docked thermometer and one that's out of reach look the same.

For that it has to be switched on and connected to Home Assistant over Bluetooth while you cook.

It's a second way to hear a thermometer and never the only one. When both the base station and a receiver hear it, the newest
reading counts, and none is counted twice.

> [!NOTE]
> While Home Assistant is connected to the base station, it stops announcing itself over Bluetooth, so the Chef iQ app can't find
> it that way. I haven't tried what the app still shows over Wi-Fi in that time.

The base station also has Wi-Fi. On mine, all of the 41 network ports I tried were closed, and the only names it looked up were
servers of the maker and of Amazon. So Bluetooth is the only way in I've found that stays at home.

## Pair it

You need a Bluetooth adapter, or a Bluetooth proxy with a current version of ESPHome that lets others connect through it. I have
paired mine through the adapter of a computer. I haven't tried a proxy.

1. Close the Chef iQ app on every phone. A phone that is connected to the base station keeps everybody else out, and Home
   Assistant doesn't even see it.
2. Carry the base station near the Bluetooth receiver for a moment, if they are far apart. With a weak signal the pairing often
   breaks off.
3. On the page **Cook**, open **Thermometers** and select **Pair a base station**. It shows up after a few seconds:

   <img src="images/station/found.webp" width="320" alt="Pair a base station. iQ Sense 100 is nearby with a good signal and has a button Pair.">

4. Select **Pair**. The page now waits for two minutes for somebody to press the button:

   <picture>
     <source media="(prefers-reduced-motion: reduce)" srcset="images/pair-still.webp">
     <img src="images/pair-moving.webp" width="320" alt="Press the power button of the base station twice. A drawing shows a finger that presses twice, and below it a clock counts down. Then the page says Pairing, and that iQ Sense 100 is paired.">
   </picture>

5. Press the power button of the base station twice, one press right after the other. It then lets somebody new in for about a
   minute, and Home Assistant takes that minute by itself.
6. When it says that the base station is paired, you can put it back beside the oven:

   <img src="images/station/paired.webp" width="320" alt="iQ Sense 100 is paired. It extends the range of your thermometers now. Put it back beside the oven, and keep it switched on and connected while you cook.">

If it doesn't work, the page says why. The most frequent reason is that the two presses were too far apart:

<img src="images/station/no-window.webp" width="320" alt="The two presses did not arrive. Nobody pressed in time, or the presses were too far apart. Buttons Try again and Cancel.">

[Troubleshooting](troubleshooting.md#pairing-a-base-station-fails) goes through every one of these messages.

You can also pair without the page, in **Settings > Devices & services > Chef iQ (local)** with **Add base station**.

## See what it hears

The base station is now below your thermometers, with the signal of each one that it hears:

<img src="images/station/list.webp" width="320" alt="Base stations. Oven is connected and hears Probe 1 and Probe 2 with a strong signal.">

Thermometers that aren't on your list yet show up under **Add a thermometer**, also when only the base station hears them.

Tap it to give it a name or to look at its details:

<img src="images/station/change.webp" width="320" alt="The base station Oven is connected. Below are the switch Use it, its name, the signal of both probes, and how well Home Assistant hears it.">

Home Assistant keeps the connection for as long as it runs. If it breaks, for example because the base station was switched off,
it comes back by itself a little after the base station is heard again. The cook goes on meanwhile, with whatever your other
receivers hear.

## Look whether it's on before you cook

The base station switches itself off. On mine it happened 20 minutes after something had connected to it, even though that
connection was still there and thermometers were in use. Each new connection gives it another 20 minutes.

Home Assistant makes use of that. While a thermometer is out of its dock, it connects anew every 15 minutes, so the base station
should stay on until you're done. You don't see any of this, and **Connected** stays where it is. On my base station I measured
both: the 20 minutes, and that it stayed on past them after it was connected anew. That was done with another program that
connects the same way, because this integration has only met simulated ones.

When all thermometers are in their docks, Home Assistant leaves it alone, and it goes off after a while. Nothing can switch it
on from afar. So before the next cook, press its power button once if it's off. The page **Cook** reminds you as soon as a
thermometer is out of its dock and the base station isn't connected:

<img src="images/station/wanted.webp" width="320" alt="Oven is not connected. Press its power button once, so that it extends the range while you cook.">

After you switched it on it can take a quarter of a minute until it says **Connected**, and the reminder goes away.

## Let the maker's app have it

Switch **Use it** off. Home Assistant then disconnects, and the app can use the base station again. It stays paired, so
switching it on later doesn't need the button.

## Choose between several

You can pair more than one, for example one in the kitchen and one at the grill. Each has its own name and its own **Use it**,
and a thermometer is taken from whichever has the newest reading.

I only have one, so I haven't tried this with two.

## Pair it again

If the base station was reset, or if it was paired through an adapter that's gone, Home Assistant hears it but can't connect.
Tap it and select **Pair again**. It goes through the same steps and keeps its name.

<img src="images/station/lost.webp" width="320" alt="The base station Oven is not connected and was last heard 25 minutes ago. The page asks whether it is off, because it switches itself off after about 20 minutes when all thermometers are in their docks. There are buttons Pair again and Unpair this base station.">

## Unpair it

Tap it and select **Unpair this base station**. Home Assistant disconnects and forgets the key that they shared. Your
thermometers and past cooks stay.

<img src="images/station/unpair.webp" width="320" alt="Unpair Oven? Home Assistant disconnects from it and no longer hears thermometers through it. Buttons Keep it and Unpair.">

If it was paired through a proxy, the proxy can only forget the key while it's connected to the base station, so unpair it while
it's switched on and near.

## What the maker's app can still do

| | Home Assistant is connected | **Use it** is off |
|---|---|---|
| The app finds the base station over Bluetooth | No | Yes |
| The base station talks to the maker's cloud over Wi-Fi | Home Assistant doesn't touch that | The same |

Settings and updates of the base station are the business of the app. Home Assistant only asks it to pass on what it hears, and
changes nothing in it.
