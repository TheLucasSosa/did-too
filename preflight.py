"""Freeze rendered inputs without importing MLX or touching weights."""
from pathlib import Path
import argparse
import json
from transformers import AutoTokenizer

from story import CHECKS, chat, prepare, verify_snapshot, ROOT, require


def plan(directory):
    verify_snapshot(directory, tokenizer_only=True)
    tok = AutoTokenizer.from_pretrained(directory, local_files_only=True, trust_remote_code=False)
    for text in CHECKS:
        chat(tok, text)
    return prepare(tok)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", type=Path, default=Path(".model"))
    parser.add_argument("--freeze", action="store_true")
    args = parser.parse_args()
    docs = plan(args.model)
    path = ROOT / "inputs.json"
    if args.freeze:
        with path.open("x") as f:
            json.dump(docs, f, indent=2)
            f.write("\n")
    require(docs == json.loads(path.read_text()), "Inputs disagree with the frozen plan")
    for form, pair in docs.items():
        for color, doc in pair.items():
            print(form, color, doc["edit"], doc["prefix"][doc["edit"]], doc["answers"][color])
            print({k: "".join(doc["tokens"][slice(*v)]) for k,v in doc["spans"].items() if v})
