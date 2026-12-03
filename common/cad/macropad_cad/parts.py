"""The printed parts, built in world (assembled) coordinates.

top_plate  - the deck: tilted switch/display plate with hanging screw bosses (black, glossy face down)
frame      - the halo: a thin translucent ring under the deck, set back as a glowing shadow line
base       - the tub: floor and walls in one, USB-C port, Pico cradle, LED-stick posts, foot grooves
bar_spine  - small clamp that holds the 2.25" bar display in its pocket
ballast    - drop-in weight with cable lanes (see ballast.py)
foot_front, foot_back - TPU strips in the base's grooves, over the eight screw heads

The edition adds the centre-control mount (``L.ed.plate_cuts`` / ``base_features``)
and its own parts (``L.ed.parts``, e.g. the rotary knob).
``print_pose`` returns each part rotated/translated onto the print bed.
"""

from __future__ import annotations

from functools import lru_cache

from build123d import (
    Cone,
    Cylinder,
    Circle,
    Face,
    Part,
    Polygon,
    Polyline,
    Pos,
    RectangleRounded,
    Rot,
    Sketch,
    SlotCenterToCenter,
    Spline,
    Vector,
    chamfer,
    extrude,
    trace,
)

from .components import CXY, box, cyl
from .layout import Layout

BIG = 400.0


# ----------------------------------------------------------------- helpers
def outline(L: Layout, inset: float = 0.0) -> Face:
    c = L.p.case
    return Pos(L.W / 2, L.D / 2) * RectangleRounded(L.W - 2 * inset, L.D - 2 * inset, max(c.corner_r - inset, 0.5))


def prism(face: Face, z0: float, z1: float) -> Part:
    return Pos(0, 0, z0) * extrude(face, amount=z1 - z0)


def plate_band(L: Layout, w0: float, w1: float) -> Part:
    """Slab between two planes parallel to the top surface (plate frame w)."""
    return L.ploc * box(-BIG / 2, BIG, -BIG / 2, BIG, w0, w1)


def rrect_prism(x: float, y: float, sx: float, sy: float, r: float, z0: float, z1: float) -> Part:
    r = min(r, sx / 2 - 0.01, sy / 2 - 0.01)
    return Pos(x, y, z0) * extrude(RectangleRounded(sx, sy, r), amount=z1 - z0)


def rrect_chamfer_cut(x: float, y: float, sx: float, sy: float, r: float, z_top: float, ch: float) -> Part:
    """45-degree bevel into a surface at z_top (local frame), widening upwards."""
    extra = 0.3
    prof = RectangleRounded(sx + 2 * (ch + extra), sy + 2 * (ch + extra), r + ch + extra)
    return Pos(x, y, z_top + extra) * extrude(prof, amount=ch + extra, dir=(0, 0, -1), taper=45)


def prism_y(cx: float, cz: float, w: float, h: float, r: float, y0: float, y1: float) -> Part:
    """Rounded-rectangle prism running along +Y (for openings in the back wall)."""
    r = min(r, w / 2 - 0.01, h / 2 - 0.01)
    solid = extrude(RectangleRounded(w, h, r), amount=y1 - y0)
    return Pos(cx, y0, cz) * Rot(-90, 0, 0) * solid


def outer_edges_of_face(part: Part, normal: Vector, tol: float = 0.999):
    faces = [f for f in part.faces() if f.normal_at().dot(normal) > tol]
    faces.sort(key=lambda f: -f.area)
    return faces[0].outer_wire().edges()


