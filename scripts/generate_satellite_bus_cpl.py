#!/usr/bin/env python3
"""Generate fab/ism-satellite-bus-cpl.csv from the satellite bus PCB placements.

Reads footprint (at X Y [R]) + Reference/Value from kicad/ism-satellite-bus.kicad_pcb
and writes a JLCPCB-style centroid CSV. Mounting holes with exclude_from_pos_files
are omitted. Positions are board-local (KiCad Y flipped for the fab CSV).
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PCB = ROOT / "kicad" / "ism-satellite-bus.kicad_pcb"
OUT = ROOT / "fab" / "ism-satellite-bus-cpl.csv"

FOOTPRINT_RE = re.compile(
    r'\(footprint "(?P<lib>[^"]+)"(?P<body>.*?)(?=\n  \(footprint |\n  \(segment |\n  \(via |\n\))',
    re.S,
)
AT_RE = re.compile(r"\(at (?P<x>-?[\d.]+) (?P<y>-?[\d.]+)(?: (?P<rot>-?[\d.]+))?\)")
REF_RE = re.compile(r'\(property "Reference" "(?P<ref>[^"]+)"')
VAL_RE = re.compile(r'\(property "Value" "(?P<val>[^"]+)"')
PKG_RE = re.compile(r'^[^:]+:(?P<pkg>.+)$')


def parse_placements(text: str) -> list[dict[str, str | float]]:
    rows: list[dict[str, str | float]] = []
    for match in FOOTPRINT_RE.finditer(text):
        body = match.group("body")
        if "exclude_from_pos_files" in body:
            continue
        at = AT_RE.search(body)
        ref = REF_RE.search(body)
        val = VAL_RE.search(body)
        if not (at and ref and val):
            raise SystemExit("footprint missing at/Reference/Value")
        lib = match.group("lib")
        pkg_match = PKG_RE.match(lib)
        package = pkg_match.group("pkg") if pkg_match else lib
        rows.append(
            {
                "Ref": ref.group("ref"),
                "Val": val.group("val"),
                "Package": package,
                "PosX": float(at.group("x")),
                "PosY": -float(at.group("y")),
                "Rot": float(at.group("rot") or 0.0),
                "Side": "top",
            }
        )
    rows.sort(key=lambda row: (str(row["Ref"][0]), str(row["Ref"])))
    return rows


def write_cpl(rows: list[dict[str, str | float]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(format_cpl(rows), encoding="utf-8")


def format_cpl(rows: list[dict[str, str | float]]) -> str:
    # Match kicad-cli pcb export pos --format csv quoting.
    lines = ["Ref,Val,Package,PosX,PosY,Rot,Side"]
    for row in rows:
        lines.append(
            ",".join(
                [
                    f'"{row["Ref"]}"',
                    f'"{row["Val"]}"',
                    f'"{row["Package"]}"',
                    f'{row["PosX"]:.6f}',
                    f'{row["PosY"]:.6f}',
                    f'{row["Rot"]:.6f}',
                    row["Side"],  # type: ignore[arg-type]
                ]
            )
        )
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify fab CPL matches PCB")
    parser.add_argument("--pcb", type=Path, default=PCB)
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args(argv)

    text = args.pcb.read_text(encoding="utf-8")
    rows = parse_placements(text)
    if not rows:
        print("no placeable footprints found", file=sys.stderr)
        return 1

    expected = format_cpl(rows)
    if args.check:
        if not args.out.is_file():
            print(f"missing {args.out}", file=sys.stderr)
            return 1
        existing = args.out.read_text(encoding="utf-8")
        if existing != expected:
            print("CPL out of date versus PCB placements", file=sys.stderr)
            print("--- expected ---", file=sys.stderr)
            print(expected, file=sys.stderr)
            print("--- found ---", file=sys.stderr)
            print(existing, file=sys.stderr)
            return 1
        print(f"OK: {args.out} matches {args.pcb.name} ({len(rows)} parts)")
        return 0

    args.out.write_text(expected, encoding="utf-8")
    print(f"wrote {args.out} ({len(rows)} parts)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
