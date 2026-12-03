"""Write every deliverable into the edition's ``exports`` folder.

step/     editable B-rep solids (assembled position) + full colour assembly
stl/      print-ready meshes, already oriented on the bed
3mf/      print-ready, named and coloured (open directly in Bambu/Prusa/Orca)
gltf/     coloured assembly for the web viewer
freecad/  native FreeCAD document (needs FreeCAD; see ``freecad_doc.py``)
"""

from __future__ import annotations

import copy
import json
import os
import shutil
import subprocess
from pathlib import Path

from build123d import Color, Compound, Mesher, Pos, export_gltf, export_step, export_stl
from OCP.BRepTools import BRepTools

from . import components, fit_tests, parts
from .layout import Layout
from .render import hex_rgb
from .style import component_color, part_color

PLA_DENSITY = 1.24  # g/cm3

PRINT_NOTES = {
    "top_plate": "The deck. Print top face DOWN (as exported) on a smooth sheet: that face becomes the glossy show "
                 "face. Black PETG or PLA. 0.2 mm layers, 4 walls, 20% gyroid. Heat-set 8x M3 inserts into the boss ends.",
    "frame": "The halo. Print as exported (lying flat). Translucent or frosted white PETG: the LED sticks light it. "
             "0.2 mm layers, 100% infill (it is only 2.4 mm tall).",
    "base": "The tub. Print as exported (floor down). Silver or grey. 0.2 mm layers, 3 walls, 20% infill.",
    "foot_front": "TPU 95A, as exported, 100% infill. Press into the front groove over the screw heads.",
    "foot_back": "TPU 95A, as exported, 100% infill. Press into the back groove over the screw heads.",
    "bar_spine": "Print as exported (flat side down). 100% infill or 5 walls - it is a small spring clamp.",
    "ballast": "Print flat bottom down, 100% infill. Trenches face up; no supports. "
               "Drop into the base after the LEDs, centre module and Pico are mounted.",
}


def _colored(shape, name: str, hex_color: str):
    s = copy.copy(shape)
    s.label = name
    s.color = Color(*hex_rgb(hex_color))
    return s


def assembly(L: Layout, with_components: bool = True) -> Compound:
    printed = [_colored(p, n, part_color(L.ed, n)) for n, p in parts.all_parts(L).items()]
    children = [Compound(label="printed_parts", children=printed)]
    if with_components:
        groups = []
        for cname, pieces in components.placed_components(L).items():
            kids = [_colored(s, f"{cname} {pn}", component_color(L.ed, cname.split(" ")[0], pn)) for pn, s in pieces.items()]
            groups.append(Compound(label=cname, children=kids))
        children.append(Compound(label="components", children=groups))
    return Compound(label=f"nyxilab_macropad_{L.ed.name}", children=children)


def assembly_flat(L: Layout, with_components: bool = True) -> Compound:
    """Same content as ``assembly`` but one level deep: the glTF writer drops deeper nesting.
    Leaf labels keep the grouping ("switch K00 housing", "joystick knob", ...)."""
    asm = assembly(L, with_components)
    leaves = list(asm.children[0].children)
    if with_components:
        for group in asm.children[1].children:
            leaves += list(group.children)
    return Compound(label="nyxilab_macropad", children=leaves)


def _fresh_mesh(shape):
    """Drop cached triangulations (checks and STL export leave finer ones behind), so the
    glTF tessellation only depends on its own deflection settings."""
    BRepTools.Clean_s(shape.wrapped)
    return shape


def _write_3mf(path: Path, items: list[tuple[str, object, str]]):
    mesher = Mesher()
    for name, shape, color in items:
        mesher.add_shape(_colored(shape, name, color), linear_deflection=0.01, angular_deflection=0.08)
    mesher.write(str(path))


def _part_step(out: Path, L: Layout, name: str, part) -> None:
    export_step(_colored(part, name, part_color(L.ed, name)), str(out / "step" / f"{name}.step"))


def _assembly_steps(out: Path, L: Layout) -> None:
    asm = assembly(L)
    export_step(asm, str(out / "step" / "macropad_assembly.step"))
    comps_only = Compound(label="reference_components", children=[c for c in asm.children if c.label == "components"])
    export_step(comps_only, str(out / "step" / "reference_components.step"))


def export_steps(out: Path, L: Layout, verbose: bool = True) -> None:
    """Only the STEP files (each part in world coordinates, the assembly, the reference components).
    They are not committed: the release job builds them with ``build.py step``."""
    out = Path(out)
    (out / "step").mkdir(parents=True, exist_ok=True)
    for name, part in parts.all_parts(L).items():
        _part_step(out, L, name, part)
        if verbose:
            print(f"  step/{name}.step")
    _assembly_steps(out, L)
    if verbose:
        print("  step/macropad_assembly.step, step/reference_components.step")


