"""Compare standalone civilian study artifacts against the pinned original."""

import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
from zipfile import ZIP_DEFLATED, ZipFile


SOURCE_REVISION = "98f5c515602d6a5f3428cb543b7c2596f46ca887"
BOARD = "ism-satellite-bus"
MODEL = "bus_study"
EXAMPLE = "power_budget_examples.py"
LAYERS = "F.Cu,B.Cu,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts,F.Paste,B.Paste"


def git(directory, *arguments):
    return subprocess.check_output(["git", "-C", str(directory), *arguments])


def digest(contents):
    return hashlib.sha256(contents).hexdigest()


def source_hashes(source, destination):
    names = git(source, "ls-tree", "-rz", "--name-only", "HEAD", "--", ".").decode().split("\0")
    checked = {}
    for name in filter(None, names):
        original = (source / name).read_bytes()
        migrated = (destination / name).read_bytes()
        if original != migrated:
            raise AssertionError(f"Content differs for source file {name}")
        checked[name] = digest(original)
    if not checked:
        raise AssertionError("Original study contains no tracked files")
    return checked


def normalized(path, contents):
    if path.suffix in {".json", ".gbrjob"}:
        data = json.loads(contents)
        data.pop("date", None)
        if path.suffix == ".gbrjob":
            data["Header"].pop("CreationDate", None)
        elif isinstance(data.get("source"), str):
            data["source"] = Path(data["source"]).name
        return json.dumps(data, sort_keys=True).encode()
    if path.suffix in {".gbr", ".gbl", ".gbs", ".gbp", ".gbo", ".gm1",
                       ".gtl", ".gts", ".gtp", ".gto", ".drl"}:
        return b"\n".join(
            re.sub(
                rb"^(G04 Created by KiCad \(PCBNEW [^)]+\)) date \d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}\*$",
                rb"\1*", re.sub(rb"^(; DRILL file \{[^}]+\}) date \S+$", rb"\1", line)
            )
            for line in contents.splitlines()
            if not re.match(rb"^(%TF\.CreationDate,|G04 #@! TF\.CreationDate,|; #@! TF\.CreationDate,)", line)
        )
    return contents


def output_hashes(output):
    return {
        str(path.relative_to(output)): digest(normalized(path, path.read_bytes()))
        for path in sorted(output.rglob("*"))
        if path.is_file() and path.name != "commands.log" and path.suffix != ".zip"
    }


def run_outputs(study, output):
    (output / "fab").mkdir(parents=True)
    pcb = f"kicad/{BOARD}.kicad_pcb"
    schematic = f"kicad/{BOARD}.kicad_sch"
    commands = [
        (["kicad-cli", "sch", "erc", "--format", "json", "--severity-all", "--exit-code-violations",
          "-o", str(output / "erc.json"), schematic], {0, 5}),
        (["kicad-cli", "pcb", "drc", "--format", "json", "--severity-all", "--exit-code-violations",
          "-o", str(output / "drc.json"), pcb], {0, 5}),
        (["kicad-cli", "pcb", "export", "gerbers", "-o", str(output / "fab") + "/",
          "-l", LAYERS, pcb], {0}),
        (["kicad-cli", "pcb", "export", "drill", "-o", str(output / "fab") + "/",
          "--format", "excellon", "--excellon-units", "mm", pcb], {0}),
        (["kicad-cli", "pcb", "export", "pos", "-o", str(output / "centroid.csv"),
          "--format", "csv", "--units", "mm", "--side", "both", pcb], {0}),
        (["openscad", "-o", str(output / f"{MODEL}.stl"), f"shell/{MODEL}.scad"], {0}),
        ([sys.executable, "-B", f"docs/{EXAMPLE}"], {0}),
    ]
    failures = []
    exit_codes = {}
    with (output / "commands.log").open("w", encoding="utf-8") as log:
        for command, allowed in commands:
            result = subprocess.run(command, cwd=study, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    text=True, encoding="utf-8", errors="replace", check=False,
                                    env={**os.environ, "LC_ALL": "C.UTF-8", "TZ": "UTC"})
            display = shlex.join(command)
            log.write(f"$ {display}\n{result.stdout}\nExit: {result.returncode}\n")
            exit_codes[" ".join(command[:3]) if command[0] == "kicad-cli" else Path(command[0]).name] = result.returncode
            if result.returncode not in allowed:
                failures.append([display, result.returncode])
            if command[0] == sys.executable:
                (output / "teaching-example.txt").write_text(result.stdout, encoding="utf-8")

    fab_files = sorted((output / "fab").iterdir())
    with ZipFile(output / f"{BOARD}-gerbers.zip", "w", compression=ZIP_DEFLATED) as archive:
        for path in fab_files:
            archive.write(path, path.name)
    expected = [output / "erc.json", output / "drc.json", output / "centroid.csv",
                output / f"{MODEL}.stl", output / "teaching-example.txt"]
    missing = [path.name for path in expected if not path.is_file() or path.stat().st_size == 0]
    if len(fab_files) < 11 or not any(path.suffix == ".drl" for path in fab_files):
        missing.append("nine Gerber layers, Gerber job, and drill data")
    return {"failures": failures, "exit_codes": exit_codes, "missing": missing, "hashes": output_hashes(output)}


def main():
    source = Path(sys.argv[1]).resolve()
    destination = Path(__file__).resolve().parent.parent
    output = Path(sys.argv[2]).resolve()
    output.mkdir(parents=True, exist_ok=True)
    if git(source, "rev-parse", "HEAD").decode().strip() != SOURCE_REVISION:
        raise AssertionError("Unexpected original checkout revision")
    source_files = source_hashes(source, destination)
    original = run_outputs(source, output / "original")
    migrated = run_outputs(destination, output / "destination")
    passed = (not original["failures"] and not migrated["failures"] and not original["missing"]
              and not migrated["missing"] and original["exit_codes"] == migrated["exit_codes"]
              and original["hashes"] == migrated["hashes"])
    with ZipFile(source / "fab" / f"{BOARD}-gerbers.zip") as archive:
        checked_in_gerbers = {
            name: digest(normalized(Path(name), archive.read(name)))
            for name in archive.namelist()
        }
    rebuilt_gerbers = {
        name.removeprefix("fab/"): checksum for name, checksum in original["hashes"].items()
        if name.startswith("fab/")
    }
    historical_matches = {
        "gerbers_and_drills": checked_in_gerbers == rebuilt_gerbers,
        "centroid_csv": source_files[f"fab/{BOARD}-cpl.csv"] == original["hashes"].get("centroid.csv"),
        "stl": source_files[f"mechanical/{MODEL}.stl"] == original["hashes"].get(f"{MODEL}.stl"),
    }
    summary = {
        "checked_in_exports_match_fresh_original": historical_matches,
        "source_revision": SOURCE_REVISION,
        "destination_revision": git(destination, "rev-parse", "HEAD").decode().strip(),
        "toolchain": {
            tool: subprocess.check_output(command, stderr=subprocess.STDOUT, text=True).strip()
            for tool, command in {"kicad-cli": ["kicad-cli", "version"],
                                  "openscad": ["openscad", "--version"],
                                  "python": [sys.executable, "--version"]}.items()
        },
        "source_file_sha256": source_files,
        "original": original,
        "destination": migrated,
        "passed": passed,
    }
    (output / "parity.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Civilian study parity: {'passed' if passed else 'failed'}")
    if not passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