# --------------------------------------------------------------- top plate
@lru_cache(maxsize=None)
def top_plate(L: Layout) -> Part:
    p = L.p
    c, sw, tol, fas = p.case, p.sw, p.tol, p.fas
    T = c.plate_t

    body = prism(outline(L), -1, L.H_b + 5) & plate_band(L, -T, 0)
    body = chamfer(outer_edges_of_face(body, L.plane.z_dir), c.top_chamfer)
    body = chamfer(outer_edges_of_face(body, -L.plane.z_dir), c.deck_under_chamfer)

    # locating lip that drops inside the frame
    ring = outline(L, c.wall + tol.fit) - outline(L, c.wall + tol.fit + c.plate_lip_t)
    body += prism(ring, 0, L.H_b + 5) & plate_band(L, -T - c.plate_lip_h, -T + 0.5)

    # screw bosses (world-vertical) with heat-set inserts at their lower ends
    z_boss = c.base_t + tol.boss_gap
    for _, x, y in L.bosses:
        body += (Pos(x, y, z_boss) * Cylinder(fas.boss_d / 2, BIG, align=CXY)) & plate_band(L, -BIG, -1.5)
    for _, x, y in L.bosses:
        body -= Pos(x, y, z_boss - 1) * Cylinder(fas.insert_d / 2, fas.insert_depth + 1, align=CXY)
        body -= Pos(x, y, z_boss - 0.01) * Cone(fas.insert_d / 2 + 0.5, fas.insert_d / 2, 0.5, align=CXY)

    # MX switch cut-outs with clip relief under a 1.5 mm skin
    for k in L.keys:
        body -= L.ploc * box(k.u - sw.hole / 2, k.u + sw.hole / 2, k.v - sw.hole / 2, k.v + sw.hole / 2, -T - 5, 1)
        body -= L.ploc * box(k.u - sw.pocket_u / 2, k.u + sw.pocket_u / 2, k.v - sw.pocket_v / 2,
                             k.v + sw.pocket_v / 2, -T - 5, -sw.skin)

    body -= L.loc_d19 * d19_cuts(L)
    body -= L.loc_bar * bar_cuts(L)
    body -= L.ed.plate_cuts(L)  # joystick opening or encoder mount

    if c.logo_h:
        v_logo = (L.rows[3] + p.sw.cap / 2 + L.V) / 2
        body -= L.ploc * Pos(L.u_c, v_logo, -c.logo_depth) * extrude(logo_mark(c.logo_h), amount=c.logo_depth + 1)
    return body


def logo_mark(height: float) -> Sketch:
    """Crescent moon with a four-point star in its opening, centred on the origin.

    At 9 mm the strokes and the walls between them are 1.4 mm or wider, so a 0.4 mm nozzle
    prints the mark; engraved letters of the same height do not survive.
    """
    r = height / 2
    crescent = Circle(r) - Pos(0.42 * r, 0) * Circle(0.82 * r)
    tip, waist = 0.48 * r, 0.22 * r
    star = Polygon((tip, 0), (waist, waist), (0, tip), (-waist, waist),
                   (-tip, 0), (-waist, -waist), (0, -tip), (waist, -waist))
    # the star stops short of x = 0: section A-A of the drawings cuts the plate there, and a cut
    # through the bare tip is a zero-area face
    return crescent + Pos(0.52 * r, 0) * star


def d19_cuts(L: Layout) -> Part:
    """Pockets for the 1.9" module, in the module frame (z=0 = glass top)."""
    p = L.p
    d, c, pk = p.d19, p.case, p.tol.pocket
    s = c.disp_skin
    z_under = -(c.plate_t - s) - 3
    z_pcb_top = -(d.lcm_t + d.tape_t)
    va = d.va_margin + c.window_margin
    wx0, wx1 = d.aa_x0 - va, d.aa_x0 + d.aa_l + va
    wy = d.aa_w / 2 + va
    cuts = rrect_prism((wx0 + wx1) / 2, 0, wx1 - wx0, 2 * wy, 0.8, -0.5, s + 1)
    cuts += rrect_chamfer_cut((wx0 + wx1) / 2, 0, wx1 - wx0, 2 * wy, 0.8, s, c.window_chamfer)
    cuts += box(d.lcm_x0 - pk, d.lcm_x0 + d.lcm_l + d.fpc_allow + pk, -d.lcm_w / 2 - pk, d.lcm_w / 2 + pk, z_under, 0)
    cuts += box(-pk, d.pcb_l + pk, -d.pcb_w / 2 - pk, d.pcb_w / 2 + pk, z_under, z_pcb_top)
    cuts += box(-pk, 3.2, -10.6, 10.6, z_under, z_pcb_top + 1.2)  # header solder joints
    for x in (d.hole_inset, d.pcb_l - d.hole_inset):
        for sy in (-1, 1):
            cuts += cyl(x, sy * (d.pcb_w / 2 - d.hole_inset), z_under, z_pcb_top + 3.0, p.fas.m2_pilot_d)
    return cuts


