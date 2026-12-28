# The photographs of the food

Blender takes the light once, the page adds the temperature. `frontend/food.js` colours every spot of the cut from the temperature at its depth: colour(T) x light + gloss. So one set of pictures shows every degree. Cooked meat never turns red again: the colour comes from the hottest each depth has been.

The outside has four pictures, and the page goes from one to the next: `raw`, `set` (closed by the heat, grey and wet), `cooked` (young and light brown) and `done` (the deep crust). It does not fade evenly: dark and high places brown first, in patches that grow together, as in an oven.

    # one render at a time on a Mac: two can crash Metal
    B=/Applications/Blender.app/Contents/MacOS/Blender
    $B -b --factory-startup -P render/render.py -- roast            # small and quick, to look at
    $B -b --factory-startup -P render/render.py -- roast final      # about 2.5 minutes
    $B -b --factory-startup -P render/render.py -- probes final     # both probes, and the photo of them on the board
    uv run --no-project --with numpy python render/pack.py /tmp/cook-render custom_components/chefiq_local/frontend/img roast probes

`only=base,set,light,gloss,done,shadow,mask` renders some pictures again, `out=folder` puts them elsewhere. `pack.py` needs ffmpeg and cwebp and all pictures of the food; without `final` it enlarges them. Look at the result with `dev/preview.py`, for example `/cook?at=60&food=beef-roast` (more in its head).

A quick cook has no food, so none is made up for it: `food.js` draws the probe alone, in the glow of what its sensors feel.

## Files

- `shapes.py`: noise, cells, outlines, and the plane of the cut as a picture (`Sheet`): muscles, the fat between them, bundles of fibres, marbling, and how deep each place lies for the heat. Only numpy.
- `studio.py`: camera, lights, board, needle, short names for shader nodes. The same for every food: do not move anything here, or all foods must be rendered again. The window lights only a part of the board (`lit`), so that the picture needs no vignette. After a change to the camera or the needle also `probes`. `lip()` is how the meat presses against the steel: the probe is cut out along it once for all foods.
- `body.py`: builds the food from its description and takes the pictures. `meat.py`: cut, crust, raw outside, juice, pepper and string for the descriptions.
- `strands.py`: meat that falls into strands when it is very hot, and the bark and the smoke ring, for brisket and shoulder.
- `bird.py`: breast of turkey and chicken: long fibres that fan out from a far point, skin raw and roasted, herbs. `fillet.py`: fish: `Leaves` are the cones of muscle whose borders show as arches in the cut and as chevrons on top (the same function draws both), which part when cooked.
- `bones.py`: a bone cut through by the knife (`sawn()` paints it into the maps of a cut, as `extra`), and scraped ribs that stand out of the food, for lamb and ham.
- `foods/<look>.py`: one food each. `probes.py`: the probes. `pack.py`: the files of the page.

## A new food

Copy `foods/steak.py` to `foods/<look>.py`; the name is `look` in `foods.py` of the integration. Lengths are centimetres. The needle is fixed: its point lies at x = -4.3, z = -0.2, it leaves the food at x = 4.2, z = 0.25. The board moves to the lowest point of the outline.

