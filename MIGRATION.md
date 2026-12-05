# Migration evidence

Civilian 3U bus, teaching power budget and payload mass/power/data placeholders.

Standalone history began from the original ISM `satellite/` subtree at revision
`1e7f6c93bb9fa88a6060b67d5cb8532861da5914`. Byte-for-byte study-output parity
against that monorepo checkout was retired after the split; this repository now
pins [`ism-kicad-library`](https://github.com/international-squirrel-machines/ism-kicad-library)
(`75ca793`) as `common/` and regenerates the bus CPL from the satellite PCB.

KiCad project files keep embedded study symbols/footprint geometry for the
educational bus stubs. Shared ISM assets resolve through `common/kicad/` plus
stock KiCad 8 libraries. Payload remains mass / power / data only.