def export_all(out: Path, L: Layout, freecad: bool = True, verbose: bool = True) -> dict:
    out = Path(out)
    notes = {**PRINT_NOTES, **L.ed.print_notes}
    for sub in ("step", "stl", "stl/fit-tests", "3mf", "3mf/fit-tests", "gltf", "freecad"):
        (out / sub).mkdir(parents=True, exist_ok=True)
    manifest: dict = {"layout": L.summary(), "parts": {}, "fit_tests": {}}

    world = parts.all_parts(L)
    for name, part in world.items():
        _part_step(out, L, name, part)
        posed = parts.print_pose(name, part, L)
        export_stl(posed, str(out / "stl" / f"{name}.stl"), tolerance=0.01, angular_tolerance=0.08)
        _write_3mf(out / "3mf" / f"{name}.3mf", [(name, posed, part_color(L.ed, name))])
        bb = posed.bounding_box()
        manifest["parts"][name] = {
            "bed_footprint_mm": [round(bb.size.X, 1), round(bb.size.Y, 1)],
            "height_mm": round(bb.size.Z, 1),
            "volume_cm3": round(part.volume / 1000, 1),
            "solid_mass_g_pla": round(part.volume / 1000 * PLA_DENSITY, 0),
            "notes": notes[name],
        }
        if verbose:
            print(f"  {name:10s} {bb.size.X:6.1f} x {bb.size.Y:5.1f} x {bb.size.Z:5.1f} mm  {part.volume / 1000:6.1f} cm3")

    for name, fn in fit_tests.for_layout(L).items():
        coupon = fn(L)
        bb = coupon.bounding_box()
        coupon = Pos(0, 0, -bb.min.Z) * coupon
        export_stl(coupon, str(out / "stl" / "fit-tests" / f"{name}.stl"), tolerance=0.01, angular_tolerance=0.08)
        _write_3mf(out / "3mf" / "fit-tests" / f"{name}.3mf", [(name, coupon, "#E8B64C")])
        manifest["fit_tests"][name] = [round(bb.size.X, 1), round(bb.size.Y, 1), round(bb.size.Z, 1)]

    _assembly_steps(out, L)
    export_gltf(_fresh_mesh(assembly_flat(L)), str(out / "gltf" / "macropad_assembly.glb"), binary=True,
                linear_deflection=0.05, angular_deflection=0.3)
    export_gltf(_fresh_mesh(assembly_flat(L, with_components=False)), str(out / "gltf" / "macropad_case.glb"), binary=True,
                linear_deflection=0.03, angular_deflection=0.2)

    if freecad:
        fc = export_freecad(out, L, verbose=verbose)
        kept = out / "freecad" / f"nyxilab_macropad_{L.ed.name}.FCStd"  # a previous build's document, if FreeCAD is absent
        fc = str(kept) if not os.path.isabs(fc) and kept.exists() else fc
        manifest["freecad"] = os.path.relpath(fc, out.parent) if os.path.isabs(fc) else fc
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


def find_freecad() -> str | None:
    cand = [os.environ.get("FREECAD_CMD"), shutil.which("freecadcmd"), shutil.which("FreeCADCmd")]
    return next((c for c in cand if c and Path(c).exists()), None)


def export_freecad(out: Path, L: Layout, verbose: bool = True) -> str:
    fc = find_freecad()
    if not fc:
        msg = "skipped (set FREECAD_CMD to freecadcmd to build the .FCStd)"
        if verbose:
            print("  FreeCAD:", msg)
        return msg
    job = {
        "out": str((out / "freecad" / f"nyxilab_macropad_{L.ed.name}.FCStd").resolve()),
        "parts": [{"name": n, "step": str((out / "step" / f"{n}.step").resolve()), "color": hex_rgb(part_color(L.ed, n))}
                  for n in parts.all_parts(L)],
        "components_step": str((out / "step" / "reference_components.step").resolve()),
        "params": {k: v for k, v in L.summary().items() if isinstance(v, (int, float))},
        "edition": L.ed.name,
    }
    job_file = out / "freecad" / "_job.json"
    job_file.write_text(json.dumps(job))
    script = Path(__file__).with_name("freecad_doc.py")
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", MACROPAD_FC_JOB=str(job_file.resolve()))
    Path(job["out"]).unlink(missing_ok=True)
    # FreeCAD's GUI layer captures print(), so success = a freshly written document
    proc = subprocess.run([fc, str(script)], env=env, capture_output=True, text=True, timeout=900)
    job_file.unlink(missing_ok=True)
    ok = proc.returncode == 0 and Path(job["out"]).exists()
    if verbose:
        print("  FreeCAD:", "wrote " + job["out"] if ok else "FAILED\n" + proc.stdout[-2000:] + proc.stderr[-2000:])
    return job["out"] if ok else "failed"
