# Recreate the board comparisons

Both boards use the same camera, lighting and scale. The script imports the KiCad models together in one Blender scene. The component envelopes approximate the modules. The drawings are CAD illustrations of unbuilt prototypes.

![Populated boards](compare-boards.png)

![Bare boards](compare-bare.png)

Use KiCad 9.0.7 and Blender 4.0 from the project root. Export the two scenes into a local build directory. The script writes the final comparisons into `docs`. Add `draft` at the end of either Blender command for a small preview in the build directory.

```sh
mkdir build
kicad-cli pcb export glb -f -o build/a2.glb --include-pads --include-silkscreen --include-soldermask --cut-vias-in-body --user-origin 100x70mm hardware/Keelbit.kicad_pcb
kicad-cli pcb export glb -f -o build/b1.glb --include-pads --include-silkscreen --include-soldermask --cut-vias-in-body --user-origin 100x70mm hardware/B1/Keelbit-B1.kicad_pcb
blender -b --factory-startup --python-exit-code 1 -P tools/render_case.py -- build/a2.glb boards build/b1.glb
kicad-cli pcb export glb -f -o build/a2-bare.glb --no-components --include-pads --include-silkscreen --include-soldermask --cut-vias-in-body --user-origin 100x70mm hardware/Keelbit.kicad_pcb
kicad-cli pcb export glb -f -o build/b1-bare.glb --no-components --include-pads --include-silkscreen --include-soldermask --cut-vias-in-body --user-origin 100x70mm hardware/B1/Keelbit-B1.kicad_pcb
blender -b --factory-startup --python-exit-code 1 -P tools/render_case.py -- build/a2-bare.glb bare build/b1-bare.glb
```

See the [A2 enclosure](../enclosure) and [B1 enclosure](../enclosure/B1) for the assembly renders, printing instructions and STEP files.
