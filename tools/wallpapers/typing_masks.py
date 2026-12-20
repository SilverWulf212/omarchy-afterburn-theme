"""Bake one transparent light pass per artwork for the optional typing overlay."""
import numpy as np
from PIL import Image

from motion_render import PROGRAMS, ROOT, lighting, spot

for name, spec in PROGRAMS.items():
    with Image.open(ROOT / spec["still"]) as image:
        masks = lighting(name, image.convert("RGB"))
    envelope = sum(layer[0] for layer in masks)
    field = {
        "voltage": (.64, .56, .36, .50),
        "overdrive": (.59, .60, .46, .24),
        "nozzle": (.79, .72, .23, .32),
        "ember": (.76, .75, .28, .32),
        "phantom": (.66, .59, .35, .35),
        "redline": (.71, .57, .32, .52),
        "horizon": (.50, .60, .32, .30),
        "lite": (.65, .57, .34, .38),
        "cyber": (.61, .58, .44, .42),
    }
    alpha = envelope * spot(*field[name])
    # Normalize the bright filaments, leaving the soft bloom and margins intact.
    alpha = np.clip(alpha / np.percentile(alpha, 99.8), 0, 1)
    alpha = np.asarray(Image.fromarray(alpha).resize((480, 201), Image.Resampling.BILINEAR))
    plate = Image.new("RGBA", alpha.shape[::-1], spec["accent"])
    plate.putalpha(Image.fromarray(np.rint(alpha * 144).astype("uint8")))
    plate.save(ROOT / "extras/typing" / (name + ".webp"), lossless=True, method=6)