def bar_cuts(L: Layout) -> Part:
    """Pockets for the 2.25" bar module, in the module frame (z=0 = glass top)."""
    p = L.p
    b, c, pk = p.bar, p.case, p.tol.pocket
    s = c.disp_skin
    z_under = -(c.plate_t - s) - 3
    z_pcb_top = -(b.lcm_t + b.tape_t)
    va = b.va_margin + c.window_margin
    wx0, wx1 = b.aa_x0 - va, b.aa_x0 + b.aa_l + va
    wy = b.aa_w / 2 + va
    cuts = rrect_prism((wx0 + wx1) / 2, 0, wx1 - wx0, 2 * wy, 0.8, -0.5, s + 1)
    cuts += rrect_chamfer_cut((wx0 + wx1) / 2, 0, wx1 - wx0, 2 * wy, 0.8, s, c.window_chamfer)
    cuts += box(b.lcm_x0 - b.fpc_allow - pk, b.lcm_x0 + b.lcm_l + pk, -b.lcm_w / 2 - pk, b.lcm_w / 2 + pk, z_under, 0)
    cuts += box(-pk, b.pcb_l + pk, -b.pcb_w / 2 - pk, b.pcb_w / 2 + pk, z_under, z_pcb_top)
    cuts += box(b.pcb_l - 3.2, b.pcb_l + pk, -10.3, 10.3, z_under, z_pcb_top + 1.2)
    for sy in (-1, 1):
        cuts += cyl(b.hole_x, sy * b.hole_y, z_under, z_pcb_top + 3.66, p.fas.m2_pilot_d)
    return cuts


# ------------------------------------------------------------------- frame
def _boss_saddles(L: Layout, z0: float) -> Part:
    """The bosses' clearance through the walls (the corner and edge bosses stand partly in them)."""
    fas, tol = L.p.fas, L.p.tol
    cut = None
    for _, x, y in L.bosses:
        cyl_ = Pos(x, y, z0) * Cylinder(fas.boss_d / 2 + tol.fit + 0.05, BIG, align=CXY)
        cut = cyl_ if cut is None else cut + cyl_
    return cut


@lru_cache(maxsize=None)
def frame(L: Layout) -> Part:
    """The halo: a thin ring between the tub and the deck, parallel to the deck.

    Its face sits ``halo_recess`` behind the deck and the tub, so it reads as a shadow line; printed
    translucent, the LED sticks light it from inside.  It still takes the screws' clamp load, now a
    short column between the deck and the tub's rim.
    """
    c = L.p.case
    ring = outline(L, c.halo_recess) - outline(L, c.wall)
    body = prism(ring, 0, L.H_b + 5) & plate_band(L, -c.plate_t - c.halo_h, -c.plate_t)
    return body - _boss_saddles(L, 0)


# -------------------------------------------------------------------- base
@lru_cache(maxsize=None)
def base(L: Layout, with_pico: bool = True, with_centre: bool = True) -> Part:
    """``with_centre``: the edition's mount (joystick posts; nothing for the rotary edition)."""
    p = L.p
    c, fas, pc = p.case, p.fas, p.pico
    # the tub: floor and walls in one piece, its rim parallel to the deck under the halo
    walls = prism(outline(L) - outline(L, c.wall), 0, L.H_b + 5) & plate_band(L, -BIG, -c.plate_t - c.halo_h)
    body = prism(outline(L), 0, c.base_t) + walls
    body = chamfer(outer_edges_of_face(body, Vector(0, 0, -1)), c.base_chamfer)
    body = chamfer(outer_edges_of_face(body, L.plane.z_dir), c.tub_top_chamfer)
    body -= _boss_saddles(L, c.base_t)

    # USB-C: thin wall that captures the receptacle + a pill-shaped recess for the plug overmold
    uc = L.usb_center
    rw, rh, rr = c.usb_recess
    body -= prism_y(uc.X, uc.Z, rw, rh, rr, L.usb_face_y, L.D + 1)
    cl = c.usb_open_clear
    body -= prism_y(uc.X, uc.Z, pc.usb_w + 2 * cl, pc.usb_h + 2 * cl, 1.2 + cl, L.D - c.wall - 1, L.D + 1)

    # Pico 2 cradle (two standoffs, centre rail, forward stop), LED stick posts, centre-control mount
    if with_pico:
        body = _pico_cradle(L, body)
    body = _led_posts(L, body)
    if with_centre:
        body = L.ed.base_features(L, body)

    # countersunk case screws, their heads at the floor of the foot grooves
    g = c.foot_groove
    csk_h = (fas.m3_csk_d - fas.m3_clear_d) / 2
    for _, x, y in L.bosses:
        body -= Pos(x, y, -1) * Cylinder(fas.m3_clear_d / 2, c.base_t + 2, align=CXY)
        body -= Pos(x, y, g - 0.01) * Cone(fas.m3_csk_d / 2, fas.m3_clear_d / 2, csk_h, align=CXY)

    # the grooves for the two foot strips, one over each row of screws
    for y in foot_rows(L):
        body -= Pos(0, 0, -1) * extrude(foot_slot(L, y, 0.0), amount=g + 1)

    if c.sign_h:
        # turned over about y: it is read from below, with the pad rolled over sideways
        cutter = Rot(0, 180, 0) * extrude(signature(c.sign_h, c.sign_stroke), amount=c.sign_depth + 1)
        body -= Pos(L.W / 2, c.sign_y, c.sign_depth) * cutter
    return body


