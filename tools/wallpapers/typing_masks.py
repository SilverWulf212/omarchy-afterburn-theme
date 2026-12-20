"""Bake localized typing highlights. All nine masks share the video light passes."""
import numpy as np
from PIL import Image

from motion_render import PROGRAMS, ROOT, Y, X, lighting, ramp, spot


def highlight(name, layers):
    a, b, c, d, e = (layer[0] for layer in layers)
    if name == "horizon":
        # Light travels out from the horizon along the grid. Leave the sky dark.
        return (b + .22 * c + 1.6 * d + e) * ramp(.54, .59, Y), 1.05, 170
    if name == "cyber":
        return (a + .28 * b + c) * (.6 + spot(.82, .38, .19, .14)), 1.12, 172
    if name == "lite":
        # Confine ink to the plane and curved trail. Never tint the open paper.
        return (a + .16 * b + c) * spot(.67, .54, .32, .32), 1.25, 130
    if name == "overdrive":
        return (a + .32 * b + c + .14 * d + e) * spot(.79, .63, .28, .18), 1.13, 167
    if name == "phantom":
        return (.55 * a + b + c) * spot(.65, .51, .34, .38), .96, 102
    if name == "redline":
        hub = np.hypot((X - .714) * 2.38, Y - .568)
        rim = (a + .34 * b + c) * ramp(.12, .34, hub)
        return rim * (1 - .65 * ramp(.87, .94, Y)) + .19 * e, 1.14, 164
    if name == "voltage":
        return (a + .24 * b + .2 * c + .30 * d) * spot(.64, .5, .38, .53), 1.16, 178
    if name == "nozzle":
        return (a + .6 * b + c + e) * spot(.81, .72, .22, .34), 1.08, 153
    if name == "ember":
        return (a + .45 * b + c + .4 * d) * spot(.76, .75, .29, .28), 1.1, 155
    raise ValueError(name)


for name, spec in PROGRAMS.items():
    with Image.open(ROOT / spec["still"]) as image:
        field, power, peak = highlight(name, lighting(name, image.convert("RGB")))
    alpha = np.clip(field / np.percentile(field, 99.8), 0, 1) ** power
    alpha = np.asarray(Image.fromarray(alpha).resize((480, 201), Image.Resampling.BILINEAR))
    plate = Image.new("RGBA", alpha.shape[::-1], spec["accent"])
    plate.putalpha(Image.fromarray(np.rint(alpha * peak).astype("uint8")))
    plate.save(ROOT / "extras/typing" / (name + ".webp"), lossless=True, method=6)
