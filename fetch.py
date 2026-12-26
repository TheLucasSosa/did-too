"""Download only the pinned Qwen files. Run explicitly on a new machine."""
from pathlib import Path
from subprocess import run

from story import SNAPSHOT, digest, require, verify_snapshot

if __name__ == "__main__":
    target = Path(".model")
    target.mkdir(exist_ok=True)
    for name, sha in SNAPSHOT["files"].items():
        path = target / name
        if path.exists():
            require(digest(path) == sha, f"Existing {name} failed verification")
            continue
        print(f"Fetching {name}", flush=True)
        url = f"https://huggingface.co/{SNAPSHOT['repository']}/resolve/{SNAPSHOT['revision']}/{name}"
        temp = target / (name + ".part")
        run(["curl", "--fail", "--location", "--proto", "=https", "--proto-redir", "=https",
             "--retry", "2", "--output", str(temp), url], check=True)
        require(digest(temp) == sha, f"Downloaded {name} failed verification")
        temp.replace(path)
    verify_snapshot(target)
