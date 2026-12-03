"""Colours used for renders, the 3MF/GLB/STEP exports and the FreeCAD file.

The look: a black, glossy deck (printed face down on a smooth sheet), a translucent halo
that glows in the layer colour, and a silver tub.  Change freely - only renders use this.
Editions add their own entries (``Edition.part_colors`` etc.).
"""

from __future__ import annotations

from .edition import Edition

PART_COLORS = {
    "top_plate": "#17181B",  # the deck: black, glossy face down
    "frame": "#B7A2FF",  # the halo: frosted translucent, lit in the MEDIA layer's violet
    "base": "#C8CBD0",  # the tub: silver
    "bar_spine": "#8E949A",
    "ballast": "#6B6560",
    "foot_front": "#2A2B2F",  # TPU
    "foot_back": "#2A2B2F",
}

COMPONENT_COLORS = {
    "cap": "#E9E9EC",  # light keycaps on the black deck
    "housing": "#F2F2F0",
    "stem": "#D8436E",
    "pins": "#C9A227",
    "pcb": "#1F5FA8",
    "usb": "#B8BCC0",
    "chips": "#1A1A1A",
    "lcm": "#0D0E11",
    "screen": "#10141D",  # an IPS panel switched off: near black, so it disappears into the deck
    "back": "#2E2E2E",
    "mech": "#A0A0A0",
    "header": "#202020",
    "led": "#F1F0EC",
    "lens": "#CDBDFF",  # lit in the MEDIA layer's violet
    "caps": "#A88A5C",
}

COMPONENT_OVERRIDES = {
    ("pico", "pcb"): "#B5122B",
    ("led", "pcb"): "#111111",
}


def part_color(ed: Edition, name: str) -> str:
    return {**PART_COLORS, **ed.part_colors}[name]


def component_color(ed: Edition, component: str, piece: str) -> str:
    overrides = {**COMPONENT_OVERRIDES, **ed.component_overrides}
    colors = {**COMPONENT_COLORS, **ed.component_colors}
    return overrides.get((component, piece), colors.get(piece, "#777777"))
