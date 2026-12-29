"""Verify the standalone Atrium mod and build a local test package."""

import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parent
LIBRARY = Path("DLLMods/realrack-aula")
PACK = Path("Furniture/realrack-aula")
MATERIALS = Path("Materials/realrack-aula")
CHECKS = ROOT / "checks"
ASSEMBLY = "RealRackAulaMotion"
SOURCES = sorted((ROOT / LIBRARY).glob("*.cs")) + sorted((ROOT / "shared").glob("*.cs"))


def check_assets(work):
    generated = work / "generated"
    subprocess.run([sys.executable, "-B", ROOT / "generate.py", "--output", generated], check=True)
    for folder in (PACK, MATERIALS):
        tracked = {p.name: p for p in (ROOT / folder).iterdir() if p.is_file()}
        replica = {p.name: p for p in (generated / folder).iterdir()}
        differing = sorted(tracked.keys() ^ replica.keys())
        differing += sorted(name for name in tracked.keys() & replica.keys()
                            if tracked[name].read_bytes() != replica[name].read_bytes())
        if differing:
            raise SystemExit(f"Generated assets differ in {folder}: {', '.join(differing)}")
    print("Furniture and materials match the generated assets.", flush=True)
    for check in sorted(CHECKS.glob("check-aula-*.py")):
        subprocess.run([sys.executable, "-B", check], cwd=ROOT, check=True)


def compile_mod(game, work):
    env = dict(os.environ, SOFTWARE_INC_PATH=str(game), PACK=str(ROOT / PACK), CHECKS=str(CHECKS))
    tests = {
        "CatalogTest": "Passed ",
        "AtriumRuntimeTest": "Passed ",
        "ObjCheck": f"{len(list((ROOT / PACK).glob('*.obj')))} files,",
    }
    for name in (ASSEMBLY, *tests):
        sources = SOURCES if name == ASSEMBLY else [CHECKS / (name + ".cs"), *SOURCES]
        result = subprocess.run([sys.executable, "-B", ROOT / "tools/compile.py", name, *sources],
                                cwd=work, env=env, text=True, stdout=subprocess.PIPE, check=True)
        if name == ASSEMBLY:
            print(f"Compiled {ASSEMBLY}.dll.", flush=True)
        else:
            print(result.stdout.strip(), flush=True)
            if not result.stdout.startswith(tests[name]):
                raise SystemExit(f"Failed: {name}")


def package(work):
    destination = ROOT / "dist/Atrium-Testpaket.zip"
    destination.parent.mkdir(exist_ok=True)
    files = [ROOT / "README.md"]
    for folder in (ROOT / "docs", ROOT / PACK, ROOT / MATERIALS):
        files.extend(sorted(path for path in folder.iterdir() if path.is_file()))
    with tempfile.TemporaryDirectory(dir=destination.parent) as stage:
        archive = Path(stage) / destination.name
        with ZipFile(archive, "w", ZIP_DEFLATED) as output:
            output.write(work / (ASSEMBLY + ".dll"), LIBRARY / (ASSEMBLY + ".dll"))
            for path in files:
                output.write(path, path.relative_to(ROOT))
        with ZipFile(archive) as output:
            if output.testzip() is not None:
                raise SystemExit("Invalid package")
        archive.replace(destination)
    print(destination)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, default=os.getenv("SOFTWARE_INC_PATH"))
    args = parser.parse_args()
    if not args.game or not (args.game / "Software Inc_Data/Managed/Assembly-CSharp.dll").is_file():
        parser.error("Provide the Software Inc installation via --game or SOFTWARE_INC_PATH")
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        check_assets(work)
        compile_mod(args.game.resolve(), work)
        package(work)
