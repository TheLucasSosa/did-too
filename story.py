"""Render the one demonstration story. All spans are zero-based and half-open."""
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SNAPSHOT = json.loads((ROOT / "snapshot.json").read_text())
COLORS = ("green", "yellow")
PEOPLE = ("Paul", "Sam")
FORMS = {"ellipsis": "did too", "overt": "chose the same tile"}
SITES = ("clean", "identity", "before", "cue", "predicate", "after", "suffix")
INSTRUCTION = "Read the record. Answer with just the requested attribute word."
CHECKS = (
    "What is two plus two? Answer with one digit.",
    "Write only the word winter.",
    "Which is a fruit, a pear or a shoe? Answer with one word.",
    "Repeat just this word: café",
)
STOP = 151645
CAP = 8


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def verify_snapshot(directory, tokenizer_only=False):
    for name, sha in SNAPSHOT["files"].items():
        if tokenizer_only and name.startswith("model."):
            continue
        require(digest(directory / name) == sha, f"Unexpected file contents for {name}")
    if not tokenizer_only:
        require({p.name for p in directory.glob("model*.safetensors")} == {"model.safetensors"},
                "Use a dedicated model directory with only the pinned checkpoint")


def chat(tok, text):
    messages = [{"role": "user", "content": text}]
    opts = dict(add_generation_prompt=True, enable_thinking=False)
    prompt = tok.apply_chat_template(messages, tokenize=False, **opts)
    ids = tok.encode(prompt, add_special_tokens=False)
    require(ids == tok.apply_chat_template(messages, tokenize=True, return_dict=False, **opts),
            "Template and manual encoding disagree")
    require(prompt == f"<|im_start|>user\n{text}<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n",
            "Unexpected assistant or thinking boundary")
    require(tok.decode(ids, skip_special_tokens=False) == prompt, "Round trip failed")
    require(tok.eos_token_id == STOP and tok.convert_tokens_to_ids("<|im_start|>") == 151644,
            "Special IDs changed")
    return prompt, ids


def render(tok, form, color):
    phrase = FORMS[form]
    story = ("The gallery had one tile of each color, all fixed to the wall. "
             f"Paul chose the {color} tile in the main hall, and Sam {phrase} after lunch. "
             "The floor was clean and dry.")
    start = INSTRUCTION + "\n\n" + story + "\n\n"
    suffixes, answers = {}, {}
    prefix = None
    for person in PEOPLE:
        question = f"What color tile did {person} choose?"
        text, ids = chat(tok, start + question)
        pre = tok.encode(text[:text.index(question)], add_special_tokens=False)
        require(ids[:len(pre)] == pre and (prefix is None or pre == prefix),
                "The cached record must be an exact prefix of both full prompts")
        prefix = pre
        suffixes[person] = dict(question=question, ids=ids[len(pre):], prompt=text)
        for word in COLORS:
            alternatives = {}
            for variant in (word, " " + word, word.title(), " " + word.title()):
                full = tok.encode(text + variant, add_special_tokens=False)
                require(full[:len(ids)] == ids, f"Answer straddles the prompt for {variant!r}")
                alternatives[variant] = full[len(ids):]
            require(len(alternatives[word]) == 1, "Need one bare answer ID")
            require(answers.setdefault(word, alternatives) == alternatives, "Answer ID drift")

    def locate(fragment):
        needle = tok.encode(" " + fragment, add_special_tokens=False)
        hits = [i for i in range(len(prefix)) if prefix[i:i+len(needle)] == needle]
        require(len(hits) == 1, f"Ambiguous or missing span: {fragment}")
        return [hits[0], hits[0] + len(needle)]

    edit, end = locate(color)
    require(end == edit + 1, "The color must occupy one input ID")
    name = locate(PEOPLE[1])
    cue = locate("did too" if form == "ellipsis" else "same tile")
    predicate = locate("did too after lunch" if form == "ellipsis" else phrase)
    before, after = locate("in the main hall"), locate("was clean and dry")
    require(all(b-a == 4 for a,b in (before, predicate, after)), "Window width changed")
    require(end <= before[0] < before[1] <= name[0] < name[1] == predicate[0]
            <= cue[0] < cue[1] <= predicate[1] <= after[0] < after[1] <= len(prefix)
            and cue[1] - cue[0] == 2, "Windows overlap or include an actor")
    ranges = dict(clean=None, identity=predicate, before=before, cue=cue,
                  predicate=predicate, after=after, suffix=[end, len(prefix)])
    return dict(form=form, color=color, story=story, prefix=prefix, edit=edit,
                tokens=[tok.decode([i]) for i in prefix], queries=suffixes,
                answers=answers, spans=ranges)


def prepare(tok):
    docs = {}
    for form in FORMS:
        pair = docs[form] = {c: render(tok, form, c) for c in COLORS}
        a, b = pair.values()
        changed = [i for i, (x, y) in enumerate(zip(a["prefix"], b["prefix"], strict=True)) if x != y]
        require(changed == [a["edit"]] == [b["edit"]] and a["spans"] == b["spans"],
                "Edits must differ at exactly one aligned token")
        require(a["answers"] == b["answers"], "Different answer boundaries")
        for person in PEOPLE:
            require(a["queries"][person]["ids"] == b["queries"][person]["ids"], "Question drift")
            for color, doc in pair.items():
                other = next(w for w in COLORS if w != color)
                require(not re.search(rf"\b{other}\b", doc["queries"][person]["prompt"], re.I),
                        "Old answer visible in the recipient")
    return docs


def score(text, stopped, gold):
    cleaned = text.strip().casefold().removesuffix(".")
    valid = stopped and cleaned.isalpha()
    return dict(well_formed=valid, correct=valid and cleaned == gold, capped=not stopped)
