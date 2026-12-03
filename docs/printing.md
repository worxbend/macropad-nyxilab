# Printing

All parts print **without supports** and fit a 180 × 180 mm bed. The files are already
oriented; just drop them on the plate:

- joystick edition: `joystick/cad/exports/3mf/` (and `stl/`)
- rotary edition: `rotary/cad/exports/3mf/` (and `stl/`). The halo (`frame`), the bar
  spine and the two foot strips are the same parts in both editions; the deck
  (`top_plate`) and the tub (`base`) differ, and the
  rotary edition adds the knob. `ballast` is in both editions; each mesh follows
  that edition's centre module.

Or grab the zips from the [downloads page](https://worxbend.github.io/macropad-nyxilab/guide/downloads.html).

| Part | Colour | Bed footprint | Height | Orientation | Settings |
|---|---|---|---|---|---|
| `top_plate` (deck) | black | 159 × 100 mm | 31 mm | top face **down**, on a smooth sheet | 0.2 mm layers, 4 walls, 20 % gyroid, 5 top/bottom layers |
| `frame` (halo) | translucent or frosted white PETG | 158 × 99 mm | 2.4 mm | lying flat (as exported) | 0.2 mm, 100 % infill |
| `base` (tub) | silver or grey | 159 × 98 mm | 27.7 mm | floor down | 0.2 mm, 3 walls, 20 % infill |
| `foot_front`, `foot_back` | TPU 95A, any colour | 154 × 7.5 mm | 2 mm | as exported | 0.2 mm, 100 % infill |
| `bar_spine` | any | 72 × 25 mm | 6 mm | flat side down | 0.2 mm, 100 % infill |
| `ballast` | any | 149 × 88 mm | 19 mm | flat bottom down | 0.2 mm, 100 % infill |
| `knob` (rotary) | silver, like the tub | Ø48 mm | 18.7 mm | top face **down** | 0.12–0.16 mm layers, 4 walls, 30 % infill |

Material: PLA or PETG both work for the deck, the tub and the small parts. PETG is a
little tougher for the self-tapping screws and the clips of the switches; PLA gives
crisper edges. The halo wants translucent PETG, the foot strips TPU 95A. Approximate
filament use: deck ~60 g, halo ~4 g, tub ~70 g, foot strips ~3 g each, knob ~24 g,
ballast ~100 g (joystick) or ~107 g (rotary). The ballast figure is the solid mass:
print it at 100 % infill.

The suggested colourway (the one in the renders): black deck, frosted or translucent
halo glowing in the layer colour, silver tub, light keycaps, and a silver knob on the
rotary edition, which reads as a crown on the black deck.

**The halo is the light.** The two RGB sticks sit inside the case, pointing up, and
light the halo from inside: printed in translucent or frosted white PETG, it glows as a
thin line all around the pad in the layer colour (in the joystick edition light also
comes out around the stick). Print it at 100 % infill for an even glow; it is only
2.4 mm tall.

**Deck tips**
- The deck prints top face down, so the bed makes its show face. On a smooth glass or
  smooth PEI sheet it comes out glossy, like black glass, and the screens' black borders
  disappear into it. (A textured sheet gives a matte finish instead.)
- The 0.8 mm diamond-cut chamfer on the top edge is a 45° overhang in this orientation;
  it prints without supports.
- The 1.5 mm switch skin and the 2 mm display skin are the first layers – level the bed
  well and use a normal (not squished) first layer so the 14.0 mm holes stay accurate.
- The screw bosses stand up to 26 mm tall; print them at normal speed with the part fan on.

**Halo tips**
- Print it lying flat, as exported. It is a thin ring, so let the first layer go down
  slowly and keep it clean: any blob shows when it glows.

**Tub tips**
- Floor down, no supports. Use the brim only if your printer lifts corners; the 1.5 mm
  float chamfer around the bottom already compensates elephant's foot.
- The ceilings of the two foot-strip grooves under the floor are 7.6 mm bridges, and the
  USB-C port sits in the back wall – default bridge settings are fine.
- The signature under the tub is on the first layer: grooves 1.4 mm wide, 0.4 mm deep. Print the
  first layer at normal height and without extra squish, or the grooves close up.
- The four LED-stick posts and the Pico standoffs are small; slow down the outer walls
  a little if they come out stringy.

## The ballast

Print `ballast` flat bottom down, trenches up, at 100 % infill. The sloped top
prints without supports. Drop it into the tub after the LED sticks,
the centre module and the Pico are mounted, and before the halo and the deck go on. Press the
wires into the trenches (assembly, section 6). It stays clear of both LED sticks.
On the joystick edition the slicer shows two bodies: the main fill, and a strip that
sits between the left LED stick and the Pico. Print both.

## The knob (rotary edition)

- Print it **top face down** (as exported). The fluted grip then runs straight up the
  sides, the indicator dimple stays crisp, and the 45° shoulder prints without supports.
- Use fine layers (0.12–0.16 mm) for a smooth grip, 4 walls so the D-bore has solid
  walls, and no brim.
- The bore is a press fit on the 6 mm D-shaft and ends exactly at the shaft tip, so the
  knob stops at the right height (0.7 mm above the plate). Too tight or too loose? Change
  `Knob.bore_clear` in `rotary/cad/edition.py` (default 0.10 mm; 0.05 is tighter,
  0.20 looser), run `make cad-rotary` and reprint just the knob. It is a 30-minute print.
- Shaft lengths vary between KY-040 batches (15, 20 and 25 mm exist). Measure from the
  top of the encoder body to the shaft tip and set `EncoderKY040.shaft_len`.

## Print the fit tests first

`<edition>/cad/exports/3mf/fit-tests/` (≈1 h in total, a few grams each):

| Coupon | What to check |
|---|---|
| `fit_switch` | three cut-outs 13.9 / 14.0 / 14.1 mm – a switch should click in and not wobble |
| `fit_plate_d19` | 1.9" module drops into its pocket, glass touches the skin, the four M2 holes line up |
| `fit_plate_bar` | 2.25" module fits the pocket, the two M2 holes line up with the hole end |
| `fit_plate_joy` | joystick edition: the knob tilts fully in every direction without touching the bevel |
| `fit_plate_enc` | rotary edition: the KY-040 body drops into the square pocket, the washer and nut clamp it |
| `fit_usb` | Pico 2 on its standoffs, USB-C receptacle sits in the port, a cable plugs in fully |
| `fit_joystick` | joystick edition: the KY-023 holes line up with the four posts |
| `fit_led` | an LED stick lies flat on the two posts and both holes line up |

For the rotary edition, also print the knob early: it is the best test of the shaft fit.

If a coupon is off, measure the part and change the matching value in
`common/cad/macropad_cad/params.py` or the edition's `edition.py` (values marked
`MEASURE` are the likely suspects – see
[design.md](design.md#dimensions-that-came-from-photos-measure-these)), then `make cad`.
Common adjustments:

- switches loose / tight → `MXSwitch.hole` (13.9–14.1)
- modules too tight in their pockets → `PrintTol.pocket` (default 0.25)
- deck lip too tight in the halo, or the bosses tight in their saddles → `PrintTol.fit` (default 0.20)
- foot strips loose / tight in their grooves → `Case.foot_fit` (default 0.05 per side)
- LED stick holes don't match the posts → `LedStick.hole_pitch` / `hole_y`

## Heat-set inserts

Eight **M3 × 5.7 × 4.6 mm** inserts (Ruthex RX-M3x5.7 / CNC Kitchen standard M3) go into
the lower ends of the deck's bosses (hole Ø4.0 × 6.2, with a lead-in chamfer).
Lay the deck top-down on the table: the bosses lean 10° (they are vertical in the
assembled case), so tilt the soldering iron to follow the boss axis. Press to flush,
let cool.

No inserts? Change `Fasteners.insert_d` to `2.6` and use M3 self-tapping screws
(e.g. M3 × 8 countersunk plastite) – fine for a few assembly cycles.
