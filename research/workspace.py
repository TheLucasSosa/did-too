"""Recreate the path names recorded by the original runners, outside the checkout."""
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil

ROOT = Path(__file__).resolve().parent
TOPICS = {
    "reference": range(1, 8),
    "retrieval": range(8, 13),
    "ordering": range(13, 16),
    "binding": range(16, 24),
    "repair": range(24, 34),
}
PILOTS = {f"p{i:02d}": ROOT / topic / f"p{i:02d}"
          for topic, numbers in TOPICS.items() for i in numbers}
PILOTS["p14dev"] = ROOT / "ordering/p14dev"

# The hashed inputs use paths relative to the original experiment workspace.
# Keep this translation here so no trace, manifest or frozen code needs editing.
def archived_path(name):
    number = int(name[1:3])
    if number >= 32:
        return Path("records") / name
    group = ("overnight" if number <= 7 else "morning" if number <= 12
             else "followup" if number <= 14 else "daytime")
    return Path(group) / name


def scorer(folder):
    return folder / ("score.py" if (folder / "score.py").is_file() else "summarize.py")


SHARED = {
    "overnight": ("reference", ("audit.py", "paired_report.py", "verify.py")),
    "morning": ("retrieval", ("auditlib.py", "verify.py")),
    "followup": ("ordering", ("tags.py", "verify_tags.py")),
}


@contextmanager
def workspace(model=None):
    """Use real files for scripts that resolve __file__, and never copy model weights."""
    with TemporaryDirectory(prefix="did-too-") as directory:
        root = Path(directory)
        for name, source in PILOTS.items():
            shutil.copytree(source, root / archived_path(name),
                            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store"))
        for group, (topic, files) in SHARED.items():
            for file in files:
                shutil.copyfile(ROOT / topic / file, root / group / file)
        for group in ("followup", "daytime"):
            shutil.copyfile(ROOT / "runtime.py", root / group / "runtime.py")
        demo = root / "did-too"
        demo.mkdir()
        for file in ("demo.py", "story.py", "requirements.txt", "snapshot.json"):
            shutil.copyfile(ROOT.parent / file, demo / file)
        if model is not None:
            pilot = root / ".pilot"
            pilot.mkdir()
            (pilot / "qwen").symlink_to(Path(model).resolve(strict=True), target_is_directory=True)
        yield root
