# Build and test

There's nothing to compile. The integration is Python, the page is plain JavaScript modules, and what's in the repository is
what Home Assistant loads. This guide shows how to see the page without cooking, how to test, and how the pictures are made.

You need [uv](https://docs.astral.sh/uv/), which gets the right Python by itself, and [Node.js](https://nodejs.org) 24. For the
tests with Home Assistant you also need Docker, and for the pictures Google Chrome and the WebP tools (`brew install webp`, or
`apt install webp`).

## See the page without cooking

```bash
uv run --no-project --python 3.14 --with numpy --with aiohttp python dev/preview.py
```

Then open `http://localhost:8377/cook?at=60`, which is a roast 60 minutes into its cook. The food is simulated, and the rest is
the real page with the real logic behind it. It loads itself again when you save one of its files, and the keys in the corner
jump ahead in time.

The address decides what you see, and the head of [`dev/preview.py`](../../dev/preview.py) lists all of it. Some to begin with:

| Address | What |
|---|---|
| `/cook?at=127&oven=225&alert=125` | A roast that has reached its target |
| `/cook?at=125&oven=225&alert=125&out=30` | The same roast after 30 minutes of rest |
| `/cook?at=60&food=salmon&probes=3&units=C` | Three thermometers, in Celsius |
| `/cook?nobody=1` | The first run |
| `/cook/station?idle=1&press=4` | Pairing, where somebody presses the button after four seconds |
| `/cook?at=60&quiet=6` | A thermometer that isn't heard |
| `/card?at=60&probes=2&theme=dark` | The card |

## Run the tests

| Command | What it tests | It needs |
|---|---|---|
| `tests/unit/run.sh` | The logic of a cook, the forecast against simulated food, the packets, the texts | uv |
| `node --test tests/unit/*.mjs` | Numbers and texts of the page | Node.js |
| `tests/inside/run.sh` | The integration inside Home Assistant's own container, without a network | Docker |
| `tests/end-to-end/run.sh` | A whole Home Assistant with simulated thermometers and phones, and a browser that presses the buttons. Two of its files run side by side, so all of it takes about 8 minutes; a name behind it, such as `cooking`, runs one part. | Docker, Node.js, Chrome |

## Check how it looks

```bash
node dev/audit.mjs
```

This opens every screen of the page and the card in nine window sizes, from a small phone to a desktop, in English and German,
and scrolls through each of them. It reports text that is cut off, sticks out, lies under something or runs into other text, keys
that overlap or are too small for a finger, colors that are hard to read, and pages that move sideways. It needs Chrome and about
two minutes, and it should find nothing before a change goes out.

With names behind it, it only looks at the screens that begin with them, as in `node dev/audit.mjs cook-read station`. With
`--pictures=/tmp/look` it also saves each picture there, with a green frame around what it found. Go through them once after a
larger change, because a program doesn't notice when something is merely ugly.

## Try it in a Home Assistant of its own

```bash
dev/house/up --cooking
```

This starts a new Home Assistant in Docker at `http://127.0.0.1:8129`, with two simulated thermometers, two pretended phones,
and a roast and a steak on them. It prints where it wrote the password. Without `--cooking` nothing is set up yet, so you can go
through that yourself. `--taken` adds the thermometers without food, and `--german` and `--celsius` do what they say.
`dev/house/down` removes all of it.

The thermometers come from the integration `chefiq_simulator` in [`tests/simulator`](../../tests/simulator). It pretends to be a
Bluetooth receiver, so everything after the antenna is the real thing. Its actions put a thermometer into its dock, warm a tip,
take a receiver away, press the button of a base station, or let the clock run. Never install it in a Home Assistant that you
cook with.

## Where things are

| File | What |
|---|---|
| `kitchen.py` | What a cook is. No Home Assistant in it, so it can be tested alone. |
| `forecast.py` | The forecast and the rest. Only numpy. |
| `foods.py` | The foods and the marks on their scales |
| `radio.py`, `report.py`, `station.py`, `agent.py` | Listening to thermometers, reading what a base station says, staying connected to one, and pairing on Linux |
| `stove.py`, `store.py` | Holding it all together inside Home Assistant, and keeping it over a restart |
| `alerts.py`, `phones.py` | What the phones get |
| `commands.py` | [The messages of the page](interface.md) |
| `config_flow.py`, `probes.py`, `sensor.py`, `number.py`, `event.py`, `binary_sensor.py`, `actions.py`, `repairs.py` | What Home Assistant shows of it |
| `frontend/page.js`, `frontend/manage.js` | The page while you cook, and its lists and settings |
| `frontend/food.js`, `frontend/chart.js`, `frontend/card.js` | The picture of the food, the curves, the card |
| `frontend/locales/` | The languages of the page |

To add a language, copy `frontend/locales/en.js` and `translations/en.json`, translate them, and run the unit tests. What a
language lacks is shown in English.

## The photographs of the food

They are renderings. Blender takes a piece of food apart into light, gloss and depth, and the page colors it by temperature.
[`render/README.md`](../../render/README.md) has the commands and shows how to add a food. The finished files are in
`frontend/img`, so you only need Blender if you change one.

## Take the pictures of the guides again

```bash
node dev/pictures.mjs
node dev/moving.mjs
node dev/screenshots.mjs
```

The first takes the still pictures of the page and the card from the preview. With names
behind it, it only takes those, as in `node dev/pictures.mjs station card`. The second records the two moving ones. The third
starts the test house and takes the pictures inside Home Assistant, which takes about five minutes. All of them write to
`docs/images`. They show simulated food, invented names and invented addresses, and please keep it that way.

The icon of the integration is made from the two photographed probes with `uv run --with numpy --with pillow python render/icon.py`.
