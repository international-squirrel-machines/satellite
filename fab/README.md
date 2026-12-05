# Fab package — ISM Satellite bus board (#31)

| File | Use |
|------|------|
| `ism-satellite-bus-gerbers.zip` | Study Gerber + Excellon upload package |
| `ism-satellite-bus-cpl.csv` | Centroid / pick-and-place (satellite-unique) |
| `BOM.csv` | SMT BOM stub (educational) |

## Scope limits (hard)

- Civilian / educational bus board only
- Payload = **mass / power / data** stubs — no weapons, seekers, guidance-to-target, warheads, or fuzing
- **No** ITAR/EAR bus or payload designs
- **Not** a production fab release — study Gerbers for CI/fab-diff practice

## Centroid

Board placements live in `kicad/ism-satellite-bus.kicad_pcb`. Regenerate the CPL
from those placements (do not copy sibling vehicle placeholders):

```bash
python3 scripts/generate_satellite_bus_cpl.py
python3 scripts/generate_satellite_bus_cpl.py --check
```

## Regenerate Gerbers

Requires KiCad 8 `kicad-cli` and the pinned `ism-kicad-library` checkout symlinked
as `common/`:

```bash
PCB=kicad/ism-satellite-bus.kicad_pcb
mkdir -p fab/gerbers_tmp
kicad-cli pcb export gerbers -o fab/gerbers_tmp/ \
  -l F.Cu,B.Cu,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts,F.Paste,B.Paste "$PCB"
kicad-cli pcb export drill -o fab/gerbers_tmp/ --format excellon --excellon-units mm "$PCB"
(cd fab/gerbers_tmp && zip -q ../ism-satellite-bus-gerbers.zip *)
rm -rf fab/gerbers_tmp
kicad-cli pcb export pos -o fab/ism-satellite-bus-cpl.csv \
  --format csv --units mm --side both "$PCB"
```
