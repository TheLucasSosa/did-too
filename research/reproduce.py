"""Run one frozen pilot on Apple silicon and score a new, separate trace."""
import argparse
from pathlib import Path
import subprocess
import sys

from workspace import ROOT, PILOTS, archived_path, scorer, workspace


def reproduce(pilot, model, output):
    import fcntl

    if not __debug__:
        raise RuntimeError("Enable Python assertions for the original checks")
    output = output.resolve()
    if output.suffix != ".jsonl":
        raise ValueError("Specify a new .jsonl file")
    for suffix in (".jsonl", ".summary.json", ".pairs.csv"):
        target = output.with_suffix(suffix)
        if target.exists():
            raise FileExistsError(target)
    output.parent.mkdir(parents=True, exist_ok=True)
    lock = ROOT / ".pilot" / "inference.lock"
    lock.parent.mkdir(exist_ok=True)
    with lock.open("a") as handle, workspace(model) as root:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        folder = root / archived_path(pilot)
        # Each runner opens its output exclusively. Keep even a partial log on error.
        for script in (folder / "run.py", scorer(folder)):
            subprocess.run([sys.executable, script, output], cwd=root, check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pilot", choices=sorted(PILOTS))
    parser.add_argument("--model", type=Path, default=ROOT.parent / ".model")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    reproduce(args.pilot, args.model, args.out)
