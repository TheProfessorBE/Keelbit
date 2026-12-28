# Keelbit A2 desktop enclosure

Building the Ebyte version? Use the same base with a [B1 lid](B1).

![Exploded CAD render of the SMA lid, populated A2 board and base](../docs/case-exploded.png)

The assembled case measures **62.7 × 40.7 × 22.8 mm** with the right-angle SMA lid or **62.7 × 40.7 × 16.4 mm** with the wire lid, excluding the connector, antennas and cable. The populated board in this render comes from KiCad. The enclosure meshes come from the printable files. The antenna leads and fasteners are omitted in the exploded view. This is a vented indoor prototype. It has not been printed or weatherproofed.

## Print two parts

| Part | Printable STL | Editable STEP |
|---|---|---|
| Base for either version | [base.stl](base.stl) | [base.step](base.step) |
| Lid for 45–46 cm wire, 3.2 mm top opening | [lid-wire.stl](lid-wire.stl) | [lid-wire.step](lid-wire.step) |
| Lid for right-angle SMA jack, 13 mm side opening | [lid-sma.stl](lid-sma.stl) | [lid-sma.step](lid-sma.step) |

Use the base and **one** lid. STLs are already oriented for printing in millimetres. The base sits on its floor, and each lid sits lettering down with the posts pointing up. Start with PLA or PETG, 0.2 mm layers, three walls and 15–25% infill. Try printing without supports. The thin lettering and recessed screw heads may need adjustment for your nozzle. The render shows optional light paint in the engraving.

## Assemble

1. Check the carrier alone in the base. The four mounting holes align with the posts. The XIAO USB-C socket faces the 14 mm opening. The design assumes direct soldering with no headers. Trim protruding pins well clear of the floor.
2. Connect the XIAO's 2.4 GHz antenna and guide the small coax through the 3.5 mm side slot. Mount the antenna outside, away from the VHF antenna. Leave some slack at the small connector. Keep the lead clear of the two button holes.
3. On the wire version, thread the whip through the lid. The small tab closes the side cutout. On the SMA version, lower the soldered jack into the open slot opposite USB-C. Fit the tall lid, then connect the cable. The 13 × 13 mm side opening clears a plug of up to 12 mm across the corners in CAD. Check knurling and strain relief too. Hold the jack when tightening.
4. Use four **2.5 × 18 mm** thread-forming screws for the **SMA** lid or **2.5 × 12 mm** for the **wire** lid. Lengths are measured under the head. Longer screws can pierce the base. Choose plastic-compatible threads with heads under 5.4 mm in diameter and at most 1.7 mm high. The pilot diameter is 2.1 mm. Verify on a scrap print since filament, screw profile and printer tolerances vary. Tighten by hand and stop before the PCB bends.
5. The two small access holes line up with RST and BOOT on the standard XIAO ESP32C3. Verify their position before using a nonconductive pointer. The RP2040 bench board has a different button layout.

## CAD and checks

Run from the root of the repository. The Python script regenerates the STLs, STEP files and [dimensions](dimensions.json). STEP parts share the assembled coordinate system. CadQuery uses the installed Arial font for engraving. A substitute font can change text geometry.

```sh
python -m pip install cadquery==2.6.1 trimesh
python enclosure/case.py
python -m unittest discover -s tests -p test_fabrication.py -v
```

The script verifies closed single solids, mesh volumes and intersections against the board, module bodies, USB plug, antenna exit, buttons and RF connector envelopes. It checks clearance for the pre-soldered connector during insertion, a 12 mm mating plug and screwdriver access. The standard-library test also checks every mesh edge and the dimensions of each shipped STL. Physical fit and screw retention remain unverified.

### Render the assembly

With KiCad 9.0.7 and Blender 4.0, run from the repository root. The position of the export origin matters. The script checks the imported board size and height. Add `draft` at the end of either Blender command for a lower-resolution preview beside the GLB.

```sh
kicad-cli pcb export glb -f -o board.glb --include-pads --include-silkscreen --include-soldermask --cut-vias-in-body --user-origin 100x70mm hardware/Keelbit.kicad_pcb
blender -b --factory-startup --python-exit-code 1 -P tools/render_case.py -- board.glb pair
blender -b --factory-startup --python-exit-code 1 -P tools/render_case.py -- board.glb exploded
```

The original mechanical design is licensed under [CERN-OHL-P-2.0](../LICENSES/CERN-OHL-P-2.0.txt).