# Pen strokes of the signature on a 76 x 41 grid, y up: the initial, then the scribble that runs into
# the lower loop, then the long upper loop with its tail.  Every bend is wider than the stroke and each stroke
# ends inside its neighbour: a tighter bend or two ends on one point give a non-manifold mesh.
SIGN_GRID_W, SIGN_GRID_H = 76.0, 41.0
SIGN_INITIAL = ((14, 27), (6, 23.5), (2, 15), (6, 7), (13, 6), (19, 12), (19, 21))  # closed oval
SIGN_STROKES = (
    ((18.8, 13.3), (21.5, 14.5), (23, 19), (26, 23), (29, 19), (30, 15), (32, 12.5), (34.5, 15), (37, 17.5),
     (39.5, 15), (42, 12.5), (44.5, 15), (46.5, 16.5), (48.8, 13.5), (50, 6.5), (54.7, 0.9), (62.7, 1.3),
     (69.4, 7.3), (70.7, 15.3), (67.4, 20.7), (60.4, 20.9)),
    ((61.4, 21.2), (68.7, 22.7), (74, 29.3), (74.8, 35.3), (70.7, 39.5), (64, 38.7), (58, 32.7), (52.7, 28.7),
     (47.4, 27), (39.4, 25)),
)


# Caption letters as pen strokes: x-height 4, capitals 6, descender -2.  (advance width, strokes);
# a stroke whose last point repeats its first is a closed ring.
_BOWL = ((3, 3.2), (2.2, 4), (0.8, 4), (0, 3.2), (0, 0.8), (0.8, 0), (2.2, 0), (3, 0.8))
SIGN_GLYPHS = {
    "S": (3.4, (((3.4, 5.2), (2.6, 6), (0.8, 6), (0, 5.2), (0, 3.8), (0.8, 3), (2.6, 3), (3.4, 2.2), (3.4, 0.8),
                 (2.6, 0), (0.8, 0), (0, 0.8)),)),
    "E": (3.0, (((3, 6), (0, 6), (0, 0), (3, 0)), ((0, 3), (2.4, 3)))),
    "i": (0.0, (((0, 0), (0, 4)), ((0, 5.3), (0, 6)))),
    "g": (3.0, (_BOWL, ((3, 4), (3, -1.2), (2.2, -2), (0.4, -2)))),
    "n": (3.0, (((0, 0), (0, 4)), ((0, 3.2), (0.8, 4), (2.2, 4), (3, 3.2), (3, 0)))),
    "a": (3.0, (((0.3, 3.4), (0.9, 4), (2.2, 4), (3, 3.2), (3, 0)),
                ((2.6, 2.2), (0.8, 2.2), (0, 1.5), (0, 0.7), (0.8, 0), (2.6, 0)))),
    "d": (3.0, (_BOWL, ((3, 6), (3, 0)))),
    "t": (2.4, (((1, 6), (1, 0.8), (1.8, 0), (2.4, 0)), ((0, 4), (2.4, 4)))),
    "u": (3.0, (((0, 4), (0, 0.8), (0.8, 0), (2.2, 0), (3, 0.8)), ((3, 4), (3, 0)))),
    "r": (2.2, (((0, 0), (0, 4)), ((0, 3.2), (0.8, 4), (2.2, 4)))),
    "e": (3.0, (((0, 2), (3, 2)), ((3, 2), (3, 3.2), (2.2, 4), (0.8, 4), (0, 3.2), (0, 0.8), (0.8, 0), (2.6, 0)))),
    "o": (3.0, (_BOWL + (_BOWL[0],),)),
    " ": (1.0, ()),
}
SIGN_LETTER_GAP = 1.8


