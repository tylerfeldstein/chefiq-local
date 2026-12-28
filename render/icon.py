"""The pair of thermometers on nothing, as Home Assistant and its Marketplace show it beside the name of the integration: brand/icon.png and icon@2x.png.

    uv run --with numpy --with pillow python render/icon.py

It takes the two photographs in frontend/img, which have the probe above and its glow below. A list shows the icon as small as 24 pixels. So a part of each
needle between its lines is left out, the steel is brighter, and the black handle is charcoal with an edge of light, or nobody would see it on black.
"""
from pathlib import Path
import math

import numpy as np
from PIL import Image, ImageFilter

HOME = Path(__file__).resolve().parents[1] / "custom_components/chefiq_local"
HANDLE = 226          # so many pixels at the end are not steel
OUT = (190, 388)      # from the second line to the fourth
SIZE = 1024


def probe(name):
    """Cut out, level and shorter."""
    photo = Image.new("RGBA", (900, 200))
    with Image.open(HOME / f"frontend/img/{name}.webp") as img:
        photo.paste(img.convert("RGBA").crop((0, 0, img.width, img.height // 2)), (20, 60))
    photo = photo.rotate(-math.degrees(math.atan2(45, 830)), resample=Image.Resampling.BICUBIC, center=(20, 131))
    photo = photo.crop(photo.getbbox())
    short = Image.new("RGBA", (photo.width - OUT[1] + OUT[0], photo.height))
    short.paste(photo.crop((0, 0, OUT[0], photo.height)), (0, 0))
    short.paste(photo.crop((OUT[1], 0, photo.width, photo.height)), (OUT[0], 0))
    black, rows = name == "black", np.asarray(short).astype(float)
    handle, rgb = (np.arange(short.width) > short.width - HANDLE)[None, :, None], rows[..., :3] / 255
    rgb = np.where(handle, np.clip(rgb ** 0.7 * 1.25 + 0.055, 0, 1) if black else rgb, rgb ** 0.62)
    if black:
        alpha = short.getchannel("A")
        inner = alpha.filter(ImageFilter.MinFilter(5)).filter(ImageFilter.GaussianBlur(1))
        edge = 0.75 * handle * (np.asarray(alpha) / 255 * (1 - np.asarray(inner) / 255))[..., None]
        rgb = rgb * (1 - edge) + 0.65 * edge
    rows[..., :3] = rgb * 255
    return Image.fromarray(rows.astype("uint8"))


def pair(apart=44, spread=2.5, angle=45):
    """Side by side, the handles a little further apart than the tips."""
    whole, middle = Image.new("RGBA", (2000, 2000)), (1000, 1000)
    for name, side, turn in (("black", -1, spread), ("yellow", 1, -spread)):
        one, layer = probe(name), Image.new("RGBA", whole.size)
        layer.paste(one, (1000 - one.width // 2, 1000 - one.height // 2 + side * (one.height + apart) // 2))
        whole.alpha_composite(layer.rotate(angle + turn, resample=Image.Resampling.BICUBIC, center=middle))
    whole = whole.crop(whole.getbbox())
    scale = SIZE * 0.98 / max(whole.size)
    whole = whole.resize((round(whole.width * scale), round(whole.height * scale)), Image.Resampling.LANCZOS)
    icon = Image.new("RGBA", (SIZE, SIZE))
    icon.alpha_composite(whole, ((SIZE - whole.width) // 2, (SIZE - whole.height) // 2))
    return icon


if __name__ == "__main__":
    icon = pair()
    for file, size in (("icon.png", 256), ("icon@2x.png", 512)):
        icon.resize((size, size), Image.Resampling.LANCZOS).save(HOME / "brand" / file, optimize=True)
        print(file, (HOME / "brand" / file).stat().st_size // 1024, "KB")
