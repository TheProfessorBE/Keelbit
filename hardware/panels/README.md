# Paired A2 and B1 layouts

Both contain one A2 above one B1. Each 58 × 74 mm piece yields two 58 × 36 mm boards after separation. Quantity five yields five of each. The two **individual** ZIPs are the simplest option for a case fit. They arrive with all four rounded corners routed.

| Upload | Order setting | Separation |
|---|---|---|
| [A2](../fab/Keelbit-A2-JLCPCB.zip) and [B1](../B1/fab/Keelbit-B1-JLCPCB.zip) separately | Single PCB, one design per ZIP | Ready to assemble |
| [Hand-cut](Keelbit-A2-B1-HandCut.zip) | Single PCB, one solid outline with ink guides | Cut and trim both boards yourself |
| [Tabs](Keelbit-A2-B1-Tabs.zip) | Panel by customer, two designs | Two perforated bridges and a routed central slot |

Choose **one** option. Use 1.6 mm FR-4, 1 oz, two layers, bare board without assembly. Check the preview and total with shipping. JLCPCB describes the [single-outline prototype option](https://jlcpcb.com/help/article/pcb-panelization) and [mixed-design panel pricing](https://jlcpcb.com/help/article/different-design-in-your-pcb-files). A panel with separable layouts may cost more. The 58 mm width falls below [the 70 mm V-cut minimum](https://jlcpcb.com/blog/v-cut-panelization-standards).

Separate the bare boards before assembly. On the hand-cut version, the dashed centre is the initial cut. Trim the waste strip back to both solid guides. Follow the corner marks to clear the case radii. Use suitable FR-4 cutting equipment, eye protection and dust extraction. Check the finished dimensions before fitting parts. On the tabbed version the 2 mm channel leaves two bridges, each with a row of five 0.60 mm non-plated holes on 1.10 mm pitch at both ends. Support the PCB while separating and remove any protruding tabs.

## Regenerate and check

Run `tools/panel.py` with the Python distributed with KiCad 9 and `kicad-cli` on PATH. Pass `--cli` to specify the CLI location. The generator reads both individual boards and uses new, electrically independent ground zones with 0.70 mm setbacks along the join. It preserves the component, trace and drill locations. Both single-board checks and both panel layout checks must pass. Run `python tools/check_pair.py` with standard Python to check the packaged layers, outlines, pad assignments, separation strip and drill coordinates.

The variants have passed these software checks. Neither has been manufactured or separated.
