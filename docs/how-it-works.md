# How it works

This follows a temperature from the tip of the needle to the time on the page. You don't need any of it to cook. The bytes are
in [the protocol](developers/protocol.md).

## Listening

A Chef iQ thermometer has five temperature sensors: four in the needle, from the tip upwards, and one in the end that stays in
the air. About once a second it sends what they say as a Bluetooth advertisement. That's the kind of message a device normally
uses to say that it exists. It's meant for everybody and nobody answers it. The thermometer refuses connections altogether.

Home Assistant collects these messages from all its Bluetooth adapters and proxies, and the integration picks out those with the
maker's number (1485) that look like a thermometer in every detail. The number alone wouldn't do, because some other devices put
a measurement where that number belongs. Then it takes the ones on your list and ignores the rest.

There are three kinds of messages. One has the temperatures, one the battery, and one the name. So a thermometer that was taken
out of its dock a moment ago shows its temperatures first, and its battery and number a few seconds later.

From the many readings the integration keeps one every 15 seconds, for up to 36 hours. This happens for every thermometer on
your list, whether you've said what it's on or not. That's why a cook that you name late still has its whole curve.

If you have a base station, it's connected all the time and reports what it hears about every three seconds. Those readings go
the same way as the others, and one that arrives twice counts once.

## The middle of the food

What matters is the coldest place in the food, because it's done last. With four sensors in a row you don't have to hit it with
the tip: the page takes the coldest one as the middle and shows which one that is.

A sensor that sticks out of a thin steak measures the air and not the food. The integration notices that by how closely it
follows the air, and leaves it out.

When a thermometer says that a sensor has no reading, the last value of the middle stands in for up to five minutes, but it
never sets off the alarm.

## The forecast

Heat needs time to get to the middle. At first the middle doesn't move at all, then it rises steadily, then it slows down,
because the closer it gets to the temperature of the air, the less pulls it up. A straight line through the last readings is
wrong for most of that, and wrong by hours at the beginning.

So the integration treats your food as a body with a temperature at every depth, and works out how the heat moves through it.
With $r$ from 0 in the middle to 1 at the surface:

$$\frac{\partial T}{\partial t} = \frac{1}{\tau}\left(\frac{\partial^2 T}{\partial r^2} + \frac{s}{r}\frac{\partial T}{\partial r}\right)$$

$$\left.\frac{\partial T}{\partial r}\right|_{r=1} = B\left(T_{air} - T - w\,e^{-t/d}\,(p(T) - 1500)\right)$$

The first line is how heat travels inside. The second is what the surface gets from the air, less what drying costs it, where
$p$ is the pressure of steam in pascal. A wet surface stays cool like sweating skin, and that's why a brisket stands still for
hours at 150 °F while the smoker is much hotter.

Nine numbers in this are unknown, because nobody knows your roast:

| Number | What it is |
|---|---|
| $\tau$ | How long heat needs to get through, which depends mostly on how thick the food is |
| $B$ | How well the air hands its heat over. A fan makes it larger. |
| $s$ | The shape: 0 for something flat, 1 for a roll, 2 for a ball |
| $w$, $d$ | How strongly the surface dries, and how long until it has |
| Two for the place of the probe | By how much it misses the middle, and how far its tip is beyond it |
| The distance between two sensors | Compared with the thickness |
| The air | By how much the air at the food is hotter than at the sensor |

They are found by trying. The equation is run with the air that was measured, its result is compared with all four sensors, and
the numbers are changed until both agree (Levenberg-Marquardt, from eight different beginnings). Early in a cook the readings
can't tell everything apart, so there it leans on what's usual, learned from 214 simulated cooks.

Many sets of numbers fit about equally well. 48 of them are run into the future, with the air as it was during the last 15
minutes. The middle one of their answers is the time you see. How far they are apart tells how sure it is, and that's the range:
it's made so that the food is ready within it eight times out of ten.

Towards the end this is mixed with the rate at which the middle is rising now, because then the present says more than any
theory. All of it runs on your own computer, again and again while you cook. A slow computer is asked less often.

### How far off it is

I compared it with two simpler ways on seven simulated cooks: roasts, a turkey, chicken and pork loin, one of them with an oven
that was opened twice. The simulation is a different and finer one than the forecast uses, with an oven that swings, a probe
that sits off center, and readings that get lost. This is how many minutes the time was off, as the median of the seven and in
the worst case:

| Part of the cook that was over | Straight line | Newton's law of cooling | This forecast | Width of its range |
|---|---|---|---|---|
| 40 % | 74, worst 86 | 106, worst 118 | 7, worst 14 | 36 min |
| 60 % | 4, worst 11 | 9, worst 11 | 2, worst 3 | 21 min |
| 80 % | 2, worst 5 | 1, worst 2 | under 1, worst 1 | 11 min |
| 95 % | 1, worst 1 | 1, worst 1 | under 1, worst 1 | 6 min |

The cooks took from 51 minutes to almost three hours, and all 28 ranges had the true time in them.

Simulated food is kinder than real food. I've compared the forecast with one real roast so far: 95 minutes before the end it was
off by 5 minutes, and 60 minutes before the end by 1. One roast proves little, and the table says more about the method than
about your oven.

What it can't know is that you'll turn the oven up in half an hour, or open the door. It then corrects itself within some
minutes.

## The rest

When the food comes out, the outside is much hotter than the middle, and that heat still moves inwards. So the middle goes on
rising on the board, and more so after a hot oven. The same equation says how far, now with the air of a room at 72 °F. Still
air takes heat away more slowly than an oven brings it, between a twentieth and two fifths as fast, and nobody knows where in
between your kitchen is. That's why the range is wide.

The page uses this twice. Before you decide on a target, it says where the food will probably end up. After it came out, the
range is worked out once more from the real moment.

I've compared this with one real rest as well. It said 120 to 129 °F, and it was 125.

The rest has done its work when the middle is 1 °F below its highest for about a minute. From then on the food only cools.

## When something happens by itself

The page is made for people with greasy hands, so it notices what it can:

- **Soon** and **Take it out** come from the forecast and from the temperature. Two readings in a row have to be at the target,
  so that one wrong one doesn't ring.
- If nobody pressed **It is out**, the page looks at the air. When it has been much cooler than before for three minutes, which
  is longer than a look into the oven, and the middle was close to its target, the moment is marked with a sentence that says
  so. You can take it back.
- A probe that was pulled out shows in the middle, which then falls by 8 °F within three minutes. Food can't cool that fast.
- An hour after the probe was pulled out, the cook is stored.

All limits are in the [reference](reference.md#when-something-happens-by-itself).

## The page

The page is served by your own Home Assistant and speaks with it over the same connection as every dashboard. All screens in the
house show the same thing at the same moment, and what one person presses, the others see.

The photos of the food are [rendered](../render/README.md) and not photographed. The studio takes the light, the shadows and the
gloss once, and the page adds the color: each spot of the cut gets the color that meat has at the temperature of its depth.
That's why the pink shrinks while you watch. Cooked meat doesn't turn red again when it cools, so the color follows the highest
temperature that each depth has had.
