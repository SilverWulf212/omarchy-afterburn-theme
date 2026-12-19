# Afterburn edition previews

**Generated** by `tools/make-previews.py`; do not hand-edit the PNGs, manifest or this file by hand.
Each 1600×900 card is composited from that edition's real signature wallpaper in `backgrounds/`
(Lite's default still comes from `.editions/lite/backgrounds/1-horizon.jpg`), the accent and ANSI
swatches in its `colors.toml`, and the tagline, personality, cursor effect, border rotation, ember
style and mood in its `edition.conf`. The simulated terminal window is illustrative artwork drawn
with Pillow and JetBrains Mono; it is not a screenshot of a live session.

The manifest `previews.json` records each card's edition name, exact accent from `colors.toml`, tagline
and wallpaper source. The repository root `preview.png` is the native theme-selector thumbnail (a
1200px render of the default wallpaper, checked by `tools/wallpapers/selector-previews.py`); it is
not replaced by these showcase cards. Use `previews/afterburn.png` as the README hero card.

## Rebuild

Requires Python 3.11+ and Pillow; no network access.

```sh
python3 tools/make-previews.py
python3 tools/make-previews.py --check
```

`--check` verifies that all seven cards and `previews.json` exist, that every card is at least
1200×675, that manifest accents match each `colors.toml`, and that the root selector `preview.png` is
still present at 1200px wide. It writes nothing and exits 0 only when everything passes.
