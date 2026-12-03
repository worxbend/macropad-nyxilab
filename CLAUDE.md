# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Git commits and pull requests

Do not add any Claude/AI attribution to commits or PRs in this repo. That means no `Co-Authored-By: Claude ...` trailers, no "Generated with Claude Code" lines, and no other mention of Claude in commit messages or PR descriptions.

## Project overview

Monorepo for a hand-wired macropad: 12 MX keys, a 1.9" 170x320 ST7789 and a 2.25" 76x284 ST7789P3 display,
two 8 x WS2812B LED sticks on the base, Raspberry Pi Pico 2 (RP2350, USB-C clone; RP2040 Pico also supported).
Two editions differ only in the centre control: **joystick** (KY-023) and **rotary** (KY-040 encoder + printed knob).
Four projects plus the shared code, and the host bridge:

- `joystick/cad`, `rotary/cad` - one `edition.py` each (the centre control's geometry, checks, drawing notes), a
  `build.py`, and the committed outputs in `exports/` (STL, 3MF, FreeCAD, GLB, blueprints, manifest, checks; STEP is gitignored,
  built by `build.py step` in the release job).
- `joystick/firmware`, `rotary/firmware` - PlatformIO projects: `include/config.h` (pins), `src/keymap.cpp`, the
  centre control (`stick.cpp` / `knob.cpp` implementing `app::Centre`), `main.cpp` (4 lines), `test/`, `dist/` (UF2s).
- `common/cad/macropad_cad` - the shared case model (build123d), which calls the edition through `Edition` hooks.
- `common/firmware/lib` - the shared firmware as PlatformIO libraries: `nyx_core` (engine, keymap types, LED effects;
  pure C++, tests in `common/firmware/test`), `nyx_hw` (matrix, USB HID, settings), `nyx_ui` (renderer, panels, LEDs),
  `nyx_app` (the application loop; `app::Centre` is the edition interface).
- `host/` - `nyxd`, the optional Linux daemon (a Rust crate: `nyxd` + `nyxctl` binaries) that feeds the HOST layer's
  dashboard over a vendor HID interface (system metrics, sway workspaces via sway IPC, the MPRIS player via a `playerctl`
  child) and runs commands for `HOST(n)` keys; `nyxctl` talks to it over a Unix socket.
  Design + protocol: `docs/host-bridge.md`.
- `pcb/` - the PCB version (no hand wiring): fit check outputs per edition, `netlist.json` / `pinout.md`, the four
  KiCad boards in `pcb/kicad/`, order files in `pcb/fab/`; guide `docs/pcb-build.md`.
- `docs/` - guides (design, printing, build guide, PCB build, soldering, wiring, assembly, host bridge), generated images in `docs/images/<edition>/` and
  `docs/images/` (wiring diagrams, wiring maps, soldering figures), `docs/viewer.html` (both editions).
- `web/` - the product page (`index.html`, `site.css`, `site.js`; plain HTML, no build step), copied to the site root.
  Its renders and the two scroll-scrubbed frame sequences are `docs/images/site/` from `tools/site_renders.py`.
- `tools/` - `ui_sim/`, `wiring_diagram.py`, `wiring_map.py`, `soldering_figures.py`, `build_viewer.py`,
  `build_site.py` (the website: product page at the root, guides + viewer + downloads under `guide/`, old root
  URLs kept as redirects; fails on a broken local link;
  `.github/workflows/pages.yml` builds it on pull requests and deploys `site/` to GitHub Pages on push to main),
  `serve_site.py` (live-reload dev server), `site_renders.py`.

## Commands

```bash
make setup              # .venv (build123d, manifold3d, trimesh, moderngl, markdown) + PlatformIO
make cad                # both editions: checks + exports + renders + drawings  (= python <ed>/cad/build.py all)
make cad-joystick CMD=check   # one edition, one step (check | export | render | drawings | all); cad-rotary likewise
make cad-check          # 241 (joystick) / 266 (rotary) interference pairs + clearances + printability; non-zero exit on failure
make firmware           # both editions for the Pico 2 -> <ed>/firmware/dist/nyxilab-macropad-<ed>-pico2.uf2
make firmware-all       # + the RP2040 builds; firmware-joystick, firmware-rotary(-pico), flash-joystick, flash-rotary
make test               # native tests: common (80), joystick (11), rotary (10), mocked hardware (32 + 35 groups), host daemon (41, cargo)
make test-sanitize      # the native C++ tests again under ASan + UBSan
make host-run           # nyxd from the source tree (cargo run); host-install = cargo install --path host
make docs               # ui-sim + diagrams (wiring, wiring maps, soldering figures) + viewer + site-renders + site
make site               # site/ for GitHub Pages; python3 -m http.server -d site to look at it
make site-dev           # work on the site: build, serve on :8000, rebuild + reload the browser on every save
make site-renders       # docs/images/site (product-page renders + frame sequences); rerun after a CAD change
make pcb                # PCB version: outlines, connectors, cable routes, fit check, PCB ballast, nets (pcb/)
make pcb-kicad          # the four KiCad boards, routed by Freerouting, with KiCad's DRC (KiCad 10, system Python)
make pcb-fab            # order files per board (Gerbers, drill, pick-and-place, BOM) + docs/images/pcb renders
```

CI (`.github/workflows/ci.yml`) installs Python tools only from the hash-locked, wheel-only files in
`.github/requirements/*.txt`; to change a version, edit the `.in` file and re-run the `uv pip compile` command
in its header.

FreeCAD export runs only when `freecadcmd` is on PATH or `FREECAD_CMD` is set (otherwise the previous document
is kept). Renders need EGL (GPU or Mesa).

## Architecture

### CAD
`common/cad/macropad_cad`: `params.py` (shared dimensions; `MEASURE` = from photos, verify) -> `layout.py`
(`Layout(edition)`: derived positions; plate frame `u,v,w` on the tilted top surface, world X right / Y back / Z up)
-> `components.py` (reference models + keep-outs) -> `parts.py` (`top_plate`, `frame`, `base`, `bar_spine`, `ballast`, `foot_*` in world
coordinates; `print_pose` orients them). `ballast.py` is the drop-in weight and the cable lanes. `edition.py` defines the `Edition` hooks: `plate_cuts`, `base_features`,
`parts`, `components`, `keepouts`, `sweep`, `fit_tests`, `clearances`, drawing notes. `checks.py` must stay green
for both editions after any change; `<ed>/cad/exports/checks.json` and `manifest.json` feed the viewer.
Key design facts: the case is a tub (`base`: floor + walls, USB-C port), a thin halo ring (`frame`: 2.4 mm,
translucent, set 0.5 mm back as a shadow line) and the deck (`top_plate`, printed face down: glossy show face); two
TPU foot strips (`foot_front`/`foot_back`) sit in grooves over the screw heads. Every visible edge is a 45 degree
chamfer (round-overs do not print on the bed side). Screw bosses belong to the deck and are world-vertical (all 8
case screws M3x8, heads at the groove floor); the halo is the compression member between deck and tub rim; the
boss saddles in the halo and the tub walls locate both, the deck's 2.5 mm lip locates the halo (deeper, it would
reach where the PCB version's switch boards end). The interior envelope (wall line, bosses, floor, plate underside)
is what the components and the PCB version fit into: change the exterior freely, the interior only with
`make cad-check` and `make pcb`. The joystick stands on posts from the base (plate bosses would hit the dome sweep);
the KY-040 is panel-mounted (M7 nut on a 2 mm clamp section, square key pocket from below); the knob's bore ends at
the shaft tip so presses reach the switch; the LED sticks sit on 3 mm posts either side of the Pico; the Pico clone
has no USB-end holes, so the tub's thin USB wall captures the receptacle. The corner radius (7) is the most the
corner bosses allow. The committed STLs are the regression reference: change them only on purpose.

### Firmware
- Actions are 32-bit (`type:8 | arg:24`, `keycodes.h`). A layer is `{name, colour, CentreDef, keys}`; `CentreDef` is
  `STICK(mode)` or `KNOB(cw, ccw, press, label)`. `ActType::Centre` actions (`JOY()`, `KNOB_PRESET()`, `KNOB_CYCLE`)
  go to `EngineHost::on_centre`, which `nyx_app` forwards to the edition's `Centre::on_mode`.
- `engine.cpp`: layers, tap-hold with hold-on-other-key, macros, knob binding resolution (`encoder_binding`), queued
  taps, wheel steps -> `HidState`. Presets are injected with `set_encoder_presets` (rotary only).
- `nyx_app/app.cpp`: core 0 = scan/debounce/engine/`Centre::task`/USB/console/UI snapshot, core 1 = displays + LEDs.
  `Settings.centre_modes[]` = stick mode or knob preset per base layer; `Settings.centre[16]` = the Centre's bytes
  (joystick calibration / knob direction).
- The project's `include/config.h` is on the include path of the libraries (`-I${PROJECT_DIR}/include`). Pin maps are
  only there; `tools/wiring_diagram.py` parses both and asserts the shared pins agree - keep `docs/wiring.md` in sync.
- The core defines `USB_MANUFACTURER`/`USB_PRODUCT` macros; don't reuse those names.
- Host bridge: `core/host_proto.h` is the protocol's source of truth and `host/src/protocol.rs` must match it
  (`host/tests/interop.rs` compiles the C++ parser and runs it against the Rust encoder). `make test-host` also runs
  clippy with `-D warnings` and `cargo fmt --check` (rustfmt.toml: 120 columns). `hw/host_hid` is a second HID interface (usage page
  0xFF4E) registered before `usb_begin()`; its receive callback runs in TinyUSB's soft IRQ, hence the SPSC ring.
  Any `Layer.view` but `View::Keys` (`Host`, `Sway`, `Player`: `mp::is_host_view`) is a dashboard page; such layers are
  skipped by `LNEXT` while no daemon is linked. The HOST layer is three pages (`L_SWAY`, `L_PLAYER` have `page_of = L_HOST`).
  Adding a layer shifts `FN_LAYER`: UI scenes use `mp::FN_LAYER`, never a number.