def signature(height: float, stroke: float) -> Sketch:
    """Hand-drawn signature with the caption "Signature Edition" under it.

    Origin: the middle of the scribble's lower edge.  The caption is drawn with the same pen, not
    a font: font outlines at this size have slivers that the 3MF mesher rejects, and their stems
    are thinner than a 0.4 mm nozzle prints.
    """
    k = height / SIGN_GRID_H
    half_w = SIGN_GRID_W / 2
    sketch = trace(Spline(*[((x - half_w) * k, y * k) for x, y in SIGN_INITIAL], periodic=True), stroke)
    for points in SIGN_STROKES:
        sketch += trace(Spline(*[((x - half_w) * k, y * k) for x, y in points]), stroke)
    return sketch + Pos(0, -0.28 * height) * caption("Signature Edition", height / 31, stroke)


def caption(text: str, unit: float, stroke: float) -> Sketch:
    """One line of ``SIGN_GLYPHS`` letters, centred in x on the origin, baseline at y = 0."""
    width = sum(SIGN_GLYPHS[ch][0] for ch in text) + SIGN_LETTER_GAP * (len(text) - 1)
    sketch = Sketch()
    x = -width / 2
    for ch in text:
        advance, strokes = SIGN_GLYPHS[ch]
        for points in strokes:
            closed = points[0] == points[-1]
            line = Polyline(*[((x + px) * unit, py * unit) for px, py in points[:len(points) - closed]], close=closed)
            sketch += trace(line, stroke)
        x += advance + SIGN_LETTER_GAP
    return sketch


def foot_rows(L: Layout) -> tuple[float, float]:
    """World y of the two screw rows (front, back); the strips run along them."""
    rows = sorted({round(y, 6) for _, _, y in L.bosses})
    assert len(rows) == 2, "the foot strips expect the bosses in a front and a back row"
    return rows[0], rows[1]


def foot_slot(L: Layout, y: float, inset: float) -> Sketch:
    """A stadium along a row of screws; its round ends are concentric with the corner screws."""
    c = L.p.case
    x0 = min(x for _, x, yy in L.bosses if abs(yy - y) < 1e-6)
    x1 = max(x for _, x, yy in L.bosses if abs(yy - y) < 1e-6)
    return Pos((x0 + x1) / 2, y) * SlotCenterToCenter(x1 - x0, c.foot_w - 2 * inset)


def foot_strip(L: Layout, front: bool) -> Part:
    """TPU strip pressed into a groove: 1 mm in the base, 1 mm standing proud as the foot."""
    c = L.p.case
    y = foot_rows(L)[0 if front else 1]
    strip = Pos(0, 0, c.foot_groove - c.foot_t) * extrude(foot_slot(L, y, c.foot_fit), amount=c.foot_t)
    return chamfer(outer_edges_of_face(strip, Vector(0, 0, -1)), c.foot_chamfer)


def _pico_cradle(L: Layout, body: Part) -> Part:
    """Standoffs at the two debug-end holes, a centre rail and a forward stop.
    The USB end is held by the receptacle sitting in the frame's port."""
    p = L.p
    fas, pc = p.fas, p.pico
    ploc = L.loc_pico
    rail = box(14.0, 42.0, -2.5, 2.5, -pc.standoff_h - 0.5, 0)
    stop = box(pc.length + 0.3, pc.length + 2.8, -4.0, 4.0, -pc.standoff_h - 0.5, pc.t + 1.0)
    body += ploc * (rail + stop)
    for sy in (-1, 1):
        hx, hy = pc.length - pc.hole_from_end, sy * pc.hole_spacing / 2
        body += ploc * cyl(hx, hy, -pc.standoff_h - 0.5, 0, 4.2)  # clears pins 20/21 joints
    for sy in (-1, 1):
        hx, hy = pc.length - pc.hole_from_end, sy * pc.hole_spacing / 2
        wpt = (ploc * Pos(hx, hy, 0)).position
        body -= Pos(wpt.X, wpt.Y, 0.8) * Cylinder(fas.m2_pilot_d / 2, wpt.Z, align=CXY)
    return body


def _led_posts(L: Layout, body: Part) -> Part:
    """Two posts per LED stick at its mounting holes, M2 self-tapping from above."""
    c, fas = L.p.case, L.p.fas
    top = c.base_t + c.led_post_h
    for q in L.led_holes:
        body += Pos(q.X, q.Y, c.base_t - 0.5) * Cylinder(c.led_post_d / 2, top - c.base_t + 0.5, align=CXY)
    for q in L.led_holes:
        body -= Pos(q.X, q.Y, 0.8) * Cylinder(fas.m2_pilot_d / 2, top, align=CXY)
    return body


