"""The Overview tab's ROM map as a picture for a save's README: one square per region of the game's image, coloured by
what it is. It holds region types and counts, never the game's bytes, names or offsets.

It is drawn from the scan ROM Explorer saved (rom_explorer.py) and never starts one. The rows, colours and layout are
the page's own (static/js: `romTypeRows`, `romMapTypes`, `squareMapLayout`); tests/test_rom_map_card.py compares the
type list with the page's.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections import Counter
from html import escape

from ..rom.asset_inspection import groups
from . import rom_explorer

CARD = "decompdecomp-rom-map.svg"
DRAWING = 1  # raise it when the picture changes, so saved ones are drawn again
WIDTH = 880
INK, FAINT_INK, PAGE = "#c9d1d9", "#8b949e", "#0d1117"
# The page's colours in its dark theme, as the other cards are dark (app.css mixes some of them).
COLORS = {
    "--cc-1": "#1380c7", "--cc-2": "#4fb9f6", "--cc-3": "#d73337", "--cc-4": "#1b9247", "--cc-5": "#dfa11a",
    "--cc-6": "#956b86", "--cc-7": "#058c8d", "--faint": "#636a6f", "--line": "#353b40", "--muted": "#999fa4",
    "--rom-color-coral": "#dc6133", "--rom-color-pink": "#c24f57", "--rom-color-lavender": "#b99bae",
    "--rom-color-sky": "#79b0de", "--rom-color-mint": "#7fbc8c", "--rom-color-olive": "#2fa699",
    "--rom-color-amber": "#9d9a7f", "--rom-color-teal": "#0688a4", "--rom-color-rose": "#bfa4b5",
    "--rom-color-sand": "#efcc94",
}
TYPES = [
    ("code", "Function", "--cc-1"), ("data", "Data", "--faint"), ("unknown", "Unknown", "--line"),
    ("repeated bytes", "Repeated bytes", "--muted"), ("padding", "Padding", "--muted"),
    ("rom header", "ROM header", "--faint"), ("image", "Image", "--cc-2"), ("audio", "Audio", "--cc-3"),
    ("3d model", "3D model", "--cc-4"), ("compressed", "Compressed", "--cc-5"),
    ("archive file", "Archive file", "--cc-7"), ("strings", "Strings", "--cc-6"), ("animation", "Animation", "--cc-2"),
    ("collision", "Collision", "--cc-4"), ("object placements", "Placements", "--faint"),
    ("world grid", "World grid", "--cc-1"), ("music sequence", "Music sequence", "--cc-3"), ("demo", "Demo", "--cc-6"),
    ("other", "Other data", "--cc-7"), ("microcode", "RSP microcode", "--cc-5"),
]
_KNOWN = {key for key, _, _ in TYPES}


def _kinds(report, annotations) -> list[str]:
    """Each square's type in address order. The parts of one asset are one square, as in the page's default view."""
    regions = [{**r, "annotation": annotations.get(r["id"]) or {}} for r in report["regions"]]
    joined = groups({**report, "regions": regions})
    inside = {member for group in joined for member in group["region_ids"]}
    rows = [(g["start"], g["kind"]) for g in joined]
    rows += [(r["start"], r["annotation"].get("kind") or r["kind"]) for r in regions if r["id"] not in inside]
    return [kind if kind in _KNOWN else "other" for _, kind in sorted(rows, key=lambda row: row[0])]


def _types(kinds) -> dict:
    """{type: (label, count, colour)}. A type whose colour an earlier one took gets a spare one, never another's."""
    counts = Counter(kinds)
    chosen, used = {}, set()
    for key, _, preferred in TYPES:
        if key in counts:
            chosen[key] = None if preferred in used else preferred
            used.add(preferred)
    palette = dict.fromkeys([color for _, _, color in TYPES if color.startswith("--cc-")]
                            + [color for color in COLORS if color.startswith("--rom-color-")])
    spare = (color for color in palette if color not in used)
    return {key: (label, counts[key], COLORS[chosen[key] or next(spare)]) for key, label, _ in TYPES if key in counts}


def _layout(width, count):
    size = max(5, min(26, math.floor(math.sqrt(width * 300 / count))))
    gap = 3 if size >= 12 else 2
    return size, gap, max(1, (width + gap) // (size + gap))


def draw(report, annotations, title="", mark="") -> str:
    kinds = _kinds(report, annotations)
    types = _types(kinds)
    left, inner = 16, WIDTH - 32
    legend, x, y = [], left, 66
    for label, count, color in types.values():
        text = f"{label} ({count:,})"
        wide = 24 + round(len(text) * 6.7)
        if x + wide > WIDTH - left:
            x, y = left, y + 20
        legend.append(f'<rect x="{x}" y="{y - 9}" width="10" height="10" rx="2" fill="{color}"/>'
                      f'<text x="{x + 15}" y="{y}" font-size="12" fill="{FAINT_INK}">{escape(text)}</text>')
        x += wide + 6
    size, gap, columns = _layout(inner, max(1, len(kinds)))
    top, step = y + 18, size + gap
    height = top + math.ceil(len(kinds) / columns) * step - gap + left
    # One path per type: thousands of squares as elements of their own made a file several times as big. The round
    # corners are the stroke's.
    round_by = 2.5 if size >= 10 else 1.5 if size >= 7 else 1
    side = f"{size - 2 * round_by:g}"
    paths = {key: [] for key in types}
    for i, kind in enumerate(kinds):
        px, py = left + i % columns * step + round_by, top + i // columns * step + round_by
        paths[kind].append(f"M{px:g} {py:g}h{side}v{side}h-{side}z")
    name = f"{title}: ROM map" if title else "ROM map"
    return "\n".join([
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {height}" width="{WIDTH}" height="{height}" '
        f'role="img" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif">',
        f"<!-- {mark} -->",
        f"<title>{escape(name)}</title>",
        f'<rect width="{WIDTH}" height="{height}" rx="8" fill="{PAGE}"/>',
        f'<text x="{left}" y="30" font-size="18" font-weight="600" fill="{INK}">ROM map</text>',
        f'<text x="{WIDTH - left}" y="30" font-size="12" text-anchor="end" fill="{FAINT_INK}">'
        f'{report["size"]:,} bytes, one square per region, in address order</text>',
        *legend,
        *(f'<path d="{"".join(squares)}" fill="{types[key][2]}" stroke="{types[key][2]}" '
          f'stroke-width="{2 * round_by:g}" stroke-linejoin="round"/>' for key, squares in paths.items()),
        "</svg>", ""])


def refresh(net, proj, folder, title="") -> bool:
    """Draw the map again when the saved scan changed; whether the folder has one. A project with no scan on this
    computer keeps the picture another one saved."""
    path = folder / CARD
    saved = path.read_text(encoding="utf-8") if path.is_file() else ""
    row = net.project_store(proj["id"]).one("SELECT value FROM settings WHERE key=?",
                                            rom_explorer.PREFIX + str(proj["id"]))
    if row is None:
        return bool(saved)
    # (the settings row names its report by hash, so a save that changes nothing here never loads a big report)
    mark = "scan " + hashlib.sha256(json.dumps([DRAWING, title, row["value"]]).encode()).hexdigest()[:16]
    if f"<!-- {mark} -->" in saved:
        return True
    state = rom_explorer._read(net, proj)
    report = state.get("report")
    if not report or not report.get("regions"):
        return bool(saved)
    path.write_text(draw(report, state.get("annotations") or {}, title, mark), encoding="utf-8")
    return True