- `OUTLINE`: the cut from the front, about x = -7.9 to 4.2, so that the collar of the needle just shows. Flat below up to about x = 2, or it floats above the board; not the same on both sides. The lowest 0.55 mm are pressed flat (`SINK`). The needle should run through the middle of its height, and the left half be the thicker one, so that sensors 1 to 4 lie at falling depth (`pack.py` prints them; 4 should be 0.3 to 0.6).
- `BAND`: how far the heat reaches in; about half the thickness, larger gives a softer change. `DEEP`: length towards the back. `ROUND`: from which part of it the end closes. `UNEVEN`: how irregular the outline is.
- `FLAT = True`: a slice such as a steak, whose upper side runs level to the back. `STEEP` (below 1): the change from grey to red is narrow, as after a hot pan. `END`: how much shallower for the heat the end is where the needle comes out.
- `cut(sheet)`: returns `mask` (fat, extra, crust), `raw` and `cooked` (height, tone around 1, roughness), and if wanted `brown` (how much the browning of the crust reaches into the meat, 0 to 1), `drift` (where it cooks sooner, -1 to 1) and `shield` (where fat keeps the heat off, 0 to 1), each a picture of `sheet.shape` made from `sheet.X`, `sheet.Z` (places) and `sheet.out` (distance from the outline). `flesh()` does this for meat: `MUSCLES` are (x, z, direction of the grain in degrees, size, how much the grain lies in the picture), `SEAMS` between which of them the line of fat is thicker than elsewhere, `marble` and `fine` how much marbling, `bundle` how wide the bundles of fibres are, `crust` and `brown` how thick the crust is and how far the brown below it reaches, `kernels` lumps of fat with veins. Keep kernels and thick seams away from the point of the needle: they read as arrows. Draw fibres with the tone, hardly with the height: a knife leaves a flat face, and relief looks like leather; for bread or fish write your own. `extra` is a second material with its own colours, such as bone or skin: set `EXTRA` like `FAT`.
- `crust(x, y, z)`: how far the outside stands out. `side(state, Mat)`: its material, `raw` or `cooked`. Optional `rim(g, state, fat)`: the crust in the cut. `fresh()` and `crusted()` put fat above the height `cap` and left of `flank`. `wet(x, y)`: juice on the board (return zeros for none). Optional `dress(state, v, out, b)`: string, pepper and the like.
- `RELIEF` height of the cut, raw and cooked, `GLOW` how far light spreads inside, `MOIST` how uneven the wet film is, `SHINE` how bright it glints (glints are separate small places in `wetness()`), `AVERAGE` the colour of the cut as the board sees it, `done` when cooked through.
- Only if a food needs it: `dent` from `cut()`, a pair (raw, cooked) of maps with real hollows in cm, for bubbles and gaps that throw a shadow; `RINGS` (150) makes the mesh of the cut finer for them. `BULGE` (.17): how far the border of the cut lies back; pale even food wants less, or it shows a dark fold beside the needle. `SPARK` (1): how much the cut glints. `BROWNS` ([58, 112]): between these °F of the hottest sensor the outside turns from raw to browned. `YOUNG` (.8): how light the young crust is, from 0 (as dark as `done`) to 1. `SET`, two colours, and `SET_RED` (.80): what raw meat looks like once the heat has closed it; `set_(Mat)` instead draws it for a food that does not turn grey, such as poultry, fish or bread. `BEADS` (900): how many beads of juice stand on the cooked cut. `THROUGH` ([138, 160]): between these °F of the middle the board changes to that of the picture `done`; `late(x, y)`: juice on that board, `JUICE`: the colour of all juice. `LUMPS` (.45): how uneven the face of the cut is; pale food looks like clay with more than 0.4. `SEEP`: the colour of the juice along the steel (dark red if missing). `paint(x, y, z)`: maps for the material of the outside, read there with `g.attr(name)`.
- `LEAN`, `FAT`, `EXTRA`: [°F, colour] in rising order, at most 12, 6 and 6. `TURNS`: between these °F the raw surface becomes the cooked one. `LINE`: the °F whose old place is drawn while the food rests. `STILL`: °F of the tile. `QUALITY`: of the WebP, 88 if missing; keep a food below 350 KB.

## The format

`img/<look>.webp` is one sheet, 1600 px wide, with all pictures one below the other; `img/<look>-small.webp` a finished tile, also used without WebGL; `black.webp` and `yellow.webp` the probes, cut out, and below that in grey how much of the cut the steel mirrors, which the page gives the colour of the meat at that moment; `idle.webp` both on the board. `img/foods.js` is written by `pack.py`:

- `NEEDLE`: places of the four sensors and of the sensor for the air, as fractions of the picture. `EXPOSURE`: the light of the film curve, `DRIFT`: °F by which places cook sooner or later. `pack.py` and `food.js` share the film (`tone()` and `film()`) the browning (`BROWN`), the dryness (`damp()`: the cut is wettest at about 128 °F and dries from 140 °F on) and the fade into the page (`window()` and `seen`): change both.
- `FOODS[look].at[part]` = [x, y, width, height in the sheet, x, y in the picture, scale].
  All places are those of a picture of 1200 x 640. `cooked` (1.33 times as large) and `raw`: the finished photo with browned and raw outside. `lightRaw`, `lightCooked`, `glossRaw`, `glossCooked`: grey, square root of the value, whose top is `light` and `gloss`. `fat`, `extra`: where they are. The threads are drawn into them by `pack.py` from the maps, because the light inside the meat washes them out. These four, `fat` and `face` are 1.33 times as large. `done`: the board when the food is cooked through, without red juice. `solid`: the food itself, which does not fade at the border as the board does. `face`: what the page colours. `shadow`: what the needle does to the light, 0.5 means nothing. `depth`: 0 at the surface, 1 in the middle, and `brown`, both a third as large, `drift` half as large.
- `tones`: how dark and how light the young crust is, by which the page knows what browns first.
- `swatch`: [°F, r, g, b] of the lean as the finished picture shows it, measured by `pack.py`; `albedo()` gives it to the page. `top`: how much of the picture above the food is empty.
- `deep`: depth at the four sensors. `file`, `small`: hashes, part of the address, so that a new picture is loaded at once.
