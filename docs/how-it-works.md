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
hours at 150 °F while the smoker is much hotter. In the fast air of an air fryer the surface dries soon, so the food gets hot much
faster. Nothing with water in it gets above 212 °F.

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
the numbers are changed until both agree (Levenberg-Marquardt, from eight different beginnings). If all sensors said the same when
the food went in, the equation starts there, because that's the one moment when the heat at every depth is known.

Early in a cook the readings can't tell everything apart. There the numbers lean on physics that others have measured: meat
carries heat about equally well whatever it is (1.32 · 10⁻⁷ m²/s, 0.48 W/m·K), and an oven hands its heat over within narrow limits
(around 20 W/m²·K). So $\tau$, $B$ and the distance between the sensors all follow from the thickness, and the thickness begins with
what's common for the food you chose, or with what you said. The readings then correct all of it.

The air sensor lies in the cold that comes off the food, so in a hot oven it says less than the oven is set to, and it says more
as the surface gets warmer. The equation expects both. If you say what the oven is set to, that number takes the place of the reading.
It may be up to about 20 °F off without a second thought, and by more if the food says so. An open door still counts, because the
reading falls then.

Many sets of numbers fit about equally well. 48 of them are run into the future, with the air as it was lately. The middle one of
their answers is the time you see. Early in a cook the air still climbs, so only its last minutes count for what comes. How far they are apart tells how sure it is, and that's the range.

Towards the end this is mixed with the rate at which the middle is rising now, because then the present says more than any
theory. In brisket and pork shoulder the present counts for more throughout, only the last hours are compared, and the range is
wider, because nobody can say when a stall ends. All of it runs on your own computer, again and again while you cook. A slow
computer is asked less often.

### In a pan

The air says nothing about a pan. So the page also tries another explanation, in which the food is heated by something as hot as
a pan, and how hot is one more thing to find. Whichever of the two explains the readings clearly better is taken. In the rest only
one side was on the pan last, and that counts too. If you say that it is in a pan, or in an oven, only that
one is tried. On a grill both are.

### How far off it is

Nobody can promise a time for a piece of meat. Two studies that roasted the same cut in the same way measured a rise that
differs by 8 °F (Boyle 1968 and Funk 1965, strip loin). So the honest answer is a range that gets narrower as readings come in.

I check it with a simulated kitchen: 226 cooks of every food in the list, on low heat, in ovens and in air fryers, with surfaces that dry
out sooner or later, an air sensor that lags behind, and probes that miss the middle. It's another and finer model than the forecast uses. The kitchen itself is
checked against published measurements, with a likely size where the source names none. For example:

| Roast, and when it came out | Rise that was measured | Rise in the simulated kitchen: the middle one, and 8 of 10 |
|---|---|---|
| Strip loin, 300 °F oven, at 129 °F | 11 °F (Boyle), 18 °F (Funk) | 9 °F, 3 to 17 |
| Rib roast at 124 °F | 18 °F | 25 °F, 11 to 33 |
| Turkey breast at 165 °F | 11 °F | 8 °F, 3 to 16 |
| Pork loin, 425 °F oven | 15.5 °F | 19 °F, 7 to 27 |

This is what the forecast gets wrong there, as the median, in parts of the whole time or in degrees:

| What | Low heat | Oven | Air fryer |
|---|---|---|---|
| The time, when a quarter of the cook is over | 14 % of the cook | 10 % | 18 % |
| The time, when half is over | 6 % | 4 % | 5 % |
| The time, when 70 % is over | 2 % | 1 % | 2 % |
| The time, when 90 % is over | 0.5 % | 0.5 % | 0.3 % |
| The rise in the rest, said when 90 % is over | 0.3 °F | 1.5 °F | 3.4 °F |

In an air fryer the food rises by 16 °F there, as the median, and thick pieces by more than 25 °F. The forecast says too little of that
rather than too much. The true time was in the range 98 times out of 100 at half of the cook. The true rise was in its range, shortly
before the end, 97 times out of 100 on low heat, 96 in an oven, and 57 in an air fryer. In a pan
the time is off by 4 % at half, for those cooks where it can be said that early, and by 2 % later. There the rise is
in the range about 7 times out of 10 once it rests.

If you say what the oven is set to, the rise in an air fryer is off by 2.0 °F in place of 3.4 °F shortly before the end, and it's in
its range 93 times out of 100 in place of 59. The time at a quarter of the cook is off by 10 % there in place of 19 %. In an oven the
rise is off by 0.9 °F in place of 1.4 °F, and on low heat nothing changes. With a number that is 50 °F too high or too low, the rise in
an air fryer is still off by only 2.0 °F. These numbers come from 194 other simulated cooks.

Real cooks are harder. Recordings that other people have published, mostly of long smokes with a single sensor, show errors of
about 10 % of the time at half and at 70 % of the cook, and more before that, and in one of six moments no time could be named. Smokers go up and down, lids are opened and meat is wrapped,
and nothing measured before can foresee that. It corrects itself within some minutes.

## The rest

When the food comes out, the outside is much hotter than the middle, and that heat still moves inwards. So the middle goes on
rising on the board, and more so after a hot oven and in a big piece. The same equation says how far, now with the air of a room at
72 °F. How fast food loses heat there depends on foil, board and draft, between 3.5 and 13 W/m²·K, so all of that is tried.

The page uses this three times. If you choose a target for after the rest, it takes the expected rise away from it and rings that
much earlier, at most 30 °F. Before there is a forecast it takes what the same food did the last time, or what is usual: 10 °F for a
roast, 5 for a steak. While the food cooks, it says where it will probably end up. And after it came out, every new reading shows how
this piece really cools, so the range is worked out again and again until it has stopped rising.

The rest has done its work when the middle is 1 °F below its highest for about a minute. From then on the food only cools.

## When something happens by itself

The page is made for people with greasy hands, so it notices what it can:

- A cook starts when the air around the probe is above 120 °F for a minute and a half and the food stays cooler, or when the
  sensors rise fast and steadily as they do in a pan. A probe without food in it warms far too fast, and hot water at once, so
  neither counts.
- **Soon** and **Take it out** come from the forecast and from the temperature. Two readings in a row have to be at the target,
  so that one wrong one doesn't ring.
- If nobody pressed **It is out**, the page looks at the air. When it has been much cooler than before for three minutes, which
  is longer than a look into the oven, and the middle was close to its target, the moment is marked with a sentence that says
  so. What counts is when the air began to fall, not when it was noticed. You can take it back.
- A probe that was pulled out shows in the middle, which then falls by 8 °F within three minutes. Food can't cool that fast.
- Without a target, food that was cooked and has been in cool air for nine minutes is resting since it left the heat. If it gets
  hot around it again, the cook goes on.
- An hour after the probe was pulled out, the cook is stored.

All limits are in the [reference](reference.md#when-something-happens-by-itself).

## The page

The page is served by your own Home Assistant and speaks with it over the same connection as every dashboard. All screens in the
house show the same thing at the same moment, and what one person presses, the others see.

The photos of the food are [rendered](../render/README.md) and not photographed. The studio takes the light, the shadows and the
gloss once, and the page adds the color: each spot of the cut gets the color that meat has at the temperature of its depth.
That's why the pink shrinks while you watch. Cooked meat doesn't turn red again when it cools, so the color follows the highest
temperature that each depth has had. The outside goes through four stages, from raw to well browned, by how warm it has become.
