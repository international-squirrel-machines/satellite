# ISM Satellite — KiCad (OBC / EPS / radio) (#31)

Civilian / educational **bus** study board for ISM-SAT-1. Open with **KiCad 8**.

## Scope / weapons boundary (hard)

- Bus electronics stubs only: OBC, EPS sense/control, radio UART, magnetorquer PWM, payload enable
- Payload = **mass / power / data** stubs — enable line is a bus power gate, not a weapon interface
- **No** weapons, seekers, guidance-to-target, warheads, or fuzing
- **No** ITAR/EAR bus or payload designs
- ADCS channel is coarse magnetorquer-class — **not** weapons pointing

## Libraries

Pin [`ism-kicad-library`](https://github.com/international-squirrel-machines/ism-kicad-library)
at `75ca793` (or newer) and symlink the checkout root as `common/` at the repo root.

| File | Role |
|------|------|
| `sym-lib-table` | `${KIPRJMOD}/../common/kicad/ISM.kicad_sym` + stock KiCad 8 symbol libs |
| `fp-lib-table` | `${KIPRJMOD}/../common/kicad/ISM.pretty` + stock KiCad 8 footprint libs |

Study schematic symbols remain embedded in `ism-satellite-bus.kicad_sch`. Footprint
geometry for the bus stubs is embedded in the PCB; lib ids prefer stock packages
where they exist (`Package_DFN_QFN`, `Connector_PinHeader_2.54mm`, `MountingHole`).

## Schematic / PCB (`ism-satellite-bus`)

Satellite-unique 3U placement: OBC mid-port, IMU toward +Z, radio on the antenna
edge, harness headers starboard.

| Net / header | Role |
|--------------|------|
| I2C | IMU / sensors stub |
| SPI | Flash / secondary bus stub |
| J1 `I2C_EPS` | EPS telemetry / control stub |
| J2 `UART_RADIO` | TT&C radio UART stub |
| J3 `PWM_MTQ` | Magnetorquer drive stub (coarse ADCS) |
| J4 `GPIO_PL_EN` | Payload bus-power enable stub |
| 3V3 / 5V / GND | Rails with PWR_FLAG |

Regenerate the centroid after moving parts:

```bash
python3 scripts/generate_satellite_bus_cpl.py
```
