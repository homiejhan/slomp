"""The page's look (docs/DESIGN-plain-look.md): what it is made of, and what must not come back.

On Jan 2, 2027 the page was rebuilt without the things that made it read as machine-made: 53 drawn icons and
pictures, 9 gradients, 24 pill shapes, 16 blurred shadows, 26 purple colors, cards that lifted on hover and deals that
slid in one after another. These tests count them in the page's own file, so a later change can't bring one back
unnoticed. They read the styles and the script as text; how the page looks and works is checked in a browser.
"""
from __future__ import annotations

import colorsys
import re

from slomp.site import STATIC

PAGE = (STATIC / "index.html").read_text(encoding="utf-8")
CSS = PAGE[PAGE.index("<style>"):PAGE.index("</style>")]


def _pictograph(ch: str) -> bool:
    """Emoji, dingbats (a check mark, a star) and arrows: pictures that sit in text as if they were letters."""
    o = ord(ch)
    return o >= 0x1F000 or 0x2600 <= o <= 0x27BF or 0x2B00 <= o <= 0x2BFF or 0x2190 <= o <= 0x21FF or o == 0xFE0F


def _shadows(css: str):
    """Every shadow of every box-shadow, as its lengths in px: x, y, blur, spread."""
    for value in re.findall(r"box-shadow\s*:\s*([^;}]+)", css):
        for one in re.split(r",(?![^(]*\))", value):
            if one.strip() != "none":
                bare = re.sub(r"(?:rgba?|hsla?|var)\([^)]*\)", "", one)
                yield ([float(v) for v in re.findall(r"(?<![\w#.(,-])(-?\d*\.?\d+)(?:px)?(?=\s|$)", bare)] + [0, 0, 0, 0])[:4]


def _hues(text: str):
    """Each hex color's hue in degrees, with how strong and how light it is."""
    for h in re.findall(r"#([0-9a-fA-F]{6})\b", text):
        hue, light, strong = colorsys.rgb_to_hls(*(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)))
        yield round(hue * 360), strong, light, "#" + h


def test_the_page_says_it_in_words_not_pictures():
    assert [ch for ch in PAGE if _pictograph(ch)] == []                       # no emoji, check marks or arrows
    assert PAGE.count("<svg") == 1 and 'class="brand"' in PAGE[:PAGE.index("<svg")][-400:]      # the one drawing is the logo
    assert not re.search(r"\b(?:ICONS|ART|SEAL)\b|\bicon\(", PAGE[PAGE.index("<script>"):])      # no icon set in the script
    # what the icons used to say is said in words
    for words in ("Price checked", "· confirmed", "Popular cities:", ">Previous<", ">Next<", ">Pause<", ">Close<", "<b>Note:</b>"):
        assert words in PAGE, words


def test_the_page_is_flat_and_square():
    assert not re.search(r"(?:linear|radial|conic)-gradient\(|createLinearGradient|<linearGradient", PAGE)
    assert [s for s in _shadows(CSS) if s[2] > 0] == []                        # a shadow with no blur is a drawn line
    # corners: 2px on controls, and the spinner's circle; nothing rounder, and no pills
    assert set(re.findall(r"border-radius:\s*([^;}]+)", CSS)) == {"2px", "50%"} and CSS.count("border-radius: 50%") == 1
    assert not re.search(r"backdrop-filter|filter:\s*(?:blur|drop-shadow)", CSS)


def test_the_page_has_one_color_and_it_is_the_tags():
    colors = list(_hues(PAGE))
    strong = sorted({c for hue, s, light, c in colors if s >= 0.25 and 0.12 <= light <= 0.9})
    assert strong == sorted(["#ffd60a", "#b3261e", "#ff8f7e"])               # the tag's yellow; red for an ending, light and dark
    assert [c for hue, s, light, c in colors if 260 <= hue <= 340 and s >= 0.25 and 0.12 <= light <= 0.9] == []      # no purple
    # the yellow is for what a deal saves (and the logo, the card's count and the tour's ring); ends and errors are red
    assert re.search(r"\.badge \{[^}]*background: var\(--tag\)", CSS) and re.search(r"\.end\.urgent \{[^}]*color: var\(--hot\)", CSS)


def test_nothing_lifts_slides_or_takes_turns():
    assert not re.search(r":hover[^{}]*\{[^}]*transform", CSS)                 # nothing lifts or grows under the pointer
    assert set(re.findall(r"@keyframes (\w+)", CSS)) == {"appear", "spin"}     # a fade, and the wait's turning circle
    assert "animation-delay" not in CSS and "shimmer" not in CSS
    assert re.search(r"@keyframes appear \{ from \{ opacity: 0; \} \}", CSS)   # the fade moves nothing
    assert re.search(r"prefers-reduced-motion: reduce\) \{\s*\*, \*::before, \*::after \{ animation: none !important; transition: none !important; \}", CSS)


def test_the_page_is_set_in_its_own_typeface():
    assert re.search(r'@font-face \{\s*font-family: "Libre Franklin";[^}]*src: url\("libre-franklin\.woff2"\) format\("woff2"\);', CSS)
    assert re.search(r'--font: "Libre Franklin", "Helvetica Neue", Helvetica, Arial, sans-serif;', CSS)
    assert "ui-rounded" not in PAGE and "system-ui" not in PAGE
    assert '<link rel="preload" href="libre-franklin.woff2" as="font" type="font/woff2" crossorigin>' in PAGE
    assert (STATIC / "libre-franklin.woff2").stat().st_size < 40_000           # every weight, in one small file