# --------------------------------------------------------------- bar spine
def _bosses_in_bar_frame(L: Layout, gap: float) -> Part:
    """Case bosses as a clearance volume in the bar frame.

    The outer screw sits against the back-left boss, so the foot is cut back
    there and stays thick on the free sides.
    """
    radius = L.p.fas.boss_d / 2 + gap
    bosses = [Pos(x, y, -20) * Cylinder(radius, 80, align=CXY) for _, x, y in L.bosses]
    body = bosses[0]
    for boss in bosses[1:]:
        body += boss
    return L.loc_bar.inverse() * body


def _screw_pads(b, z0: float, zb: float, clear_d: float) -> Part:
    """Round pad around each M2 head, 2 mm outside the seat.

    A rectangular foot of that width met the plate. The cap toward the
    components stays only as deep as the head seat.
    """
    head_d, head_seat, wall = 4.2, 2.5, 2.0
    reach = head_d / 2 + wall
    stop = 5.5  # SMD and ZIF hang below the PCB from x = 5.9
    pads = cyl(b.hole_x, b.hole_y, z0, zb - 0.2, 2 * reach)
    pads += cyl(b.hole_x, -b.hole_y, z0, zb - 0.2, 2 * reach)
    pads -= box(stop, b.hole_x + reach + 1, -(b.hole_y + reach + 1), b.hole_y + reach + 1,
                z0 + head_seat, zb)
    # The pads end 0.05 mm short of the beam, so the neck joins them to it.
    pads += box(b.hole_x, 6.0, -6.0, 6.0, z0, zb - b.back_h - 1.0)
    for sy in (-1, 1):
        pads -= cyl(b.hole_x, sy * b.hole_y, z0 - 1, zb + 1, clear_d)
        pads -= cyl(b.hole_x, sy * b.hole_y, z0 - 1, z0 + head_seat, head_d)
    return pads


@lru_cache(maxsize=None)
def bar_spine_local(L: Layout) -> Part:
    """Clamp for the bar display, in the bar module frame (z=0 = glass top).

    Screwed through the module's two holes with M2x8, it arches over the
    FPC/ZIF/components and presses the PCB near the header end.
    """
    p = L.p
    b, fas = p.bar, p.fas
    zb = -(b.lcm_t + b.tape_t + b.pcb_t)  # PCB back
    z0 = zb - 6.0  # flat print face
    x_pad0, x_pad1 = b.pcb_l - b.free_back_zone[1], b.pcb_l - b.free_back_zone[0]
    beam = box(4.0, x_pad0 + 1.0, -4.0, 4.0, z0, zb - b.back_h - 1.0)
    pad = box(x_pad0, x_pad1, -6.0, 6.0, z0, zb + 0.2)
    spine = _screw_pads(b, z0, zb, fas.m2_clear_d) + beam + pad - _bosses_in_bar_frame(L, 0.5)
    return spine


@lru_cache(maxsize=None)
def bar_spine(L: Layout) -> Part:
    return L.loc_bar * bar_spine_local(L)


# -------------------------------------------------------------------- knob
@lru_cache(maxsize=None)
# ------------------------------------------------------------- print poses
def print_pose(name: str, part: Part, L: Layout) -> Part:
    """Rotate/translate a world-space part onto the build plate (z >= 0, centred)."""
    if name == "top_plate" or name.startswith("fit_plate"):
        part = Rot(180 - L.p.case.tilt_deg, 0, 0) * part
    elif name == "frame":
        part = Rot(-L.p.case.tilt_deg, 0, 0) * part  # the halo lies flat, its deck side up
    elif name == "bar_spine":
        part = bar_spine_local(L)
    else:
        part = L.ed.print_pose(name, part, L) or part
    bb = part.bounding_box()
    return Pos(-(bb.min.X + bb.max.X) / 2, -(bb.min.Y + bb.max.Y) / 2, -bb.min.Z) * part


def all_parts(L: Layout) -> dict[str, Part]:
    from .ballast import ballast

    out = {
        "top_plate": top_plate(L),
        "frame": frame(L),
        "base": base(L),
        "bar_spine": bar_spine(L),
        "ballast": ballast(L),
        "foot_front": foot_strip(L, front=True),
        "foot_back": foot_strip(L, front=False),
    }
    out.update(L.ed.parts(L))
    return out
