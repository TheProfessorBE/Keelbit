# B1 enclosure · E22-170M22S

[Shared base STL](../base.stl) · [SMA lid STL](lid-sma.stl) · [Wire lid STL](lid-wire.stl) · [Base STEP](../base.step) · [SMA STEP](lid-sma.step) · [Wire STEP](lid-wire.step)

![Closed B1 with the right-angle SMA and a second B1 board seated in the shared base](../../docs/b1-case-pair.png)

The [B1 carrier](../../hardware/B1) shares the A2 base, mounting holes, USB-C, button locations and connector alignment. The B1 lids identify the E22 build. Print one base and one lid. The STLs are oriented for printing, and the STEP parts share the assembled coordinate system. Check the [printing and assembly guide](../README.md#assemble) for head diameter, insert direction and antenna routing.

| Version | Outside dimensions, excluding connectors | Four screws |
|---|---|---|
| Right-angle SMA | 62.7 × 40.7 × 22.8 mm | 2.5 × 18 mm |
| Wire | 62.7 × 40.7 × 16.4 mm | 2.5 × 12 mm |

The modeled SMA plug has a 12 mm outside diameter. Check your cable, especially the knurling. Feed the separate Wi-Fi antenna lead out through the small side slot. The radio's IPEX stays empty. Both covers are indoor prototypes. CAD checks passed for the shared base, E22 body, bypass parts, Wi-Fi lead, mating plug or wire, driver access and screw depth. No physical print has been tested.

![B1 cover, populated board and base shown apart](../../docs/b1-case-exploded.png)

Run with CadQuery 2.6.1 and trimesh, KiCad 9 and Blender 4.0 from the project root.

```sh
python enclosure/case.py --b1
kicad-cli pcb export glb -f -o board.glb --include-pads --include-silkscreen --include-soldermask --cut-vias-in-body --user-origin 100x70mm hardware/B1/Keelbit-B1.kicad_pcb
blender -b --factory-startup --python-exit-code 1 -P tools/render_case.py -- board.glb pair b1
blender -b --factory-startup --python-exit-code 1 -P tools/render_case.py -- board.glb exploded b1
```

[Original hardware license](../../LICENSES/CERN-OHL-P-2.0.txt)
